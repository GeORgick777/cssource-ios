#!/usr/bin/env python3
"""Regression tests for the Simulator runtime gate evaluation.

The tests feed synthetic ``boot_diag.log``, console, unified-log and crash-report
texts to ``check_simulator_runtime.evaluate()`` and check which stage reacts to
which defect. The marker lists themselves are tied to the pinned sources by
``test_ios_unattended.py``.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

import check_simulator_runtime as gate

BUILD_VERSION = """\
build/source-engine-ios-render-build/Payload/SourceEngine.app/hl2_launcher:
Load command 12
          cmd LC_BUILD_VERSION
      platform IOSSIMULATOR
        minos 12.0
          sdk 18.5
    ntools 1
      tool ld
   version 1115.7.3
"""

MAIN_ENTRY_LINE = "--- main() entered, pid=501 ---"
# The boot_diag.log of run 50354278638, two lines: the pinned stub replaced its process
# behind the call, and the second image never reached main() again (patch_ios_skip_reexec.py).
REEXEC_CALL_LINE = "About to call execve() to re-exec with updated env (iOS sandbox may block this)"
REEXEC_BOOT_LOG = f"--- main() entered, pid=47148 ---\n{REEXEC_CALL_LINE}\n"
# One line per boot marker, in the order the transformed stub and liblauncher print them.
BOOT_LINES = (
    MAIN_ENTRY_LINE,
    "re-exec skipped on iOS",
    "Calling IOS_LaunchDialog()",
    "IOS_LaunchDialog() returned",
    'dlopen("/data/Containers/Bundle/Application/1/SourceEngine.app/liblauncher.dylib")',
    "dlopen() returned 0x104808400, dlerror=(none)",
    'dlsym("LauncherMain") returned 0x104a0f1c0',
    "Calling launchermain() -- if boot_diag.log ends here, the crash/hang is inside liblauncher.dylib",
    "LauncherMain() entered (liblauncher.dylib)",
    "About to call steamApplication.Run()",
    "CSourceAppSystemGroup::Create() entered",
    "About to call CreateSDLMgr()",
    "CreateSDLMgr()/AddSystem() returned",
    "About to call AddSystems() -- loads engine/inputsystem/materialsystem dylibs",
    "AddSystems() returned true",
    'About to call pMaterialSystem->SetShaderAPI("shaderapidx9.dylib") -- loads shaderapidx9.dylib',
    "SetShaderAPI() returned",
    "CSourceAppSystemGroup::Create() about to return true",
    "CSourceAppSystemGroup::PreInit() entered",
    "DebugLogger initialized (or disabled) -- engine.log should exist by now if -nolog wasn't passed",
)
# BOOT_MARKERS entry and BOOT_LINES index of the line that reports the dlopen() handle.
NULL_HANDLE = gate.BOOT_MARKERS.index(("dlopen() returned ", "pointer"))
assert BOOT_LINES[NULL_HANDLE] == "dlopen() returned 0x104808400, dlerror=(none)"

UNATTENDED_LINE = 0
VIDEO_TARGET_LINES = (2, 3)  # fprintf(stderr) and Msg() both write it
FRAMEWORK_LINES = (4, 5)

CONSOLE_LINES = (
    '2026-12-18 12:00:01.000 hl2_launcher[501:2000] IOS_LaunchDialog: unattended start, args="-dev 2 -log -gl_dump_strings"',
    "SDL version: 2.0.17 rev: SDL-2.0.17-hg-13578:nomallocasync:nomali",
    "SDL video target is 'uikit'",
    "SDL video target is 'uikit'",
    'DIAG: IOS: dlopen("libEGL.framework/libEGL") = 0x11b0f3c00 bundle: (loaded from the bundle)',
    'DIAG: IOS: dlopen("libGLESv2.framework/libGLESv2") = 0x11b278000 bundle: (loaded from the bundle)',
    "DIAG: CreateHiddenGameWindow(1280x720) entered",
    "DIAG: about to call SDL_CreateWindow",
    "DIAG: SDL_CreateWindow returned 0x600000f00000",
    "DIAG: iOS: showing window immediately (no deferred-show on a fixed-size screen)",
    "DIAG: about to call eglGetPlatformDisplay",
    "DIAG: eglGetPlatformDisplay returned 0x600001c00000",
    "DIAG: about to call eglInitialize",
    "DIAG: eglInitialize returned 1",
    "DIAG: about to call eglChooseConfig",
    "DIAG: eglChooseConfig returned 1, numConfigs=1",
    "DIAG: about to call eglCreateContext",
    "DIAG: eglCreateContext returned 0x600001a1c000",
    "DIAG: about to call SDL_Metal_CreateView",
    "DIAG: SDL_Metal_CreateView returned 0x600000c0c400",
    "DIAG: SDL_Metal_GetLayer returned 0x600000c1c800",
    "DIAG: about to call eglCreateWindowSurface",
    "DIAG: eglCreateWindowSurface returned 0x600000d0c000",
    "DIAG: about to call eglMakeCurrent",
    "DIAG: eglMakeCurrent returned 1",
    "DIAG: past the ANGLE/EGL setup block",
    "DIAG: about to call GetOpenGLEntryPoints (resolves every GL entry point -- if this hangs, look at VoidFnPtrLookup_GlMgr/eglGetProcAddress)",
    "DIAG: GetOpenGLEntryPoints returned 0x600001e00000",
    "GL_RENDERER: ANGLE (Apple, ANGLE Metal Renderer: Apple M1, Unspecified Version)",
    "GL_VENDOR: Google Inc.",
    "GL_VERSION: OpenGL ES 3.0.0 (Revision 0)",
    "DIAG: about to call glGenFramebuffers",
    "DIAG: glGenFramebuffers returned, m_readFBO=1",
    "DIAG: glViewport/glScissor done",
    "DIAG: about to call SDL_GL_SwapWindow #1",
    "DIAG: SDL_GL_SwapWindow #1 returned",
    "DIAG: about to call SDL_GL_SwapWindow #2",
    "DIAG: SDL_GL_SwapWindow #2 returned",
    "DIAG: about to call SDL_GL_SwapWindow #3",
    "DIAG: SDL_GL_SwapWindow #3 returned",
    "DIAG: CreateHiddenGameWindow about to return true",
    "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.",
    "Check your -game parameter or VCONFIG setting.",
)
# Indexes into CONSOLE_LINES of the lines other tests single out; index() fails when a line is edited away.
GL_ENTRY_POINTS_RETURNED = CONSOLE_LINES.index("DIAG: GetOpenGLEntryPoints returned 0x600001e00000")
GL_STRING_LINES = tuple(CONSOLE_LINES.index(line) for line in CONSOLE_LINES if line.startswith(("GL_RENDERER: ", "GL_VENDOR: ", "GL_VERSION: ")))
GL_GEN_FRAMEBUFFERS = CONSOLE_LINES.index("DIAG: about to call glGenFramebuffers")

SYSTEM_LOG = (
    "2026-12-18 12:00:00.500 Df hl2_launcher[501:2000] IOS_GetDocsDir: /data/Containers/Data/Application/2/Documents\n"
    "2026-12-18 12:00:01.000 Df hl2_launcher[501:2000] IOS_LaunchDialog: unattended start, args=\"-dev 2 -log -gl_dump_strings\"\n"
)

# The run 50319061312 evidence, reduced: the crash report as simulator_runtime.sh copies it
# (the "===== <path> =====" line, the .ips header line and the body lines the verdict reads,
# values unchanged), the console of the denied launch and the signature probe lines of the
# lifecycle script for a host that starts the two forms without a kill and not the third.
CRASH_REPORT = """\
===== /Users/runner/Library/Logs/DiagnosticReports/hl2_launcher-2026-12-18-152654.ips =====
{"app_name":"hl2_launcher","timestamp":"2026-12-18 15:26:54.00 +0000","app_version":"1.0","bug_type":"309","os_version":"macOS 15.8.3"},
{
  "captureTime" : "2026-12-18 15:26:50.0344 +0000",
  "pid" : 46163,
  "procLaunch" : "2026-12-18 15:26:49.7741 +0000",
  "procName" : "hl2_launcher",
  "procPath" : "\\/Users\\/USER\\/Library\\/Developer\\/CoreSimulator\\/Devices\\/FC67E6B0\\/data\\/Containers\\/Bundle\\/Application\\/0443B341\\/SourceEngine.app\\/hl2_launcher",
  "parentProc" : "launchd_sim",
  "parentPid" : 43805,
  "responsibleProc" : "SimulatorTrampoline",
  "codeSigningID" : "",
  "codeSigningTeamID" : "",
  "codeSigningFlags" : 16777216,
  "sip" : "disabled",
  "exception" : {"codes":"0x0000000000000000, 0x0000000000000000","rawCodes":[0,0],"type":"EXC_CRASH","signal":"SIGKILL (Code Signature Invalid)"},
  "termination" : {"flags":66,"code":1,"namespace":"CODESIGNING","indicator":"Taskgated Invalid Signature"},
  "faultingThread" : 0,
  "threads" : [{"triggered":true,"id":149773,"threadState":{"x":[{"value":0}]}}]
}
"""
CRASH_PATH = "/Users/runner/Library/Logs/DiagnosticReports/hl2_launcher-2026-12-18-152654.ips"
DENIED_CONSOLE = "Simulator device failed to launch com.v0idx9.sourceengine.hl2. The request was denied by service delegate (SBMainWorkspace).\n"
PROBE = (
    "probe_variant=linker probe_signature=flags=0x20002(adhoc,linker-signed) probe_exit=0 probe_stopped_after_120s=no probe_main_ran=yes probe_crash=none\n"
    "probe_variant=adhoc probe_signature=flags=0x2(adhoc) probe_exit=0 probe_stopped_after_120s=no probe_main_ran=yes probe_crash=none\n"
    'probe_variant=adhoc-entitlements probe_signature=flags=0x2(adhoc) probe_exit=1 probe_stopped_after_120s=no probe_main_ran=no '
    'probe_crash="termination" : {"flags":66,"code":1,"namespace":"CODESIGNING","indicator":"Taskgated Invalid Signature"}\n'
)
# log show --style compact of the host; the amfid and kernel messages are worded as in the
# public logs of ad-hoc signatures that were rejected (not from run 50319061312, whose host
# log was not collected).
HOST_LOG = (
    "Timestamp                       (CDT)     Thread    Type    Activity    PID    TTL\n"
    "2026-12-18 15:26:49.795 Df amfid[2134:1e2b3c4] /Users/runner/Library/Developer/CoreSimulator/Devices/FC67E6B0/data/Containers/Bundle/Application/0443B341/SourceEngine.app/hl2_launcher not valid: "
    "Error Domain=AppleMobileFileIntegrityError Code=-424 \"The file is adhoc signed but contains restricted entitlements\" UserInfo={NSURL=file:///Users/runner/Library/Developer/CoreSimulator/Devices/FC67E6B0/data/Containers/Bundle/Application/0443B341/SourceEngine.app/hl2_launcher}\n"
    "2026-12-18 15:26:49.801 Df kernel[0:1a2b3c4] mac_vnode_check_signature: /Users/runner/Library/Developer/CoreSimulator/Devices/FC67E6B0/data/Containers/Bundle/Application/0443B341/SourceEngine.app/hl2_launcher: "
    "code signature validation failed fatally: When validating /Users/runner/Library/Developer/CoreSimulator/Devices/FC67E6B0/data/Containers/Bundle/Application/0443B341/SourceEngine.app/hl2_launcher:\n"
    "Code has restricted entitlements, but the validation of its code signature failed.\n"
    "2026-12-18 15:26:49.802 Df kernel[0:1a2b3c5] proc 46163: load code signature error 4 for file \"hl2_launcher\"\n"
    "2026-12-18 15:27:40.100 Df kernel[0:1a2b3c6] PMRD: idle exit\n"
)


def boot_text() -> str:
    return "\n".join(BOOT_LINES) + "\n"


def reexec_text() -> str:
    """The log of a build without patch_ios_skip_reexec.py had the call been handed back to main().

    Two entries of one start: the first is followed by the call only, the second by every
    marker such a build prints -- all of the gate's markers but the one that replaced the call.
    """
    return "\n".join((BOOT_LINES[0], REEXEC_CALL_LINE, BOOT_LINES[0], *BOOT_LINES[2:])) + "\n"


def console_text() -> str:
    return "\n".join(CONSOLE_LINES) + "\n"


def evaluate(
    build_version: str = BUILD_VERSION,
    boot: str | None = None,
    console: str | None = None,
    system_log: str = SYSTEM_LOG,
    engine_log: str = "",
    crash: str = "",
    host_log: str = "",
    probe: str = "",
) -> dict:
    return gate.evaluate(
        build_version,
        boot_text() if boot is None else boot,
        console_text() if console is None else console,
        system_log,
        engine_log,
        crash,
        host_log,
        probe,
    )


def killed_at_exec() -> dict:
    """The evidence of a start the host kernel ended at exec: no boot_diag.log, no device log."""
    return evaluate(boot="", console=DENIED_CONSOLE, system_log="", crash=CRASH_REPORT, host_log=HOST_LOG, probe=PROBE)


def failing_markers(stage: dict) -> list[str]:
    return [entry["marker"] for entry in stage["markers"] if not entry["ok"]]


class SimulatorRuntimeGateTest(unittest.TestCase):
    def test_synthetic_logs_match_the_marker_lists(self) -> None:
        # The fixture is a passing run: every marker is found in order, none is matched by accident.
        self.assertEqual(CONSOLE_LINES[UNATTENDED_LINE].count(gate.UNATTENDED_MARKER), 1)
        self.assertEqual(CONSOLE_LINES[GL_ENTRY_POINTS_RETURNED], "DIAG: GetOpenGLEntryPoints returned 0x600001e00000")
        self.assertTrue(CONSOLE_LINES[GL_STRING_LINES[0]].startswith("GL_RENDERER: "))
        self.assertTrue(CONSOLE_LINES[GL_STRING_LINES[1]].startswith("GL_VENDOR: "))
        self.assertTrue(CONSOLE_LINES[GL_STRING_LINES[2]].startswith("GL_VERSION: "))
        # The order of the pinned sources: entry points, the -gl_dump_strings lines, the framebuffer.
        self.assertEqual(GL_STRING_LINES, (GL_ENTRY_POINTS_RETURNED + 1, GL_ENTRY_POINTS_RETURNED + 2, GL_ENTRY_POINTS_RETURNED + 3))
        self.assertLess(GL_STRING_LINES[2], GL_GEN_FRAMEBUFFERS)
        for index in FRAMEWORK_LINES:
            self.assertTrue(CONSOLE_LINES[index].startswith('DIAG: IOS: dlopen("'))
        self.assertEqual(CONSOLE_LINES.count("SDL video target is 'uikit'"), 2)
        console_markers = [entry["marker"] for entry in evaluate()["angle"]["markers"]]
        self.assertEqual(console_markers, [marker for marker, _ in gate.CONSOLE_MARKERS])
        self.assertNotIn("SDL version: ", console_markers)
        # One line per boot marker; the line of a marker carries the value the marker names.
        self.assertEqual(len(BOOT_LINES), len(gate.BOOT_MARKERS))
        for (marker, _), line in zip(gate.BOOT_MARKERS, BOOT_LINES):
            self.assertTrue(line.startswith(marker), (marker, line))
        self.assertEqual(sum(line.startswith(gate.MAIN_ENTRY) for line in BOOT_LINES), 1)
        self.assertEqual(BOOT_LINES.count(gate.SKIP_REEXEC), 1)
        self.assertNotIn(REEXEC_CALL_LINE, BOOT_LINES)
        self.assertEqual(sum(line.startswith(gate.MAIN_ENTRY) for line in reexec_text().splitlines()), 2)

    def test_complete_run_passes_every_stage(self) -> None:
        report = evaluate()
        self.assertTrue(report["passed"])
        for stage in gate.STAGES:
            self.assertTrue(report[stage]["passed"], stage)
        self.assertEqual(report["bundle"]["platform"], "IOSSIMULATOR")
        self.assertEqual(report["terminal"]["message"], "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.")
        self.assertEqual(len(report["boot"]["markers"]), len(gate.BOOT_MARKERS))
        self.assertEqual(len(report["angle"]["markers"]), len(gate.CONSOLE_MARKERS))
        self.assertEqual(report["angle"]["unattended_start"], CONSOLE_LINES[UNATTENDED_LINE])
        self.assertEqual(report["inputs"]["boot_run_lines"], len(BOOT_LINES))

    def test_pointer_values_followed_by_more_text_are_read(self) -> None:
        self.assertEqual(gate.check_value("pointer", "0x104808400, dlerror=(none)"), (True, "0x104808400"))
        self.assertEqual(gate.check_value("pointer", "0x11b0f3c00 bundle: (loaded from the bundle)"), (True, "0x11b0f3c00"))
        self.assertEqual(gate.check_value("pointer", "0x0, dlerror=Library not loaded"), (False, "0x0"))
        self.assertEqual(gate.check_value("pointer", "0x0000000000000000"), (False, "0x0000000000000000"))
        self.assertEqual(gate.check_value("pointer", "(nil)")[0], False)
        self.assertEqual(gate.check_value("pointer", "")[0], False)
        self.assertEqual(gate.check_value("flag", "1"), (True, "1"))
        self.assertEqual(gate.check_value("flag", "0"), (False, "0"))
        self.assertEqual(gate.check_value("config", "1, numConfigs=1"), (True, "1, numConfigs=1"))
        self.assertEqual(gate.check_value("config", "1, numConfigs=0")[0], False)
        self.assertEqual(gate.check_value("config", "0, numConfigs=0")[0], False)
        with self.assertRaises(ValueError):
            gate.check_value("unknown", "1")

    def test_a_stub_that_still_re_execs_fails_the_boot_stage(self) -> None:
        # The iOS build no longer re-execs (patch_ios_skip_reexec.py). A build of the pinned
        # file that gets away with the call -- two entries, then every marker it prints --
        # still fails: the gate names the call and the marker that took its place.
        reexec = reexec_text()
        self.assertNotIn(gate.SKIP_REEXEC, reexec)
        self.assertEqual(gate.last_run(reexec), reexec)
        report = evaluate(boot=reexec)
        self.assertFalse(report["passed"])
        self.assertFalse(report["boot"]["passed"])
        # The verdict names the complete line of the log.
        self.assertEqual(report["boot"]["failures"], [REEXEC_CALL_LINE])
        self.assertEqual(failing_markers(report["boot"]), [gate.SKIP_REEXEC])
        for stage in ("bundle", "angle", "terminal", "stability"):
            self.assertTrue(report[stage]["passed"], stage)
        # Without the line of the call the missing marker alone fails the stage.
        silent = "\n".join(line for line in reexec.splitlines() if line != REEXEC_CALL_LINE) + "\n"
        self.assertNotEqual(silent, reexec)
        report = evaluate(boot=silent)
        self.assertEqual(report["boot"]["failures"], [])
        self.assertEqual(failing_markers(report["boot"]), [gate.SKIP_REEXEC])

    def test_run_50354278638_boot_log_fails_the_boot_stage(self) -> None:
        # What the Simulator run left behind: the entry, the call, nothing else. The second
        # image of the process never reached main() again: no dialog, no window, no crash.
        self.assertEqual(REEXEC_BOOT_LOG.splitlines(), ["--- main() entered, pid=47148 ---", REEXEC_CALL_LINE])
        self.assertEqual(gate.last_run(REEXEC_BOOT_LOG), REEXEC_BOOT_LOG)
        report = evaluate(boot=REEXEC_BOOT_LOG)
        self.assertFalse(report["passed"])
        self.assertFalse(report["boot"]["passed"])
        self.assertEqual(report["boot"]["failures"], [REEXEC_CALL_LINE])
        # The first missing marker is the one that proves the tested binary carries the fix.
        self.assertEqual(failing_markers(report["boot"]), [marker for marker, _ in gate.BOOT_MARKERS[1:]])
        self.assertEqual(failing_markers(report["boot"])[0], "re-exec skipped on iOS")
        self.assertEqual(report["inputs"]["boot_run_lines"], 2)
        self.assertTrue(report["boot"]["markers"][0]["ok"])
        for stage in ("bundle", "angle", "terminal", "stability"):
            self.assertTrue(report[stage]["passed"], stage)
        text = gate.format_report(report)
        self.assertIn("About to call execve() to re-exec", text)
        self.assertIn("MISSING/BAD re-exec skipped on iOS -> not found after the previous marker", [line.strip() for line in text.splitlines()])

    def test_missing_boot_marker_fails_the_boot_stage(self) -> None:
        boot = "\n".join(line for line in BOOT_LINES if line != "SetShaderAPI() returned") + "\n"
        report = evaluate(boot=boot)
        self.assertFalse(report["passed"])
        self.assertFalse(report["boot"]["passed"])
        self.assertEqual(failing_markers(report["boot"]), ["SetShaderAPI() returned"])
        for stage in ("bundle", "angle", "terminal", "stability"):
            self.assertTrue(report[stage]["passed"], stage)

    def test_null_launcher_handles_fail_the_boot_stage(self) -> None:
        for replacement, marker in (
            ("dlopen() returned 0x0, dlerror=Library not loaded", "dlopen() returned "),
            ('dlsym("LauncherMain") returned 0x0', 'dlsym("LauncherMain") returned '),
            ('dlsym("LauncherMain") returned (nil)', 'dlsym("LauncherMain") returned '),
        ):
            with self.subTest(replacement=replacement):
                boot = boot_text().replace(
                    "dlopen() returned 0x104808400, dlerror=(none)" if replacement.startswith("dlopen") else 'dlsym("LauncherMain") returned 0x104a0f1c0',
                    replacement,
                )
                report = evaluate(boot=boot)
                self.assertFalse(report["boot"]["passed"])
                self.assertEqual(failing_markers(report["boot"]), [marker])

    def test_boot_failure_lines_fail_the_boot_stage(self) -> None:
        for failure in gate.BOOT_FAILURES:
            with self.subTest(failure=failure):
                report = evaluate(boot=boot_text() + failure + "\n")
                self.assertFalse(report["boot"]["passed"])
                self.assertEqual(report["boot"]["failures"], [failure])

    def test_boot_markers_must_stay_in_order(self) -> None:
        lines = list(BOOT_LINES)
        run = lines.index("About to call steamApplication.Run()")
        self.assertEqual(lines[run + 1], "CSourceAppSystemGroup::Create() entered")
        lines[run], lines[run + 1] = lines[run + 1], lines[run]
        self.assertEqual(lines[run], "CSourceAppSystemGroup::Create() entered")
        self.assertEqual(lines[run + 1], "About to call steamApplication.Run()")
        report = evaluate(boot="\n".join(lines) + "\n")
        self.assertFalse(report["boot"]["passed"])
        # The marker that moved behind the next one is the one no longer found.
        self.assertEqual(failing_markers(report["boot"]), ["CSourceAppSystemGroup::Create() entered"])

    def test_stale_boot_log_of_an_earlier_start_is_ignored(self) -> None:
        # BootDiag()/BootDiag2() append, so a container that survived an earlier start can
        # hold a complete log in front of the start under test.
        fresh = boot_text()
        truncated = "\n".join(BOOT_LINES[:NULL_HANDLE]) + "\ndlopen() returned 0x0, dlerror=Library not loaded: @rpath/liblauncher.dylib\n"
        self.assertEqual(len(truncated.splitlines()), NULL_HANDLE + 1)
        self.assertEqual(gate.last_run(fresh + truncated), truncated)
        # Without the tail the complete older start would satisfy every marker.
        self.assertTrue(all(entry["ok"] for entry in gate.ordered_markers(fresh + truncated, gate.BOOT_MARKERS)))
        report = evaluate(boot=fresh + truncated)
        self.assertFalse(report["boot"]["passed"])
        # Only the null handle is read; everything the failed start never reached is missing.
        self.assertEqual(failing_markers(report["boot"]), ["dlopen() returned "] + [marker for marker, _ in gate.BOOT_MARKERS[NULL_HANDLE + 1:]])
        self.assertEqual(report["boot"]["markers"][NULL_HANDLE]["value"], "0x0")
        self.assertEqual(report["boot"]["markers"][NULL_HANDLE]["marker"], "dlopen() returned ")
        self.assertEqual(report["inputs"]["boot_run_lines"], len(truncated.splitlines()))
        # A complete last start passes although the older start failed or stopped early.
        failed_old = "\n".join(line for line in BOOT_LINES if line != "SetShaderAPI() returned") + "AddSystems() returned false\n"
        self.assertFalse(evaluate(boot=failed_old)["boot"]["passed"])
        report = evaluate(boot=failed_old + fresh)
        self.assertTrue(report["boot"]["passed"])
        self.assertEqual(report["boot"]["failures"], [])

    def test_last_run_merges_only_the_entries_of_one_start(self) -> None:
        self.assertEqual(gate.last_run(""), "")
        self.assertEqual(gate.last_run("no marker here\n"), "")
        self.assertEqual(gate.last_run(boot_text()), boot_text())
        self.assertEqual(gate.last_run(boot_text() + boot_text()), boot_text())
        # The two entries of a stub that re-exec'd itself belong to one start.
        reexec = reexec_text()
        self.assertEqual(reexec.count(gate.MAIN_ENTRY), 2)
        self.assertEqual(gate.last_run(reexec), reexec)
        self.assertEqual(gate.last_run(boot_text() + reexec), reexec)
        # The entry, the call, nothing more (run 50354278638).
        self.assertEqual(gate.last_run(boot_text() + REEXEC_BOOT_LOG), REEXEC_BOOT_LOG)
        # A start that logged its entry and nothing more is still the start under test.
        entry = "--- main() entered, pid=501 ---\n"
        self.assertEqual(gate.last_run(boot_text() + entry), entry)

    def test_missing_console_marker_fails_only_the_angle_stage(self) -> None:
        console = "\n".join(line for line in CONSOLE_LINES if line != "DIAG: SDL_GL_SwapWindow #2 returned") + "\n"
        report = evaluate(console=console)
        self.assertFalse(report["passed"])
        self.assertFalse(report["angle"]["passed"])
        self.assertEqual(failing_markers(report["angle"]), ["DIAG: SDL_GL_SwapWindow #2 returned"])
        for stage in ("bundle", "boot", "terminal", "stability"):
            self.assertTrue(report[stage]["passed"], stage)

    def test_null_egl_objects_fail_the_angle_stage(self) -> None:
        for good, null in (
            ("DIAG: SDL_CreateWindow returned 0x600000f00000", "DIAG: SDL_CreateWindow returned 0x0"),
            ("DIAG: eglGetPlatformDisplay returned 0x600001c00000", "DIAG: eglGetPlatformDisplay returned 0x0"),
            ("DIAG: eglCreateContext returned 0x600001a1c000", "DIAG: eglCreateContext returned 0x0"),
            ("DIAG: SDL_Metal_CreateView returned 0x600000c0c400", "DIAG: SDL_Metal_CreateView returned 0x0"),
            ("DIAG: SDL_Metal_GetLayer returned 0x600000c1c800", "DIAG: SDL_Metal_GetLayer returned (nil)"),
            ("DIAG: eglCreateWindowSurface returned 0x600000d0c000", "DIAG: eglCreateWindowSurface returned 0x0"),
            ("DIAG: GetOpenGLEntryPoints returned 0x600001e00000", "DIAG: GetOpenGLEntryPoints returned 0x0"),
        ):
            with self.subTest(null=null):
                report = evaluate(console=console_text().replace(good, null))
                self.assertFalse(report["angle"]["passed"])
                self.assertEqual(failing_markers(report["angle"]), [good.rsplit(" ", 1)[0] + " "])
                value = report["angle"]["markers"][gate.CONSOLE_MARKERS.index((good.rsplit(" ", 1)[0] + " ", "pointer"))]["value"]
                self.assertIn(value, null)

    def test_egl_failures_fail_the_angle_stage(self) -> None:
        for good, bad in (
            ("DIAG: eglInitialize returned 1", "DIAG: eglInitialize returned 0"),
            ("DIAG: eglMakeCurrent returned 1", "DIAG: eglMakeCurrent returned 0"),
            ("DIAG: eglChooseConfig returned 1, numConfigs=1", "DIAG: eglChooseConfig returned 0, numConfigs=0"),
            ("DIAG: eglChooseConfig returned 1, numConfigs=1", "DIAG: eglChooseConfig returned 1, numConfigs=0"),
        ):
            with self.subTest(bad=bad):
                self.assertIn(good, console_text())
                report = evaluate(console=console_text().replace(good, bad))
                self.assertFalse(report["angle"]["passed"])
                self.assertEqual(len(failing_markers(report["angle"])), 1)

    def test_framework_loads_are_required_and_reported(self) -> None:
        report = evaluate()
        egl, gles = report["angle"]["markers"][1:3]
        self.assertEqual((egl["marker"], egl["value"]), ('DIAG: IOS: dlopen("libEGL.framework/libEGL") = ', "0x11b0f3c00"))
        self.assertEqual((gles["marker"], gles["value"]), ('DIAG: IOS: dlopen("libGLESv2.framework/libGLESv2") = ', "0x11b278000"))
        loads = [line for line in report["information"] if line.startswith("DIAG: IOS: dlopen(")]
        self.assertEqual(loads, [CONSOLE_LINES[index] for index in FRAMEWORK_LINES])
        # Which of the two attempts loaded the framework does not gate; the report keeps the line.
        fallback = console_text().replace(
            CONSOLE_LINES[FRAMEWORK_LINES[1]],
            CONSOLE_LINES[FRAMEWORK_LINES[1]].replace(
                "bundle: (loaded from the bundle)",
                "bundle: dlopen(/x/Frameworks/libGLESv2.framework/libGLESv2, 0x0002): tried: (no such file), bare name: (loaded by the bare name)",
            ),
        )
        self.assertNotEqual(fallback, console_text())
        report = evaluate(console=fallback)
        self.assertTrue(report["angle"]["passed"])
        self.assertIn(fallback.splitlines()[FRAMEWORK_LINES[1]], report["information"])
        # Both attempts failed for both frameworks: _glGetProcAddress stays NULL, the engine dies on
        # the first required GL entry point, and the gate names the two loads.
        broken = re.sub(
            r"= 0x[0-9a-f]+ bundle: \(loaded from the bundle\)",
            lambda _: "= 0x0 bundle: dlopen(/x/lib.framework/lib, 0x0002): tried: (no such file), bare name: dlopen(lib.framework/lib, 0x0002): tried: (no such file)",
            console_text(),
        )
        self.assertNotEqual(broken, console_text())
        report = evaluate(console=broken)
        self.assertFalse(report["angle"]["passed"])
        self.assertEqual(failing_markers(report["angle"]), [egl["marker"], gles["marker"]])
        self.assertEqual([entry["value"] for entry in report["angle"]["markers"][1:3]], ["0x0", "0x0"])
        for value in ("0x0", "(nil)", ""):
            with self.subTest(value=value):
                null = console_text().replace(
                    CONSOLE_LINES[FRAMEWORK_LINES[0]],
                    f'DIAG: IOS: dlopen("libEGL.framework/libEGL") = {value} bundle: (APP_LIB_PATH is not set), '
                    "bare name: dlopen(libEGL.framework/libEGL, 0x0002): tried: (no such file)",
                )
                self.assertNotEqual(null, console_text())
                self.assertEqual(failing_markers(evaluate(console=null)["angle"]), [egl["marker"]])

    def test_missing_gl_entry_points_fail_the_angle_stage_and_are_reported(self) -> None:
        # VoidFnPtrLookup_GlMgr() ends the process on the first required entry point it cannot
        # resolve and GetOpenGLEntryPoints() has its own guard; neither leaves a crash report.
        for message in (
            "Could not find required OpenGL entry point 'glGenFramebuffers'!",
            "Missing basic required OpenGL functionality.",
        ):
            with self.subTest(message=message):
                console = "\n".join(CONSOLE_LINES[:GL_GEN_FRAMEBUFFERS]) + "\n" + message + "\n"
                self.assertNotIn(message, console_text())
                report = evaluate(console=console)
                self.assertFalse(report["passed"])
                self.assertFalse(report["angle"]["passed"])
                self.assertEqual(failing_markers(report["angle"])[0], "DIAG: about to call glGenFramebuffers")
                self.assertFalse(report["terminal"]["passed"])
                self.assertTrue(report["stability"]["passed"])
                self.assertIn(message, report["stability"]["loader_errors"])
                # The line is a failure signature, not information.
                self.assertNotIn(message, report["information"])
                self.assertTrue(report["boot"]["passed"])
                reported = [line.strip() for line in gate.format_report(report).splitlines()]
                self.assertIn("MISSING/BAD DIAG: about to call glGenFramebuffers -> not found after the previous marker", reported)

    def test_stdout_markers_are_informational(self) -> None:
        # printf() output (SDL version before the spew hook, Plat_DebugString of -gl_dump_strings)
        # shares the redirected console file and may arrive late: it never gates.
        information = evaluate()["information"]
        self.assertEqual([line.split(":")[0] for line in information], ["SDL version", "DIAG", "DIAG", "GL_RENDERER", "GL_VENDOR", "GL_VERSION"])
        without = "\n".join(line for line in CONSOLE_LINES if not line.startswith(("SDL version: ", "GL_"))) + "\n"
        self.assertNotEqual(without, console_text())
        report = evaluate(console=without)
        self.assertTrue(report["angle"]["passed"])
        self.assertEqual(len(report["information"]), 2)
        late = without.replace("SDL video target is 'uikit'\n", "SDL video target is 'uikit'\nSDL version: 2.0.17 rev: late\n")
        self.assertNotEqual(late, without)
        report = evaluate(console=late)
        self.assertTrue(report["angle"]["passed"])
        self.assertEqual(report["information"][0], "SDL version: 2.0.17 rev: late")

    def test_information_pattern_is_a_list_of_plain_literals(self) -> None:
        # test_ios_unattended.py splits the pattern on "|" and looks every piece up in the sources.
        alternatives = gate.INFORMATION_PATTERN.pattern.split("|")
        self.assertGreater(len(alternatives), 1)
        self.assertEqual(len(set(alternatives)), len(alternatives))
        for alternative in alternatives:
            # re.escape() also escapes the space; every other character must be plain.
            self.assertEqual(re.escape(alternative).replace("\\ ", " "), alternative)
            self.assertEqual(gate.INFORMATION_PATTERN.findall("x\n" + alternative + "value\n")[0], alternative)

    def test_unattended_start_must_be_recorded(self) -> None:
        without = "\n".join(line for line in CONSOLE_LINES if gate.UNATTENDED_MARKER not in line) + "\n"
        self.assertNotEqual(without, console_text())
        report = evaluate(console=without, system_log="")
        self.assertFalse(report["angle"]["passed"])
        self.assertIsNone(report["angle"]["unattended_start"])
        # NSLog also reaches the unified log, so one of the two is enough.
        report = evaluate(console=without)
        self.assertTrue(report["angle"]["passed"])
        self.assertEqual(report["angle"]["unattended_start"], SYSTEM_LOG.splitlines()[1])
        self.assertTrue(evaluate(console=console_text(), system_log="")["angle"]["passed"])

    def test_terminal_condition_accepts_both_missing_gameinfo_messages(self) -> None:
        cstrike = console_text().replace("subdirectory 'hl2'", "subdirectory 'cstrike'")
        self.assertNotEqual(cstrike, console_text())
        report = evaluate(console=cstrike)
        self.assertTrue(report["terminal"]["passed"])
        self.assertEqual(report["terminal"]["message"], "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'cstrike'.")
        legacy = "\n".join(line for line in CONSOLE_LINES if "gameinfo.txt" not in line) + "\n"
        self.assertTrue(evaluate(console=legacy + "/Documents/hl2/gameinfo.txt is missing.\n")["terminal"]["passed"])
        report = evaluate(console=legacy)
        self.assertFalse(report["terminal"]["passed"])
        self.assertIsNone(report["terminal"]["message"])
        # DebugLogger is initialized by then, so engine.log may carry it as well.
        self.assertTrue(evaluate(console=legacy, engine_log="/Documents/hl2/gameinfo.txt is missing.\n")["terminal"]["passed"])

    def test_terminal_pattern_needs_the_complete_message(self) -> None:
        pattern = gate.TERMINAL_PATTERN
        for message in (
            "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.",
            "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'cstrike'.",
            "/Documents/hl2/gameinfo.txt is missing.",
        ):
            with self.subTest(message=message):
                # The matched part is the complete message from its first letter; only the path
                # before "gameinfo.txt is missing." stays outside.
                found = pattern.search("prefix\n" + message + "\nsuffix").group(0)
                self.assertTrue(message.endswith(found))
                self.assertIn(found, ("Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.", "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'cstrike'.", "gameinfo.txt is missing."))
        for message in (
            "Setup file 'GameInfo.txt' doesn't exist",
            "gameinfo.txt.bak is missing.",
            "gameinfo.txt",
            "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'",
            "Loading gameinfo.txt from hl2",
        ):
            with self.subTest(message=message):
                self.assertIsNone(pattern.search(message))

    def test_crash_report_fails_the_stability_stage(self) -> None:
        crash = "/Users/runner/Library/Logs/DiagnosticReports/hl2_launcher-2026-12-18-120005.ips\n"
        report = evaluate(crash=crash)
        self.assertFalse(report["passed"])
        self.assertFalse(report["stability"]["passed"])
        # A file that only names its reports, one path per line, is still read as such.
        self.assertEqual(
            report["stability"]["crash_reports"],
            [{"path": crash.strip(), "process": None, "exception": None, "termination": None, "code_signing_flags": None}],
        )
        self.assertFalse(report["stability"]["before_main"])
        self.assertFalse(report["stability"]["killed_by_signature"])
        for stage in ("bundle", "boot", "angle", "terminal"):
            self.assertTrue(report[stage]["passed"], stage)
        self.assertTrue(evaluate(crash="\n  \n")["stability"]["passed"])
        # Without the optional evidence the signature section of the report is empty.
        self.assertEqual(report["signature"], {"host_log": [], "probe": []})
        text = gate.format_report(report)
        self.assertIn("  host signature log:\n      (none)\n  signature probe:\n      (none)\n", text)

    def test_crash_reports_are_read_from_the_copied_ips_blocks(self) -> None:
        # simulator_runtime.sh copies each .ips behind a "===== <path> =====" line; the
        # verdict takes the fields of the report from the block, not its lines.
        reports = evaluate(crash=CRASH_REPORT)["stability"]["crash_reports"]
        self.assertEqual(len(reports), 1)
        self.assertEqual(
            reports[0],
            {
                "path": CRASH_PATH,
                "process": "hl2_launcher",
                "exception": {"codes": "0x0000000000000000, 0x0000000000000000", "rawCodes": [0, 0], "type": "EXC_CRASH", "signal": "SIGKILL (Code Signature Invalid)"},
                "termination": {"flags": 66, "code": 1, "namespace": "CODESIGNING", "indicator": "Taskgated Invalid Signature"},
                "code_signing_flags": 16777216,
            },
        )
        # 16777216 is 0x1000000, CS_KILLED alone: the kernel never accepted the signature.
        self.assertEqual(gate.describe_crash(reports[0]).split("; "), [
            CRASH_PATH,
            "EXC_CRASH SIGKILL (Code Signature Invalid)",
            "termination CODESIGNING code 1 Taskgated Invalid Signature",
            "codeSigningFlags 0x1000000 (CS_KILLED)",
        ])
        self.assertTrue(gate.killed_by_signature(reports[0]))
        # An ordinary crash after main(): the flags of a process that ran, no CODESIGNING termination.
        ordinary = {
            "path": "hl2_launcher.ips",
            "process": "hl2_launcher",
            "exception": {"codes": "0x0, 0x0", "rawCodes": [0, 0], "type": "EXC_BAD_ACCESS", "signal": "SIGABRT"},
            "termination": {"flags": 0, "code": 6, "namespace": "SIGNAL", "indicator": "Abort Trap: 6"},
            "code_signing_flags": 0x20002,
        }
        self.assertFalse(gate.killed_by_signature(ordinary))
        self.assertEqual(gate.describe_crash(ordinary).split("; ")[-1], "codeSigningFlags 0x20002 (CS_ADHOC, CS_LINKER_SIGNED)")
        self.assertEqual(gate.describe_crash({"path": "x.ips"}), "x.ips")

    def test_code_signing_flags_are_named_after_cs_blobs_h(self) -> None:
        # xnu-11215.81.4 osfmk/kern/cs_blobs.h: one name per bit, every bit once.
        bits = [bit for bit, _ in gate.CS_FLAGS]
        self.assertEqual(bits, sorted(bits))
        self.assertEqual(len(set(bits)), len(bits))
        self.assertEqual(gate.CS_FLAGS[0], (0x00000001, "CS_VALID"))
        self.assertEqual(gate.CS_FLAGS[-1], (0x80000000, "CS_DATAVAULT_CONTROLLER"))
        self.assertEqual(dict(gate.CS_FLAGS)[0x01000000], "CS_KILLED")
        self.assertEqual(dict(gate.CS_FLAGS)[0x00020000], "CS_LINKER_SIGNED")
        self.assertEqual(dict(gate.CS_FLAGS)[0x20000000], "CS_SIGNED")

        def names(value: int) -> str:
            return gate.describe_crash({"path": "x", "code_signing_flags": value}).split("(", 1)[1].rstrip(")")

        self.assertEqual(names(16777216), "CS_KILLED")
        # The Phase 3 application as ld signs it, the Simulator bundle as codesign signs it.
        self.assertEqual(names(0x20002), "CS_ADHOC, CS_LINKER_SIGNED")
        self.assertEqual(names(0x2), "CS_ADHOC")
        self.assertEqual(names(0x21020002), "CS_ADHOC, CS_LINKER_SIGNED, CS_KILLED, CS_SIGNED")
        # No bit of the header set is reported as such rather than guessed.
        self.assertEqual(names(1 << 45), "no flag of cs_blobs.h")
        # A value that is not an integer is left out.
        self.assertEqual(gate.describe_crash({"path": "x", "code_signing_flags": "16777216"}), "x")

    def test_several_crash_reports_keep_their_own_fields(self) -> None:
        other = CRASH_REPORT.replace(CRASH_PATH, "/Users/runner/Library/Logs/DiagnosticReports/SourceEngine-2026-12-18-153001.ips")
        other = other.replace('"procName" : "hl2_launcher"', '"procName" : "SourceEngine"')
        other = other.replace(
            '"exception" : {"codes":"0x0000000000000000, 0x0000000000000000","rawCodes":[0,0],"type":"EXC_CRASH","signal":"SIGKILL (Code Signature Invalid)"}',
            '"exception" : {"codes":"0x0000000000000001, 0x0000000000000000","rawCodes":[1,0],"type":"EXC_BAD_ACCESS","signal":"SIGSEGV"}',
        )
        self.assertNotEqual(other, CRASH_REPORT)
        reports = evaluate(crash=CRASH_REPORT + other)["stability"]["crash_reports"]
        self.assertEqual([report["process"] for report in reports], ["hl2_launcher", "SourceEngine"])
        self.assertEqual([report["exception"]["type"] for report in reports], ["EXC_CRASH", "EXC_BAD_ACCESS"])
        self.assertEqual([report["code_signing_flags"] for report in reports], [16777216, 16777216])
        # The second block ends the first: the process of the first report is not read again.
        self.assertEqual(reports[0]["termination"]["indicator"], "Taskgated Invalid Signature")
        self.assertEqual(gate.describe_crash(reports[1]).split("; ")[1], "EXC_BAD_ACCESS SIGSEGV")
        # A block cut off before its fields (head -n 150 of a long report) keeps its path.
        cut = "===== /Reports/hl2_launcher-2026-12-18-160000.ips =====\n" + CRASH_REPORT.splitlines()[1] + "\n"
        self.assertEqual(gate.parse_crash_reports(cut), [{"path": "/Reports/hl2_launcher-2026-12-18-160000.ips", "process": None, "exception": None, "termination": None, "code_signing_flags": None}])
        self.assertEqual(gate.parse_crash_reports(""), [])
        # A field that is there but cannot be parsed is reported as absent, not guessed.
        broken = CRASH_REPORT.replace('"codeSigningFlags" : 16777216', '"codeSigningFlags" : unknown')
        self.assertIsNone(gate.parse_crash_reports(broken)[0]["code_signing_flags"])
        broken = CRASH_REPORT.replace('"termination" : {"flags":66', '"termination" : {"flags":66,')
        self.assertIsNone(gate.parse_crash_reports(broken)[0]["termination"])

    def test_host_log_passages_keep_the_reason_line(self) -> None:
        # The kernel prints its reason on the line after "failed fatally:"; amfid prints its
        # verdict in one line. Both are kept, unrelated kernel lines are not.
        passages = gate.matching_passages(HOST_LOG, gate.HOST_SIGNATURE_PATTERN)
        self.assertEqual(len(passages), 3)
        self.assertIn("AppleMobileFileIntegrityError Code=-424", passages[0])
        self.assertNotIn("\n", passages[0])
        self.assertTrue(passages[1].startswith("2026-12-18 15:26:49.801 Df kernel[0:1a2b3c4] mac_vnode_check_signature: "))
        self.assertTrue(passages[1].endswith("code signature validation failed fatally: When validating /Users/runner/Library/Developer/CoreSimulator/Devices/FC67E6B0/data/Containers/Bundle/Application/0443B341/SourceEngine.app/hl2_launcher:\n      Code has restricted entitlements, but the validation of its code signature failed."))
        self.assertNotIn("load code signature error", passages[1])
        self.assertIn('proc 46163: load code signature error 4 for file "hl2_launcher"', passages[2])
        for line in passages:
            self.assertNotIn("PMRD", line)
        self.assertEqual(gate.matching_passages("", gate.HOST_SIGNATURE_PATTERN), [])
        self.assertEqual(gate.matching_passages("nothing here\n", gate.HOST_SIGNATURE_PATTERN), [])
        # The same message logged twice is listed once (the second line has its own
        # timestamp, so it is a message of its own and not a continuation) ...
        twice = "2026-12-18 15:26:49.801 Df kernel[0:1a2b3c4] x failed fatally: a\n" * 2
        self.assertEqual(gate.matching_passages(twice, gate.HOST_SIGNATURE_PATTERN), ["2026-12-18 15:26:49.801 Df kernel[0:1a2b3c4] x failed fatally: a"])
        self.assertEqual(len(gate.matching_passages("load code signature error " + "y" * 2000, gate.HOST_SIGNATURE_PATTERN)[0]), 700)
        self.assertEqual(len(gate.matching_passages("\n".join("through MACF policy: %d" % index for index in range(30)), gate.HOST_SIGNATURE_PATTERN)), 20)

    def test_probe_lines_name_which_signature_forms_started(self) -> None:
        records = gate.parse_probe(PROBE)
        self.assertEqual([record["variant"] for record in records], ["linker", "adhoc", "adhoc-entitlements"])
        self.assertEqual(
            records[2],
            {
                "variant": "adhoc-entitlements",
                "signature": "flags=0x2(adhoc)",
                "exit": "1",
                "stopped_after_120s": "no",
                "main_ran": "no",
                "crash": '"termination" : {"flags":66,"code":1,"namespace":"CODESIGNING","indicator":"Taskgated Invalid Signature"}',
            },
        )
        self.assertEqual(gate.parse_probe(""), [])
        # Lines that are not a probe record are ignored; an empty value stays empty.
        self.assertEqual(gate.parse_probe("head -n 40 of the host log\nprobe_variant=adhoc probe_signature= probe_error=codesign\n"), [{"variant": "adhoc", "signature": "", "error": "codesign"}])
        self.assertEqual(gate.probe_termination("none"), "no crash report")
        self.assertEqual(gate.probe_termination(""), "no crash report")
        self.assertEqual(gate.probe_termination(records[2]["crash"]), "Taskgated Invalid Signature (CODESIGNING code 1)")
        self.assertEqual(gate.probe_termination('"termination" : {"flags":0}'), "{'flags': 0}")
        self.assertEqual(gate.probe_termination('"termination" : {"flags":66'), "crash report without a parsable termination")
        self.assertEqual(
            gate.describe_probe(records),
            [
                "linker: main() ran, simctl exit 0, no crash report, signature flags=0x20002(adhoc,linker-signed)",
                "adhoc: main() ran, simctl exit 0, no crash report, signature flags=0x2(adhoc)",
                "adhoc-entitlements: main() did not run, simctl exit 1, Taskgated Invalid Signature (CODESIGNING code 1), signature flags=0x2(adhoc)",
                "probe comparison: adhoc started on this host and adhoc-entitlements did not (Taskgated Invalid Signature (CODESIGNING code 1))",
                "probe comparison: linker started on this host and adhoc-entitlements did not (Taskgated Invalid Signature (CODESIGNING code 1))",
            ],
        )
        # A record that lost its signature and exit still says whether main() ran ...
        failed = PROBE.replace("probe_signature=flags=0x2(adhoc) probe_exit=1 probe_stopped_after_120s=no probe_main_ran=no ", "", 1)
        self.assertNotEqual(failed, PROBE)
        self.assertEqual(gate.parse_probe(failed)[2]["crash"], records[2]["crash"])
        lines = gate.describe_probe(gate.parse_probe(failed))
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[2], "adhoc-entitlements: main() did not run, simctl exit ?, Taskgated Invalid Signature (CODESIGNING code 1), signature unknown")
        self.assertIn("probe comparison: adhoc started on this host and adhoc-entitlements did not", lines[3])
        # ... and a form that could not be built, signed or installed says so and is compared
        # with nothing: with adhoc not started, only linker is compared with the killed form.
        broken = gate.parse_probe(PROBE.replace("probe_variant=adhoc probe_signature=flags=0x2(adhoc) probe_exit=0 probe_stopped_after_120s=no probe_main_ran=yes probe_crash=none", "probe_variant=adhoc probe_signature= probe_error=install", 1))
        self.assertNotEqual([record for record in broken if record["variant"] == "adhoc"], gate.parse_probe(PROBE)[1:2])
        lines = gate.describe_probe(broken)
        self.assertEqual(len(lines), 4)
        self.assertEqual(lines[1], "adhoc: could not be started (install)")
        self.assertEqual(lines[3], "probe comparison: linker started on this host and adhoc-entitlements did not (Taskgated Invalid Signature (CODESIGNING code 1))")
        self.assertEqual(gate.describe_probe(gate.parse_probe("probe_variant=linker probe_error=compile\n")), ["linker: could not be started (compile)"])
        self.assertEqual(gate.describe_probe([]), [])

    def test_process_killed_at_exec_is_a_failed_boot_and_a_crash(self) -> None:
        report = killed_at_exec()
        self.assertFalse(report["passed"])
        self.assertEqual([stage for stage in gate.STAGES if not report[stage]["passed"]], ["boot", "angle", "terminal", "stability"])
        # Nothing of a start exists: every boot marker is missing, the process never reached main().
        self.assertEqual(failing_markers(report["boot"]), [marker for marker, _ in gate.BOOT_MARKERS])
        self.assertEqual(report["inputs"]["boot_run_lines"], 0)
        stability = report["stability"]
        self.assertTrue(stability["before_main"])
        self.assertTrue(stability["killed_by_signature"])
        self.assertEqual(len(stability["crash_reports"]), 1)
        self.assertEqual(stability["loader_errors"], [])
        self.assertEqual(report["inputs"]["host_system_log_lines"], len(HOST_LOG.splitlines()))
        self.assertEqual(len(report["signature"]["host_log"]), 3)
        self.assertEqual(len(report["signature"]["probe"]), 3)
        # The verdict names the kill, the kernel's reason and the probe comparison.
        report["boot"]["log"] = "missing"
        text = gate.format_report(report)
        boot_section = text.split("\n  angle", 1)[0]
        self.assertIn("Simulator runtime gate: FAILED", text)
        self.assertIn(f"  {'boot':<11} FAIL  0/{len(gate.BOOT_MARKERS)} markers in order\n      boot_diag.log was not collected: no marker of this start exists\n", text)
        # Not one marker exists, so none is listed on its own: the report says where the
        # process stopped, for the boot log and for the console.
        self.assertNotIn("MISSING/BAD", text)
        self.assertTrue(boot_section.endswith("boot_diag.log was not collected: no marker of this start exists"), boot_section)
        angle_section = text.split("\n  angle", 1)[1].split("\n  terminal", 1)[0]
        self.assertTrue(angle_section.endswith("      unattended start: NOT FOUND\n      the console holds no marker of the engine: the process never reached CSDLMgr::Init()"), angle_section)
        self.assertIn(f"  {'stability':<11} FAIL  crash reports: 1\n", text)
        self.assertIn("      " + CRASH_PATH + "; EXC_CRASH SIGKILL (Code Signature Invalid); termination CODESIGNING code 1 Taskgated Invalid Signature; codeSigningFlags 0x1000000 (CS_KILLED)\n", text)
        self.assertIn("      killed by the kernel at exec: the signature of the main executable was rejected\n", text)
        self.assertIn('      the process never reached main(): boot_diag.log holds no "--- main() entered"\n', text)
        self.assertIn("      Code has restricted entitlements, but the validation of its code signature failed.\n", text)
        self.assertIn("      probe comparison: adhoc started on this host and adhoc-entitlements did not (Taskgated Invalid Signature (CODESIGNING code 1))\n", text)
        # A boot_diag.log that was collected but holds no marker says the same thing its own way.
        del report["boot"]["log"]
        boot_section = gate.format_report(report).split("\n  angle", 1)[0]
        self.assertNotIn("MISSING/BAD", boot_section)
        self.assertNotIn("was not collected", boot_section)
        self.assertTrue(boot_section.endswith("boot_diag.log holds no marker of the engine: the process never reached main()"), boot_section)
        report["boot"]["log"] = "read"
        self.assertTrue(gate.format_report(report).split("\n  angle", 1)[0].endswith("boot_diag.log holds no marker of the engine: the process never reached main()"))
        # A crash behind main() is not read as a kill at exec, with or without a CODESIGNING
        # termination: main() wrote its entry.
        self.assertFalse(evaluate(crash=CRASH_REPORT)["stability"]["before_main"])
        self.assertTrue(evaluate(crash=CRASH_REPORT)["stability"]["killed_by_signature"])
        self.assertTrue(evaluate()["stability"]["passed"])
        self.assertFalse(evaluate(boot="", crash=CRASH_REPORT, host_log="", probe="")["passed"])

    def test_loader_errors_are_reported(self) -> None:
        self.assertEqual(evaluate()["stability"]["loader_errors"], [])
        system_log = SYSTEM_LOG + '\n2026-12-18 12:00:02.000 Ef hl2_launcher[501:2000] dyld[501]: Symbol not found: _eglCreateWindowSurface\n'
        report = evaluate(system_log=system_log)
        self.assertTrue(report["stability"]["passed"])
        self.assertEqual(len(report["stability"]["loader_errors"]), 1)
        self.assertIn("Symbol not found", report["stability"]["loader_errors"][0])
        console = console_text().replace(
            "DIAG: CreateHiddenGameWindow(1280x720) entered",
            "Referenced from: /x/hl2_launcher\nSymbol not found: _eglSwapBuffers\nDIAG: CreateHiddenGameWindow(1280x720) entered",
        )
        report = evaluate(console=console)
        self.assertTrue(report["angle"]["passed"])
        self.assertEqual(len(report["stability"]["loader_errors"]), 2)

    def test_bundle_must_be_a_simulator_build(self) -> None:
        self.assertTrue(evaluate(BUILD_VERSION)["bundle"]["passed"])
        device = BUILD_VERSION.replace("platform IOSSIMULATOR", "platform IOS")
        report = evaluate(device)
        self.assertFalse(report["bundle"]["passed"])
        self.assertEqual(report["bundle"]["platform"], "IOS")
        self.assertEqual(report["bundle"]["minos"], "12.0")
        self.assertEqual(report["bundle"]["sdk"], "18.5")
        self.assertFalse(report["passed"])
        self.assertFalse(evaluate("")["bundle"]["passed"])

    def test_empty_inputs_fail_without_raising(self) -> None:
        report = gate.evaluate("", "", "", "", "", "")
        self.assertFalse(report["passed"])
        # Nothing collected means nothing crashed as far as the evidence goes.
        for stage in gate.STAGES:
            self.assertEqual(report[stage]["passed"], stage == "stability", stage)
        self.assertEqual(report["inputs"]["boot_run_lines"], 0)
        self.assertIsNone(report["terminal"]["message"])
        text = gate.format_report(report)
        self.assertIn("FAILED", text)
        self.assertIn("gameinfo.txt requirement NOT reached", text)
        self.assertIn("unattended start: NOT FOUND", text)
        self.assertIn("(none)", text)
        self.assertEqual(text.count("FAIL "), len(gate.STAGES) - 1)
        self.assertEqual(text.count("PASS "), 1)

    def test_main_writes_the_report_and_returns_the_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {
                "build-version.txt": BUILD_VERSION,
                "boot_diag.log": boot_text(),
                "console.log": console_text(),
                "system.log": SYSTEM_LOG,
                "crash-reports.txt": "",
            }
            for name, text in files.items():
                (root / name).write_text(text, encoding="utf-8")
            output = root / "gate" / "report.json"
            common = [
                "--build-version", str(root / "build-version.txt"),
                "--boot-diag", str(root / "boot_diag.log"),
                "--console", str(root / "console.log"),
                "--system-log", str(root / "system.log"),
                "--crash-reports", str(root / "crash-reports.txt"),
                "--output", str(output),
            ]

            original_argv = gate.sys.argv
            try:
                gate.sys.argv = ["check_simulator_runtime.py", *common]
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    self.assertEqual(gate.main(), 0)
                self.assertIn("Simulator runtime gate: PASSED", printed.getvalue())
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertTrue(report["passed"])
                self.assertEqual(report["inputs"]["engine_log"], "not provided")
                self.assertEqual(report["inputs"]["host_system_log"], "not provided")
                self.assertEqual(report["inputs"]["signature_probe"], "not provided")
                self.assertEqual(report["inputs"]["console"], "read")
                self.assertEqual(report["boot"]["log"], "read")
                self.assertEqual(report["signature"], {"host_log": [], "probe": []})
                # An optional input that was not written is reported, not fatal.
                gate.sys.argv = ["check_simulator_runtime.py", *common, "--engine-log", str(root / "engine.log")]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(gate.main(), 0)
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(report["inputs"]["engine_log"], "missing")
                self.assertEqual(report["passed"], True)
                # The host log and the probe reach the report when they were collected.
                (root / "host-system-log.txt").write_text(HOST_LOG, encoding="utf-8")
                (root / "signature-probe.txt").write_text(PROBE, encoding="utf-8")
                optional = ["--host-system-log", str(root / "host-system-log.txt"), "--signature-probe", str(root / "signature-probe.txt")]
                gate.sys.argv = ["check_simulator_runtime.py", *common, *optional]
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    self.assertEqual(gate.main(), 0)
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(report["inputs"]["host_system_log"], "read")
                self.assertEqual(report["inputs"]["signature_probe"], "read")
                self.assertEqual(len(report["signature"]["host_log"]), 3)
                self.assertEqual([record["variant"] for record in report["signature"]["probe"]], ["linker", "adhoc", "adhoc-entitlements"])
                # The probe evidence never gates: a passing run passes with a killed probe form.
                self.assertTrue(report["passed"])
                self.assertIn("probe comparison: adhoc started on this host and adhoc-entitlements did not", printed.getvalue())
                gate.sys.argv = ["check_simulator_runtime.py", *common]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(gate.main(), 0)
                self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["inputs"]["signature_probe"], "not provided")
                (root / "crash-reports.txt").write_text("hl2_launcher.ips\n", encoding="utf-8")
                errors = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                    self.assertEqual(gate.main(), 1)
                self.assertEqual(errors.getvalue(), "")
                self.assertFalse(json.loads(output.read_text(encoding="utf-8"))["passed"])
                # A required input that was not collected is not an evaluation of the engine.
                (root / "console.log").unlink()
                gate.sys.argv = ["check_simulator_runtime.py", *common]
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                    self.assertEqual(gate.main(), 2)
                self.assertEqual(errors.getvalue().splitlines(), [f"ERROR: required input is missing: {root / 'console.log'}"])
            finally:
                gate.sys.argv = original_argv

    def test_main_judges_a_start_the_kernel_ended_at_exec(self) -> None:
        # Run 50319061312 left no boot_diag.log, nothing in the device log and one crash
        # report. That is a failed run (exit 1) and not evidence that was never collected
        # (exit 2): the gate step of the workflow then prints the verdict.
        self.assertEqual(gate.REQUIRED_INPUTS, ("build_version", "console", "system_log", "crash_reports"))
        self.assertEqual(gate.OPTIONAL_INPUTS, ("boot_diag", "engine_log", "host_system_log", "signature_probe"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, text in {
                "build-version.txt": BUILD_VERSION,
                "console.txt": DENIED_CONSOLE,
                "system-log.txt": "getpwuid_r did not find a match for uid 501\n",
                "crash-reports.txt": CRASH_REPORT,
                "host-system-log.txt": HOST_LOG,
                "signature-probe.txt": PROBE,
            }.items():
                (root / name).write_text(text, encoding="utf-8")
            output = root / "gate" / "report.json"
            original_argv = gate.sys.argv
            try:
                gate.sys.argv = [
                    "check_simulator_runtime.py",
                    "--build-version", str(root / "build-version.txt"),
                    "--boot-diag", str(root / "boot_diag.log"),
                    "--console", str(root / "console.txt"),
                    "--system-log", str(root / "system-log.txt"),
                    "--crash-reports", str(root / "crash-reports.txt"),
                    "--host-system-log", str(root / "host-system-log.txt"),
                    "--signature-probe", str(root / "signature-probe.txt"),
                    "--output", str(output),
                ]
                printed, errors = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(errors):
                    self.assertEqual(gate.main(), 1)
                self.assertEqual(errors.getvalue(), "")
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertFalse(report["passed"])
                self.assertEqual(report["inputs"]["boot_diag"], "missing")
                self.assertEqual(report["inputs"]["engine_log"], "not provided")
                self.assertEqual(report["boot"]["log"], "missing")
                self.assertEqual([stage for stage in gate.STAGES if not report[stage]["passed"]], ["boot", "angle", "terminal", "stability"])
                self.assertTrue(report["stability"]["killed_by_signature"])
                self.assertTrue(report["stability"]["before_main"])
                self.assertEqual(report["stability"]["crash_reports"][0]["code_signing_flags"], 16777216)
                self.assertEqual(len(report["signature"]["host_log"]), 3)
                self.assertEqual([record["main_ran"] for record in report["signature"]["probe"]], ["yes", "yes", "no"])
                text = printed.getvalue()
                self.assertIn("Simulator runtime gate: FAILED", text)
                self.assertIn("killed by the kernel at exec: the signature of the main executable was rejected", text)
                self.assertIn("Taskgated Invalid Signature", text)
                self.assertIn("boot_diag.log was not collected: no marker of this start exists", text)
                # A boot_diag.log is the only former required input that may be absent.
                (root / "crash-reports.txt").unlink()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                    self.assertEqual(gate.main(), 2)
                self.assertEqual(errors.getvalue().splitlines(), [f"ERROR: required input is missing: {root / 'crash-reports.txt'}"])
            finally:
                gate.sys.argv = original_argv


if __name__ == "__main__":
    unittest.main()
