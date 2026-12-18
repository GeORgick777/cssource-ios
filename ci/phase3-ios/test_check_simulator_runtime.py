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

BOOT_LINES = (
    "--- main() entered, pid=501 ---",
    "About to call execve() to re-exec with updated env (iOS sandbox may block this)",
    # main() runs a second time when the execve() succeeds.
    "--- main() entered, pid=501 ---",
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


def boot_text() -> str:
    return "\n".join(BOOT_LINES) + "\n"


def console_text() -> str:
    return "\n".join(CONSOLE_LINES) + "\n"


def evaluate(build_version: str = BUILD_VERSION, boot: str | None = None, console: str | None = None, system_log: str = SYSTEM_LOG, engine_log: str = "", crash: str = "") -> dict:
    return gate.evaluate(build_version, boot_text() if boot is None else boot, console_text() if console is None else console, system_log, engine_log, crash)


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

    def test_second_main_entry_after_execve_is_tolerated(self) -> None:
        # main() execve()s itself once; when that succeeds the process starts over, and the
        # gate has to accept the markers behind the second entry as well as a single entry.
        self.assertEqual(boot_text().count("--- main() entered"), 2)
        self.assertTrue(evaluate()["boot"]["passed"])
        single = [line for line in BOOT_LINES if "execve" not in line]
        del single[0]
        self.assertEqual(len(single), len(BOOT_LINES) - 2)
        self.assertTrue(evaluate(boot="\n".join(single) + "\n")["boot"]["passed"])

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
        lines[10], lines[11] = lines[11], lines[10]
        self.assertEqual(lines[10], "CSourceAppSystemGroup::Create() entered")
        self.assertEqual(lines[11], "About to call steamApplication.Run()")
        report = evaluate(boot="\n".join(lines) + "\n")
        self.assertFalse(report["boot"]["passed"])
        # The marker that moved behind the next one is the one no longer found.
        self.assertEqual(failing_markers(report["boot"]), ["CSourceAppSystemGroup::Create() entered"])

    def test_stale_boot_log_of_an_earlier_start_is_ignored(self) -> None:
        # BootDiag()/BootDiag2() append, so a container that survived an earlier start can
        # hold a complete log in front of the start under test.
        fresh = boot_text()
        truncated = "\n".join(BOOT_LINES[:6]) + "\ndlopen() returned 0x0, dlerror=Library not loaded: @rpath/liblauncher.dylib\n"
        self.assertEqual(gate.last_run(fresh + truncated), truncated)
        # Without the tail the complete older start would satisfy every marker.
        self.assertTrue(all(entry["ok"] for entry in gate.ordered_markers(fresh + truncated, gate.BOOT_MARKERS)))
        report = evaluate(boot=fresh + truncated)
        self.assertFalse(report["boot"]["passed"])
        # Only the null handle is read; everything the failed start never reached is missing.
        self.assertEqual(failing_markers(report["boot"]), ["dlopen() returned "] + [marker for marker, _ in gate.BOOT_MARKERS[5:]])
        self.assertEqual(report["boot"]["markers"][4]["value"], "0x0")
        self.assertEqual(report["boot"]["markers"][4]["marker"], "dlopen() returned ")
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
        # execve() failed and main() continued in the same process: one entry.
        single = "\n".join(BOOT_LINES[2:]) + "\n"
        self.assertEqual(single.count(gate.MAIN_ENTRY), 1)
        self.assertEqual(gate.last_run(single), single)
        self.assertEqual(gate.last_run(boot_text() + single), single)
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
        self.assertEqual(report["stability"]["crash_reports"], [crash.strip()])
        for stage in ("bundle", "boot", "angle", "terminal"):
            self.assertTrue(report[stage]["passed"], stage)
        self.assertTrue(evaluate(crash="\n  \n")["stability"]["passed"])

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
                self.assertEqual(report["inputs"]["console"], "read")
                # An optional input that was not written is reported, not fatal.
                gate.sys.argv = ["check_simulator_runtime.py", *common, "--engine-log", str(root / "engine.log")]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(gate.main(), 0)
                self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["inputs"]["engine_log"], "missing")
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


if __name__ == "__main__":
    unittest.main()
