# kevlens real-time report

| Item | Value |
|---|---|
| Trace file | /tmp/rtdemo-pi.kev |
| System | QNX 8.0.0 (x86pc) |
| CPUs | 2 |
| Clock | 2,493.6 MHz |
| Duration | 3,025.937 ms |
| Events | 110,713 (THREAD 48291, COMM 16695, KER_CALL 15608, KER_EXIT 15588, USREVENT 6059, SYSTEM 4321, INTERRUPT 3248, CONTROL 785, PROCESS 118) |
| Processes / threads | 23 / 123 |

## Verdict

- **rtdemo [2609175/5] control**: 3000 cycles, 1 deadline misses (deadline 998.5 µs), 63 late releases, worst response 1,119.3 µs; 0 priority-inversion windows on this thread
- **8 priority-inversion windows** found; worst: io-sock [163853/37] virtio_pci0 (prio 21) waited 444.9 µs in READY while tracelogger [2580502/1] (prio 10) ran 436.7 µs

## Periodic tasks

Cycles are delimited by user events 100 (start) and 101 (end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.

### rtdemo [2609175/5] control

| Metric | n | min µs | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| Release interval | 2999 | 614.2 | 998.5 | 1,132.8 | 5,093.0 |
| Release jitter (abs(interval − period)) | 2999 | 0.0 | 9.2 | 145.2 | 4,094.5 |
| Response time (start → end) | 3000 | 143.5 | 150.5 | 451.4 | 1,119.3 |

Period 998.5 µs, deadline 998.5 µs → **1 misses**, 63 late releases.

Response-time histogram:

```
     143.5 –      224.9 µs | ######################################## 2923
     224.9 –      306.2 µs |                                          16
     306.2 –      387.5 µs |                                          0
     387.5 –      468.8 µs | #                                        57
     468.8 –      550.1 µs |                                          2
     550.1 –      631.4 µs |                                          0
     631.4 –      712.7 µs |                                          0
     712.7 –      794.0 µs |                                          1
     794.0 –      875.3 µs |                                          0
     875.3 –      956.6 µs |                                          0
     956.6 –    1,037.9 µs |                                          0  <-- deadline
   1,037.9 –    1,119.3 µs |                                          1
```

#### Why each deadline was missed

Causes: overrun 1.

| Cycle | At (ms) | Response µs | Running µs | Waiting µs | Cause |
|---|---|---|---|---|---|
| 50 | 62.922 | 1,119.3 | 845.7 | READY 129.2, MUTEX 102.9, REPLY 41.4 | own execution: the thread itself ran 845.7 µs of the 1,119.3 µs |

## Priority inversion

Windows ≥ 50.0 µs where a thread was READY while lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) until a lower-priority *releaser* woke it while that releaser was itself kept off the CPU by medium-priority threads.

| Waiting thread | Prio | State | At (ms) | Wait µs | Released by | Lower-priority threads that ran instead |
|---|---|---|---|---|---|---|
| io-sock [163853/37] virtio_pci0 | 21 | READY | 22.795 | 444.9 | – | tracelogger [2580502/1] prio 10: 436.7 µs |
| io-sock [163853/37] virtio_pci0 | 21 | READY | 122.815 | 299.9 | – | devb-eide [65544/14] fsys_resmgr prio 10: 292.4 µs |
| io-sock [163853/20] pf | 21 | READY | 2,354.698 | 224.4 | – | devb-eide [65544/14] fsys_resmgr prio 10: 205.7 µs |
| io-sock [163853/37] virtio_pci0 | 21 | READY | 1.023 | 147.4 | – | tracelogger [2580502/1] prio 10: 141.1 µs |
| io-usb-otg [282642/8] io-sock | 21 | READY | 2,195.694 | 83.5 | – | tracelogger [2580502/4] prio 10: 79.4 µs |
| io-usb-otg [282642/7] usbdi_resmgr | 21 | READY | 1,178.009 | 76.5 | – | tracelogger [2580502/4] prio 10: 71.6 µs |
| io-usb-otg [282642/7] usbdi_resmgr | 21 | READY | 2,199.059 | 70.9 | – | tracelogger [2580502/3] prio 10: 54.4 µs |
| rtdemo [2609175/1] | 41 | READY | 0.968 | 94.4 | – | io-sock [163853/37] virtio_pci0 prio 21: 54.3 µs |

## Scheduling latency (READY → RUNNING)

| Thread | Prio | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| procnto-smp-instr [1/4] ipi_cpu_1 | 255 | 436 | 12.6 | 28.5 | 50.3 |
| procnto-smp-instr [1/3] ipi_cpu_0 | 255 | 135 | 14.8 | 29.7 | 35.3 |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | 226 | 23.2 | 47.8 | 638.4 |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | 3009 | 12.8 | 33.0 | 56.5 |
| rtdemo [2609175/2] sensor | 40 | 3 | 59.3 | 4,978.1 | 5,078.5 |
| rtdemo [2609175/5] control | 40 | 6066 | 17.2 | 36.6 | 130.1 |
| procnto-smp-instr [1/14] proc_pool_thread | 40 | 15 | 38.2 | 122.8 | 130.1 |
| io-sock [163853/16] clock | 21 | 35 | 42.3 | 333.3 | 445.5 |
| io-sock [163853/37] virtio_pci0 | 21 | 42 | 67.9 | 399.4 | 444.9 |
| io-sock [163853/20] pf | 21 | 52 | 53.8 | 382.2 | 425.7 |
| io-usb-otg [282642/8] io-sock | 21 | 27 | 43.9 | 369.5 | 406.3 |
| io-sock [163853/15] clock | 21 | 28 | 216.3 | 372.3 | 378.6 |
| io-sock [163853/25] resmgr | 21 | 10 | 78.0 | 321.7 | 333.3 |
| io-sock [163853/33] iousb_poll_tq | 21 | 121 | 27.1 | 200.8 | 316.7 |
| io-usb-otg [282642/7] usbdi_resmgr | 21 | 64 | 34.2 | 177.0 | 177.7 |

## Message passing round trips (MsgSend → reply)

| Client | Server | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| io-sock | io-usb-otg | 57 | 165.5 | 2,770.6 | 3,101.1 |
| tracelogger | devb-eide | 129 | 748.1 | 1,684.3 | 1,879.1 |
| sshd-session | devc-pty | 20 | 258.9 | 915.7 | 1,009.8 |
| rtdemo | procnto-smp-instr | 5 | 814.9 | 971.4 | 977.2 |
| sshd-session | io-sock | 40 | 348.8 | 825.5 | 836.2 |
| io-sock | procnto-smp-instr | 51 | 135.6 | 386.2 | 500.9 |
| io-usb-otg | procnto-smp-instr | 36 | 186.1 | 372.1 | 392.7 |
| rtdemo | rtdemo | 3000 | 60.4 | 114.4 | 308.3 |
| procnto-smp-instr | devb-eide | 1 | 278.8 | 278.8 | 278.8 |

## Kernel calls (entry → exit, including blocking)

| Call | n | total µs | p50 µs | max µs |
|---|---|---|---|---|
| MSG_RECEIVEPULSEV | 3326 | 17,576,979.5 | 837.2 | 1,000,008.3 |
| MSG_RECEIVEV | 3341 | 11,234,050.4 | 970.5 | 1,005,971.1 |
| SYNC_SEM_WAIT | 120 | 7,512,913.3 | 46,898.7 | 1,005,392.9 |
| TRACE_EVENT | 259 | 5,896,128.9 | 12,919.9 | 297,089.4 |
| SYNC_CONDVAR_WAIT | 41 | 4,936,323.7 | 108,015.8 | 1,007,898.5 |
| THREAD_JOIN | 7 | 3,019,897.7 | 598.8 | 3,016,800.0 |
| MSG_SENDV | 3298 | 362,044.8 | 61.0 | 3,101.1 |
| SIGNAL_WAITINFO | 19 | 153,615.4 | 18.9 | 21,938.4 |
| MSG_REPLYV | 3300 | 39,490.0 | 9.1 | 275.8 |
| SYNC_MUTEX_LOCK | 59 | 14,347.1 | 247.0 | 268.3 |
| MSG_READV | 129 | 10,046.6 | 68.9 | 336.3 |
| MSG_SENDVNC | 41 | 9,699.0 | 170.2 | 977.2 |
| MSG_SEND_PULSE | 259 | 9,050.1 | 33.6 | 71.3 |
| SYNC_RWLOCK | 244 | 3,190.6 | 7.7 | 403.9 |
| TIMER_SETTIME | 89 | 2,825.8 | 26.4 | 423.4 |

## Interrupts (entry → exit)

_No samples._
