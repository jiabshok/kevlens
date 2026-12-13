/*
 * rtdemo — a small QNX OS 8.0 real-time workload for kevlens.
 *
 * Threads (all pinned to one CPU so the scheduling is deterministic):
 *   control  SCHED_FIFO 40  periodic loop driven by a timer pulse; each cycle
 *                            sends a message to the sensor server, does some
 *                            work, and brackets the cycle with user events
 *                            100 (start) / 101 (end) in the kernel trace.
 *   sensor   SCHED_FIFO 30  message-passing server (MsgReceive / MsgReply).
 *   hog      SCHED_FIFO 20  medium-priority CPU burst, woken on demand.
 *   logger   SCHED_FIFO 10  low-priority thread that shares a lock with
 *                            the control thread.
 *
 * Every N cycles the classic priority-inversion scenario is staged:
 * the logger takes the shared lock just before a control release, control
 * preempts it, wakes the hog, and then blocks on the lock.
 *   -l sem  : the lock is a POSIX semaphore (no owner, no priority
 *             inheritance) -> the hog starves the logger, control misses
 *             its deadline.                                    [default]
 *   -l pi   : the lock is a pthread mutex with PTHREAD_PRIO_INHERIT ->
 *             the logger is boosted to 40, releases quickly, no miss.
 *
 * The program also measures its own response times with ClockCycles(), so
 * the numbers kevlens derives from the trace can be cross-checked.
 *
 * Build:  make            (see Makefile; needs the QNX SDP 8.0 environment)
 * Run:    see ../../scripts/capture.sh
 *
 * SPDX-License-Identifier: MIT
 */
#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <sched.h>
#include <semaphore.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/neutrino.h>
#include <sys/siginfo.h>
#include <sys/syspage.h>
#include <sys/trace.h>

#define EV_CYCLE_START   100
#define EV_CYCLE_END     101
#define EV_STAGE         102   /* d0 = cycle where the inversion is staged */

#define PRIO_CONTROL     40
#define PRIO_SENSOR      30
#define PRIO_HOG         20
#define PRIO_LOGGER      10

#define PULSE_CODE_TICK  (_PULSE_CODE_MINAVAIL + 1)

static unsigned period_us = 1000;      /* -p */
static unsigned duration_s = 3;        /* -d */
static unsigned stage_every = 50;      /* -n (0 = never) */
static unsigned work_us = 80;          /* -w */
static unsigned hog_us = 3000;         /* -H */
static unsigned hold_us = 300;         /* -L: logger critical section */
static unsigned cpu = 0;               /* -c */
static int use_pi = 0;                 /* -l pi|sem */
static int control_trace = 1;          /* -T disables TraceEvent start/stop */

static uint64_t cycles_per_sec;
static pthread_mutex_t pi_mutex;
static sem_t no_pi_sem;
static sem_t arm_logger, wake_hog;
static int sensor_chid = -1;
static uint64_t logger_lock_at_ns;     /* CLOCK_MONOTONIC, written by control */

#define CHECK(expr) do { if ((expr) == -1) { \
    fprintf(stderr, "rtdemo: %s failed: %s (line %d)\n", #expr, strerror(errno), __LINE__); \
    exit(EXIT_FAILURE); } } while (0)
#define CHECK0(expr) do { int rc_ = (expr); if (rc_ != 0) { \
    fprintf(stderr, "rtdemo: %s failed: %s (line %d)\n", #expr, strerror(rc_), __LINE__); \
    exit(EXIT_FAILURE); } } while (0)

static void spin_us(unsigned us)
{
    uint64_t end = ClockCycles() + cycles_per_sec * us / 1000000u;
    while (ClockCycles() < end) {
        /* busy */
    }
}

static uint64_t now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000u + (uint64_t)ts.tv_nsec;
}

static void pin_to_cpu(void)
{
    if (ThreadCtl(_NTO_TCTL_RUNMASK, (void *)(uintptr_t)(1u << cpu)) == -1) {
        fprintf(stderr, "rtdemo: warning: cannot pin thread to CPU %u: %s\n",
                cpu, strerror(errno));
    }
}

static void shared_lock(void)
{
    if (use_pi) {
        CHECK0(pthread_mutex_lock(&pi_mutex));
    } else {
        while (sem_wait(&no_pi_sem) == -1 && errno == EINTR) {
        }
    }
}

static void shared_unlock(void)
{
    if (use_pi) {
        CHECK0(pthread_mutex_unlock(&pi_mutex));
    } else {
        CHECK(sem_post(&no_pi_sem));
    }
}

/* ------------------------------------------------------------------ sensor */
struct sensor_req { uint32_t cycle; };
struct sensor_rep { uint32_t cycle; int32_t value; };

static void *sensor_main(void *arg)
{
    (void)arg;
    pin_to_cpu();
    for (;;) {
        struct sensor_req req;
        struct _msg_info info;
        rcvid_t rcvid = MsgReceive(sensor_chid, &req, sizeof req, &info);
        if (rcvid == -1) {
            if (errno == EINTR) continue;
            perror("rtdemo: MsgReceive");
            return NULL;
        }
        if (rcvid == 0) continue;           /* pulse: ignore */
        spin_us(10);                        /* "read the sensor" */
        struct sensor_rep rep = { req.cycle, (int32_t)(req.cycle * 7 % 1000) };
        MsgReply(rcvid, EOK, &rep, sizeof rep);
    }
}

/* ------------------------------------------------------------------ hog */
static void *hog_main(void *arg)
{
    (void)arg;
    pin_to_cpu();
    for (;;) {
        while (sem_wait(&wake_hog) == -1 && errno == EINTR) {
        }
        spin_us(hog_us);
    }
    return NULL;                            /* not reached */
}

/* ------------------------------------------------------------------ logger */
static void *logger_main(void *arg)
{
    (void)arg;
    pin_to_cpu();
    for (;;) {
        while (sem_wait(&arm_logger) == -1 && errno == EINTR) {
        }
        struct timespec at = {
            .tv_sec = (time_t)(logger_lock_at_ns / 1000000000u),
            .tv_nsec = (long)(logger_lock_at_ns % 1000000000u),
        };
        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &at, NULL);
        shared_lock();
        spin_us(hold_us);                   /* "flush the log" while holding the lock */
        shared_unlock();
    }
    return NULL;                            /* not reached */
}

/* ------------------------------------------------------------------ control */
struct result {
    unsigned cycles, misses;
    uint64_t worst_ns, sum_ns;
};

static void *control_main(void *arg)
{
    struct result *res = arg;
    pin_to_cpu();

    int chid, coid;
    CHECK(chid = ChannelCreate(0));
    CHECK(coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0));
    int sensor_coid;
    CHECK(sensor_coid = ConnectAttach(0, 0, sensor_chid, _NTO_SIDE_CHANNEL, 0));

    struct sigevent ev;
    SIGEV_PULSE_INIT(&ev, coid, PRIO_CONTROL, PULSE_CODE_TICK, 0);
    timer_t timer;
    CHECK(timer_create(CLOCK_MONOTONIC, &ev, &timer));

    const uint64_t period_ns = (uint64_t)period_us * 1000u;
    const uint64_t deadline_cycles = cycles_per_sec * period_us / 1000000u;
    const unsigned total = (unsigned)((uint64_t)duration_s * 1000000u / period_us);

    struct itimerspec its = {
        .it_value = { .tv_sec = 0, .tv_nsec = (long)period_ns },
        .it_interval = { .tv_sec = 0, .tv_nsec = (long)period_ns },
    };
    if (period_ns >= 1000000000u) {
        its.it_value.tv_sec = its.it_interval.tv_sec = (time_t)(period_ns / 1000000000u);
        its.it_value.tv_nsec = its.it_interval.tv_nsec = (long)(period_ns % 1000000000u);
    }
    const uint64_t t0 = now_ns();
    CHECK(timer_settime(timer, 0, &its, NULL));

    for (unsigned n = 0; n < total; n++) {
        struct _pulse pulse;
        if (MsgReceivePulse(chid, &pulse, sizeof pulse, NULL) == -1) {
            if (errno == EINTR) { n--; continue; }
            perror("rtdemo: MsgReceivePulse");
            break;
        }
        const uint64_t start = ClockCycles();
        TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, EV_CYCLE_START, (int)n, 0);

        struct sensor_req req = { n };
        struct sensor_rep rep;
        CHECK(MsgSend(sensor_coid, &req, sizeof req, &rep, sizeof rep));

        if (stage_every && n > 0 && n % stage_every == 0) {
            /* the logger already holds the lock (armed last cycle) */
            CHECK(sem_post(&wake_hog));
            shared_lock();
            spin_us(20);
            shared_unlock();
        }
        if (stage_every && (n + 1) % stage_every == 0) {
            /* arm the logger to take the lock 50 us before the next release */
            logger_lock_at_ns = t0 + (uint64_t)(n + 2) * period_ns - 50000u;
            TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, EV_STAGE, (int)(n + 1), 0);
            CHECK(sem_post(&arm_logger));
        }

        spin_us(work_us);                   /* "control law" */
        TraceEvent(_NTO_TRACE_INSERTSUSEREVENT, EV_CYCLE_END, (int)n, 0);

        const uint64_t dt = ClockCycles() - start;
        res->cycles++;
        res->sum_ns += dt * 1000000000u / cycles_per_sec;
        if (dt > deadline_cycles) res->misses++;
        if (dt * 1000000000u / cycles_per_sec > res->worst_ns)
            res->worst_ns = dt * 1000000000u / cycles_per_sec;
    }
    timer_delete(timer);
    return NULL;
}

static pthread_t spawn(void *(*fn)(void *), void *arg, int prio)
{
    pthread_attr_t attr;
    struct sched_param sp = { .sched_priority = prio };
    pthread_t t;
    CHECK0(pthread_attr_init(&attr));
    CHECK0(pthread_attr_setinheritsched(&attr, PTHREAD_EXPLICIT_SCHED));
    CHECK0(pthread_attr_setschedpolicy(&attr, SCHED_FIFO));
    CHECK0(pthread_attr_setschedparam(&attr, &sp));
    CHECK0(pthread_create(&t, &attr, fn, arg));
    pthread_attr_destroy(&attr);
    return t;
}

static void usage(const char *prog)
{
    fprintf(stderr,
        "usage: %s [-l sem|pi] [-p period_us] [-d seconds] [-n stage_every]\n"
        "          [-w work_us] [-H hog_us] [-L hold_us] [-c cpu] [-T]\n", prog);
    exit(EXIT_FAILURE);
}

int main(int argc, char **argv)
{
    int opt;
    while ((opt = getopt(argc, argv, "l:p:d:n:w:H:L:c:T")) != -1) {
        switch (opt) {
        case 'l':
            use_pi = strcmp(optarg, "pi") == 0;
            if (!use_pi && strcmp(optarg, "sem") != 0)
                usage(argv[0]);
            break;
        case 'p': period_us = (unsigned)strtoul(optarg, NULL, 0); break;
        case 'd': duration_s = (unsigned)strtoul(optarg, NULL, 0); break;
        case 'n': stage_every = (unsigned)strtoul(optarg, NULL, 0); break;
        case 'w': work_us = (unsigned)strtoul(optarg, NULL, 0); break;
        case 'H': hog_us = (unsigned)strtoul(optarg, NULL, 0); break;
        case 'L': hold_us = (unsigned)strtoul(optarg, NULL, 0); break;
        case 'c': cpu = (unsigned)strtoul(optarg, NULL, 0); break;
        case 'T': control_trace = 0; break;
        default: usage(argv[0]);
        }
    }
    if (period_us < 100 || duration_s == 0) usage(argv[0]);

    cycles_per_sec = SYSPAGE_ENTRY(qtime)->cycles_per_sec;

    /* main runs above everything while setting up */
    struct sched_param sp = { .sched_priority = PRIO_CONTROL + 1 };
    CHECK0(pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp));
    pin_to_cpu();

    pthread_mutexattr_t ma;
    CHECK0(pthread_mutexattr_init(&ma));
    CHECK0(pthread_mutexattr_setprotocol(&ma, PTHREAD_PRIO_INHERIT));
    CHECK0(pthread_mutex_init(&pi_mutex, &ma));
    CHECK(sem_init(&no_pi_sem, 0, 1));
    CHECK(sem_init(&arm_logger, 0, 0));
    CHECK(sem_init(&wake_hog, 0, 0));
    CHECK(sensor_chid = ChannelCreate(0));

    if (control_trace) {
        CHECK(TraceEvent(_NTO_TRACE_DELALLCLASSES));
        CHECK(TraceEvent(_NTO_TRACE_CLRCLASSPID, _NTO_TRACE_KERCALL));
        CHECK(TraceEvent(_NTO_TRACE_CLRCLASSTID, _NTO_TRACE_KERCALL));
        CHECK(TraceEvent(_NTO_TRACE_CLRCLASSPID, _NTO_TRACE_THREAD));
        CHECK(TraceEvent(_NTO_TRACE_CLRCLASSTID, _NTO_TRACE_THREAD));
        CHECK(TraceEvent(_NTO_TRACE_SETALLCLASSESWIDE));   /* priorities in THREAD events */
        CHECK(TraceEvent(_NTO_TRACE_ADDALLCLASSES));
        CHECK(TraceEvent(_NTO_TRACE_START));
    }

    struct result res = { 0 };
    spawn(sensor_main, NULL, PRIO_SENSOR);
    spawn(hog_main, NULL, PRIO_HOG);
    spawn(logger_main, NULL, PRIO_LOGGER);
    pthread_t ctl = spawn(control_main, &res, PRIO_CONTROL);

    /* drop below the workload so it is not disturbed */
    sp.sched_priority = 5;
    pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    pthread_join(ctl, NULL);

    if (control_trace) {
        TraceEvent(_NTO_TRACE_STOP);
    }
    printf("rtdemo: lock=%s period=%uus cycles=%u misses=%u worst=%" PRIu64 "us mean=%" PRIu64
           "us (self-measured with ClockCycles)\n",
           use_pi ? "pi-mutex" : "semaphore", period_us, res.cycles, res.misses,
           res.worst_ns / 1000u, res.cycles ? res.sum_ns / res.cycles / 1000u : 0);
    return 0;
}
