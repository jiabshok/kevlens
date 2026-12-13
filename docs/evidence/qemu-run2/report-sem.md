# kevlens real-time report

| Item | Value |
|---|---|
| Trace file | /tmp/rtdemo-sem.kev |
| System | QNX 8.0.0 (x86pc) |
| CPUs | 2 |
| Clock | 2,494.1 MHz |
| Duration | 3,014.844 ms |
| Events | 109,330 (THREAD 47583, COMM 16527, KER_CALL 15317, KER_EXIT 15298, USREVENT 6059, SYSTEM 4411, INTERRUPT 3242, CONTROL 775, PROCESS 118) |
| Processes / threads | 23 / 123 |

## Verdict

- **rtdemo [12886039/5] control**: 3000 cycles, 59 deadline misses (deadline 997.4 µs), 166 late releases, worst response 3,775.0 µs; 59 priority-inversion windows on this thread
- **65 priority-inversion windows** found; worst: rtdemo [12886039/5] control (prio 40) waited 3,456.9 µs in SEM; it was released by rtdemo [12886039/4] logger (prio 10), which could not run while rtdemo [12886039/3] hog (prio 20) ran 2,658.2 µs

## Periodic tasks

Cycles are delimited by user events 100 (start) and 101 (end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.

### rtdemo [12886039/5] control

| Metric | n | min µs | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| Release interval | 2999 | 143.6 | 997.4 | 3,332.2 | 3,820.3 |
| Release jitter (abs(interval − period)) | 2999 | 0.0 | 12.7 | 2,334.8 | 2,822.9 |
| Response time (start → end) | 3000 | 128.7 | 151.0 | 3,310.7 | 3,775.0 |

Period 997.4 µs, deadline 997.4 µs → **59 misses**, 166 late releases.

Response-time histogram:

```
     128.7 –      432.6 µs | ######################################## 2941
     432.6 –      736.4 µs |                                          0
     736.4 –    1,040.3 µs |                                          0  <-- deadline
   1,040.3 –    1,344.1 µs |                                          0
   1,344.1 –    1,648.0 µs |                                          0
   1,648.0 –    1,951.9 µs |                                          0
   1,951.9 –    2,255.7 µs |                                          0
   2,255.7 –    2,559.6 µs |                                          0
   2,559.6 –    2,863.4 µs |                                          0
   2,863.4 –    3,167.3 µs |                                          0
   3,167.3 –    3,471.2 µs | #                                        55
   3,471.2 –    3,775.0 µs |                                          4
```

#### Why each deadline was missed

Causes: inversion 59.

| Cycle | At (ms) | Response µs | Running µs | Waiting µs | Cause |
|---|---|---|---|---|---|
| 50 | 61.808 | 3,775.0 | 527.9 | SEM 3,167.3, REPLY 43.0, READY 36.8 | priority inversion: waited 3,167.3 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,909.2 µs instead |
| 1700 | 1,711.810 | 3,711.7 | 186.2 | SEM 3,456.9, READY 34.7, REPLY 33.9 | priority inversion: waited 3,456.9 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,658.2 µs instead |
| 1150 | 1,161.793 | 3,594.4 | 181.4 | SEM 3,345.1, READY 35.0, REPLY 32.9 | priority inversion: waited 3,345.1 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,904.7 µs instead |
| 2850 | 2,863.753 | 3,510.4 | 209.3 | SEM 3,233.8, READY 36.6, REPLY 30.6 | priority inversion: waited 3,233.8 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,742.0 µs instead |
| 600 | 611.849 | 3,406.1 | 229.9 | SEM 3,074.5, REPLY 54.6, READY 47.0 | priority inversion: waited 3,074.5 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,868.3 µs instead |
| 150 | 161.759 | 3,383.5 | 227.9 | SEM 3,071.4, REPLY 44.0, READY 40.2 | priority inversion: waited 3,071.4 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,788.4 µs instead |
| 500 | 511.770 | 3,356.9 | 199.2 | SEM 3,083.1, READY 42.4, REPLY 32.1 | priority inversion: waited 3,083.1 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,631.3 µs instead |
| 2950 | 2,963.781 | 3,339.9 | 185.6 | SEM 3,085.5, READY 36.6, REPLY 32.2 | priority inversion: waited 3,085.5 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,189.9 µs instead |
| 100 | 111.759 | 3,336.1 | 197.6 | SEM 3,071.7, READY 33.9, REPLY 32.9 | priority inversion: waited 3,071.7 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,894.4 µs instead |
| 2050 | 2,061.783 | 3,335.5 | 190.4 | SEM 3,076.3, READY 34.8, REPLY 33.9 | priority inversion: waited 3,076.3 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,841.5 µs instead |
| 2100 | 2,111.831 | 3,334.6 | 197.2 | SEM 3,058.6, REPLY 41.4, READY 37.4 | priority inversion: waited 3,058.6 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,844.2 µs instead |
| 1050 | 1,061.781 | 3,334.2 | 181.8 | SEM 3,084.2, READY 35.7, REPLY 32.5 | priority inversion: waited 3,084.2 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,818.6 µs instead |
| 2400 | 2,411.826 | 3,331.8 | 194.7 | SEM 3,058.3, REPLY 40.1, READY 38.6 | priority inversion: waited 3,058.3 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,865.4 µs instead |
| 2700 | 2,711.816 | 3,328.7 | 189.2 | SEM 3,067.5, REPLY 37.8, READY 34.3 | priority inversion: waited 3,067.5 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,880.3 µs instead |
| 1800 | 1,811.793 | 3,324.8 | 182.1 | SEM 3,062.7, READY 45.1, REPLY 35.0 | priority inversion: waited 3,062.7 µs in SEM, released by rtdemo [12886039/4] logger (prio 10); lower-priority rtdemo [12886039/3] hog (prio 20) ran 2,879.8 µs instead |

## Priority inversion

Windows ≥ 50.0 µs where a thread was READY while lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) until a lower-priority *releaser* woke it while that releaser was itself kept off the CPU by medium-priority threads.

| Waiting thread | Prio | State | At (ms) | Wait µs | Released by | Lower-priority threads that ran instead |
|---|---|---|---|---|---|---|
| rtdemo [12886039/5] control | 40 | SEM | 1,711.920 | 3,456.9 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,658.2 µs; io-sock [163853/33] iousb_poll_tq prio 21: 488.3 µs; procnto-smp-instr [1/15] proc_pool_thread prio 40: 77.6 µs |
| rtdemo [12886039/5] control | 40 | SEM | 1,161.897 | 3,345.1 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,904.7 µs; io-sock [163853/15] clock prio 21: 236.3 µs |
| rtdemo [12886039/5] control | 40 | SEM | 2,863.876 | 3,233.8 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,742.0 µs; io-sock [163853/15] clock prio 21: 281.6 µs |
| rtdemo [12886039/5] control | 40 | SEM | 62.227 | 3,167.3 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,909.2 µs |
| rtdemo [12886039/5] control | 40 | SEM | 911.894 | 3,068.1 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,907.2 µs |
| rtdemo [12886039/5] control | 40 | SEM | 1,761.852 | 3,063.0 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,900.4 µs |
| rtdemo [12886039/5] control | 40 | SEM | 561.910 | 3,062.2 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,899.6 µs |
| rtdemo [12886039/5] control | 40 | SEM | 861.899 | 3,062.0 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,898.4 µs |
| rtdemo [12886039/5] control | 40 | SEM | 711.845 | 3,065.4 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,898.4 µs |
| rtdemo [12886039/5] control | 40 | SEM | 961.900 | 3,070.6 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,898.0 µs |
| rtdemo [12886039/5] control | 40 | SEM | 2,011.855 | 3,059.8 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,898.0 µs |
| rtdemo [12886039/5] control | 40 | SEM | 2,211.862 | 3,054.8 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,897.7 µs |
| rtdemo [12886039/5] control | 40 | SEM | 2,311.841 | 3,059.3 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,896.6 µs |
| rtdemo [12886039/5] control | 40 | SEM | 1,911.844 | 3,053.1 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,896.2 µs |
| rtdemo [12886039/5] control | 40 | SEM | 1,561.848 | 3,059.0 | rtdemo [12886039/4] logger prio 10 | rtdemo [12886039/3] hog prio 20: 2,895.7 µs |

## Scheduling latency (READY → RUNNING)

| Thread | Prio | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| procnto-smp-instr [1/4] ipi_cpu_1 | 255 | 409 | 16.5 | 40.1 | 51.6 |
| procnto-smp-instr [1/3] ipi_cpu_0 | 255 | 214 | 17.4 | 30.2 | 34.9 |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | 236 | 23.3 | 41.6 | 53.9 |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | 3007 | 12.8 | 35.2 | 53.6 |
| devb-eide [65544/3] | 254 | 5 | 18.6 | 37.1 | 37.5 |
| rtdemo [12886039/2] sensor | 40 | 7 | 41.1 | 5,425.1 | 5,689.6 |
| procnto-smp-instr [1/15] proc_pool_thread | 40 | 16 | 51.2 | 170.6 | 174.9 |
| rtdemo [12886039/5] control | 40 | 5893 | 16.6 | 35.5 | 92.6 |
| io-usb-otg [282642/9] io-sock | 21 | 26 | 46.7 | 469.1 | 565.0 |
| io-sock [163853/33] iousb_poll_tq | 21 | 120 | 22.8 | 263.2 | 501.7 |
| io-usb-otg [282642/8] usbdi_resmgr | 21 | 79 | 32.7 | 211.1 | 328.4 |
| io-sock [163853/15] clock | 21 | 26 | 212.4 | 282.4 | 301.5 |
| devb-eide [65544/4] eide_driver_thread | 21 | 3 | 22.3 | 257.1 | 261.9 |
| devb-eide [65544/6] async_io | 21 | 13 | 49.1 | 221.9 | 237.8 |
| io-sock [163853/16] clock | 21 | 33 | 26.8 | 195.0 | 203.5 |

## Message passing round trips (MsgSend → reply)

| Client | Server | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| rtdemo | procnto-smp-instr | 5 | 601.3 | 4,679.9 | 4,844.2 |
| io-sock | io-usb-otg | 57 | 178.8 | 3,586.7 | 4,144.3 |
| tracelogger | devb-eide | 127 | 1,150.8 | 2,525.5 | 2,939.7 |
| io-usb-otg | procnto-smp-instr | 36 | 205.1 | 725.6 | 927.6 |
| io-sock | procnto-smp-instr | 51 | 117.8 | 508.0 | 608.0 |
| devb-eide | procnto-smp-instr | 4 | 431.2 | 553.2 | 554.5 |
| procnto-smp-instr | devb-eide | 1 | 304.1 | 304.1 | 304.1 |
| rtdemo | rtdemo | 3000 | 61.0 | 116.1 | 195.8 |

## Kernel calls (entry → exit, including blocking)

| Call | n | total µs | p50 µs | max µs |
|---|---|---|---|---|
| MSG_RECEIVEPULSEV | 3329 | 17,337,283.8 | 834.7 | 1,000,276.9 |
| MSG_RECEIVEV | 3284 | 10,781,575.6 | 969.6 | 1,006,571.2 |
| SYNC_SEM_WAIT | 238 | 7,658,794.5 | 44,674.7 | 1,005,943.6 |
| TRACE_EVENT | 255 | 5,811,420.6 | 12,891.1 | 260,174.9 |
| SYNC_CONDVAR_WAIT | 42 | 4,946,351.5 | 108,197.0 | 1,007,895.5 |
| THREAD_JOIN | 7 | 3,006,458.7 | 484.1 | 3,003,634.8 |
| MSG_SENDV | 3236 | 388,822.4 | 61.6 | 4,144.3 |
| MSG_REPLYV | 3242 | 36,580.8 | 8.9 | 516.2 |
| MSG_READV | 127 | 25,701.4 | 131.5 | 597.7 |
| MSG_SENDVNC | 45 | 15,053.7 | 217.0 | 4,844.2 |
| MSG_SEND_PULSE | 263 | 13,272.9 | 47.2 | 315.9 |
| SYNC_SEM_POST | 241 | 3,952.6 | 12.3 | 55.5 |
| SYNC_TYPE_DESTROY | 504 | 3,396.1 | 2.4 | 695.6 |
| TIMER_SETTIME | 81 | 3,017.3 | 30.1 | 212.4 |
| SYNC_MUTEX_UNLOCK | 40 | 1,522.8 | 38.5 | 97.3 |

## Interrupts (entry → exit)

_No samples._
