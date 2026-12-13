import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

from kevlens.cli import main  # noqa: E402
from kevlens.model import build  # noqa: E402
from kevlens.parser import parse_lines  # noqa: E402
from kevlens.perfetto import to_chrome_trace  # noqa: E402
from kevlens.report import (analyse_cycles, explain_misses, find_inversions,  # noqa: E402
                            render_markdown)
from synth import PERIOD, Synth, rtdemo_trace  # noqa: E402

# A short excerpt in the exact layout of the QNX 8.0 SAT guide example
# (header, multi-line PROCCREATE_NAME, kernel call, message passing).
DOC_STYLE = """\
TRACEPRINTER version 1.02
TRACEPARSER LIBRARY version 1.02
 -- HEADER FILE INFORMATION --
       TRACE_FILE_NAME:: doc_style.kev
  TRACE_CYCLES_PER_SEC:: 500000000
         TRACE_CPU_NUM:: 1
         TRACE_SYSNAME:: QNX
     TRACE_SYS_RELEASE:: 8.0.0
 -- KERNEL EVENTS --
t:0x00001000 CPU:00 CONTROL: BUFFER sequence = 1, num_events = 10
t:0x00001000 CPU:00 CONTROL :TIME msb:0x00000002 lsb(offset):0x00001000
t:0x00001100 CPU:00 PROCESS :PROCCREATE_NAME
                      ppid:1
                       pid:777
                      name:usr/bin/client
t:0x00001200 CPU:00 PROCESS :PROCCREATE_NAME
                      ppid:1
                       pid:888
                      name:usr/bin/server
t:0x00001300 CPU:00 THREAD  :THRUNNING     pid:777 tid:1
t:0x00001400 CPU:00 KER_CALL:MSG_SENDV/11 coid:0x00000003 msg:"" (0x00040116)
t:0x00001500 CPU:00 COMM    :SND_MESSAGE   rcvid:0x0000004f pid:888
t:0x00001600 CPU:00 THREAD  :THREPLY       pid:777 tid:1
t:0x00001700 CPU:00 THREAD  :THREADY       pid:888 tid:1
t:0x00001800 CPU:00 THREAD  :THRUNNING     pid:888 tid:1
t:0x00001900 CPU:00 COMM    :REC_MESSAGE   rcvid:0x0000004f pid:888
t:0x00001a00 CPU:00 INT_ENTR:0x00000051 (81)       IP:0xf008433e
t:0x00001b00 CPU:00 INT_EXIT:0x00000051 (81) inkernel:0x00000f01
t:0x00002000 CPU:00 KER_CALL:MSG_REPLYV/15 rcvid:0x0000004f status:0x00000000
t:0x00002100 CPU:00 COMM    :REPLY_MESSAGE tid:1 pid:777
t:0x00002200 CPU:00 THREAD  :THREADY       pid:777 tid:1
t:0x00002300 CPU:00 THREAD  :THRECEIVE     pid:888 tid:1
t:0x00002400 CPU:00 THREAD  :THRUNNING     pid:777 tid:1
t:0x00002500 CPU:00 KER_EXIT:MSG_SENDV/11 rbytes:16 status:0x00000000
t:0x00002600 CPU:00 USREVENT:EVENT:555 STR:"Hello world"
t:0x00002700 CPU:00 KER_EXIT:MSG_READV/16
                    rbytes:22540
                      rmsg:"" (0x1a15080f 0x6e696273 0x6e69742f)
"""


class ParserTests(unittest.TestCase):
    def test_header_and_events(self):
        tr = parse_lines(io.StringIO(DOC_STYLE))
        self.assertEqual(tr.header["TRACE_SYS_RELEASE"], "8.0.0")
        self.assertEqual(tr.cycles_per_sec, 500e6)
        self.assertEqual(tr.cpu_count, 1)
        self.assertEqual(tr.warnings, [])
        names = [(e.cls, e.name) for e in tr.events]
        self.assertIn(("KER_CALL", "MSG_SENDV"), names)
        self.assertIn(("INT_ENTR", "0x00000051"), names)

    def test_multiline_args_are_folded(self):
        tr = parse_lines(io.StringIO(DOC_STYLE))
        procs = [e for e in tr.events if e.name == "PROCCREATE_NAME"]
        self.assertEqual(procs[0].args["pid"], "777")
        self.assertEqual(procs[0].args["name"], "usr/bin/client")
        readv = [e for e in tr.events if e.name == "MSG_READV"][0]
        self.assertEqual(readv.args["rbytes"], "22540")

    def test_msb_from_control_time_and_ns_conversion(self):
        tr = parse_lines(io.StringIO(DOC_STYLE))
        self.assertEqual(tr.events[0].cycles, (2 << 32) | 0x1000)
        sendv = [e for e in tr.events if e.cls == "KER_CALL"][0]
        self.assertAlmostEqual(sendv.ts_ns, (0x1400 - 0x1000) * 2.0)  # 500 MHz -> 2 ns/cycle

    def test_irq_and_user_event_fields(self):
        tr = parse_lines(io.StringIO(DOC_STYLE))
        irq = [e for e in tr.events if e.cls == "INT_ENTR"][0]
        self.assertEqual(irq.args["irq"], "81")
        usr = [e for e in tr.events if e.cls == "USREVENT"][0]
        self.assertEqual(usr.name, "555")
        self.assertEqual(usr.args["str"], "Hello world")

    def test_unannounced_rollover(self):
        text = (" -- KERNEL EVENTS -- \n"
                "t:0xfffffff0 CPU:00 THREAD  :THRUNNING     pid:1 tid:1 \n"
                "t:0x00000010 CPU:00 THREAD  :THREADY       pid:1 tid:1 \n")
        tr = parse_lines(io.StringIO(text))
        self.assertEqual(tr.events[1].cycles - tr.events[0].cycles, 0x20)

    def test_rollover_from_synth_generator(self):
        tr = parse_lines(io.StringIO(rtdemo_trace(cycles=5, base=0xFFF00000)))
        ts = [e.ts_ns for e in tr.events]
        self.assertEqual(ts, sorted(ts))
        self.assertGreater(tr.duration_ns, 4 * PERIOD)


    def test_unindented_long_keys_and_split_strings(self):
        # Layout seen in real QNX 8.0 traceprinter output (values made up):
        # keys are right-aligned, so long ones start in column 0, and a
        # message buffer containing '\n' continues on a line starting with '"'.
        text = "\n".join([
            "  TRACE_CYCLES_PER_SEC:: 1000000000",
            " -- KERNEL EVENTS -- ",
            "t:0x00001000 CPU:00 KER_CALL        :TIMER_SETTIME/72  ",
            "                        id:0x00000000",
            "         itime->nsec(nsec):0",
            "itime->interval_nsec(nsec):1000000",
            "t:0x00002000 CPU:00 KER_CALL        :MSG_RECEIVEPULSEV/24",
            "                      chid:0x00000001",
            "                    msg[0]:\"",
            "\" (0x0000000a 0x00000000 0x00000000)",
            "t:0x00003000 CPU:00 THREAD          :THRUNNING          pid:7 tid:1 priority:10 policy:1",
            "",
        ])
        tr = parse_lines(io.StringIO(text))
        self.assertEqual(tr.warnings, [])
        self.assertEqual(len(tr.events), 3)
        self.assertEqual(tr.events[0].args["itime->interval_nsec(nsec)"], "1000000")
        self.assertEqual(tr.events[1].args["chid"], "0x00000001")
        self.assertEqual(tr.events[2].name, "THRUNNING")


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.model = build(parse_lines(io.StringIO(DOC_STYLE)))

    def test_thread_names(self):
        s = Synth()
        s.ev(0, "PROCESS :PROCCREATE_NAME\nppid:1\npid:5000\nname:./rtdemo")
        s.ev(10, "PROCESS :PROCTHREAD_NAME\npid:5000\ntid:2\nname:control")
        s.th(20, "RUNNING", 5000, 2, 40)
        model = build(parse_lines(io.StringIO(s.text())))
        self.assertEqual(model.label((5000, 2)), "rtdemo [5000/2] control")
        names = [e["args"]["name"] for e in to_chrome_trace(model)["traceEvents"]
                 if e["ph"] == "M" and e["name"] == "thread_name" and e["pid"] == 5000]
        self.assertEqual(names, ["control (tid 2) prio 40"])

    def test_process_names(self):
        self.assertEqual(self.model.procs[777], "client")
        self.assertEqual(self.model.procs[888], "server")

    def test_msg_round_trip_and_flows(self):
        (client, server, _start, rtt), = self.model.msg_round_trips
        self.assertEqual(client, (777, 1))
        self.assertEqual(server, 888)
        self.assertAlmostEqual(rtt, (0x2500 - 0x1400) * 2.0)
        kinds = sorted(f.kind for f in self.model.flows)
        self.assertEqual(kinds, ["reply", "send"])

    def test_states_and_cpu_track(self):
        states = [s.name for s in self.model.threads[(777, 1)].states]
        self.assertEqual(states[:3], ["RUNNING", "REPLY", "READY"])
        runners = [s.name for s in self.model.cpu_running[0]]
        self.assertEqual(runners[:2], ["client [777/1]", "server [888/1]"])

    def test_irq_segment(self):
        (seg,) = self.model.irqs[0]
        self.assertEqual(seg.name, "IRQ 81")
        self.assertAlmostEqual(seg.dur, 0x100 * 2.0)


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.model = build(parse_lines(io.StringIO(rtdemo_trace(cycles=20, bad_cycle=10))))

    def test_cycles_and_deadline_miss(self):
        (c,) = analyse_cycles(self.model, 100, 101, PERIOD, None)
        self.assertEqual(c.thread, (5000, 2))
        self.assertEqual(len(c.responses), 20)
        self.assertEqual([i for i, _, _ in c.misses], [10])
        self.assertEqual(len(c.overruns), 1)

    def test_priority_inversion_detected(self):
        invs = find_inversions(self.model, threshold_ns=50_000)
        self.assertTrue(invs)
        worst = invs[0]
        self.assertEqual(worst.victim, (5000, 2))
        self.assertEqual(worst.state, "MUTEX")
        top_culprit = max(worst.culprits.items(), key=lambda x: x[1])[0]
        self.assertEqual(top_culprit, (5000, 5))  # the medium-priority hog

    def test_no_inversion_without_bad_cycle(self):
        model = build(parse_lines(io.StringIO(rtdemo_trace(cycles=10, bad_cycle=-1))))
        self.assertEqual(find_inversions(model), [])

    def test_idle_semaphore_waiter_is_not_an_inversion(self):
        # A prio-21 worker sleeps on a semaphore for the whole trace while
        # prio-10 work runs: nobody starved its waker, so no inversion.
        s = Synth()
        s.ev(0, "PROCESS :PROCCREATE_NAME\nppid:1\npid:77\nname:io-sock")
        s.th(1_000, "RUNNING", 77, 3, 21)
        s.th(2_000, "SEM", 77, 3, 21)
        s.th(2_100, "RUNNING", 88, 1, 10)
        s.th(5_000_000, "READY", 88, 1, 10)
        s.th(5_000_100, "RUNNING", 99, 1, 30)   # a higher-prio thread posts
        s.th(5_000_200, "READY", 77, 3, 21)
        model = build(parse_lines(io.StringIO(s.text())))
        self.assertEqual(find_inversions(model), [])

    def test_priority_inheritance_boost_is_not_an_inversion(self):
        # PI mutex: the prio-10 holder runs boosted to 40 while the prio-20
        # hog is READY; the hog waiting is the scheduler working correctly.
        s = Synth()
        s.ev(0, "PROCESS :PROCCREATE_NAME\nppid:1\npid:5000\nname:./rtdemo")
        s.th(1_000, "RUNNING", 5000, 2, 40)
        s.th(2_000, "READY", 5000, 5, 20)            # hog wants the CPU
        s.th(3_000, "READY", 5000, 4, 40)            # holder boosted
        s.th(3_100, "MUTEX", 5000, 2, 40)
        s.th(3_200, "RUNNING", 5000, 4, 40)
        s.th(1_003_200, "READY", 5000, 2, 40)        # unlock wakes control
        s.th(1_003_300, "RUNNING", 5000, 4, 10)      # holder restored ...
        s.th(1_003_400, "READY", 5000, 4, 10)        # ... and preempted
        s.th(1_003_500, "RUNNING", 5000, 2, 40)
        model = build(parse_lines(io.StringIO(s.text())))
        self.assertEqual(find_inversions(model), [])

    def test_inversion_culprits_only_on_the_releasers_cpu(self):
        # 2 CPUs: the inversion happens on CPU 0; a prio-25 thread busy on
        # CPU 1 the whole time could not have served the releaser.
        s = Synth(cpus=2)
        s.ev(0, "PROCESS :PROCCREATE_NAME\nppid:1\npid:5000\nname:./rtdemo")
        s.th(500, "RUNNING", 7000, 1, 25, cpu=1)
        s.th(1_000, "RUNNING", 5000, 2, 40)
        s.th(2_000, "READY", 5000, 4, 10)
        s.th(2_100, "SEM", 5000, 2, 40)
        s.th(2_200, "RUNNING", 5000, 5, 20)            # hog on CPU 0
        s.th(2_002_200, "READY", 5000, 5, 20)
        s.th(2_002_300, "RUNNING", 5000, 4, 10)        # releaser runs on CPU 0
        s.th(2_010_000, "READY", 5000, 2, 40)          # posts the semaphore
        s.th(2_010_100, "RUNNING", 5000, 2, 40)
        s.th(2_020_000, "READY", 7000, 1, 25, cpu=1)
        model = build(parse_lines(io.StringIO(s.text())))
        (inv,) = [i for i in find_inversions(model) if i.victim == (5000, 2)]
        self.assertEqual(set(inv.culprits), {(5000, 5)})

    def test_inversion_names_the_releaser(self):
        worst = find_inversions(self.model, threshold_ns=50_000)[0]
        self.assertEqual(worst.releaser, (5000, 4))   # the low-priority logger
        self.assertEqual(worst.releaser_prio, 10)

    def test_miss_is_explained_as_inversion(self):
        (c,) = analyse_cycles(self.model, 100, 101, PERIOD, None)
        (m,) = explain_misses(self.model, c, find_inversions(self.model))
        self.assertEqual((m.cycle, m.kind), (10, "inversion"))
        self.assertIn("released by rtdemo [5000/4] (prio 10)", m.text)
        self.assertIn("rtdemo [5000/5] (prio 20)", m.text)
        self.assertGreater(m.states["MUTEX"], 2_900_000)

    @staticmethod
    def _two_cycles(bad):
        """Control (prio 40) runs cycle 0 normally; `bad(s, t)` fills cycle 1."""
        s = Synth()
        s.ev(0, "PROCESS :PROCCREATE_NAME\nppid:1\npid:5000\nname:./rtdemo")
        for c, t in enumerate((100_000, 100_000 + PERIOD)):
            s.th(t, "RUNNING", 5000, 2, 40)
            s.ev(t + 100, f"USREVENT:EVENT:100, d0:0x{c:08x} d1:0x00000000")
            done = bad(s, t) if c == 1 else t + 50_000
            s.ev(done, f"USREVENT:EVENT:101, d0:0x{c:08x} d1:0x00000000")
            s.th(done + 100, "RECEIVE", 5000, 2, 40)
            s.th(done + 200, "RUNNING", 1, 1, 0)
        model = build(parse_lines(io.StringIO(s.text())))
        (c,) = analyse_cycles(model, 100, 101, PERIOD, None)
        return model, c

    def test_pi_miss_names_the_boosted_holder(self):
        def bad(s, t):
            s.th(t + 1_000, "READY", 5000, 5, 20)      # hog wants the CPU
            s.th(t + 1_100, "MUTEX", 5000, 2, 40)
            s.th(t + 1_200, "RUNNING", 5000, 4, 40)    # holder boosted 10 -> 40
            s.th(t + 1_801_200, "READY", 5000, 2, 40)  # unlock
            s.th(t + 1_801_300, "READY", 5000, 4, 10)
            s.th(t + 1_801_400, "RUNNING", 5000, 2, 40)
            return t + 1_850_000
        model, c = self._two_cycles(bad)
        self.assertEqual(find_inversions(model), [])
        (m,) = explain_misses(model, c, [])
        self.assertEqual((m.cycle, m.kind), (1, "blocked"))
        self.assertIn("until rtdemo [5000/4] released it", m.text)
        self.assertIn("boosted from 10 to 40", m.text)

    def test_long_own_execution_is_an_overrun(self):
        model, c = self._two_cycles(lambda s, t: t + 1_500_000)
        (m,) = explain_misses(model, c, [])
        self.assertEqual(m.kind, "overrun")

    def test_report_renders(self):
        md = render_markdown(self.model, period_ns=PERIOD)
        self.assertIn("priority-inversion windows", md)
        self.assertIn("1 deadline misses", md)
        self.assertIn("rtdemo [5000/2]", md)
        self.assertIn("Why each deadline was missed", md)
        self.assertIn("Causes: inversion 1.", md)


class ExportAndCliTests(unittest.TestCase):
    def test_chrome_trace_is_valid(self):
        model = build(parse_lines(io.StringIO(rtdemo_trace(cycles=5))))
        doc = json.loads(json.dumps(to_chrome_trace(model)))
        phases = {e["ph"] for e in doc["traceEvents"]}
        self.assertTrue({"M", "X", "b", "e", "i", "s", "f"} <= phases)
        for e in doc["traceEvents"]:
            if e["ph"] == "X":
                self.assertGreaterEqual(e["dur"], 0)

    def test_time_window_clips_and_drops(self):
        model = build(parse_lines(io.StringIO(rtdemo_trace(cycles=20, bad_cycle=10))))
        full = to_chrome_trace(model)
        lo, hi = 10_000_000, 12_000_000  # ns
        part = to_chrome_trace(model, window=(lo, hi))
        body = [e for e in part["traceEvents"] if e["ph"] != "M"]
        self.assertTrue(body)
        self.assertLess(len(part["traceEvents"]), len(full["traceEvents"]))
        for e in body:
            self.assertGreaterEqual(e["ts"], lo / 1000)
            self.assertLessEqual(e["ts"] + e.get("dur", 0), hi / 1000 + 1e-6)
        named = {(e["pid"], e["tid"]) for e in part["traceEvents"]
                 if e["ph"] == "M" and e["name"] == "thread_name"}
        self.assertIn((5000, 2), named)

    def test_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "t.txt")
            with open(src, "w") as fp:
                fp.write(rtdemo_trace(cycles=8, bad_cycle=3))
            out_json, out_md = os.path.join(d, "t.json"), os.path.join(d, "t.md")
            self.assertEqual(main(["convert", src, "-o", out_json]), 0)
            self.assertEqual(main(["report", src, "-o", out_md, "--period-us", "1000"]), 0)
            with open(out_json) as fp:
                self.assertIn("traceEvents", json.load(fp))
            with open(out_md) as fp:
                self.assertIn("# kevlens real-time report", fp.read())

    def test_cli_rejects_non_trace(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "x.txt")
            with open(src, "w") as fp:
                fp.write("hello\n")
            with self.assertRaises(SystemExit):
                main(["summary", src])


if __name__ == "__main__":
    unittest.main()
