// SPDX-License-Identifier: Apache-2.0
// Phase 4 diagnostic initramfs /init (PID 1).
//
// Emits the legacy NEXUS_DIAG lines verbatim to fd 1 *and* mirrors them into
// /dev/kmsg, so both become real printk records that pstore CONSOLE and
// netconsole can capture. Also emits an early greppable marker, best-effort
// effective-DTB proof, and one /dev/pmsg0 marker that survives a warm reboot
// into pstore.
//
// Hard constraints honoured by construction:
//   - no libc stdio/printf; only open/read/write/close/fstat/getpid/uname/mount
//   - one read-only procfs mount (MS_RDONLY|MS_NOSUID|MS_NODEV|MS_NOEXEC) so the
//     effective device tree is readable at /proc/device-tree; no block device,
//     no other mount, nothing written to any filesystem
//   - writes only to fd 1, /dev/kmsg and /dev/pmsg0
//   - no malloc, no threads, no locale
//
// /dev/pmsg0 is deliberately NOT a static device node in the ramdisk: pstore
// registers it with a dynamic major (register_chrdev(0, ...)), so a guessed
// major could open an unrelated device. devtmpfs provides it on a board with
// a live ramoops backend; when it is absent the pmsg step is skipped.
#include <fcntl.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <unistd.h>

#define KMSG     "/dev/kmsg"
#define PMSG     "/dev/pmsg0"
#define FDT_BA   "/proc/device-tree/chosen/bootargs"
#define FDT_NAM  "/proc/device-tree/name"
#define FDT_COMP "/proc/device-tree/compatible"
#define SYS_FDT  "/sys/firmware/fdt"
// The lab packer tags each of the two embedded DTB copies with one string here,
// so a boot can say which tree the loader passed. See BOOT_LOG_CAPTURE.md.
#define FDT_MARK "/proc/device-tree/reserved-memory/nexus-ramboot-marker/nexus,present"

// Seconds the diagnostic init idles before panicking back to the normal boot path.
#define NEXUS_DIAG_IDLE_SECONDS 60

// Retry short writes; never aborts the caller. Returns 0 on success.
static int wr_all(int fd, const char *p, size_t n)
{
    while (n > 0) {
        ssize_t w = write(fd, p, n);
        /* A zero-byte return makes no progress; treat it as failure so PID 1
           cannot spin forever on a device that accepts the call and writes nothing. */
        if (w <= 0)
            return -1;
        p += (size_t)w;
        n -= (size_t)w;
    }
    return 0;
}

static void wr_str(int fd, const char *s) { wr_all(fd, s, strlen(s)); }

// One printk record into /dev/kmsg. "<6>" pins KERN_INFO so the record is not
// filtered and is stored as a level-6 kmsg record.
static void kmsg_line(const char *s)
{
    int k = open(KMSG, O_WRONLY | O_CLOEXEC);
    if (k < 0)
        return;
    wr_str(k, "<6>");
    wr_str(k, s);
    wr_str(k, "\n");
    close(k);
}

// The legacy pair: verbatim to fd 1 (console) plus a /dev/kmsg mirror.
static void say(const char *s)
{
    wr_str(STDOUT_FILENO, s);
    wr_str(STDOUT_FILENO, "\n");
    kmsg_line(s);
}

// Bounded append helpers: never write at index >= cap.
static size_t put_str(char *b, size_t cap, size_t o, const char *s)
{
    while (*s && o + 1 < cap)
        b[o++] = *s++;
    return o;
}

static size_t put_ll(char *b, size_t cap, size_t o, long long v)
{
    char t[24];
    size_t n = 0;
    /* Negate in unsigned arithmetic: -LLONG_MIN would otherwise overflow a signed
       long long (undefined behaviour). */
    unsigned long long u = v < 0 ? 0ULL - (unsigned long long)v : (unsigned long long)v;
    if (v < 0 && o + 1 < cap)
        b[o++] = '-';
    do {
        t[n++] = (char)('0' + (u % 10u));
        u /= 10u;
    } while (u && n < sizeof t);
    while (n && o + 1 < cap)
        b[o++] = t[--n];
    return o;
}

static size_t put_hex2(char *b, size_t cap, size_t o, unsigned char c)
{
    static const char hx[] = "0123456789abcdef";
    if (o + 1 < cap) b[o++] = hx[c >> 4];
    if (o + 1 < cap) b[o++] = hx[c & 0xf];
    return o;
}

// Log "<lab> <path> size=<st_size>" for any readable file.
static void log_size(const char *lab, const char *path)
{
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    struct stat st;
    int ok;
    char l[128];
    size_t o = 0, cap = sizeof l;

    if (fd < 0)
        return;
    ok = (fstat(fd, &st) == 0);
    close(fd);
    if (!ok)
        return;
    o = put_str(l, cap, o, lab);
    o = put_str(l, cap, o, " ");
    o = put_str(l, cap, o, path);
    o = put_str(l, cap, o, " size=");
    o = put_ll(l, cap, o, (long long)st.st_size);
    l[o] = '\0';
    kmsg_line(l);
}

// Log "<lab> <path> first8=<hex>" for the first up to 8 bytes of a file.
static void log_first8(const char *lab, const char *path)
{
    unsigned char b[8];
    char l[128];
    size_t o = 0, cap = sizeof l;
    ssize_t r, i;
    int fd = open(path, O_RDONLY | O_CLOEXEC);

    if (fd < 0)
        return;
    r = read(fd, b, sizeof b);
    close(fd);
    if (r < 0)
        return;
    o = put_str(l, cap, o, lab);
    o = put_str(l, cap, o, " ");
    o = put_str(l, cap, o, path);
    o = put_str(l, cap, o, " first8=");
    for (i = 0; i < r; i++)
        o = put_hex2(l, cap, o, b[i]);
    l[o] = '\0';
    kmsg_line(l);
}

// Log "<lab> <path> str=<printable>" turning NULs into ',' and dropping
// control bytes, so the two concatenated strings in `compatible` stay legible.
static void log_strs(const char *lab, const char *path)
{
    char buf[120];
    char l[260];
    size_t o = 0, cap = sizeof l;
    ssize_t r, i;
    int fd = open(path, O_RDONLY | O_CLOEXEC);

    if (fd < 0)
        return;
    r = read(fd, buf, sizeof buf - 1);
    close(fd);
    if (r < 0)
        return;
    for (i = 0; i < r; i++) {
        unsigned char c = (unsigned char)buf[i];
        if (c == 0)
            buf[i] = ',';
        else if (c < 0x20 || c >= 0x7f)
            buf[i] = '?';
    }
    buf[r] = '\0';
    o = put_str(l, cap, o, lab);
    o = put_str(l, cap, o, " ");
    o = put_str(l, cap, o, path);
    o = put_str(l, cap, o, " str=");
    o = put_str(l, cap, o, buf);
    l[o] = '\0';
    kmsg_line(l);
}

// Log "<lab> present=<tag>" for the lab marker's plain string, or
// "<lab> present=absent" when the file does not exist (a tree without the
// marker), or "<lab> present=unreadable" when it exists but cannot be read.
// Non-printable bytes become '?' so a corrupt property cannot inject control
// characters into the console or the pstore record.
static void log_tag(const char *lab, const char *path)
{
    char buf[32];
    char l[128];
    size_t o = 0, cap = sizeof l;
    ssize_t r, i;
    int fd = open(path, O_RDONLY | O_CLOEXEC);

    if (fd < 0) {
        o = put_str(l, cap, o, lab);
        o = put_str(l, cap, o, " present=absent");
        l[o] = '\0';
        kmsg_line(l);
        return;
    }
    r = read(fd, buf, sizeof buf - 1);
    close(fd);
    o = put_str(l, cap, o, lab);
    if (r <= 0) {
        o = put_str(l, cap, o, " present=unreadable");
        l[o] = '\0';
        kmsg_line(l);
        return;
    }
    o = put_str(l, cap, o, " present=");
    for (i = 0; i < r; i++) {
        unsigned char c = (unsigned char)buf[i];
        if (c == 0)
            break;              /* the FDT string terminator */
        l[o++] = (c < 0x20 || c >= 0x7f) ? '?' : (char)c;
    }
    l[o] = '\0';
    kmsg_line(l);
}

int main(void)
{
    struct utsname name;
    char l[160];
    size_t o;
    size_t cap = sizeof l;
    int p;

    if (getpid() != 1) {
        wr_str(STDERR_FILENO, "NEXUS_DIAG: expected PID 1\n");
        return 1;
    }

    // 1) Distinctive, greppable early marker. No colon: it must not look like
    //    a third "NEXUS_DIAG:" line to the strict QEMU smoke matcher.
    kmsg_line("NEXUS_DIAG_EARLY_MARKER_6_1_DIAGNOSTIC");

    // 2) Legacy pair: verbatim to fd 1 and mirrored into /dev/kmsg.
    if (uname(&name) == 0) {
        o = put_str(l, cap, 0, "NEXUS_DIAG: PID=1 machine=");
        o = put_str(l, cap, o, name.machine);
        o = put_str(l, cap, o, " release=");
        o = put_str(l, cap, o, name.release);
        l[o] = '\0';
        say(l);
    }
    say("NEXUS_DIAG: IDLE");

    // 3) Best-effort effective-DTB proof. The device tree is only readable
    //    through /proc/device-tree, so mount procfs read-only over the empty
    //    /proc the ramdisk creates. That is the only mount this init makes:
    //    MS_RDONLY|MS_NOSUID|MS_NODEV|MS_NOEXEC, no storage, nothing written.
    //    On an environment that already mounted /proc the call fails with EBUSY
    //    and the existing tree is used. A build with -DNEXUS_DIAG_NO_MOUNT
    //    skips it, leaving the marker unreadable if /proc was not already up.
#ifndef NEXUS_DIAG_NO_MOUNT
    mount("proc", "/proc", "proc",
          MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL);
#endif
    kmsg_line("NEXUS_DIAG_PROOF_BEGIN");
    if (uname(&name) == 0) {
        o = put_str(l, cap, 0, "NEXUS_DIAG_RELEASE uname-r=");
        o = put_str(l, cap, o, name.release);
        o = put_str(l, cap, o, " uname-v=");
        o = put_str(l, cap, o, name.version);
        l[o] = '\0';
        kmsg_line(l);
    }
    log_size("NEXUS_DIAG_FDT", SYS_FDT);
    log_size("NEXUS_DIAG_DT", FDT_BA);
    log_first8("NEXUS_DIAG_DT", FDT_NAM);
    log_strs("NEXUS_DIAG_DT", FDT_COMP);
    log_strs("NEXUS_DIAG_DT", FDT_BA);
    // Which of the two embedded copies did the loader pass? The lab packer puts
    // a distinct tag in this property in each copy; an absent file means the
    // boot used a tree without it (stock or a different DTB), and a read error
    // means /proc is not available. Both print with an explicit state so a
    // missing line is never mistaken for "the second copy".
    log_tag("NEXUS_DIAG_TREE", FDT_MARK);
    kmsg_line("NEXUS_DIAG_PROOF_END");

    // 4) One pmsg record that survives a warm reboot into pstore.
    p = open(PMSG, O_WRONLY | O_CLOEXEC);
    if (p >= 0) {
        wr_str(p, "NEXUS_DIAG_PMSG_MARKER_6_1\n");
        close(p);
    }

    // 5) Bounded idle, then a deliberate panic.
    //
    // A hung diagnostic boot leaves the operator only two choices: power-cycle,
    // which is cold and loses the ramoops record (cold persistence is
    // unverified), or leave the box stuck. Neither returns evidence.
    //
    // The kernel already runs CONFIG_PANIC_TIMEOUT=5, and panic() dumps to
    // kmsg (KMSG_DUMP_PANIC) BEFORE delaying and calling emergency_restart().
    // Triggering a panic therefore writes the record and then performs a warm
    // reset back to the normal boot path, which keeps the evidence.
    //
    // The timeout is intentionally generous: the console marker lines must have
    // reached the pstore console sink before the dump. A build with
    // -DNEXUS_DIAG_HOLD=1 keeps the box up instead, which is what a serial
    // console session wants.
#ifndef NEXUS_DIAG_HOLD
    kmsg_line("NEXUS_DIAG_PANIC_AFTER_IDLE: warm reset in about a minute, "
              "pstore record already queued");
    sleep(NEXUS_DIAG_IDLE_SECONDS);
    kmsg_line("NEXUS_DIAG_TRIGGERING_PANIC");
    // Raise a panic from this CPU. A NULL store reaches the oops/panic path
    // without depending on any root-only interface, and no libc call is needed.
    *(volatile unsigned long *)0 = 0;
#endif

    for (;;)
        pause();
}
