#!/usr/bin/env python3
"""check_phase3_sessions.py: the two starts of the Phase 3 Simulator smoke test.

The lines of the fixtures are verbatim from the job log of run 50407562004 (job
155525522803, commit b502f7522c7a): eleven markers per start and the lines around
them. fixtures/phase3-simulator/session-1.txt is the first start (CSSourceIOS,
process 5203), session-2.txt the second (process 6114).

The workflow saves four snapshots with ``log show --last 2m``, so the later ones
hold the lines of the first start too. The tests write the snapshots the way the
workflow does, from the two sessions, and hand the directory to the gate.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import check_phase3_sessions

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURES = HERE / "fixtures" / "phase3-simulator"
WORKFLOW = ROOT / ".github/workflows/ios-phase3-bootstrap.yml"
APP_DELEGATE = ROOT / "ios/CSSourceIOS/AppDelegate.mm"
ENGINE_HOST = HERE / "EngineHost.cpp"
PHASE3_PATCHES = HERE / "apply_phase3_patches.py"
SESSION_1 = (FIXTURES / "session-1.txt").read_text(encoding="utf-8")
SESSION_2 = (FIXTURES / "session-2.txt").read_text(encoding="utf-8")
# The first line of every snapshot: the column titles of log show.
HEADER = "Timestamp               Ty Process[PID:TID]\n"
# What log show printed on the standard error of the step.
NOISE = "getpwuid_r did not find a match for uid 501\n"
# The markers the workflow searched in the concatenation of the snapshots before
# the gate existed.
NINE = (
    "IOS_HOST_STARTED",
    "ENGINE_HOST_CREATED",
    "SOURCE_BOOTSTRAP_BEGIN",
    "SOURCE_APPSYSTEM_CREATE_OK",
    "SOURCE_SYSTEMS_CONNECTED",
    "SOURCE_PREINIT_OK",
    "SOURCE_INITSYSTEMS_OK",
    "SOURCE_BOOTSTRAP_COMPLETE",
    "SOURCE_SHUTDOWN_COMPLETE",
)
GATE_DIRECTORY = "build/phase3/simulator-runtime"
GATE_COMMAND = f"python3 ci/phase3-ios/check_phase3_sessions.py {GATE_DIRECTORY}"
RUN_STEP = "Run UIKit and Source bootstrap in iOS Simulator"


def line_of(session: str, marker: str) -> str:
    matching = [line for line in session.splitlines() if line.endswith(" " + marker)]
    assert len(matching) == 1, (marker, matching)
    return matching[0]


def replaced(session: str, marker: str, line: str) -> str:
    old = line_of(session, marker)
    return session.replace(old + "\n", line + "\n", 1)


def write_snapshots(area: Path, launch_1: str, shutdown_1: str, launch_2: str, shutdown_2: str) -> Path:
    """The four snapshots as the workflow saves them; each starts with the titles."""
    for name, body in zip(check_phase3_sessions.SNAPSHOTS, (launch_1, shutdown_1, launch_2, shutdown_2)):
        (area / name).write_text(HEADER + body, encoding="utf-8", newline="\n")
    return area


def overlapping(area: Path, first: str = SESSION_1, second: str = SESSION_2) -> Path:
    """Both starts happened: the snapshots of the second start hold the first too."""
    return write_snapshots(area, first, first, first + second, first + second)


def evaluate(area: Path) -> dict:
    snapshots = {name: (area / name).read_text(encoding="utf-8") for name in check_phase3_sessions.SNAPSHOTS}
    return check_phase3_sessions.evaluate(snapshots)


class Phase3SessionsGateTest(unittest.TestCase):
    """A directory for the snapshots, removed with the test."""

    def setUp(self) -> None:
        self.area = Path(tempfile.mkdtemp(prefix="cssource-sessions-"))
        self.addCleanup(shutil.rmtree, self.area, ignore_errors=True)


class TwoStartsTest(Phase3SessionsGateTest):
    def test_the_two_starts_of_run_50407562004_pass(self) -> None:
        report = evaluate(overlapping(self.area))
        self.assertTrue(report["passed"], report["problems"])
        self.assertEqual(report["problems"], [])
        self.assertIsNone(report["starts_problem"])
        self.assertEqual(report["starts"], 2)
        self.assertEqual(report["expected_starts"], 2)
        first, second = report["sessions"]
        self.assertEqual((first["process"], second["process"]), ("CSSourceIOS[5203]", "CSSourceIOS[6114]"))
        self.assertEqual(first["started"], "2026-12-18 23:11:19.783")
        self.assertEqual(second["started"], "2026-12-18 23:12:03.562")
        # From IOS_HOST_STARTED to the return of CSSEngineHostStart(), and from there
        # to the return of CSSEngineHostStop() (the smoke test waits two seconds).
        self.assertEqual((first["bootstrap_seconds"], first["shutdown_seconds"]), (1.269, 2.322))
        self.assertEqual((second["bootstrap_seconds"], second["shutdown_seconds"]), (0.053, 2.244))
        self.assertEqual((first["missing"], first["failures"], first["passed"]), ([], [], True))

    def test_every_marker_of_the_chain_is_found_in_order(self) -> None:
        report = evaluate(overlapping(self.area))
        # The chain keeps the nine markers in their order and adds what the host
        # logged when the calls of the engine returned.
        self.assertEqual([marker for marker in check_phase3_sessions.CHAIN if marker in NINE], list(NINE))
        self.assertEqual(
            [marker for marker in check_phase3_sessions.CHAIN if marker not in NINE],
            ["SOURCE_BOOTSTRAP_HOST_RETURNED_OK", "SOURCE_SHUTDOWN_HOST_RETURNED"],
        )
        for session in report["sessions"]:
            self.assertEqual([marker["marker"] for marker in session["markers"]], list(check_phase3_sessions.CHAIN))
            times = [marker["time"] for marker in session["markers"]]
            self.assertEqual(times, sorted(times))
            # Two markers share this millisecond and keep the order of the log.
            if session["number"] == 1:
                self.assertEqual(times[3:5], ["2026-12-18 23:11:21.009", "2026-12-18 23:11:21.009"])
                self.assertEqual([marker["marker"] for marker in session["markers"][3:5]], ["SOURCE_APPSYSTEM_CREATE_OK", "SOURCE_SYSTEMS_CONNECTED"])

    def test_the_overlapping_snapshots_do_not_multiply_the_starts(self) -> None:
        # The first start is in all four snapshots, the second in two.
        area = overlapping(self.area)
        concatenated = "".join((area / name).read_text(encoding="utf-8") for name in check_phase3_sessions.SNAPSHOTS)
        self.assertEqual(concatenated.count("IOS_HOST_STARTED"), 6)
        report = evaluate(area)
        self.assertEqual(report["starts"], 2)
        self.assertEqual([report["snapshots"][name]["lines"] for name in check_phase3_sessions.SNAPSHOTS], [18, 18, 44, 44])
        self.assertEqual([session["lines"] for session in report["sessions"]], [17, 26])

    def test_the_lines_a_process_logs_before_its_start_marker_belong_to_its_start(self) -> None:
        # UIKit logs two lines of the second process before IOS_HOST_STARTED: they
        # follow the last line of the first process in the log.
        entries = check_phase3_sessions.merge({name: (overlapping(self.area) / name).read_text(encoding="utf-8") for name in check_phase3_sessions.SNAPSHOTS})
        bounds = check_phase3_sessions.split_sessions(entries)
        self.assertEqual([bound["marker"] for bound in bounds], [index for index, entry in enumerate(entries) if entry["message"] == "IOS_HOST_STARTED"])
        self.assertEqual([entries[bound["begin"]]["stamp"] for bound in bounds], ["2026-12-18 23:11:19.779", "2026-12-18 23:12:03.560"])
        self.assertEqual(entries[bounds[1]["begin"] - 1]["message"], "SOURCE_SHUTDOWN_HOST_RETURNED")

    def test_the_report_names_each_marker_with_its_time(self) -> None:
        text = check_phase3_sessions.format_report(evaluate(overlapping(self.area)))
        lines = text.splitlines()
        self.assertEqual(lines[0], "Phase 3 Simulator sessions gate: PASSED")
        self.assertEqual(
            lines[2],
            "start 1: PASS CSSourceIOS[5203] 2026-12-18 23:11:19.783, 17 log lines, bootstrap 1.269 s, shutdown 2.322 s",
        )
        self.assertIn("    1. 2026-12-18 23:11:19.783 IOS_HOST_STARTED", lines)
        self.assertIn("   11. 2026-12-18 23:11:23.374 SOURCE_SHUTDOWN_HOST_RETURNED", lines)
        self.assertIn("   11. 2026-12-18 23:12:05.859 SOURCE_SHUTDOWN_HOST_RETURNED", lines)


class OneStartTest(Phase3SessionsGateTest):
    """The second launch returns a process id, but the application never logs a start."""

    def setUp(self) -> None:
        super().setUp()
        write_snapshots(self.area, SESSION_1, SESSION_1, SESSION_1, SESSION_1)

    def test_the_nine_searches_of_the_old_gate_still_pass(self) -> None:
        # The defect of the old gate: the markers of the first start are still inside
        # the two-minute window of the later snapshots.
        concatenated = "".join((self.area / name).read_text(encoding="utf-8") for name in check_phase3_sessions.SNAPSHOTS)
        self.assertTrue(all(marker in concatenated for marker in NINE))

    def test_the_gate_fails_and_says_how_many_starts_it_found(self) -> None:
        report = evaluate(self.area)
        self.assertFalse(report["passed"])
        self.assertEqual(report["starts"], 1)
        self.assertEqual(report["problems"], ["1 start(s) of the application found, 2 expected"])
        self.assertTrue(report["sessions"][0]["passed"])
        text = check_phase3_sessions.format_report(report)
        self.assertEqual(text.splitlines()[0], "Phase 3 Simulator sessions gate: FAILED")
        self.assertIn("! 1 start(s) of the application found, 2 expected", text.splitlines())


class IncompleteStartTest(Phase3SessionsGateTest):
    def test_a_start_without_its_shutdown_fails(self) -> None:
        stopped = SESSION_2.replace(line_of(SESSION_2, "SOURCE_SHUTDOWN_COMPLETE") + "\n", "")
        stopped = stopped.replace(line_of(SESSION_2, "SOURCE_SHUTDOWN_HOST_RETURNED") + "\n", "")
        report = evaluate(overlapping(self.area, second=stopped))
        self.assertFalse(report["passed"])
        second = report["sessions"][1]
        self.assertEqual(
            second["missing"],
            ["SOURCE_SHUTDOWN_COMPLETE", "SOURCE_SHUTDOWN_HOST_RETURNED"],
        )
        self.assertEqual(second["problems"], ["not logged: SOURCE_SHUTDOWN_COMPLETE, SOURCE_SHUTDOWN_HOST_RETURNED"])
        self.assertIsNone(second["shutdown_seconds"])
        self.assertEqual(second["bootstrap_seconds"], 0.053)
        self.assertIn("start 2: not logged: SOURCE_SHUTDOWN_COMPLETE, SOURCE_SHUTDOWN_HOST_RETURNED", report["problems"])
        self.assertTrue(report["sessions"][0]["passed"])

    def test_markers_in_the_wrong_order_fail(self) -> None:
        # The gate goes by the stamps of the log: a marker stamped behind the markers
        # that have to follow it is out of order, wherever it stands in a snapshot.
        # Constructed from a line of the first start: no run has logged one so late.
        late = line_of(SESSION_1, "ENGINE_HOST_CREATED").replace("23:11:21.005", "23:11:21.100")
        report = evaluate(overlapping(self.area, first=replaced(SESSION_1, "ENGINE_HOST_CREATED", late)))
        self.assertFalse(report["passed"])
        session = report["sessions"][0]
        self.assertEqual([marker["marker"] for marker in session["markers"]], ["IOS_HOST_STARTED", "ENGINE_HOST_CREATED"])
        self.assertEqual(session["missing"][0], "SOURCE_BOOTSTRAP_BEGIN")
        # They are all in the log: they come before the marker they have to follow.
        self.assertEqual(len(session["missing"]), 9)
        self.assertTrue(session["problems"][0].startswith("logged, but not behind the marker they follow: SOURCE_BOOTSTRAP_BEGIN"))
        self.assertNotIn("not logged", session["problems"][0])

    def test_markers_of_two_processes_inside_one_start_fail(self) -> None:
        stranger = line_of(SESSION_2, "SOURCE_PREINIT_OK").replace("CSSourceIOS[6114:", "CSSourceIOS[7777:")
        report = evaluate(overlapping(self.area, second=replaced(SESSION_2, "SOURCE_PREINIT_OK", stranger)))
        self.assertFalse(report["passed"])
        session = report["sessions"][1]
        self.assertEqual(len(session["markers"]), 11)
        self.assertEqual(
            session["problems"],
            [
                "the markers belong to more than one process: CSSourceIOS[6114], CSSourceIOS[7777]",
                "lines of another process inside this start: CSSourceIOS[7777]",
            ],
        )
        self.assertEqual(session["process"], ["CSSourceIOS[6114]", "CSSourceIOS[7777]"])

    def test_two_starts_with_the_same_process_are_a_problem(self) -> None:
        # Constructed: the second start with the process id of the first. No run has
        # reused a process id that fast; the log could not tell the two apart.
        report = evaluate(overlapping(self.area, second=SESSION_2.replace("CSSourceIOS[6114:", "CSSourceIOS[5203:")))
        self.assertFalse(report["passed"])
        self.assertIn("the starts have the same process, so their lines cannot be told apart: CSSourceIOS[5203], CSSourceIOS[5203]", report["problems"])

    def test_lines_of_the_first_process_after_the_second_start_fail(self) -> None:
        # Constructed from a line of the first process: it was not observed in a run.
        late = "2026-12-18 23:12:06.000 Df CSSourceIOS[5203:4d9c] [com.apple.UIKit:BackgroundTask] Ending background task with UIBackgroundTaskIdentifier: 1\n"
        report = evaluate(overlapping(self.area, second=SESSION_2 + late))
        self.assertFalse(report["passed"])
        self.assertEqual(
            report["sessions"][1]["problems"],
            ["lines of another process inside this start: CSSourceIOS[5203]"],
        )
        self.assertTrue(report["sessions"][0]["passed"])

    def test_a_failed_bootstrap_is_reported_with_its_text(self) -> None:
        # Constructed from the lines of the second start: no run has logged a failed
        # bootstrap yet. CSSEngineHostStart() stops the group before it returns 0, so
        # SOURCE_SHUTDOWN_COMPLETE can precede the failure line of the AppDelegate.
        pid = "Df CSSourceIOS[6114:58b1] "
        failed = "".join(
            line + "\n"
            for line in (
                "2026-12-18 23:12:03.562 " + pid + "IOS_HOST_STARTED",
                "2026-12-18 23:12:03.613 " + pid + "ENGINE_HOST_CREATED",
                "2026-12-18 23:12:03.614 " + pid + "SOURCE_BOOTSTRAP_BEGIN",
                "2026-12-18 23:12:03.614 " + pid + "SOURCE_SHUTDOWN_COMPLETE",
                "2026-12-18 23:12:03.614 " + pid + "SOURCE_BOOTSTRAP_FAILED: IFileSystem interface creation failed",
            )
        )
        report = evaluate(overlapping(self.area, second=failed))
        self.assertFalse(report["passed"])
        session = report["sessions"][1]
        self.assertEqual(session["failures"], ["2026-12-18 23:12:03.614 SOURCE_BOOTSTRAP_FAILED: IFileSystem interface creation failed"])
        self.assertEqual(
            session["problems"],
            [
                "not logged: SOURCE_APPSYSTEM_CREATE_OK, SOURCE_SYSTEMS_CONNECTED, SOURCE_PREINIT_OK, SOURCE_INITSYSTEMS_OK, "
                "SOURCE_BOOTSTRAP_COMPLETE, SOURCE_BOOTSTRAP_HOST_RETURNED_OK, SOURCE_SHUTDOWN_HOST_RETURNED",
                "logged, but not behind the marker they follow: SOURCE_SHUTDOWN_COMPLETE",
                "2026-12-18 23:12:03.614 SOURCE_BOOTSTRAP_FAILED: IFileSystem interface creation failed",
            ],
        )


class ReadingTest(Phase3SessionsGateTest):
    def test_lines_that_are_not_log_entries_are_ignored(self) -> None:
        area = overlapping(self.area)
        for name in check_phase3_sessions.SNAPSHOTS:
            path = area / name
            path.write_text(path.read_text(encoding="utf-8") + NOISE + "\n2026-12-18 23:12:06.000 Df CSSourceIOS\n", encoding="utf-8")
        report = evaluate(area)
        self.assertTrue(report["passed"], report["problems"])
        self.assertEqual(report["starts"], 2)

    def test_a_line_is_read_into_its_fields(self) -> None:
        entry = check_phase3_sessions.LINE.match(line_of(SESSION_1, "ENGINE_HOST_CREATED")).groupdict()
        self.assertEqual(
            entry,
            {
                "stamp": "2026-12-18 23:11:21.005",
                "kind": "Df",
                "process": "CSSourceIOS",
                "pid": "5203",
                "tid": "4d9c",
                "message": "ENGINE_HOST_CREATED",
            },
        )
        # The kind is two characters wide: a letter and a blank.
        activity = check_phase3_sessions.LINE.match("2026-12-18 23:11:21.064 A  CSSourceIOS[5203:4da4] (RunningBoardServices) didChangeInheritances")
        self.assertEqual(activity.group("kind"), "A ")
        self.assertEqual(activity.group("message"), "(RunningBoardServices) didChangeInheritances")
        self.assertIsNone(check_phase3_sessions.LINE.match(HEADER.rstrip("\n")))
        self.assertIsNone(check_phase3_sessions.LINE.match(NOISE.rstrip("\n")))

    def test_snapshots_out_of_order_are_sorted_by_their_stamps(self) -> None:
        # A line that a later snapshot holds alone, with an earlier stamp, lands in
        # the stream where its time puts it.
        early = "2026-12-18 23:11:19.700 Df CSSourceIOS[5203:4d9c] [com.apple.UIKit:KeyWindow] Window did become application key: UIWindow: 0x0\n"
        write_snapshots(self.area, SESSION_1, SESSION_1, SESSION_1, SESSION_1 + early)
        entries = check_phase3_sessions.merge({name: (self.area / name).read_text(encoding="utf-8") for name in check_phase3_sessions.SNAPSHOTS})
        self.assertEqual(len(entries), len(SESSION_1.splitlines()) + 1)
        self.assertTrue(entries[0]["message"].startswith("[com.apple.UIKit:KeyWindow] Window did become application key"))
        self.assertEqual(entries[0]["stamp"], "2026-12-18 23:11:19.700")
        self.assertEqual(len(check_phase3_sessions.split_sessions(entries)), 1)


class CommandLineTest(Phase3SessionsGateTest):
    def run_gate(self, *arguments: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = check_phase3_sessions.main([str(self.area), *arguments])
        return status, out.getvalue(), err.getvalue()

    def test_a_passing_directory_returns_0_and_writes_the_report(self) -> None:
        overlapping(self.area)
        report = self.area / "gate" / "session-gate.json"
        status, out, err = self.run_gate("--output", str(report))
        self.assertEqual((status, err), (0, ""))
        self.assertTrue(out.startswith("Phase 3 Simulator sessions gate: PASSED\n"))
        written = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(written["gate"], "phase3-simulator-sessions")
        self.assertTrue(written["passed"])
        self.assertEqual(written["chain"], list(check_phase3_sessions.CHAIN))
        self.assertEqual([session["process"] for session in written["sessions"]], ["CSSourceIOS[5203]", "CSSourceIOS[6114]"])

    def test_one_start_returns_1_and_writes_the_failed_report(self) -> None:
        write_snapshots(self.area, SESSION_1, SESSION_1, SESSION_1, SESSION_1)
        report = self.area / "session-gate.json"
        status, out, _ = self.run_gate("--output", str(report))
        self.assertEqual(status, 1)
        self.assertIn("Phase 3 Simulator sessions gate: FAILED", out)
        self.assertFalse(json.loads(report.read_text(encoding="utf-8"))["passed"])

    def test_a_missing_snapshot_is_not_a_judgement(self) -> None:
        area = overlapping(self.area)
        (area / "logs-shutdown-2.txt").unlink()
        report = self.area / "session-gate.json"
        status, out, err = self.run_gate("--output", str(report))
        self.assertEqual((status, out), (2, ""))
        self.assertEqual(err.strip(), f"ERROR: snapshot is missing: {area / 'logs-shutdown-2.txt'}")
        self.assertFalse(report.exists())

    def test_the_snapshots_have_the_names_the_workflow_writes(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        for name in check_phase3_sessions.SNAPSHOTS:
            self.assertIn(f"| tee {GATE_DIRECTORY}/{name}", workflow, name)

    def test_the_snapshots_hold_the_lines_of_the_application_only(self) -> None:
        # The gate attributes every line of a session to one process and reports a line
        # of another process as a problem: that is only sound when no snapshot holds
        # the lines of the system around the application.
        workflow = WORKFLOW.read_text(encoding="utf-8")
        commands = [line for line in workflow.splitlines() if 'simctl spawn "$udid" log show ' in line]
        self.assertEqual(len(commands), 4)
        for command in commands:
            self.assertIn("--last 2m --style compact", command)
        self.assertEqual(workflow.count("--predicate 'process == \"CSSourceIOS\"' \\\n"), 4)
        self.assertEqual(workflow.count("--predicate"), 4)


class SourceTest(unittest.TestCase):
    """Every marker of the chain is logged where the gate says it is."""

    def test_the_app_delegate_logs_its_markers(self) -> None:
        source = APP_DELEGATE.read_text(encoding="utf-8")
        # SOURCE_SHUTDOWN_HOST_RETURNED is logged twice: by the smoke test two seconds
        # after the bootstrap, and when the application resigns active.
        for marker, count in (("IOS_HOST_STARTED", 1), ("SOURCE_BOOTSTRAP_HOST_RETURNED_OK", 1), ("SOURCE_SHUTDOWN_HOST_RETURNED", 2)):
            self.assertEqual(source.count(f'NSLog(@"{marker}");'), count, marker)
        self.assertIn('NSLog(@"SOURCE_BOOTSTRAP_FAILED: %s", CSSEngineHostLastError());', source)
        # The smoke test argument is what makes the host stop by itself.
        self.assertIn('--cssource-bootstrap-smoke-test', source)
        self.assertEqual(source.count("CSSEngineHostStop();"), 2)

    def test_the_engine_host_logs_its_markers(self) -> None:
        source = ENGINE_HOST.read_text(encoding="utf-8")
        for marker in ("SOURCE_APPSYSTEM_CREATE_OK", "ENGINE_HOST_CREATED", "SOURCE_BOOTSTRAP_BEGIN"):
            self.assertEqual(source.count(f'os_log( OS_LOG_DEFAULT, "{marker}" );'), 1, marker)
        self.assertEqual(source.count("os_log("), 3)

    def test_the_phase3_patch_logs_the_markers_of_the_app_system_group(self) -> None:
        source = PHASE3_PATCHES.read_text(encoding="utf-8")
        for marker in ("SOURCE_SYSTEMS_CONNECTED", "SOURCE_PREINIT_OK", "SOURCE_INITSYSTEMS_OK", "SOURCE_BOOTSTRAP_COMPLETE", "SOURCE_SHUTDOWN_COMPLETE"):
            self.assertEqual(source.count(f'os_log( OS_LOG_DEFAULT, "{marker}" );'), 1, marker)
        self.assertEqual(source.count("os_log("), 5)

    def test_the_chain_is_the_union_in_the_order_of_a_start(self) -> None:
        delegate = {marker for marker in check_phase3_sessions.CHAIN if f'NSLog(@"{marker}");' in APP_DELEGATE.read_text(encoding="utf-8")}
        host = {marker for marker in check_phase3_sessions.CHAIN if f'"{marker}"' in ENGINE_HOST.read_text(encoding="utf-8")}
        patch = {marker for marker in check_phase3_sessions.CHAIN if f'"{marker}"' in PHASE3_PATCHES.read_text(encoding="utf-8")}
        self.assertEqual(delegate | host | patch, set(check_phase3_sessions.CHAIN))
        self.assertFalse(delegate & (host | patch))
        self.assertFalse(host & patch)


class Phase3WorkflowWiringTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        start = cls.workflow.index(f"- name: {RUN_STEP}")
        cls.step = cls.workflow[start : cls.workflow.index("\n      - name: ", start)]

    def test_the_gate_replaces_the_nine_searches(self) -> None:
        self.assertIn(GATE_COMMAND + " \\\n            --output " + GATE_DIRECTORY + "/session-gate.json \\\n", self.step)
        self.assertIn("| tee " + GATE_DIRECTORY + "/session-gate.txt\n", self.step)
        self.assertNotIn('grep -q "$marker"', self.step)
        self.assertNotIn("for marker in", self.step)
        # The concatenation stays: it is the evidence a person reads.
        self.assertIn("> " + GATE_DIRECTORY + "/all-logs.txt\n", self.step)

    def test_the_step_fails_when_the_gate_fails(self) -> None:
        self.assertIn("set -euxo pipefail\n", self.step)

    def test_the_gate_runs_after_the_last_snapshot_and_before_the_shutdown(self) -> None:
        last = f"| tee {GATE_DIRECTORY}/{check_phase3_sessions.SNAPSHOTS[-1]}"
        # The shutdown behind the gate, not the one of cleanup_simulator() above it.
        shutdown = 'xcrun simctl shutdown "$udid"\n          trap - EXIT'
        order = [self.step.index(text) for text in (last, GATE_COMMAND, shutdown)]
        self.assertEqual(order, sorted(order))

    def test_both_starts_carry_the_smoke_test_argument(self) -> None:
        launches = [line for line in self.step.splitlines() if "xcrun simctl launch " in line]
        self.assertEqual(len(launches), 2)
        for line in launches:
            self.assertIn("org.cssource.ios --cssource-bootstrap-smoke-test", line)

    def test_the_report_is_uploaded_with_the_snapshots(self) -> None:
        self.assertIn("            build/phase3\n", self.workflow)

    def test_the_workflow_still_parses_and_the_step_runs_in_bash(self) -> None:
        try:
            import yaml
        except ImportError as error:  # the unit-test workflow installs PyYAML: a missing one is a failed check
            raise AssertionError("PyYAML is not installed (python -m pip install pyyaml==6.0.3): the workflow cannot be validated without it") from error
        document = yaml.safe_load(self.workflow)
        jobs = document["jobs"]
        self.assertEqual(list(jobs), ["ios-phase3"])
        step = next(step for step in jobs["ios-phase3"]["steps"] if step["name"] == RUN_STEP)
        self.assertEqual(step["shell"], "bash")
        self.assertIn(GATE_COMMAND, step["run"])


if __name__ == "__main__":
    unittest.main()
