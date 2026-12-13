# kevlens real-time report

| Item | Value |
|---|---|
| Trace file | /data/var/tmp/rtdemo-sem.kev |
| System | QNX 8.0.0 (x86pc) |
| CPUs | 2 |
| Clock | 2,494.1 MHz |
| Duration | 3,062.616 ms |
| Events | 242,037 (THREAD 74012, KER_CALL 61726, KER_EXIT 61692, COMM 25408, SYSTEM 7304, USREVENT 6060, INTERRUPT 4063, CONTROL 1627, PROCESS 145) |
| Processes / threads | 30 / 134 |

## Verdict

- **rtdemo [1044504/5]**: 3000 cycles, 4 deadline misses (deadline 997.1 µs), 126 late releases, worst response 3,442.6 µs; 5 priority-inversion windows on this thread
- **22 priority-inversion windows** found; worst: rtdemo [1044504/5] (prio 40) waited 3,051.3 µs in SEM; it was released by rtdemo [1044504/4] (prio 10), which could not run while rtdemo [1044504/3] (prio 20) ran 2,844.8 µs

## Periodic tasks

Cycles are delimited by user events 100 (start) and 101 (end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.

### rtdemo [1044504/5]

| Metric | n | min µs | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| Release interval | 2999 | 144.5 | 997.1 | 1,898.3 | 5,886.4 |
| Release jitter (abs(interval − period)) | 2999 | 0.0 | 20.4 | 901.1 | 4,889.3 |
| Response time (start → end) | 3000 | 130.4 | 166.1 | 285.4 | 3,442.6 |

Period 997.1 µs, deadline 997.1 µs → **4 misses**, 126 late releases.

Response-time histogram:

```
     130.4 –      406.4 µs | ######################################## 2992
     406.4 –      682.4 µs |                                          4
     682.4 –      958.4 µs |                                          0
     958.4 –    1,234.4 µs |                                          0  <-- deadline
   1,234.4 –    1,510.5 µs |                                          0
   1,510.5 –    1,786.5 µs |                                          0
   1,786.5 –    2,062.5 µs |                                          0
   2,062.5 –    2,338.5 µs |                                          0
   2,338.5 –    2,614.5 µs |                                          0
   2,614.5 –    2,890.5 µs |                                          0
   2,890.5 –    3,166.6 µs |                                          0
   3,166.6 –    3,442.6 µs |                                          4
```

#### Why each deadline was missed

Causes: inversion 4.

| Cycle | At (ms) | Response µs | Running µs | Waiting µs | Cause |
|---|---|---|---|---|---|
| 1200 | 1,215.536 | 3,442.6 | 223.9 | SEM 3,096.5, READY 70.0, REPLY 52.2 | priority inversion: waited 3,096.5 µs in SEM, released by rtdemo [1044504/4] (prio 10); lower-priority rtdemo [1044504/3] (prio 20) ran 2,783.8 µs instead |
| 2450 | 2,507.537 | 3,417.5 | 223.9 | SEM 3,086.0, READY 56.9, REPLY 50.7 | priority inversion: waited 3,086.0 µs in SEM, released by rtdemo [1044504/4] (prio 10); lower-priority rtdemo [1044504/3] (prio 20) ran 2,773.0 µs instead |
| 2600 | 2,660.508 | 3,390.0 | 214.3 | SEM 3,084.1, READY 45.8, REPLY 45.8 | priority inversion: waited 3,084.1 µs in SEM, released by rtdemo [1044504/4] (prio 10); lower-priority rtdemo [1044504/3] (prio 20) ran 2,811.9 µs instead |
| 750 | 765.496 | 3,312.9 | 189.3 | SEM 3,051.3, REPLY 38.2, READY 34.1 | priority inversion: waited 3,051.3 µs in SEM, released by rtdemo [1044504/4] (prio 10); lower-priority rtdemo [1044504/3] (prio 20) ran 2,844.8 µs instead |

## Priority inversion

Windows ≥ 50.0 µs where a thread was READY while lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) until a lower-priority *releaser* woke it while that releaser was itself kept off the CPU by medium-priority threads.

| Waiting thread | Prio | State | At (ms) | Wait µs | Released by | Lower-priority threads that ran instead |
|---|---|---|---|---|---|---|
| rtdemo [1044504/5] | 40 | SEM | 765.622 | 3,051.3 | rtdemo [1044504/4] prio 10 | rtdemo [1044504/3] prio 20: 2,844.8 µs |
| rtdemo [1044504/5] | 40 | SEM | 2,660.658 | 3,084.1 | rtdemo [1044504/4] prio 10 | rtdemo [1044504/3] prio 20: 2,811.9 µs |
| rtdemo [1044504/5] | 40 | SEM | 1,215.725 | 3,096.5 | rtdemo [1044504/4] prio 10 | rtdemo [1044504/3] prio 20: 2,783.8 µs |
| rtdemo [1044504/5] | 40 | SEM | 2,507.712 | 3,086.0 | rtdemo [1044504/4] prio 10 | rtdemo [1044504/3] prio 20: 2,773.0 µs |
| io-sock [163853/34] resmgr | 21 | READY | 1,213.358 | 325.5 | – | devb-eide [65544/15] fsys_resmgr prio 10: 317.7 µs |
| io-sock [163853/28] resmgr | 21 | READY | 780.391 | 320.6 | – | devb-eide [65544/14] fsys_resmgr prio 10: 313.0 µs |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | READY | 4.938 | 327.6 | – | tracelogger [1015831/3] prio 10: 268.7 µs |
| io-usb-otg [282642/8] io-sock | 21 | READY | 2,877.450 | 230.3 | – | devb-eide [65544/14] fsys_resmgr prio 10: 207.0 µs; sshd-session [1077273/1] prio 10: 15.0 µs |
| io-sock [163853/20] pf | 21 | READY | 1,231.395 | 200.1 | – | random [131081/3] Resmgr prio 10: 123.3 µs; sshd-session [1060890/1] prio 10: 55.3 µs |
| io-sock [163853/36] virtio_pci0 | 21 | READY | 1,284.463 | 151.7 | – | devb-eide [65544/16] fsys_resmgr prio 10: 148.7 µs |
| devb-eide [65544/2] eide_driver_thread | 21 | READY | 2,421.529 | 118.8 | – | devb-eide [65544/14] fsys_resmgr prio 10: 115.6 µs |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | READY | 239.566 | 207.4 | – | devb-eide [65544/2] eide_driver_thread prio 21: 112.4 µs |
| io-sock [163853/28] resmgr | 21 | READY | 900.375 | 109.9 | – | tracelogger [1015831/4] prio 10: 104.5 µs |
| io-sock [163853/24] proc | 21 | READY | 1,380.334 | 145.3 | – | sshd-session [1060890/1] prio 10: 88.3 µs |
| io-usb-otg [282642/8] io-sock | 21 | READY | 2,878.023 | 90.9 | – | procnto-smp-instr [1/15] proc_pool_thread prio 40: 72.6 µs; sshd-session [1077273/1] prio 10: 11.6 µs |

## Scheduling latency (READY → RUNNING)

| Thread | Prio | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| procnto-smp-instr [1/4] ipi_cpu_1 | 255 | 483 | 13.7 | 30.8 | 582.8 |
| procnto-smp-instr [1/3] ipi_cpu_0 | 255 | 1213 | 13.5 | 34.0 | 58.8 |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | 1022 | 22.7 | 50.9 | 327.6 |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | 3049 | 16.6 | 48.7 | 308.2 |
| devb-eide [65544/3] | 254 | 13 | 26.9 | 54.8 | 57.6 |
| rtdemo [1044504/2] | 40 | 21 | 42.9 | 2,758.9 | 3,430.2 |
| procnto-smp-instr [1/15] proc_pool_thread | 40 | 289 | 50.6 | 777.1 | 2,602.1 |
| rtdemo [1044504/5] | 40 | 6024 | 20.6 | 50.5 | 167.4 |
| io-sock [163853/16] clock | 21 | 37 | 23.6 | 527.5 | 671.3 |
| io-sock [163853/33] iousb_poll_tq | 21 | 130 | 26.3 | 408.2 | 620.5 |
| io-sock [163853/15] clock | 21 | 63 | 270.8 | 473.1 | 494.7 |
| devb-eide [65544/2] eide_driver_thread | 21 | 37 | 33.8 | 431.6 | 443.1 |
| io-sock [163853/28] resmgr | 21 | 93 | 56.1 | 350.9 | 406.5 |
| io-sock [163853/26] resmgr | 21 | 64 | 43.9 | 341.2 | 376.4 |
| io-sock [163853/36] virtio_pci0 | 21 | 55 | 37.7 | 344.9 | 352.0 |

## Message passing round trips (MsgSend → reply)

| Client | Server | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| sshd-auth | io-sock | 118 | 361.6 | 30,910.3 | 74,669.2 |
| sshd-auth | io-sock | 113 | 353.3 | 35,590.8 | 71,045.0 |
| sshd-session | procnto-smp-instr | 318 | 122.4 | 1,017.3 | 58,558.5 |
| pid 1077274 | procnto-smp-instr | 16 | 187.7 | 42,422.1 | 49,749.4 |
| sshd-session | slogger2 | 8 | 1,169.5 | 17,890.2 | 18,938.0 |
| sshd-session | slogger2 | 12 | 1,282.3 | 16,558.8 | 17,732.0 |
| sshd-session | io-sock | 89 | 288.3 | 2,723.1 | 16,010.0 |
| sshd-auth | procnto-smp-instr | 181 | 125.9 | 1,205.0 | 13,860.5 |
| sshd-session | procnto-smp-instr | 340 | 118.0 | 3,197.9 | 12,460.1 |
| sshd-session | io-sock | 104 | 361.8 | 1,277.4 | 12,298.2 |
| slogger2 | procnto-smp-instr | 235 | 116.3 | 2,011.1 | 10,751.0 |
| sshd-auth | procnto-smp-instr | 185 | 111.8 | 1,784.1 | 9,672.9 |
| sshd | procnto-smp-instr | 14 | 920.8 | 8,844.1 | 9,051.1 |
| sshd-session | procnto-smp-instr | 36 | 110.6 | 5,687.5 | 8,168.4 |
| io-sock | io-usb-otg | 57 | 193.5 | 4,104.4 | 5,591.7 |

## Kernel calls (entry → exit, including blocking)

| Call | n | total µs | p50 µs | max µs |
|---|---|---|---|---|
| MSG_RECEIVEV | 6048 | 30,426,060.0 | 940.0 | 1,028,497.9 |
| MSG_RECEIVEPULSEV | 3669 | 19,717,791.3 | 824.9 | 1,000,023.2 |
| SYNC_SEM_WAIT | 240 | 7,835,376.2 | 41,134.4 | 1,007,529.0 |
| TRACE_EVENT | 539 | 6,048,995.9 | 9,732.9 | 262,492.3 |
| SYNC_CONDVAR_WAIT | 56 | 5,293,411.2 | 102,679.6 | 1,006,981.6 |
| SIGNAL_WAITINFO | 54 | 3,188,125.5 | 15.7 | 718,956.9 |
| THREAD_JOIN | 7 | 3,053,424.8 | 599.3 | 3,049,900.0 |
| MSG_SENDV | 14591 | 1,393,367.8 | 1.0 | 74,669.2 |
| MSG_SENDVNC | 1273 | 538,561.9 | 169.7 | 58,558.5 |
| TIMER_TIMEOUT | 120 | 167,155.1 | 11.0 | 63,866.8 |
| MSG_REPLYV | 5701 | 107,807.5 | 13.3 | 649.1 |
| SYNC_RWLOCK | 14668 | 67,234.7 | 2.7 | 528.1 |
| MSG_READV | 247 | 31,150.8 | 73.0 | 3,209.1 |
| CONNECT_DETACH | 10559 | 21,430.1 | 0.7 | 610.5 |
| MSG_SEND_PULSE | 561 | 17,183.8 | 24.6 | 552.1 |

## Interrupts (entry → exit)

_No samples._
