#!/usr/bin/env python3
"""Judge the two starts of the Phase 3 Simulator smoke test by their ordered markers.

``ios-phase3-bootstrap.yml`` starts CSSourceIOS twice with
``--cssource-bootstrap-smoke-test`` and saves four snapshots of the unified log
(``xcrun simctl spawn <udid> log show --last 2m --style compact``): after the first
start, after its termination, after the second start and after its termination.
Every snapshot covers the last two minutes, so the later ones hold the lines of the
first start as well. Searching the nine markers in the concatenation of the
snapshots passes when the second start never happened, and it says nothing about
the order of the markers.

This gate reads the snapshots as one chronological stream of unique lines and
separates one session per start of the process: a start is its ``IOS_HOST_STARTED``
line, and its session runs from the first line its process logged behind the
marker of the previous start to the line before the next session. Two sessions
are required. In each session the eleven markers of the chain appear in this
order, behind one process:

    IOS_HOST_STARTED                      ios/CSSourceIOS/AppDelegate.mm
    ENGINE_HOST_CREATED                   EngineHost.cpp, CSSEngineHostStart()
    SOURCE_BOOTSTRAP_BEGIN                EngineHost.cpp, CSSEngineHostStart()
    SOURCE_APPSYSTEM_CREATE_OK            EngineHost.cpp, CEngineAppSystemGroup::Create()
    SOURCE_SYSTEMS_CONNECTED              CAppSystemGroup::Connect() (apply_phase3_patches.py)
    SOURCE_PREINIT_OK                     CAppSystemGroup::PreInit()
    SOURCE_INITSYSTEMS_OK                 CAppSystemGroup::Init()
    SOURCE_BOOTSTRAP_COMPLETE             CAppSystemGroup::Init()
    SOURCE_BOOTSTRAP_HOST_RETURNED_OK     AppDelegate.mm: CSSEngineHostStart() returned 1
    SOURCE_SHUTDOWN_COMPLETE              CAppSystemGroup::OnShutdown()
    SOURCE_SHUTDOWN_HOST_RETURNED         AppDelegate.mm: CSSEngineHostStop() returned

A start that fails logs ``SOURCE_BOOTSTRAP_FAILED: <text>`` instead: the text is
reported. The exit status is 0 when the gate passes, 1 when it fails, and 2 when a
snapshot is missing (nothing to judge: no report is written).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

CHAIN = (
    "IOS_HOST_STARTED",
    "ENGINE_HOST_CREATED",
    "SOURCE_BOOTSTRAP_BEGIN",
    "SOURCE_APPSYSTEM_CREATE_OK",
    "SOURCE_SYSTEMS_CONNECTED",
    "SOURCE_PREINIT_OK",
    "SOURCE_INITSYSTEMS_OK",
    "SOURCE_BOOTSTRAP_COMPLETE",
    "SOURCE_BOOTSTRAP_HOST_RETURNED_OK",
    "SOURCE_SHUTDOWN_COMPLETE",
    "SOURCE_SHUTDOWN_HOST_RETURNED",
)
FAILURE_PREFIX = "SOURCE_BOOTSTRAP_FAILED:"
STARTED = CHAIN[0]
BOOTSTRAP_RETURNED = CHAIN[CHAIN.index("SOURCE_BOOTSTRAP_HOST_RETURNED_OK")]
SHUTDOWN_RETURNED = CHAIN[-1]
EXPECTED_SESSIONS = 2
# The snapshots in the order the workflow writes them.
SNAPSHOTS = ("logs-launch-1.txt", "logs-shutdown-1.txt", "logs-launch-2.txt", "logs-shutdown-2.txt")
# One line of ``log show --style compact``:
# "2026-12-18 23:11:21.005 Df CSSourceIOS[5203:4d9c] ENGINE_HOST_CREATED"
LINE = re.compile(
    r"^(?P<stamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}) (?P<kind>..) "
    r"(?P<process>[^ \[]+)\[(?P<pid>\d+):(?P<tid>[0-9a-f]+)\] (?P<message>.*)$"
)


def merge(snapshots: dict[str, str]) -> list[dict]:
    """The unique log entries of the snapshots in chronological order."""
    seen: set[str] = set()
    entries: list[dict] = []
    for name in SNAPSHOTS:
        for line in snapshots[name].splitlines():
            match = LINE.match(line)
            if match is None or line in seen:
                continue
            seen.add(line)
            entries.append(match.groupdict())
    # Stable: entries that share a millisecond keep the order of the log.
    entries.sort(key=lambda entry: entry["stamp"])
    return entries


def identity(entry: dict) -> str:
    return f"{entry['process']}[{entry['pid']}]"


def split_sessions(entries: list[dict]) -> list[dict]:
    """One session per start of the application, in the order of the starts.

    A start is its ``IOS_HOST_STARTED`` line, but the process logs lines before that
    one (UIKit, before ``didFinishLaunchingWithOptions:`` returns). The session of a
    start therefore begins at the first line of its process behind the marker of the
    previous start and ends before the first line of the next session. Returns, per
    session, the index of its marker and the index of its first line.
    """
    starts = [index for index, entry in enumerate(entries) if entry["message"] == STARTED]
    sessions: list[dict] = []
    for number, marker in enumerate(starts):
        floor = starts[number - 1] if number else 0
        begin = marker
        while begin > floor and identity(entries[begin - 1]) == identity(entries[marker]):
            begin -= 1
        sessions.append({"marker": marker, "begin": begin})
    return sessions


def seconds(later: dict, earlier: dict) -> float | None:
    try:
        end = datetime.strptime(later["stamp"], "%Y-%m-%d %H:%M:%S.%f")
        start = datetime.strptime(earlier["stamp"], "%Y-%m-%d %H:%M:%S.%f")
    except ValueError:
        return None
    return round((end - start).total_seconds(), 3)


def judge_session(number: int, session: list[dict], own: str) -> dict:
    """The markers of one start in the order of the chain, and what is wrong with them.

    ``own`` is the process of the start's IOS_HOST_STARTED line.
    """
    expected = 0
    chain: list[dict] = []
    failures: list[str] = []
    for entry in session:
        message = entry["message"]
        if message.startswith(FAILURE_PREFIX):
            failures.append(f"{entry['stamp']} {message}")
        if expected < len(CHAIN) and message == CHAIN[expected]:
            chain.append(entry)
            expected += 1
    logged = {entry["message"] for entry in session}
    problems: list[str] = []
    absent = [marker for marker in CHAIN[expected:] if marker not in logged]
    misplaced = [marker for marker in CHAIN[expected:] if marker in logged]
    if absent:
        problems.append("not logged: " + ", ".join(absent))
    if misplaced:
        problems.append("logged, but not behind the marker they follow: " + ", ".join(misplaced))
    processes = sorted({identity(entry) for entry in chain})
    if len(processes) > 1:
        problems.append("the markers belong to more than one process: " + ", ".join(processes))
    strangers = sorted({identity(entry) for entry in session if identity(entry) != own})
    if strangers:
        problems.append("lines of another process inside this start: " + ", ".join(strangers))
    problems.extend(failures)
    first = chain[0] if chain else None
    bootstrapped = chain[CHAIN.index(BOOTSTRAP_RETURNED)] if len(chain) > CHAIN.index(BOOTSTRAP_RETURNED) else None
    stopped = chain[CHAIN.index(SHUTDOWN_RETURNED)] if len(chain) > CHAIN.index(SHUTDOWN_RETURNED) else None
    return {
        "number": number,
        "process": processes[0] if len(processes) == 1 else processes,
        "started": first["stamp"] if first else None,
        "markers": [{"marker": entry["message"], "time": entry["stamp"]} for entry in chain],
        "missing": list(CHAIN[expected:]),
        "failures": failures,
        "bootstrap_seconds": seconds(bootstrapped, first) if first and bootstrapped else None,
        "shutdown_seconds": seconds(stopped, bootstrapped) if bootstrapped and stopped else None,
        "passed": not problems,
        "problems": problems,
    }


def evaluate(snapshots: dict[str, str]) -> dict:
    entries = merge(snapshots)
    bounds = split_sessions(entries)
    starts = [identity(entries[bound["marker"]]) for bound in bounds]
    judged: list[dict] = []
    for number, bound in enumerate(bounds, start=1):
        end = bounds[number]["begin"] if number < len(bounds) else len(entries)
        judged.append(judge_session(number, entries[bound["begin"] : end], starts[number - 1]))
        judged[-1]["lines"] = end - bound["begin"]
    # A problem of every start, in the words of its session.
    problems: list[str] = []
    count_problem = None if len(bounds) == EXPECTED_SESSIONS else f"{len(bounds)} start(s) of the application found, {EXPECTED_SESSIONS} expected"
    if len(set(starts)) != len(starts):
        problems.append("the starts have the same process, so their lines cannot be told apart: " + ", ".join(starts))
    for session in judged:
        problems.extend(f"start {session['number']}: {problem}" for problem in session["problems"])
    return {
        "gate": "phase3-simulator-sessions",
        "chain": list(CHAIN),
        "snapshots": {name: {"lines": len(snapshots[name].splitlines())} for name in SNAPSHOTS},
        "starts": len(bounds),
        "expected_starts": EXPECTED_SESSIONS,
        "starts_problem": count_problem,
        "sessions": judged,
        "problems": ([count_problem] if count_problem else []) + problems,
        "passed": count_problem is None and not problems,
    }


def format_report(report: dict) -> str:
    lines = ["Phase 3 Simulator sessions gate: " + ("PASSED" if report["passed"] else "FAILED")]
    lines.append("snapshots: " + "; ".join(f"{name} {detail['lines']} lines" for name, detail in report["snapshots"].items()))
    for session in report["sessions"]:
        state = "PASS" if session["passed"] else "FAIL"
        lines.append(
            f"start {session['number']}: {state} {session['process']} {session['started']}, "
            f"{session['lines']} log lines, bootstrap {session['bootstrap_seconds']} s, shutdown {session['shutdown_seconds']} s"
        )
        for number, marker in enumerate(session["markers"], start=1):
            lines.append(f"   {number:2d}. {marker['time']} {marker['marker']}")
        for problem in session["problems"]:
            lines.append(f"   ! {problem}")
    if report["starts_problem"]:
        lines.append(f"! {report['starts_problem']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path, help="directory holding the four snapshots of the workflow")
    parser.add_argument("--output", type=Path, help="write the JSON report here")
    arguments = parser.parse_args(argv)

    missing = [str(arguments.directory / name) for name in SNAPSHOTS if not (arguments.directory / name).is_file()]
    if missing:
        for path in missing:
            print(f"ERROR: snapshot is missing: {path}", file=sys.stderr)
        return 2
    snapshots = {name: (arguments.directory / name).read_text(encoding="utf-8", errors="replace") for name in SNAPSHOTS}
    report = evaluate(snapshots)
    output = format_report(report)
    if arguments.output:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(output)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
