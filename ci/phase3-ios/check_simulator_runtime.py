#!/usr/bin/env python3
"""Evaluate the Simulator runtime gate of the pinned iOS engine from collected evidence.

The renderer workflow builds the engine a second time for the iOS Simulator
(``simulator-runtime`` job), starts it there without the launch alert and copies
everything the run produced into ``build/phase3/sim/runtime``. This script reads
those files and decides whether the run passed; it never runs the engine itself.

The gate has no game content, so it checks what the engine must do *before* it
needs any. Every marker comes from the pinned sources, from
``patch_ios_angle_bundle_load.py`` or from ``patch_ios_unattended.py``:

bundle      hl2_launcher was built for the iOS Simulator platform.
boot        launcher_main/main.cpp and launcher/launcher.cpp wrote the
            Documents/boot_diag.log markers of the last start up to ``DebugLogger
            initialized``: the launcher stub started unattended, liblauncher.dylib
            loaded, every AppSystem dylib of CSourceAppSystemGroup::Create() loaded
            and SetShaderAPI() returned.
angle       CSDLMgr::Init() loaded both embedded ANGLE frameworks, created the
            hidden 1280x720 window, the EGL display, context and window surface on
            the Metal layer, resolved the GL entry points and returned from its
            three eglSwapBuffers calls (SDL_GL_SwapWindow is a macro there).
terminal    PreInit() reached its first game content requirement (gameinfo.txt).
stability   no crash report was written for the process.

Only stderr markers are checked in order. After LauncherMain() installs its spew
hook, Msg() is written to stderr; stdout carries printf() and everything the
default spew function printed before the hook, and when both streams share one
redirected file stdout may arrive late. Lines such as ``SDL version:`` and the
``GL_*`` strings of ``-gl_dump_strings`` are therefore kept as information only.

The exit status is 0 only when every stage passed, 1 when a stage failed and 2
when a required input file is missing. ``--output`` receives the full report as
JSON. ``ci/phase3-ios/test_check_simulator_runtime.py`` covers the evaluation
with synthetic logs.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SIMULATOR_PLATFORM = "IOSSIMULATOR"
MAIN_ENTRY = "--- main() entered"
LAUNCH_DIALOG = "Calling IOS_LaunchDialog()"

# Markers the pinned sources write through BootDiag()/BOOTDIAG2() into
# Documents/boot_diag.log, in the order main.cpp and launcher.cpp emit them. The second
# element names the value that follows the marker on the same line; "pointer" means it must not
# be null.
BOOT_MARKERS: tuple[tuple[str, str | None], ...] = (
    (MAIN_ENTRY, None),
    (LAUNCH_DIALOG, None),
    ("IOS_LaunchDialog() returned", None),
    ('dlopen("', None),
    ("dlopen() returned ", "pointer"),
    ('dlsym("LauncherMain") returned ', "pointer"),
    ("Calling launchermain()", None),
    ("LauncherMain() entered (liblauncher.dylib)", None),
    ("About to call steamApplication.Run()", None),
    ("CSourceAppSystemGroup::Create() entered", None),
    ("About to call CreateSDLMgr()", None),
    ("CreateSDLMgr()/AddSystem() returned", None),
    ("About to call AddSystems()", None),
    ("AddSystems() returned true", None),
    ("About to call pMaterialSystem->SetShaderAPI(", None),
    ("SetShaderAPI() returned", None),
    ("CSourceAppSystemGroup::Create() about to return true", None),
    ("CSourceAppSystemGroup::PreInit() entered", None),
    ("DebugLogger initialized", None),
)
# boot_diag.log lines that mean the run stopped early, wherever they appear.
BOOT_FAILURES = (
    "Failed to load the launcher",
    "Failed to resolve LauncherMain entry point",
    "AddSystems() returned false",
)

# NSLog() of the unattended start (launcher_main/ios/Launchdiag.m after patch_ios_unattended.py).
UNATTENDED_MARKER = "IOS_LaunchDialog: unattended start, args="

# Messages CSDLMgr::Init() and CreateHiddenGameWindow() write through Msg() to stderr, in order.
# Values: "pointer" (not null), "flag" (EGL_TRUE), "config" (EGL_TRUE and at least one config).
# The two dlopen() reports come from patch_ios_angle_bundle_load.py; the video driver name
# behind "SDL video target is '" is not checked.
CONSOLE_MARKERS: tuple[tuple[str, str | None], ...] = (
    ("SDL video target is '", None),
    ('DIAG: IOS: dlopen("libEGL.framework/libEGL") = ', "pointer"),
    ('DIAG: IOS: dlopen("libGLESv2.framework/libGLESv2") = ', "pointer"),
    ("DIAG: CreateHiddenGameWindow(1280x720) entered", None),
    ("DIAG: about to call SDL_CreateWindow", None),
    ("DIAG: SDL_CreateWindow returned ", "pointer"),
    ("DIAG: about to call eglGetPlatformDisplay", None),
    ("DIAG: eglGetPlatformDisplay returned ", "pointer"),
    ("DIAG: about to call eglInitialize", None),
    ("DIAG: eglInitialize returned ", "flag"),
    ("DIAG: about to call eglChooseConfig", None),
    ("DIAG: eglChooseConfig returned ", "config"),
    ("DIAG: about to call eglCreateContext", None),
    ("DIAG: eglCreateContext returned ", "pointer"),
    ("DIAG: about to call SDL_Metal_CreateView", None),
    ("DIAG: SDL_Metal_CreateView returned ", "pointer"),
    ("DIAG: SDL_Metal_GetLayer returned ", "pointer"),
    ("DIAG: about to call eglCreateWindowSurface", None),
    ("DIAG: eglCreateWindowSurface returned ", "pointer"),
    ("DIAG: about to call eglMakeCurrent", None),
    ("DIAG: eglMakeCurrent returned ", "flag"),
    ("DIAG: past the ANGLE/EGL setup block", None),
    ("DIAG: about to call GetOpenGLEntryPoints", None),
    ("DIAG: GetOpenGLEntryPoints returned ", "pointer"),
    ("DIAG: about to call glGenFramebuffers", None),
    ("DIAG: glGenFramebuffers returned, m_readFBO=", None),
    ("DIAG: glViewport/glScissor done", None),
    ("DIAG: about to call SDL_GL_SwapWindow #1", None),
    ("DIAG: SDL_GL_SwapWindow #1 returned", None),
    ("DIAG: about to call SDL_GL_SwapWindow #2", None),
    ("DIAG: SDL_GL_SwapWindow #2 returned", None),
    ("DIAG: about to call SDL_GL_SwapWindow #3", None),
    ("DIAG: SDL_GL_SwapWindow #3 returned", None),
    ("DIAG: CreateHiddenGameWindow about to return true", None),
)

# SetupFileSystemError() text of LocateGameInfoFile()/LoadGameInfoFile() for a missing gameinfo.txt.
# The message ends in the period; a path that merely mentions gameinfo.txt does not count.
TERMINAL_PATTERN = re.compile(
    r"Setup file 'gameinfo\.txt' doesn't exist in subdirectory '[^']*'\."
    r"|gameinfo\.txt is missing\."
)
# Dynamic loader, GL entry point and crash signatures in the console/unified log; reported,
# never required: Error() exits the process without a crash report.
LOADER_ERROR_PATTERN = re.compile(
    r"Library not loaded|Symbol not found|image not found|Referenced from:"
    r"|Could not find required OpenGL entry point|Missing basic required OpenGL functionality"
    r"|EXC_BAD_ACCESS|EXC_CRASH|SIGABRT|SIGSEGV|SIGTRAP|terminating with uncaught exception"
)
# Lines worth keeping verbatim in the report. Plain literals only.
INFORMATION_PATTERN = re.compile(
    r"GL_RENDERER:|GL_RENDERER=|GL_VENDOR:|GL_VERSION:|SDL version: |DIAG: IOS: dlopen"
)
STAGES = ("bundle", "boot", "angle", "terminal", "stability")
REQUIRED_INPUTS = ("build_version", "boot_diag", "console", "system_log", "crash_reports")
OPTIONAL_INPUTS = ("engine_log",)


def read_text(path: Path | None) -> tuple[str, str]:
    """Return ``(text, note)``; a missing file reads as empty text and is reported as such."""
    if path is None:
        return "", "not provided"
    if not path.is_file():
        return "", "missing"
    return path.read_text(encoding="utf-8", errors="replace"), "read"


def check_value(kind: str, tail: str) -> tuple[bool, str]:
    """Check the value printed behind a marker. ``tail`` is the rest of its line."""
    if kind == "pointer":
        # Apple's %p prints 0x0 for a null pointer; the value can be followed by more text
        # on the same line ("0x104808400, dlerror=(none)", the dlopen() report of the patch).
        match = re.match(r"\s*(0x[0-9a-f]+)", tail, re.IGNORECASE)
        # Anything else ((nil), empty, unparsable) counts as "not a confirmed non-null pointer".
        return (match is not None and int(match.group(1), 16) != 0), match.group(1) if match else tail.strip()[:40] or "(no value)"
    if kind == "flag":
        match = re.match(r"\s*(\d+)\b", tail)
        return (match is not None and match.group(1) == "1"), match.group(1) if match else "(no value)"
    if kind == "config":
        match = re.match(r"\s*(\d+), numConfigs=(\d+)", tail)
        ok = match is not None and match.group(1) == "1" and int(match.group(2)) >= 1
        return ok, match.group(0).strip() if match else "(no value)"
    raise ValueError(f"unknown value kind {kind!r}")


def ordered_markers(text: str, markers: tuple[tuple[str, str | None], ...]) -> list[dict]:
    """Find every marker behind the previous one."""
    results: list[dict] = []
    position = 0
    for marker, kind in markers:
        index = text.find(marker, position)
        entry: dict = {"marker": marker, "ok": False, "value": None}
        if index >= 0:
            end = text.find("\n", index)
            tail = text[index + len(marker): end if end >= 0 else len(text)]
            position = index + len(marker)
            if kind:
                entry["ok"], entry["value"] = check_value(kind, tail)
            else:
                entry["ok"] = True
        results.append(entry)
    return results


def last_run(boot_diag: str) -> str:
    """Return the part of the appended boot_diag.log that belongs to the last start.

    BootDiag()/BootDiag2() open the file in append mode, and main() writes its entry a
    second time when its execve() succeeds. Walk back from the last ``--- main() entered``
    while the text between two entries holds no ``Calling IOS_LaunchDialog()``: those
    entries belong to one start (re-exec), the entry before them to an older run.
    """
    starts = [match.start() for match in re.finditer(re.escape(MAIN_ENTRY), boot_diag)]
    if not starts:
        return ""
    index = len(starts) - 1
    while index > 0 and LAUNCH_DIALOG not in boot_diag[starts[index - 1]: starts[index]]:
        index -= 1
    return boot_diag[starts[index]:]


def matching_lines(text: str, pattern: re.Pattern[str], limit: int = 40) -> list[str]:
    lines: list[str] = []
    for line in text.splitlines():
        if pattern.search(line) and line not in lines:
            lines.append(line.strip()[:400])
            if len(lines) >= limit:
                break
    return lines


def evaluate(build_version: str, boot_diag: str, console: str, system_log: str, engine_log: str, crash_reports: str) -> dict:
    """Evaluate every stage from the collected log texts."""
    platform = re.search(r"^\s*platform\s+(\S+)", build_version, re.MULTILINE)
    minos = re.search(r"^\s*minos\s+(\S+)", build_version, re.MULTILINE)
    sdk = re.search(r"^\s*sdk\s+(\S+)", build_version, re.MULTILINE)
    bundle = {
        "platform": platform.group(1) if platform else None,
        "minos": minos.group(1) if minos else None,
        "sdk": sdk.group(1) if sdk else None,
    }
    bundle["passed"] = bundle["platform"] == SIMULATOR_PLATFORM

    boot_run = last_run(boot_diag)
    boot_markers = ordered_markers(boot_run, BOOT_MARKERS)
    boot_failures = [line for line in boot_run.splitlines() if any(failure in line for failure in BOOT_FAILURES)]
    boot = {
        "markers": boot_markers,
        "failures": [line.strip()[:300] for line in boot_failures],
    }
    boot["passed"] = bool(boot_markers) and all(entry["ok"] for entry in boot_markers) and not boot_failures

    console_markers = ordered_markers(console, CONSOLE_MARKERS)
    unattended = next(
        (line.strip()[:300] for line in (console + "\n" + system_log).splitlines() if UNATTENDED_MARKER in line),
        None,
    )
    angle = {"unattended_start": unattended, "markers": console_markers}
    angle["passed"] = unattended is not None and bool(console_markers) and all(entry["ok"] for entry in console_markers)

    combined = console + "\n" + engine_log
    terminal = TERMINAL_PATTERN.search(combined)
    terminal_stage = {"message": terminal.group(0) if terminal else None}
    terminal_stage["passed"] = terminal is not None

    reports = [line.strip() for line in crash_reports.splitlines() if line.strip()]
    loader_errors = matching_lines(console + "\n" + system_log, LOADER_ERROR_PATTERN)
    stability = {"crash_reports": reports, "loader_errors": loader_errors}
    stability["passed"] = not reports

    report = {
        "inputs": {
            "boot_diag_lines": len(boot_diag.splitlines()),
            "boot_run_lines": len(boot_run.splitlines()),
            "console_lines": len(console.splitlines()),
            "system_log_lines": len(system_log.splitlines()),
            "engine_log_lines": len(engine_log.splitlines()),
        },
        "bundle": bundle,
        "boot": boot,
        "angle": angle,
        "terminal": terminal_stage,
        "stability": stability,
        "information": matching_lines(combined, INFORMATION_PATTERN),
    }
    report["passed"] = all(report[stage]["passed"] for stage in STAGES)
    return report


def format_report(report: dict) -> str:
    lines = ["Simulator runtime gate: " + ("PASSED" if report["passed"] else "FAILED")]
    for stage in STAGES:
        detail = report[stage]
        status = "PASS" if detail["passed"] else "FAIL"
        if stage == "bundle":
            lines.append(f"  {stage:<11} {status}  platform {detail['platform']} minos {detail['minos']} sdk {detail['sdk']} (expected platform {SIMULATOR_PLATFORM})")
        elif stage in ("boot", "angle"):
            good = sum(1 for entry in detail["markers"] if entry["ok"])
            lines.append(f"  {stage:<11} {status}  {good}/{len(detail['markers'])} markers in order")
            for failure in detail.get("failures", []):
                lines.append(f"      FAILURE   {failure}")
            if stage == "angle":
                lines.append(f"      unattended start: {detail['unattended_start'] or 'NOT FOUND'}")
            for entry in detail["markers"]:
                if entry["ok"]:
                    continue
                problem = entry["value"] if entry["value"] is not None else "not found after the previous marker"
                lines.append(f"      MISSING/BAD {entry['marker']} -> {problem}")
        elif stage == "terminal":
            lines.append(f"  {stage:<11} {status}  {detail['message'] or 'gameinfo.txt requirement NOT reached'}")
        else:
            lines.append(f"  {stage:<11} {status}  crash reports: {len(detail['crash_reports'])}")
            for item in detail["crash_reports"] + detail["loader_errors"]:
                lines.append(f"      {item}")
    lines.append("  information:")
    information = report["information"]
    lines.extend(f"      {item}" for item in information)
    if not information:
        lines.append("      (none)")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--build-version", type=Path, required=True, help="vtool -show-build output of hl2_launcher")
    parser.add_argument("--boot-diag", type=Path, required=True, help="Documents/boot_diag.log of the app")
    parser.add_argument("--console", type=Path, required=True, help="output of simctl launch --console")
    parser.add_argument("--system-log", type=Path, required=True, help="output of simctl spawn log show for the process")
    parser.add_argument("--engine-log", type=Path, help="Documents/engine.log of the app, if it was written")
    parser.add_argument("--crash-reports", type=Path, required=True, help="list of crash reports written during the run")
    parser.add_argument("--output", type=Path, help="write the JSON report here")
    arguments = parser.parse_args()

    # A missing required file means the collecting step did not run or failed: that is not
    # an evaluation of the engine, so report it and do not write a gate report.
    missing = [str(getattr(arguments, name)) for name in REQUIRED_INPUTS if not getattr(arguments, name).is_file()]
    if missing:
        for path in missing:
            print(f"ERROR: required input is missing: {path}", file=sys.stderr)
        return 2

    # The order of evaluate()'s parameters.
    names = ("build_version", "boot_diag", "console", "system_log", "engine_log", "crash_reports")
    assert set(names) == set(REQUIRED_INPUTS) | set(OPTIONAL_INPUTS)
    texts = {name: read_text(getattr(arguments, name)) for name in names}
    report = evaluate(*(texts[name][0] for name in names))
    report["inputs"].update({name: texts[name][1] for name in names})
    output = format_report(report)
    if arguments.output:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(output)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
