# kevlens real-time report

| Item | Value |
|---|---|
| Trace file | /data/var/tmp/rtdemo-pi.kev |
| System | QNX 8.0.0 (x86pc) |
| CPUs | 2 |
| Clock | 2,494.1 MHz |
| Duration | 3,018.940 ms |
| Events | 108,460 (THREAD 47203, COMM 16555, KER_CALL 15159, KER_EXIT 15140, USREVENT 6060, SYSTEM 4240, INTERRUPT 3217, CONTROL 772, PROCESS 114) |
| Processes / threads | 24 / 123 |

## Verdict

- **rtdemo [1347608/5]**: 3000 cycles, 1 deadline misses (deadline 998.0 µs), 66 late releases, worst response 2,221.0 µs; 0 priority-inversion windows on this thread
- **3 priority-inversion windows** found; worst: rtdemo [1347608/2] (prio 30) waited 282.4 µs in READY while io-sock [163853/20] pf (prio 21) ran 275.8 µs

## Periodic tasks

Cycles are delimited by user events 100 (start) and 101 (end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.

### rtdemo [1347608/5]

| Metric | n | min µs | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| Release interval | 2999 | 737.1 | 998.0 | 1,117.2 | 3,059.5 |
| Release jitter (abs(interval − period)) | 2999 | 0.0 | 8.9 | 123.1 | 2,061.5 |
| Response time (start → end) | 3000 | 142.0 | 150.4 | 209.6 | 2,221.0 |

Period 998.0 µs, deadline 998.0 µs → **1 misses**, 66 late releases.

Response-time histogram:

```
     142.0 –      315.3 µs | ######################################## 2998
     315.3 –      488.5 µs |                                          0
     488.5 –      661.8 µs |                                          1
     661.8 –      835.0 µs |                                          0
     835.0 –    1,008.3 µs |                                          0  <-- deadline
   1,008.3 –    1,181.5 µs |                                          0
   1,181.5 –    1,354.7 µs |                                          0
   1,354.7 –    1,528.0 µs |                                          0
   1,528.0 –    1,701.2 µs |                                          0
   1,701.2 –    1,874.5 µs |                                          0
   1,874.5 –    2,047.7 µs |                                          0
   2,047.7 –    2,221.0 µs |                                          1
```

#### Why each deadline was missed

Causes: blocked 1.

| Cycle | At (ms) | Response µs | Running µs | Waiting µs | Cause |
|---|---|---|---|---|---|
| 50 | 58.423 | 2,221.0 | 329.4 | MUTEX 1,811.0, READY 47.6, REPLY 33.0 | blocked 1,811.0 µs in MUTEX until rtdemo [1347608/4] released it; that thread ran 1,741.8 µs at prio 40, boosted from 10 to 40 by priority inheritance (no lower-priority thread got in) |

## Priority inversion

Windows ≥ 50.0 µs where a thread was READY while lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) until a lower-priority *releaser* woke it while that releaser was itself kept off the CPU by medium-priority threads.

| Waiting thread | Prio | State | At (ms) | Wait µs | Released by | Lower-priority threads that ran instead |
|---|---|---|---|---|---|---|
| rtdemo [1347608/2] | 30 | READY | 3.023 | 282.4 | – | io-sock [163853/20] pf prio 21: 275.8 µs |
| io-usb-otg [282642/5] usbdi_resmgr | 21 | READY | 13.940 | 155.4 | – | tracelogger [1318935/4] prio 10: 147.9 µs |
| io-sock [163853/20] pf | 21 | READY | 764.642 | 76.6 | – | tracelogger [1318935/3] prio 10: 72.7 µs |

## Scheduling latency (READY → RUNNING)

| Thread | Prio | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| procnto-smp-instr [1/3] ipi_cpu_0 | 255 | 106 | 14.6 | 32.1 | 37.6 |
| procnto-smp-instr [1/4] ipi_cpu_1 | 255 | 425 | 11.4 | 27.6 | 36.7 |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | 3008 | 12.2 | 29.7 | 43.5 |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | 207 | 19.7 | 37.5 | 41.1 |
| devb-eide [65544/3] | 254 | 6 | 22.3 | 29.9 | 30.0 |
| rtdemo [1347608/2] | 40 | 4 | 152.6 | 1,985.7 | 2,038.4 |
| rtdemo [1347608/5] | 40 | 6007 | 16.2 | 33.5 | 103.2 |
| procnto-smp-instr [1/15] proc_pool_thread | 40 | 6 | 9.8 | 42.8 | 43.5 |
| io-sock [163853/20] pf | 21 | 45 | 54.8 | 373.7 | 554.2 |
| io-sock [163853/33] iousb_poll_tq | 21 | 122 | 27.8 | 273.8 | 338.9 |
| io-sock [163853/15] clock | 21 | 41 | 212.4 | 293.4 | 297.6 |
| devb-eide [65544/2] eide_driver_thread | 21 | 13 | 39.7 | 290.8 | 291.1 |
| io-usb-otg [282642/5] usbdi_resmgr | 21 | 70 | 34.5 | 166.2 | 182.3 |
| io-usb-otg [282642/8] io-sock | 21 | 28 | 45.4 | 130.7 | 133.1 |
| io-sock [163853/16] clock | 21 | 35 | 46.4 | 87.8 | 94.8 |

## Message passing round trips (MsgSend → reply)

| Client | Server | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| io-sock | io-usb-otg | 57 | 206.3 | 2,929.7 | 3,206.6 |
| tracelogger | devb-eide | 127 | 646.6 | 1,865.4 | 2,965.4 |
| rtdemo | procnto-smp-instr | 5 | 692.6 | 882.3 | 888.7 |
| devb-eide | procnto-smp-instr | 1 | 788.1 | 788.1 | 788.1 |
| io-sock | procnto-smp-instr | 51 | 123.8 | 406.8 | 471.1 |
| io-usb-otg | procnto-smp-instr | 36 | 180.8 | 349.8 | 382.5 |
| rtdemo | rtdemo | 3000 | 60.5 | 102.1 | 288.5 |

## Kernel calls (entry → exit, including blocking)

| Call | n | total µs | p50 µs | max µs |
|---|---|---|---|---|
| MSG_RECEIVEPULSEV | 3350 | 18,776,128.6 | 837.6 | 1,000,087.2 |
| MSG_RECEIVEV | 3279 | 10,870,574.9 | 970.2 | 1,007,591.5 |
| SYNC_SEM_WAIT | 121 | 7,784,173.2 | 49,514.8 | 1,006,542.2 |
| TRACE_EVENT | 254 | 5,942,196.6 | 12,920.7 | 316,494.1 |
| SYNC_CONDVAR_WAIT | 41 | 4,947,626.5 | 108,267.8 | 1,005,825.4 |
| THREAD_JOIN | 7 | 3,011,786.8 | 435.9 | 3,008,980.3 |
| MSG_SENDV | 3235 | 331,214.8 | 61.1 | 3,206.6 |
| MSG_REPLYV | 3238 | 37,464.3 | 8.9 | 428.4 |
| MSG_READV | 127 | 10,132.6 | 67.6 | 607.7 |
| MSG_SENDVNC | 42 | 9,384.8 | 153.2 | 888.7 |
| MSG_SEND_PULSE | 266 | 8,506.6 | 31.5 | 60.2 |
| TIMER_SETTIME | 97 | 3,323.0 | 26.7 | 256.6 |
| SYNC_TYPE_DESTROY | 504 | 2,495.0 | 2.7 | 171.9 |
| SYNC_SEM_POST | 124 | 2,371.1 | 19.5 | 59.9 |
| SYNC_MUTEX_LOCK | 1 | 1,903.8 | 1,903.8 | 1,903.8 |

## Interrupts (entry → exit)

_No samples._
