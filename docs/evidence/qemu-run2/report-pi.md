# kevlens real-time report

| Item | Value |
|---|---|
| Trace file | /tmp/rtdemo-pi.kev |
| System | QNX 8.0.0 (x86pc) |
| CPUs | 2 |
| Clock | 2,494.1 MHz |
| Duration | 3,009.995 ms |
| Events | 109,252 (THREAD 47916, COMM 16501, KER_CALL 15164, KER_EXIT 15146, USREVENT 6059, SYSTEM 4340, INTERRUPT 3233, CONTROL 775, PROCESS 118) |
| Processes / threads | 23 / 123 |

## Verdict

- **rtdemo [12976151/5] control**: 3000 cycles, 0 deadline misses (deadline 998.0 µs), 106 late releases, worst response 724.9 µs; 1 priority-inversion windows on this thread
- **5 priority-inversion windows** found; worst: io-sock [163853/20] pf (prio 21) waited 282.6 µs in READY while rtdemo [12976151/3] hog (prio 20) ran 280.2 µs

## Periodic tasks

Cycles are delimited by user events 100 (start) and 101 (end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.

### rtdemo [12976151/5] control

| Metric | n | min µs | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| Release interval | 2999 | 385.6 | 998.0 | 1,141.9 | 1,533.4 |
| Release jitter (abs(interval − period)) | 2999 | 0.0 | 9.9 | 147.2 | 612.4 |
| Response time (start → end) | 3000 | 142.8 | 151.4 | 457.5 | 724.9 |

Period 998.0 µs, deadline 998.0 µs → **0 misses**, 106 late releases.

Response-time histogram:

```
     142.8 –      191.3 µs | ######################################## 2687
     191.3 –      239.8 µs | ####                                     238
     239.8 –      288.3 µs |                                          14
     288.3 –      336.8 µs |                                          1
     336.8 –      385.3 µs |                                          1
     385.3 –      433.8 µs |                                          1
     433.8 –      482.4 µs | #                                        52
     482.4 –      530.9 µs |                                          4
     530.9 –      579.4 µs |                                          1
     579.4 –      627.9 µs |                                          0
     627.9 –      676.4 µs |                                          0
     676.4 –      724.9 µs |                                          1
```

## Priority inversion

Windows ≥ 50.0 µs where a thread was READY while lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) until a lower-priority *releaser* woke it while that releaser was itself kept off the CPU by medium-priority threads.

| Waiting thread | Prio | State | At (ms) | Wait µs | Released by | Lower-priority threads that ran instead |
|---|---|---|---|---|---|---|
| io-sock [163853/20] pf | 21 | READY | 2,412.161 | 282.6 | – | rtdemo [12976151/3] hog prio 20: 280.2 µs |
| io-sock [163853/33] iousb_poll_tq | 21 | READY | 1,341.498 | 89.4 | – | devb-eide [65544/16] fsys_resmgr prio 10: 84.2 µs |
| rtdemo [12976151/3] hog | 20 | READY | 1,809.015 | 463.2 | – | rtdemo [12976151/4] logger prio 10: 78.6 µs |
| rtdemo [12976151/5] control | 40 | READY | 1,809.254 | 87.9 | – | rtdemo [12976151/4] logger prio 10: 78.6 µs |
| io-sock [163853/33] iousb_poll_tq | 21 | READY | 2,367.840 | 151.1 | – | tracelogger [12947478/1] prio 10: 55.6 µs |

## Scheduling latency (READY → RUNNING)

| Thread | Prio | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| procnto-smp-instr [1/4] ipi_cpu_1 | 255 | 410 | 15.6 | 37.4 | 45.3 |
| procnto-smp-instr [1/3] ipi_cpu_0 | 255 | 177 | 17.8 | 41.8 | 45.0 |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | 232 | 23.3 | 48.3 | 67.2 |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | 3010 | 12.7 | 37.0 | 60.1 |
| rtdemo [12976151/2] sensor | 40 | 3 | 100.9 | 4,318.0 | 4,404.1 |
| procnto-smp-instr [1/9] proc_pool_thread | 40 | 16 | 55.4 | 150.8 | 155.7 |
| rtdemo [12976151/5] control | 40 | 6065 | 16.8 | 36.0 | 112.3 |
| io-sock [163853/15] clock | 21 | 31 | 221.2 | 497.3 | 540.3 |
| io-sock [163853/33] iousb_poll_tq | 21 | 122 | 25.8 | 265.6 | 399.3 |
| io-usb-otg [282642/9] io-sock | 21 | 27 | 43.6 | 300.0 | 326.2 |
| io-usb-otg [282642/8] usbdi_resmgr | 21 | 70 | 30.6 | 196.2 | 299.4 |
| io-sock [163853/20] pf | 21 | 59 | 67.5 | 235.4 | 282.6 |
| devb-eide [65544/6] async_io | 21 | 6 | 24.0 | 148.1 | 154.0 |
| io-sock [163853/16] clock | 21 | 34 | 23.0 | 98.1 | 99.7 |
| io-sock [163853/11] thread | 21 | 1 | 95.4 | 95.4 | 95.4 |

## Message passing round trips (MsgSend → reply)

| Client | Server | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| io-sock | io-usb-otg | 57 | 180.8 | 4,924.0 | 5,940.4 |
| tracelogger | devb-eide | 127 | 1,139.6 | 3,650.2 | 4,190.4 |
| io-usb-otg | procnto-smp-instr | 36 | 193.0 | 2,058.6 | 2,848.2 |
| rtdemo | procnto-smp-instr | 5 | 605.9 | 2,162.3 | 2,220.8 |
| io-sock | procnto-smp-instr | 51 | 131.1 | 539.7 | 574.9 |
| procnto-smp-instr | devb-eide | 1 | 358.0 | 358.0 | 358.0 |
| rtdemo | rtdemo | 3000 | 61.1 | 124.8 | 200.2 |

## Kernel calls (entry → exit, including blocking)

| Call | n | total µs | p50 µs | max µs |
|---|---|---|---|---|
| MSG_RECEIVEPULSEV | 3322 | 17,669,838.3 | 836.0 | 1,000,020.5 |
| MSG_RECEIVEV | 3281 | 10,771,976.0 | 970.0 | 1,004,761.3 |
| SYNC_SEM_WAIT | 120 | 7,488,851.3 | 46,868.4 | 1,004,548.8 |
| TRACE_EVENT | 255 | 5,821,217.7 | 12,899.2 | 273,708.5 |
| SYNC_CONDVAR_WAIT | 41 | 4,944,968.8 | 108,182.0 | 1,005,794.1 |
| THREAD_JOIN | 7 | 3,004,594.1 | 520.3 | 3,001,130.5 |
| MSG_SENDV | 3236 | 395,436.0 | 61.7 | 5,940.4 |
| MSG_REPLYV | 3238 | 39,083.0 | 8.9 | 203.9 |
| MSG_READV | 127 | 19,302.8 | 94.4 | 721.9 |
| SYNC_MUTEX_LOCK | 58 | 14,122.7 | 249.6 | 324.1 |
| MSG_SENDVNC | 41 | 13,383.3 | 180.7 | 2,848.2 |
| MSG_SEND_PULSE | 255 | 11,492.7 | 41.0 | 623.1 |
| TIMER_SETTIME | 86 | 3,314.7 | 29.0 | 215.7 |
| SYNC_MUTEX_UNLOCK | 95 | 2,975.7 | 21.1 | 283.6 |
| SYNC_SEM_POST | 124 | 2,934.7 | 24.2 | 65.8 |

## Interrupts (entry → exit)

_No samples._
