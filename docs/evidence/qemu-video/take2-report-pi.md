# kevlens real-time report

| Item | Value |
|---|---|
| Trace file | /tmp/rtdemo-pi.kev |
| System | QNX 8.0.0 (x86pc) |
| CPUs | 2 |
| Clock | 2,493.6 MHz |
| Duration | 3,007.811 ms |
| Events | 119,035 (THREAD 51793, COMM 17460, KER_CALL 17285, KER_EXIT 17265, USREVENT 6059, SYSTEM 4782, INTERRUPT 3427, CONTROL 845, PROCESS 119) |
| Processes / threads | 23 / 124 |

## Verdict

- **rtdemo [2981911/5] control**: 3000 cycles, 0 deadline misses (deadline 998.0 µs), 92 late releases, worst response 753.1 µs; 0 priority-inversion windows on this thread
- **6 priority-inversion windows** found; worst: io-sock [163853/37] virtio_pci0 (prio 21) waited 321.6 µs in READY while sshd-session [2830352/1] (prio 10) ran 94.8 µs

## Periodic tasks

Cycles are delimited by user events 100 (start) and 101 (end), inserted with `TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, ...)`.

### rtdemo [2981911/5] control

| Metric | n | min µs | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| Release interval | 2999 | 794.5 | 998.0 | 1,131.7 | 1,238.1 |
| Release jitter (abs(interval − period)) | 2999 | 0.0 | 10.6 | 136.9 | 240.1 |
| Response time (start → end) | 3000 | 145.0 | 155.8 | 450.0 | 753.1 |

Period 998.0 µs, deadline 998.0 µs → **0 misses**, 92 late releases.

Response-time histogram:

```
     145.0 –      195.7 µs | ######################################## 2705
     195.7 –      246.3 µs | ###                                      227
     246.3 –      297.0 µs |                                          7
     297.0 –      347.7 µs |                                          1
     347.7 –      398.4 µs |                                          0
     398.4 –      449.0 µs |                                          25
     449.0 –      499.7 µs | #                                        34
     499.7 –      550.4 µs |                                          0
     550.4 –      601.1 µs |                                          0
     601.1 –      651.7 µs |                                          0
     651.7 –      702.4 µs |                                          0
     702.4 –      753.1 µs |                                          1
```

## Priority inversion

Windows ≥ 50.0 µs where a thread was READY while lower-priority threads used its CPU, or was blocked (MUTEX / SEM / CONDVAR) until a lower-priority *releaser* woke it while that releaser was itself kept off the CPU by medium-priority threads.

| Waiting thread | Prio | State | At (ms) | Wait µs | Released by | Lower-priority threads that ran instead |
|---|---|---|---|---|---|---|
| io-sock [163853/37] virtio_pci0 | 21 | READY | 284.531 | 321.6 | – | sshd-session [2830352/1] prio 10: 94.8 µs |
| io-usb-otg [282642/9] io-sock | 21 | READY | 2,294.146 | 97.9 | – | tracelogger [2953238/3] prio 10: 93.0 µs |
| io-sock [163853/20] pf | 21 | READY | 1,769.848 | 97.3 | – | tracelogger [2953238/3] prio 10: 92.3 µs |
| io-sock [163853/37] virtio_pci0 | 21 | READY | 507.549 | 87.9 | – | tracelogger [2953238/1] prio 10: 80.8 µs |
| io-sock [163853/37] virtio_pci0 | 21 | READY | 304.479 | 78.5 | – | devb-eide [65544/16] fsys_resmgr prio 10: 73.2 µs |
| io-sock [163853/37] virtio_pci0 | 21 | READY | 149.515 | 83.6 | – | devb-eide [65544/16] fsys_resmgr prio 10: 72.1 µs |

## Scheduling latency (READY → RUNNING)

| Thread | Prio | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| procnto-smp-instr [1/3] ipi_cpu_0 | 255 | 277 | 15.3 | 38.6 | 45.2 |
| procnto-smp-instr [1/4] ipi_cpu_1 | 255 | 520 | 13.8 | 35.2 | 43.6 |
| procnto-smp-instr [1/5] clock_cpu_0 | 254 | 3015 | 13.3 | 34.7 | 58.5 |
| procnto-smp-instr [1/6] clock_cpu_1 | 254 | 334 | 23.3 | 46.1 | 55.6 |
| rtdemo [2981911/2] sensor | 40 | 4 | 321.8 | 2,136.0 | 2,183.9 |
| procnto-smp-instr [1/15] proc_pool_thread | 40 | 14 | 46.6 | 165.2 | 169.0 |
| rtdemo [2981911/5] control | 40 | 6068 | 17.6 | 39.0 | 105.5 |
| io-sock [163853/15] clock | 21 | 41 | 224.3 | 582.4 | 629.7 |
| io-sock [163853/33] iousb_poll_tq | 21 | 120 | 26.0 | 373.6 | 433.3 |
| io-sock [163853/16] clock | 21 | 42 | 30.9 | 396.3 | 421.1 |
| io-usb-otg [282642/9] io-sock | 21 | 27 | 38.9 | 399.3 | 405.3 |
| io-sock [163853/37] virtio_pci0 | 21 | 159 | 22.3 | 325.0 | 393.5 |
| devb-eide [65544/2] eide_driver_thread | 21 | 3 | 74.5 | 246.6 | 250.1 |
| io-usb-otg [282642/8] usbdi_resmgr | 21 | 73 | 31.9 | 173.5 | 208.2 |
| io-sock [163853/20] pf | 21 | 43 | 64.1 | 168.0 | 169.1 |

## Message passing round trips (MsgSend → reply)

| Client | Server | n | p50 µs | p99 µs | max µs |
|---|---|---|---|---|---|
| io-sock | io-usb-otg | 57 | 179.0 | 3,191.7 | 3,982.4 |
| tracelogger | devb-eide | 139 | 787.2 | 2,490.7 | 3,214.9 |
| io-usb-otg | procnto-smp-instr | 36 | 180.1 | 1,228.6 | 1,662.2 |
| sshd-session | devc-pty | 92 | 199.1 | 771.9 | 1,402.9 |
| sshd-session | io-sock | 184 | 302.7 | 913.2 | 1,304.1 |
| devb-eide | procnto-smp-instr | 3 | 691.0 | 691.0 | 691.0 |
| rtdemo | procnto-smp-instr | 5 | 461.5 | 496.9 | 498.2 |
| io-sock | procnto-smp-instr | 51 | 130.1 | 399.0 | 496.8 |
| procnto-smp-instr | devb-eide | 1 | 240.0 | 240.0 | 240.0 |
| rtdemo | rtdemo | 3000 | 64.6 | 122.3 | 194.4 |

## Kernel calls (entry → exit, including blocking)

| Call | n | total µs | p50 µs | max µs |
|---|---|---|---|---|
| MSG_RECEIVEPULSEV | 3365 | 17,553,302.6 | 831.6 | 999,964.5 |
| MSG_RECEIVEV | 3570 | 12,542,441.2 | 969.2 | 1,008,343.4 |
| SYNC_SEM_WAIT | 120 | 7,492,129.4 | 46,736.4 | 1,007,589.7 |
| TRACE_EVENT | 279 | 5,948,000.3 | 12,905.7 | 323,409.3 |
| SYNC_CONDVAR_WAIT | 41 | 4,910,229.4 | 105,025.4 | 1,007,188.0 |
| THREAD_JOIN | 7 | 3,004,659.9 | 544.2 | 3,001,833.8 |
| SIGNAL_WAITINFO | 91 | 776,273.3 | 19.8 | 18,769.5 |
| MSG_SENDV | 3524 | 468,023.6 | 66.5 | 3,982.4 |
| MSG_REPLYV | 3529 | 47,845.6 | 9.6 | 388.4 |
| SYNC_MUTEX_LOCK | 59 | 13,884.9 | 242.2 | 255.8 |
| MSG_READV | 139 | 12,829.4 | 69.5 | 928.5 |
| MSG_SENDVNC | 44 | 11,531.4 | 170.3 | 1,662.2 |
| MSG_SEND_PULSE | 279 | 9,781.1 | 34.0 | 69.5 |
| SYNC_RWLOCK | 674 | 8,080.1 | 7.0 | 395.3 |
| TIMER_SETTIME | 128 | 4,222.3 | 25.8 | 465.9 |

## Interrupts (entry → exit)

_No samples._
