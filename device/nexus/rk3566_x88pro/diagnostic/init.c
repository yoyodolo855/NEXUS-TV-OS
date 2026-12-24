// SPDX-License-Identifier: Apache-2.0
// Phase 4 initramfs. No shell, network, storage probes or persistent writes.
#include <stdio.h>
#include <sys/utsname.h>
#include <unistd.h>

int main(void)
{
    struct utsname name;
    if (getpid() != 1) {
        fputs("NEXUS_DIAG: expected PID 1\n", stderr);
        return 1;
    }
    if (uname(&name) == 0) {
        dprintf(STDOUT_FILENO, "NEXUS_DIAG: PID=1 machine=%s release=%s\n",
                name.machine, name.release);
    }
    dprintf(STDOUT_FILENO, "NEXUS_DIAG: IDLE\n");
    for (;;)
        pause();
}
