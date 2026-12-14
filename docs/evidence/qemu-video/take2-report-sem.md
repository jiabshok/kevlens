# kevlens real-time report

| Item | Value |
|---|---|
| Trace file | /tmp/rtdemo-sem.kev |
| System | QNX 8.0.0 (x86pc) |
| CPUs | 2 |
| Clock | 2,493.6 MHz |
| Duration | 3,014.019 ms |
| Events | 112,086 (THREAD 48568, COMM 16878, KER_CALL 15943, KER_EXIT 15920, USREVENT 6059, SYSTEM 4495, INTERRUPT 3308, CONTROL 796, PROCESS 119) |
| Processes / threads | 23 / 124 |

## Verdict

- **rtdemo [2891799/5] control**: 3000 cycles, 59 deadline misses (deadline 997.7 µs), 100 late releases, worst response 4,678.6 µs; 59 priority-inversion windows on this thread
- **64 priority-inversion windows** found; worst: rtdemo [2891799/5] control (prio 40) waited 3,156.2 µs in SEM; it was released by rtdemo [2891799/4] logger (prio 10), which could not run while rtdemo [2891799/3] hog (prio 20) ran 2,692.6 µs

## Periodic tasks

Cycles are delimited by user events 100 (start) and 101 (end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.

### rtdemo [2891799/5] control

| Metric | n | min µs | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| Release interval | 2999 | 141.5 | 997.7 | 3,313.6 | 4,705.8 |
| Release jitter (abs(interval − period)) | 2999 | 0.0 | 9.8 | 2,315.9 | 3,708.2 |
| Response time (start → end) | 3000 | 128.7 | 150.5 | 3,296.2 | 4,678.6 |

Period 997.7 µs, deadline 997.7 µs → **59 misses**, 100 late releases.

Response-time histogram:

```
     128.7 –      507.9 µs | ######################################## 2941
     507.9 –      887.0 µs |                                          0
     887.0 –    1,266.2 µs |                                          0  <-- deadline
   1,266.2 –    1,645.3 µs |                                          0
   1,645.3 –    2,024.5 µs |                                          0
   2,024.5 –    2,403.6 µs |                                          0
   2,403.6 –    2,782.8 µs |                                          0
   2,782.8 –    3,161.9 µs |                                          0
   3,161.9 –    3,541.1 µs | #                                        57
   3,541.1 –    3,920.3 µs |                                          1
   3,920.3 –    4,299.4 µs |                                          0
   4,299.4 –    4,678.6 µs |                                          1
```

#### Why each deadline was missed

Causes: inversion 59.

| Cycle | At (ms) | Response µs | Running µs | Waiting µs | Cause |
|---|---|---|---|---|---|
| 1450 | 1,462.003 | 4,678.6 | 334.3 | SEM 4,098.6, READY 191.7, REPLY 40.3, MUON_MUTEX 13.6 | priority inversion: waited 4,098.6 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority devb-eide [65544/2] eide_driver_thread (prio 21) ran 1,731.5 µs instead |
| 50 | 61.870 | 3,779.5 | 512.5 | SEM 3,179.9, READY 52.2, REPLY 35.0 | priority inversion: waited 3,179.9 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,495.4 µs instead |
| 2950 | 2,961.887 | 3,409.7 | 184.9 | SEM 3,156.2, READY 35.6, REPLY 33.0 | priority inversion: waited 3,156.2 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,692.6 µs instead |
| 1300 | 1,311.892 | 3,407.1 | 230.7 | SEM 3,083.2, READY 48.6, REPLY 44.6 | priority inversion: waited 3,083.2 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,784.0 µs instead |
| 400 | 411.808 | 3,363.6 | 204.9 | SEM 3,086.2, READY 42.6, REPLY 29.9 | priority inversion: waited 3,086.2 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,861.4 µs instead |
| 1500 | 1,511.859 | 3,344.5 | 199.0 | SEM 3,073.5, REPLY 36.1, READY 35.9 | priority inversion: waited 3,073.5 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,467.8 µs instead |
| 300 | 311.842 | 3,331.7 | 196.1 | SEM 3,060.6, REPLY 43.7, READY 31.3 | priority inversion: waited 3,060.6 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,868.4 µs instead |
| 650 | 661.805 | 3,326.2 | 178.7 | SEM 3,086.7, READY 31.0, REPLY 29.8 | priority inversion: waited 3,086.7 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,542.3 µs instead |
| 850 | 861.879 | 3,320.5 | 186.3 | SEM 3,064.4, REPLY 37.2, READY 32.6 | priority inversion: waited 3,064.4 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,860.7 µs instead |
| 1050 | 1,061.809 | 3,319.0 | 179.8 | SEM 3,061.4, REPLY 39.4, READY 38.3 | priority inversion: waited 3,061.4 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,892.2 µs instead |
| 450 | 461.850 | 3,315.0 | 183.5 | SEM 3,054.6, READY 45.2, REPLY 31.7 | priority inversion: waited 3,054.6 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,873.2 µs instead |
| 2650 | 2,661.852 | 3,313.8 | 179.4 | SEM 3,073.8, REPLY 31.3, READY 29.3 | priority inversion: waited 3,073.8 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,908.8 µs instead |
| 1800 | 1,811.897 | 3,313.4 | 190.1 | SEM 3,051.7, REPLY 38.6, READY 33.0 | priority inversion: waited 3,051.7 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,882.1 µs instead |
| 100 | 111.813 | 3,312.4 | 194.9 | SEM 3,054.9, READY 31.4, REPLY 31.1 | priority inversion: waited 3,054.9 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,890.8 µs instead |
| 2750 | 2,761.858 | 3,309.7 | 184.7 | SEM 3,053.1, REPLY 39.8, READY 32.1 | priority inversion: waited 3,053.1 µs in SEM, released by rtdemo [2891799/4] logger (prio 10); lower-priority rtdemo [2891799/3] hog (prio 20) ran 2,889.0 µs instead |

## Priority inversion

Windows ≥ 50.0 µs where a thread was READY while lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) until a lower-priority *releaser* woke it while that releaser was itself kept off the CPU by medium-priority threads.

| Waiting thread | Prio | State | At (ms) | Wait µs | Released by | Lower-priority threads that ran instead |
|---|---|---|---|---|---|---|
| rtdemo [2891799/5] control | 40 | SEM | 2,961.995 | 3,156.2 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,692.6 µs; io-sock [163853/15] clock prio 21: 223.4 µs |
| rtdemo [2891799/5] control | 40 | SEM | 2,661.957 | 3,073.8 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,908.8 µs |
| rtdemo [2891799/5] control | 40 | SEM | 2,211.916 | 3,049.4 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,900.3 µs |
| rtdemo [2891799/5] control | 40 | SEM | 2,811.905 | 3,060.7 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,897.7 µs |
| rtdemo [2891799/5] control | 40 | SEM | 2,711.916 | 3,049.8 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,897.7 µs |
| rtdemo [2891799/5] control | 40 | SEM | 2,111.909 | 3,047.8 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,896.1 µs |
| rtdemo [2891799/5] control | 40 | SEM | 1,661.906 | 3,052.8 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,894.1 µs |
| rtdemo [2891799/5] control | 40 | SEM | 2,261.913 | 3,049.6 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,893.3 µs |
| rtdemo [2891799/5] control | 40 | SEM | 2,161.927 | 3,048.8 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,892.9 µs |
| rtdemo [2891799/5] control | 40 | SEM | 1,061.933 | 3,061.4 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,892.2 µs |
| rtdemo [2891799/5] control | 40 | SEM | 961.933 | 3,050.2 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,892.2 µs |
| rtdemo [2891799/5] control | 40 | SEM | 511.915 | 3,051.9 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,891.5 µs |
| rtdemo [2891799/5] control | 40 | SEM | 1,261.903 | 3,052.2 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,891.2 µs |
| rtdemo [2891799/5] control | 40 | SEM | 1,711.911 | 3,052.2 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,891.2 µs |
| rtdemo [2891799/5] control | 40 | SEM | 111.916 | 3,054.9 | rtdemo [2891799/4] logger prio 10 | rtdemo [2891799/3] hog prio 20: 2,890.8 µs |

## Scheduling latency (READY → RUNNING)

| Thread | Prio | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| procnto-smp-instr [1/3] ipi_cpu_0 | 255 | 201 | 14.1 | 28.7 | 32.9 |
| procnto-smp-instr [1/4] ipi_cpu_1 | 255 | 459 | 12.0 | 29.9 | 32.7 |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | 3015 | 12.7 | 34.2 | 74.2 |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | 247 | 21.8 | 38.7 | 50.6 |
| devb-eide [65544/3] | 254 | 46 | 18.9 | 41.5 | 45.6 |
| rtdemo [2891799/2] sensor | 40 | 8 | 47.8 | 6,191.4 | 6,651.4 |
| procnto-smp-instr [1/14] proc_pool_thread | 40 | 25 | 54.8 | 137.4 | 138.4 |
| rtdemo [2891799/5] control | 40 | 5910 | 17.2 | 36.2 | 110.2 |
| devb-eide [65544/14] fsys_resmgr | 21 | 69 | 124.9 | 864.4 | 1,686.7 |
| io-sock [163853/16] clock | 21 | 35 | 56.2 | 614.2 | 841.8 |
| io-usb-otg [282642/9] io-sock | 21 | 27 | 45.0 | 619.1 | 758.5 |
| procnto-smp-instr [1/15] proc_pool_thread | 21 | 8 | 49.4 | 619.3 | 661.1 |
| io-sock [163853/37] virtio_pci0 | 21 | 40 | 34.1 | 402.2 | 424.2 |
| io-sock [163853/20] pf | 21 | 40 | 56.3 | 369.9 | 406.7 |
| devb-eide [65544/4] eide_driver_thread | 21 | 3 | 68.6 | 365.7 | 371.8 |

## Message passing round trips (MsgSend → reply)

| Client | Server | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| tracelogger | devb-eide | 129 | 818.0 | 3,177.9 | 15,729.6 |
| rtdemo | procnto-smp-instr | 5 | 861.1 | 3,692.0 | 3,805.0 |
| io-sock | io-usb-otg | 57 | 189.5 | 2,866.0 | 2,994.8 |
| sshd-session | devc-pty | 15 | 248.9 | 1,055.0 | 1,095.4 |
| io-sock | procnto-smp-instr | 60 | 155.3 | 870.0 | 932.2 |
| sshd-session | io-sock | 28 | 339.0 | 786.4 | 797.7 |
| io-usb-otg | procnto-smp-instr | 36 | 200.3 | 404.1 | 406.7 |
| devb-eide | procnto-smp-instr | 8 | 210.5 | 361.2 | 366.3 |
| rtdemo | rtdemo | 3000 | 60.3 | 110.7 | 285.9 |
| procnto-smp-instr | devb-eide | 1 | 277.9 | 277.9 | 277.9 |

## Kernel calls (entry → exit, including blocking)

| Call | n | total µs | p50 µs | max µs |
|---|---|---|---|---|
| MSG_RECEIVEPULSEV | 3416 | 17,303,842.0 | 834.6 | 999,957.6 |
| MSG_RECEIVEV | 3341 | 11,102,377.1 | 969.7 | 1,015,085.7 |
| SYNC_SEM_WAIT | 279 | 7,677,536.8 | 3,088.1 | 1,014,646.9 |
| TRACE_EVENT | 262 | 5,794,483.3 | 12,916.3 | 273,441.1 |
| SYNC_CONDVAR_WAIT | 43 | 4,943,164.9 | 108,158.9 | 1,007,978.9 |
| THREAD_JOIN | 7 | 3,005,031.5 | 508.3 | 3,002,249.9 |
| MSG_SENDV | 3281 | 379,374.4 | 60.9 | 15,729.6 |
| SIGNAL_WAITINFO | 14 | 120,857.1 | 7,629.9 | 18,902.3 |
| MSG_REPLYV | 3301 | 39,210.8 | 9.1 | 198.3 |
| MSG_SENDVNC | 58 | 19,283.9 | 210.4 | 3,805.0 |
| SYNC_MUTEX_LOCK | 1 | 14,471.7 | 14,471.7 | 14,471.7 |
| MSG_READV | 129 | 13,199.3 | 71.1 | 542.2 |
| MSG_SEND_PULSE | 307 | 10,934.5 | 33.4 | 242.5 |
| SYNC_SEM_POST | 282 | 4,541.9 | 11.3 | 555.2 |
| TIMER_SETTIME | 94 | 2,832.6 | 28.0 | 63.1 |

## Interrupts (entry → exit)

_No samples._
