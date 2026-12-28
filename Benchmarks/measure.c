// Two snapshots avoid adding polling to the process being measured.
#include <libproc.h>
#include <mach/mach_time.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    struct rusage_info_v4 r = {0};
    if (proc_pid_rusage(atoi(argv[1]), RUSAGE_INFO_V4, (rusage_info_t *)&r)) {
        perror("proc_pid_rusage");
        return 1;
    }
    mach_timebase_info_data_t t;
    mach_timebase_info(&t);
    printf("{\"cpu_ms\":%.6f,\"interrupt_wakes\":%llu,\"idle_wakes\":%llu,"
           "\"write_bytes\":%llu,\"footprint_mib\":%.3f}\n",
           (r.ri_user_time + r.ri_system_time) * (double)t.numer / t.denom / 1e6,
           r.ri_interrupt_wkups, r.ri_pkg_idle_wkups, r.ri_diskio_byteswritten,
           r.ri_phys_footprint / 1048576.);
    return 0;
}
