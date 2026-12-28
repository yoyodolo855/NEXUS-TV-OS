// SPDX-License-Identifier: Apache-2.0
// Phase 4 diagnostic initramfs /kexec-load — legacy kexec_load helper.
//
// WHAT THIS IS
//   A dependency-free argument parser and segment *planner* for the arm64
//   legacy kexec_load(2) syscall (__NR_kexec_load = 104, KEXEC_ARCH_AARCH64 =
//   183 << 16). It validates its inputs, prints the exact kexec_segment array
//   it would submit, and exits without touching the kernel. Dry-run is the only
//   supported action; -e/--exec is parsed for CLI compatibility but is refused,
//   because submitting a raw Image without a purgatory is not a correct load.
//
// WHAT THIS IS NOT — read before trusting it
//   This tool does NOT guarantee that the supplied image will boot, that its
//   memory placement is usable, or that this board's firmware/U-Boot will let
//   a second kernel run. It cannot: the arm64 legacy kexec_load ABI is not a
//   "copy these files to these physical addresses and jump" contract.
//
//   Verified against the pinned NEXUS kernel tree (6.1.172) on the build VM:
//     include/uapi/linux/kexec.h          struct kexec_segment / KEXEC_ARCH_*
//     include/uapi/asm-generic/unistd.h   __NR_kexec_load 104
//     kernel/kexec.c                      sys_kexec_load flags + arch check
//     kernel/kexec_core.c                 sanity_check_segment_list()
//     arch/arm64/include/asm/kexec.h      KEXEC_ARCH, KEXEC_CONTROL_PAGE_SIZE
//     arch/arm64/kernel/machine_kexec.c   machine_kexec() relocation path
//     arch/arm64/kernel/relocate_kernel.S arm64_relocate_new_kernel
//
//   The relocation stream the kernel executes (image->head) is built from the
//   *destinations* in the submitted segments and interpreted as an indirection
//   table: page-aligned words tagged IND_DESTINATION / IND_SOURCE /
//   IND_INDIRECTION / IND_DONE (include/linux/kexec.h). image->start is the
//   value the caller passes as `entry`, and arm64_relocate_new_kernel jumps to
//   it with x0=DTB address, x1..x3 = 0, MMU off. In the kexec-tools world
//   userspace therefore supplies a *purgatory* blob linked at a known physical
//   address, and entry points into it; purgatory then branches to the kernel
//   with the DT/initrd addresses it was templated with. This utility does not
//   synthesise a purgatory or any arm64 relocation/purgatory code. Feeding it
//   a raw Image plus auxiliary files and treating it as a bootable plan would
//   be wrong. This utility therefore refuses -e rather than submitting a plan
//   that merely looks complete: a real loader needs a purgatory fed to
//   kexec_load and a matching reboot with LINUX_REBOOT_CMD_KEXEC. That
//   limitation is deliberate and is documented, not hidden.
//
// SAFETY / SCOPE
//   - Reads only. Every path is opened O_RDONLY|O_NOFOLLOW and must be a
//     regular file; nothing is written to storage.
//   - Files larger than NX_MAX_FILE (64 MiB) and an empty/absent kernel are
//     refused before any syscall is prepared.
//   - Requires explicit arguments; there are no implicit defaults.
//   - Does not require PID 1. Loading an image is harmless until a reboot with
//     LINUX_REBOOT_CMD_KEXEC, which this tool never performs.
//
// BUILD
//   Cross (diagnostic ramdisk): aarch64-linux-gnu-gcc -Os -Wall -Wextra
//     -Werror -static-pie kexec-load.c
//   Host (tests, parser/planner only): cc -DKEXEC_LOAD_HOST kexec-load.c
//     The host build only changes diagnostics-related preprocessor branches; the
//     parser and planner do not use any kernel ABI, so they run unchanged.
// glibc hides open(2) flags such as O_NOFOLLOW and O_CLOEXEC behind a feature
// macro under -std=c11. It must precede the first libc header; placing it after
// any include silently has no effect and gcc 13 then rejects the flags.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

// The legacy kexec_load(2) ABI this tool targets (arming is out of scope, so
// the real syscall is not issued here). Values transcribed from the pinned
// uapi headers; see the header comment for the exact files.
//
// __NR_kexec_load            = 104  (include/uapi/asm-generic/unistd.h)
// KEXEC_ARCH_AARCH64         = 183 << 16 (include/uapi/linux/kexec.h)
// struct kexec_segment is a fixed uapi layout; do not reorder or widen it.
struct kexec_segment {
    const void *buf;
    size_t bufsz;   // __kernel_size_t is 8 bytes on arm64
    const void *mem;
    size_t memsz;
};

#define NX_KEXEC_ARCH_AARCH64 (183UL << 16)
#define NX_KEXEC_SEGMENT_MAX  16

// Kernels only require segment mem/memsz to be page aligned; 4 KiB is the
// arm64 default granule and the diagnostic image is built for it.
#define NX_PAGE_SIZE 4096UL
#define NX_MAX_FILE  (64UL * 1024UL * 1024UL)

// Exit codes: 0 plan ok, 1 runtime refusal (-e/--exec), 2 usage/argument
// error, 3 input validation refusal.
enum {
    NX_EXIT_OK = 0,
    NX_EXIT_RUNTIME = 1,
    NX_EXIT_USAGE = 2,
    NX_EXIT_REFUSED = 3,
};

// One planned input file plus its kernel-facing destination.
struct nx_input {
    const char *path;   // NULL when not supplied
    size_t size;        // st_size, 0 when absent
};

struct nx_plan {
    struct nx_input kernel;
    struct nx_input initrd;
    struct nx_input dtb;
    const char *cmdline;   // NULL when not supplied
    int exec;              // -e/--exec
    int dry_run;           // --dry-run forces planning even with -e
};

// ---- Small output helpers (no printf dependency on the ramdisk build) ------
static void out(const char *s) { fputs(s, stdout); }
static void err(const char *s) { fputs(s, stderr); }

static void put_size(size_t v)
{
    char t[32];
    size_t n = 0;
    do {
        t[n++] = (char)('0' + (v % 10));
        v /= 10;
    } while (v && n < sizeof t);
    while (n)
        fputc(t[--n], stdout);
}

static void put_hex(size_t v, int width)
{
    static const char hx[] = "0123456789abcdef";
    char t[2 * sizeof(size_t) + 1];
    int n = 0;
    while (v && n < (int)(sizeof t - 1)) {
        t[n++] = hx[v & 0xf];
        v >>= 4;
    }
    while (n < width)
        t[n++] = '0';
    while (n)
        fputc(t[--n], stdout);
}

static int usage(const char *argv0)
{
    err("usage: ");
    err(argv0);
    err(" --kernel PATH [--initrd PATH] [--dtb PATH] [--cmdline STRING]"
        " [-e|--exec] [--dry-run]\n"
        "  Plans a legacy arm64 kexec_load(2) submission and prints it.\n"
        "  Dry-run is the only supported action: -e/--exec is refused because\n"
        "  this utility does not synthesise the required purgatory/relocation\n"
        "  stream. It does NOT prove the image boots. See kexec-load.c.\n");
    return NX_EXIT_USAGE;
}

// ---- Argument parsing (pure: no filesystem or syscall access) --------------
// Returns 0 on success, or an NX_EXIT_* code. On error *msg names the fault.
int nx_parse_args(int argc, char **argv, struct nx_plan *plan, const char **msg)
{
    int i;

    memset(plan, 0, sizeof *plan);
    *msg = NULL;

    for (i = 1; i < argc; i++) {
        const char *a = argv[i];
        const char *val = NULL;

        if (strcmp(a, "--help") == 0 || strcmp(a, "-h") == 0) {
            *msg = "help";
            return NX_EXIT_OK;
        }

        // Accept both "--flag VALUE" and "--flag=VALUE".
        if (strncmp(a, "--kernel", 8) == 0 && (a[8] == '\0' || a[8] == '=')) {
            val = a[8] == '=' ? a + 9 : (i + 1 < argc ? argv[++i] : NULL);
            if (!val || !*val) { *msg = "--kernel needs a path"; return NX_EXIT_USAGE; }
            if (plan->kernel.path) { *msg = "--kernel given twice"; return NX_EXIT_USAGE; }
            plan->kernel.path = val;
        } else if (strncmp(a, "--initrd", 8) == 0 && (a[8] == '\0' || a[8] == '=')) {
            val = a[8] == '=' ? a + 9 : (i + 1 < argc ? argv[++i] : NULL);
            if (!val || !*val) { *msg = "--initrd needs a path"; return NX_EXIT_USAGE; }
            if (plan->initrd.path) { *msg = "--initrd given twice"; return NX_EXIT_USAGE; }
            plan->initrd.path = val;
        } else if (strncmp(a, "--dtb", 5) == 0 && (a[5] == '\0' || a[5] == '=')) {
            val = a[5] == '=' ? a + 6 : (i + 1 < argc ? argv[++i] : NULL);
            if (!val || !*val) { *msg = "--dtb needs a path"; return NX_EXIT_USAGE; }
            if (plan->dtb.path) { *msg = "--dtb given twice"; return NX_EXIT_USAGE; }
            plan->dtb.path = val;
        } else if (strncmp(a, "--cmdline", 9) == 0 && (a[9] == '\0' || a[9] == '=')) {
            val = a[9] == '=' ? a + 10 : (i + 1 < argc ? argv[++i] : NULL);
            if (!val) { *msg = "--cmdline needs a value"; return NX_EXIT_USAGE; }
            if (plan->cmdline) { *msg = "--cmdline given twice"; return NX_EXIT_USAGE; }
            plan->cmdline = val;
        } else if (strcmp(a, "-e") == 0 || strcmp(a, "--exec") == 0) {
            plan->exec = 1;
        } else if (strcmp(a, "--dry-run") == 0) {
            plan->dry_run = 1;
        } else {
            *msg = "unknown argument";
            return NX_EXIT_USAGE;
        }
    }

    if (!plan->kernel.path) {
        *msg = "--kernel is required";
        return NX_EXIT_USAGE;
    }
    return NX_EXIT_OK;
}

// ---- Input validation: regular files, bounded, kernel non-empty ------------
// Opens read-only with O_NOFOLLOW, requires S_ISREG, enforces the size cap and
// (for the kernel) non-emptiness. Never writes. Returns 0 or NX_EXIT_REFUSED.
int nx_check_input(struct nx_input *in, int require_nonempty, const char **msg)
{
    struct stat st;
    int fd;

    if (!in->path) {
        if (require_nonempty) {
            *msg = "no kernel supplied";
            return NX_EXIT_REFUSED;
        }
        in->size = 0;
        return 0;
    }

    fd = open(in->path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) {
        *msg = "cannot open read-only";
        return NX_EXIT_REFUSED;
    }
    if (fstat(fd, &st) != 0) {
        close(fd);
        *msg = "cannot stat";
        return NX_EXIT_REFUSED;
    }
    close(fd);

    if (!S_ISREG(st.st_mode)) {
        *msg = "not a regular file";
        return NX_EXIT_REFUSED;
    }
    if (st.st_size < 0) {
        *msg = "negative size";
        return NX_EXIT_REFUSED;
    }
    if ((unsigned long long)st.st_size > (unsigned long long)NX_MAX_FILE) {
        *msg = "larger than 64 MiB cap";
        return NX_EXIT_REFUSED;
    }
    if (require_nonempty && st.st_size == 0) {
        *msg = "empty kernel";
        return NX_EXIT_REFUSED;
    }
    in->size = (size_t)st.st_size;
    return 0;
}

static size_t round_up_page(size_t v)
{
    size_t p = NX_PAGE_SIZE;
    return (v + p - 1) & ~(p - 1);
}

// ---- Segment planning ------------------------------------------------------
// Builds the kexec_segment array using the kernel's own constraints
// (sanity_check_segment_list): page-aligned mem and memsz, bufsz <= memsz, no
// two destinations overlapping, at most KEXEC_SEGMENT_MAX entries. The `buf`
// fields are set to the input path so the printed plan is self-describing; the
// real syscall substitutes mapped pages. Returns segment count, or 0 on error
// (with *msg set).
int nx_build_segments(const struct nx_plan *plan, struct kexec_segment *segs,
                      size_t dst, const char **msg)
{
    // Simple, transparent fixed order: kernel, initrd, dtb. Each is padded up
    // to a page so its memsz is aligned, and packed page-contiguously from
    // `dst`. This is a plan, not a validated placement.
    const struct nx_input *ins[3] = { &plan->kernel, &plan->initrd, &plan->dtb };
    size_t here = dst;
    int n = 0;

    if (segs == NULL || msg == NULL)
        return 0;

    for (int k = 0; k < 3; k++) {
        size_t memsz;
        if (!ins[k]->path)
            continue;
        if (n >= NX_KEXEC_SEGMENT_MAX) {
            *msg = "more than 16 segments";
            return 0;
        }
        memsz = round_up_page(ins[k]->size);
        if (memsz == 0)
            memsz = NX_PAGE_SIZE; // never emit a zero-length segment
        segs[n].buf = ins[k]->path;
        segs[n].bufsz = ins[k]->size;
        segs[n].mem = (const void *)here;
        segs[n].memsz = memsz;
        here += memsz;
        n++;
    }

    return n;
}

// Validate a built plan the way the kernel would (mirrors
// sanity_check_segment_list). Returns 0 if acceptable, NX_EXIT_REFUSED and a
// message otherwise.
int nx_validate_segments(const struct kexec_segment *segs, int n, const char **msg)
{
    if (n <= 0) { *msg = "no segments"; return NX_EXIT_REFUSED; }
    if (n > NX_KEXEC_SEGMENT_MAX) { *msg = "too many segments"; return NX_EXIT_REFUSED; }

    for (int i = 0; i < n; i++) {
        size_t ms = (size_t)segs[i].mem;
        size_t me = ms + segs[i].memsz;
        if (me < ms || (ms & (NX_PAGE_SIZE - 1)) || (me & (NX_PAGE_SIZE - 1))) {
            *msg = "destination not page aligned";
            return NX_EXIT_REFUSED;
        }
        if (segs[i].bufsz > segs[i].memsz) {
            *msg = "bufsz exceeds memsz";
            return NX_EXIT_REFUSED;
        }
    }
    for (int i = 0; i < n; i++) {
        size_t ms = (size_t)segs[i].mem, me = ms + segs[i].memsz;
        for (int j = 0; j < i; j++) {
            size_t ps = (size_t)segs[j].mem, pe = ps + segs[j].memsz;
            if (me > ps && ms < pe) {
                *msg = "overlapping destinations";
                return NX_EXIT_REFUSED;
            }
        }
    }
    return 0;
}

static void print_plan(const struct nx_plan *plan, const struct kexec_segment *segs,
                       int n, size_t entry)
{
    out("kexec-load: plan (dry-run unless --exec succeeded)\n");
    out("  arch   = KEXEC_ARCH_AARCH64 (0x");
    put_hex(NX_KEXEC_ARCH_AARCH64, 8);
    out(")\n");
    out("  entry  = ");
    put_hex(entry, 8);
    out(" (not synthesised; no purgatory generated)\n");
    out("  cmdline= ");
    out(plan->cmdline ? plan->cmdline : "(none)");
    out("\n");
    out("  segments = ");
    put_size((size_t)n);
    out("\n");
    for (int i = 0; i < n; i++) {
        out("    [");
        put_size((size_t)i);
        out("] buf=");
        out((const char *)segs[i].buf);
        out(" bufsz=");
        put_size(segs[i].bufsz);
        out(" mem=0x");
        put_hex((size_t)segs[i].mem, 8);
        out(" memsz=0x");
        put_hex(segs[i].memsz, 8);
        out("\n");
    }
    out("kexec-load: NOTE purgatory/relocation is not generated; this plan alone "
        "is not a validated boot. Refusing to call it complete.\n");
}

int main(int argc, char **argv)
{
    static struct kexec_segment segs[NX_KEXEC_SEGMENT_MAX];
    struct nx_plan plan;
    const char *msg = NULL;
    size_t base = NX_PAGE_SIZE; // destination base; page 0 is never used
    size_t entry;
    int rc, n;

    rc = nx_parse_args(argc, argv, &plan, &msg);
    if (msg && strcmp(msg, "help") == 0) {
        usage(argv[0]);
        return NX_EXIT_OK;
    }
    if (rc != NX_EXIT_OK) {
        if (msg && strcmp(msg, "help") != 0) {
            err("kexec-load: ");
            err(msg);
            err("\n");
        }
        return usage(argv[0]);
    }

    if ((rc = nx_check_input(&plan.kernel, 1, &msg)) ||
        (rc = nx_check_input(&plan.initrd, 0, &msg)) ||
        (rc = nx_check_input(&plan.dtb, 0, &msg))) {
        err("kexec-load: refuse: ");
        err(msg);
        err("\n");
        return rc;
    }

    n = nx_build_segments(&plan, segs, base, &msg);
    if (n == 0 || nx_validate_segments(segs, n, &msg) != 0) {
        err("kexec-load: refuse: ");
        err(msg ? msg : "invalid plan");
        err("\n");
        return NX_EXIT_REFUSED;
    }

    // Entry is the first destination; callers that know better must supply a
    // real purgatory. Kept explicit so the print says it is not synthesised.
    entry = (size_t)segs[0].mem;
    print_plan(&plan, segs, n, entry);

    if (!plan.exec || plan.dry_run)
        return NX_EXIT_OK;

    err("kexec-load: -e is refused by design on this build: a purgatory/relocation"
        " stream is required and this utility does not generate one.\n");
    return NX_EXIT_RUNTIME;
}
