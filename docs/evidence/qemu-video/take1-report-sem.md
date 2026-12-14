# kevlens real-time report

| Item | Value |
|---|---|
| Trace file | /tmp/rtdemo-sem.kev |
| System | QNX 8.0.0 (x86pc) |
| CPUs | 2 |
| Clock | 2,493.6 MHz |
| Duration | 3,015.594 ms |
| Events | 123,999 (THREAD 53384, KER_CALL 18431, KER_EXIT 18409, COMM 18087, USREVENT 6059, SYSTEM 5081, INTERRUPT 3550, CONTROL 880, PROCESS 118) |
| Processes / threads | 23 / 123 |

## Verdict

- **rtdemo [2519063/5] control**: 3000 cycles, 59 deadline misses (deadline 997.4 µs), 145 late releases, worst response 3,746.2 µs; 59 priority-inversion windows on this thread
- **70 priority-inversion windows** found; worst: rtdemo [2519063/5] control (prio 40) waited 3,049.5 µs in SEM; it was released by rtdemo [2519063/4] logger (prio 10), which could not run while rtdemo [2519063/3] hog (prio 20) ran 2,897.3 µs

## Periodic tasks

Cycles are delimited by user events 100 (start) and 101 (end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.

### rtdemo [2519063/5] control

| Metric | n | min µs | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| Release interval | 2999 | 141.4 | 997.4 | 3,310.4 | 8,278.3 |
| Release jitter (abs(interval − period)) | 2999 | 0.0 | 14.7 | 2,313.0 | 7,280.9 |
| Response time (start → end) | 3000 | 128.6 | 152.8 | 3,294.6 | 3,746.2 |

Period 997.4 µs, deadline 997.4 µs → **59 misses**, 145 late releases.

Response-time histogram:

```
     128.6 –      430.1 µs | ######################################## 2941
     430.1 –      731.6 µs |                                          0
     731.6 –    1,033.0 µs |                                          0  <-- deadline
   1,033.0 –    1,334.5 µs |                                          0
   1,334.5 –    1,635.9 µs |                                          0
   1,635.9 –    1,937.4 µs |                                          0
   1,937.4 –    2,238.9 µs |                                          0
   2,238.9 –    2,540.3 µs |                                          0
   2,540.3 –    2,841.8 µs |                                          0
   2,841.8 –    3,143.3 µs |                                          0
   3,143.3 –    3,444.7 µs | #                                        55
   3,444.7 –    3,746.2 µs |                                          4
```

#### Why each deadline was missed

Causes: inversion 59.

| Cycle | At (ms) | Response µs | Running µs | Waiting µs | Cause |
|---|---|---|---|---|---|
| 50 | 56.621 | 3,746.2 | 513.2 | SEM 3,150.3, READY 48.0, REPLY 34.7 | priority inversion: waited 3,150.3 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,888.8 µs instead |
| 1450 | 1,456.680 | 3,455.1 | 234.7 | SEM 3,115.3, REPLY 62.0, READY 43.1 | priority inversion: waited 3,115.3 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,392.4 µs instead |
| 1400 | 1,406.643 | 3,454.4 | 222.7 | SEM 3,135.7, READY 50.2, REPLY 45.8 | priority inversion: waited 3,135.7 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 1,877.9 µs instead |
| 2600 | 2,614.703 | 3,450.5 | 241.7 | SEM 3,101.2, READY 53.8, REPLY 53.8 | priority inversion: waited 3,101.2 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,817.9 µs instead |
| 650 | 656.668 | 3,419.9 | 224.7 | SEM 3,080.2, REPLY 66.5, READY 48.5 | priority inversion: waited 3,080.2 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,799.1 µs instead |
| 2650 | 2,664.648 | 3,404.0 | 237.3 | SEM 3,078.7, READY 45.2, REPLY 42.9 | priority inversion: waited 3,078.7 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,797.0 µs instead |
| 2350 | 2,356.624 | 3,398.1 | 219.7 | SEM 3,084.0, READY 48.6, REPLY 45.7 | priority inversion: waited 3,084.0 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,815.5 µs instead |
| 1700 | 1,706.621 | 3,351.6 | 204.7 | SEM 3,070.7, REPLY 39.4, READY 36.7 | priority inversion: waited 3,070.7 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,846.4 µs instead |
| 2550 | 2,564.617 | 3,350.1 | 188.5 | SEM 3,074.3, READY 54.9, REPLY 32.4 | priority inversion: waited 3,074.3 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,817.8 µs instead |
| 300 | 306.595 | 3,348.9 | 199.6 | SEM 3,083.9, READY 34.0, REPLY 31.4 | priority inversion: waited 3,083.9 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,474.5 µs instead |
| 200 | 206.671 | 3,344.6 | 201.2 | SEM 3,077.9, REPLY 33.8, READY 31.7 | priority inversion: waited 3,077.9 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,701.3 µs instead |
| 2800 | 2,814.603 | 3,339.5 | 196.4 | SEM 3,061.2, REPLY 44.3, READY 37.8 | priority inversion: waited 3,061.2 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,828.4 µs instead |
| 1100 | 1,106.655 | 3,333.3 | 194.8 | SEM 3,074.0, REPLY 32.4, READY 32.2 | priority inversion: waited 3,074.0 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,548.8 µs instead |
| 550 | 556.622 | 3,331.6 | 179.7 | SEM 3,086.0, REPLY 33.6, READY 32.4 | priority inversion: waited 3,086.0 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,533.8 µs instead |
| 1000 | 1,006.732 | 3,328.3 | 190.4 | SEM 3,067.1, REPLY 38.9, READY 32.0 | priority inversion: waited 3,067.1 µs in SEM, released by rtdemo [2519063/4] logger (prio 10); lower-priority rtdemo [2519063/3] hog (prio 20) ran 2,832.2 µs instead |

## Priority inversion

Windows ≥ 50.0 µs where a thread was READY while lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) until a lower-priority *releaser* woke it while that releaser was itself kept off the CPU by medium-priority threads.

| Waiting thread | Prio | State | At (ms) | Wait µs | Released by | Lower-priority threads that ran instead |
|---|---|---|---|---|---|---|
| rtdemo [2519063/5] control | 40 | SEM | 1,606.651 | 3,049.5 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,897.3 µs |
| rtdemo [2519063/5] control | 40 | SEM | 1,856.651 | 3,049.5 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,897.2 µs |
| rtdemo [2519063/5] control | 40 | SEM | 2,206.658 | 3,049.8 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,897.0 µs |
| rtdemo [2519063/5] control | 40 | SEM | 1,356.660 | 3,051.2 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,894.0 µs |
| rtdemo [2519063/5] control | 40 | SEM | 1,156.693 | 3,057.6 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,892.4 µs |
| rtdemo [2519063/5] control | 40 | SEM | 2,106.663 | 3,050.6 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,892.4 µs |
| rtdemo [2519063/5] control | 40 | SEM | 1,956.677 | 3,052.2 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,892.2 µs |
| rtdemo [2519063/5] control | 40 | SEM | 706.673 | 3,052.2 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,891.7 µs |
| rtdemo [2519063/5] control | 40 | SEM | 1,906.655 | 3,049.2 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,891.5 µs |
| rtdemo [2519063/5] control | 40 | SEM | 2,864.740 | 3,050.3 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,890.7 µs |
| rtdemo [2519063/5] control | 40 | SEM | 256.688 | 3,065.7 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,890.7 µs |
| rtdemo [2519063/5] control | 40 | SEM | 1,756.676 | 3,051.3 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,889.7 µs |
| rtdemo [2519063/5] control | 40 | SEM | 56.985 | 3,150.3 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,888.8 µs |
| rtdemo [2519063/5] control | 40 | SEM | 1,206.654 | 3,052.1 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,888.3 µs |
| rtdemo [2519063/5] control | 40 | SEM | 2,514.678 | 3,071.2 | rtdemo [2519063/4] logger prio 10 | rtdemo [2519063/3] hog prio 20: 2,887.5 µs |

## Scheduling latency (READY → RUNNING)

| Thread | Prio | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| procnto-smp-instr [1/4] ipi_cpu_1 | 255 | 632 | 13.1 | 28.9 | 38.4 |
| procnto-smp-instr [1/3] ipi_cpu_0 | 255 | 301 | 14.5 | 33.1 | 36.1 |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | 388 | 22.2 | 54.5 | 69.1 |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | 3013 | 13.5 | 37.5 | 65.6 |
| devb-eide [65544/3] | 254 | 48 | 19.2 | 38.9 | 40.1 |
| rtdemo [2519063/2] sensor | 40 | 9 | 51.0 | 2,639.8 | 2,857.0 |
| procnto-smp-instr [1/14] proc_pool_thread | 40 | 26 | 56.6 | 540.8 | 599.9 |
| rtdemo [2519063/5] control | 40 | 5905 | 17.6 | 43.2 | 244.5 |
| io-usb-otg [282642/8] io-sock | 21 | 25 | 53.5 | 770.5 | 872.1 |
| devb-eide [65544/14] fsys_resmgr | 21 | 108 | 37.7 | 467.5 | 473.1 |
| io-sock [163853/15] clock | 21 | 27 | 219.6 | 427.3 | 468.9 |
| io-sock [163853/37] virtio_pci0 | 21 | 193 | 19.6 | 215.8 | 407.2 |
| io-sock [163853/25] resmgr | 21 | 61 | 49.6 | 328.9 | 334.1 |
| io-usb-otg [282642/7] usbdi_resmgr | 21 | 71 | 35.9 | 254.0 | 290.0 |
| io-sock [163853/16] clock | 21 | 49 | 23.6 | 228.9 | 268.4 |

## Message passing round trips (MsgSend → reply)

| Client | Server | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| tracelogger | devb-eide | 141 | 772.5 | 2,660.6 | 36,573.6 |
| io-sock | io-usb-otg | 57 | 214.4 | 3,287.2 | 3,630.8 |
| sshd-session | io-sock | 232 | 291.5 | 865.1 | 1,744.8 |
| sshd-session | devc-pty | 116 | 184.7 | 641.3 | 824.5 |
| io-sock | procnto-smp-instr | 51 | 171.8 | 641.7 | 786.9 |
| devb-eide | procnto-smp-instr | 74 | 128.8 | 579.7 | 634.1 |
| io-usb-otg | procnto-smp-instr | 36 | 203.1 | 542.3 | 598.0 |
| rtdemo | procnto-smp-instr | 5 | 446.5 | 528.9 | 529.5 |
| procnto-smp-instr | devb-eide | 1 | 272.0 | 272.0 | 272.0 |
| rtdemo | rtdemo | 3000 | 61.8 | 125.1 | 244.8 |

## Kernel calls (entry → exit, including blocking)

| Call | n | total µs | p50 µs | max µs |
|---|---|---|---|---|
| MSG_RECEIVEPULSEV | 3460 | 17,808,084.8 | 831.5 | 1,000,289.5 |
| MSG_RECEIVEV | 3715 | 13,058,203.5 | 968.0 | 1,012,481.3 |
| SYNC_SEM_WAIT | 284 | 7,701,622.2 | 3,091.3 | 1,011,860.3 |
| TRACE_EVENT | 290 | 5,830,091.9 | 12,905.2 | 287,849.2 |
| SYNC_CONDVAR_WAIT | 43 | 4,909,787.8 | 104,531.8 | 1,008,408.1 |
| THREAD_JOIN | 7 | 3,012,303.6 | 453.9 | 3,009,544.9 |
| SIGNAL_WAITINFO | 115 | 1,027,403.5 | 15.6 | 19,683.0 |
| MSG_SENDV | 3598 | 516,732.6 | 65.1 | 36,573.6 |
| MSG_REPLYV | 3674 | 52,302.3 | 9.6 | 539.6 |
| SYNC_MUTEX_LOCK | 2 | 35,425.7 | 17,712.9 | 35,297.3 |
| MSG_SENDVNC | 115 | 22,078.5 | 138.8 | 634.1 |
| MSG_READV | 141 | 12,919.7 | 68.6 | 616.6 |
| MSG_SEND_PULSE | 338 | 11,947.2 | 32.5 | 271.0 |
| SYNC_RWLOCK | 818 | 9,695.8 | 6.3 | 344.5 |
| SYNC_SEM_POST | 287 | 4,053.4 | 11.2 | 141.8 |

## Interrupts (entry → exit)

_No samples._
