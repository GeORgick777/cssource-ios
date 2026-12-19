#!/usr/bin/env python3
"""Regression tests for the Simulator runtime gate evaluation.

The tests feed synthetic ``boot_diag.log``, console, unified-log, crash-report and
``run.txt`` texts to ``check_simulator_runtime.evaluate()`` and check which stage
reacts to which defect, for both profiles of the job: ``content-free`` (no gameinfo.txt,
the start returns through LauncherMain()) and ``lifecycle`` (a gameinfo.txt of this
project, the engine itself ends the process). The marker lists themselves are tied to
the pinned sources by ``test_ios_unattended.py`` and ``test_ios_fatal_error_markers.py``.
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
# Behind the boot markers of a start that came back: what liblauncher and the stub report
# when a start without gameinfo.txt returns (patch_ios_exit_after_launcher.py).
RUN_RETURN_LINE = "steamApplication.Run() returned -1"
LAUNCHER_RETURN_LINE = "launchermain() returned 0 -- ending the process"
EXIT_LINES = (RUN_RETURN_LINE, LAUNCHER_RETURN_LINE)
# How the lifecycle start of run 50409997806 ended: Error() in
# CVideoMode_Common::SetupStartupGraphic() behind the game window, written by the spew hook
# of the launcher (patch_ios_fatal_error_markers.py). No return follows it.
BACKGROUND_IMAGE = "Can't find background image 'materials/console/background01_widescreen.vtf'"
ERROR_LINE = "Error() ends the process: " + BACKGROUND_IMAGE
# A fatal end of another path, as Sys_Error_Internal() writes it.
CLIENT_ERROR = "Could not load library client. Try restarting. If that doesn't work, verify the cache."
SYS_ERROR_LINE = "Sys_Error: " + CLIENT_ERROR

UNATTENDED_LINE = 0
# What SetupFileSystemError() warns when the game directory holds no gameinfo.txt: one Warning()
# of two lines (public/filesystem_init.cpp).
GAMEINFO_LINES = (
    "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.",
    "Check your -game parameter or VCONFIG setting.",
)
APP = "/Users/runner/Library/Developer/CoreSimulator/Devices/FC67E6B0/data/Containers/Bundle/Application/E6EBC74B/SourceEngine.app"


def stage_line(name: str) -> str:
    """What apply_phase3_patches.py prints at a transition of CAppSystemGroup."""
    return "[cssource] AppSystem stage=" + name


# The transitions of CAppSystemGroup::OnStartup(), in the order the patched file prints them.
GROUP_STARTUP = (
    "CREATION",
    "CONNECTION",
    "CONNECTION complete",
    "PREINITIALIZATION",
    "PREINITIALIZATION complete",
    "INITIALIZATION",
    "INITIALIZATION complete",
)
GROUP_STARTUP_LINES = tuple(stage_line(name) for name in GROUP_STARTUP)
SHUTDOWN_LINE = stage_line("SHUTDOWN")
# AddSystems() of the inner group: the modules it loads, in the order of run 50409997806.
MODULE_LINES = (
    "LoadLibrary: pModule: engine.dylib, path: " + APP + "/libengine.dylib",
    "LoadLibrary: pModule: inputsystem.dylib, path: " + APP + "/libinputsystem.dylib",
    "LoadLibrary: pModule: materialsystem.dylib, path: " + APP + "/libmaterialsystem.dylib",
    "LoadLibrary: pModule: datacache.dylib, path: " + APP + "/libdatacache.dylib",
    "LoadLibrary: pModule: studiorender.dylib, path: " + APP + "/libstudiorender.dylib",
    "LoadLibrary: pModule: vphysics.dylib, path: " + APP + "/libvphysics.dylib",
    "LoadLibrary: pModule: video_services.dylib, path: " + APP + "/libvideo_services.dylib",
    "LoadLibrary: pModule: vguimatsurface.dylib, path: " + APP + "/libvguimatsurface.dylib",
    "LoadLibrary: pModule: vgui2.dylib, path: " + APP + "/libvgui2.dylib",
    "Can't find module - sourcevr.dylib",
    "AppFramework : Unable to load module sourcevr.dylib!",
    "LoadLibrary: path: " + APP + "/libfilesystem_stdio.dylib",
    "LoadLibrary: pModule: shaderapidx9.dylib, path: " + APP + "/libshaderapidx9.dylib",
)
# Connect() of the inner group: the video services the iOS bundle does not carry.
MISSING_VIDEO_LINES = ("Can't find module - video_quicktime", "Can't find module - video_bink")
# Both starts of run 50409997806 up to PREINITIALIZATION of the inner group: the unattended
# start; the outer group (CSteamApplication) through its seven stages; then the inner group
# (CSourceAppSystemGroup) from CREATION, where CSDLMgr() and CreateHiddenGameWindow() set up
# ANGLE/EGL, through AddSystems(), to PREINITIALIZATION. The SDL version is printed before
# the launcher installs its spew hook: stdout, which may arrive late.
START_LINES = (
    '2026-12-18 12:00:01.000 hl2_launcher[501:2000] IOS_LaunchDialog: unattended start, args="-dev 2 -log -gl_dump_strings"',
    "SDL version: 2.0.17 rev: SDL-2.0.17-hg-13578:nomallocasync:nomali",
    *GROUP_STARTUP_LINES,
    stage_line("CREATION"),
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
    *MODULE_LINES,
    stage_line("CONNECTION"),
    *MISSING_VIDEO_LINES,
    stage_line("CONNECTION complete"),
    stage_line("PREINITIALIZATION"),
)
# The content-free start: PreInit() of the inner group fails at gameinfo.txt, so its Run()
# returns without OnShutdown(); the one SHUTDOWN is the outer group's.
CONSOLE_LINES = (*START_LINES, *GAMEINFO_LINES, SHUTDOWN_LINE)
# Indexes into CONSOLE_LINES of the lines other tests single out; index() fails when a line is edited away.
GL_ENTRY_POINTS_RETURNED = CONSOLE_LINES.index("DIAG: GetOpenGLEntryPoints returned 0x600001e00000")
GL_STRING_LINES = tuple(CONSOLE_LINES.index(line) for line in CONSOLE_LINES if line.startswith(("GL_RENDERER: ", "GL_VENDOR: ", "GL_VERSION: ")))
GL_GEN_FRAMEBUFFERS = CONSOLE_LINES.index("DIAG: about to call glGenFramebuffers")
# Written twice: by fprintf(stderr) and by Msg() (appframework/sdlmgr.cpp).
VIDEO_TARGET_LINES = tuple(index for index, line in enumerate(CONSOLE_LINES) if line == "SDL video target is 'uikit'")
FRAMEWORK_LINES = tuple(index for index, line in enumerate(CONSOLE_LINES) if line.startswith('DIAG: IOS: dlopen("'))
# The console of the lifecycle start of run 50409997806, reduced: the same start, but the
# gameinfo.txt of the fixture lets PreInit() go on, and CEngineAPI::SetStartupInfo() at its end
# loads the search paths (COM_InitFilesystem(), engine/common.cpp) and reports the base
# directory (Msg() of FileSystem_LoadSearchPaths(), public/filesystem_init.cpp) between
# PREINITIALIZATION and PREINITIALIZATION complete of the inner group. Behind the seven
# stages of both groups Main() takes the engine to the game window, where SetMode() ends the
# process in Error() at the first Valve content requirement behind the device
# (engine/sys_getmodes.cpp). The lines between are left out, except those of that end.
LIFECYCLE_UNATTENDED_LINE = (
    '2026-12-19 00:02:20.735 hl2_launcher[51526:167044] IOS_LaunchDialog: unattended start, '
    'args="-gl_dump_strings -nomessagebox -nominidumps -profile"'
)
BASE_DIR_LINE = "filesystem BaseDir: /Users/runner/Library/Developer/CoreSimulator/Devices/FC67E6B0/data/Containers/Data/Application/E6EBC74B/Documents"
GAME_WINDOW_LINE = "DIAG: CSDLMgr::CreateGameWindow(0x0) entered"
DEVICE_LINE = (
    "IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603, D3DFMT: 3, BackBufCount: 1, "
    "MultisampleType: 0, MultisampleQuality: 0"
)
LIFECYCLE_END_LINES = (
    "Requested non-existent write path MOD!",
    "Requested non-existent write path MOD!",
    "Requested non-existent write path MOD!",
    stage_line("INITIALIZATION complete"),
    GAME_WINDOW_LINE,
    DEVICE_LINE,
    "GL sampler object usage: DISABLED",
    "",
    " ##### CTexture::LoadTextureBitsFromFile couldn't find materials/debug/debugluxelsnoalpha.vtf",
    "",
    " ##### CTexture::LoadTextureBitsFromFile couldn't find materials/dev/identitylightwarp.vtf",
    "",
    " ##### CTexture::LoadTextureBitsFromFile couldn't find materials/engine/normalizedrandomdirections2d.vtf",
    BACKGROUND_IMAGE,
)
LIFECYCLE_CONSOLE_LINES = (
    LIFECYCLE_UNATTENDED_LINE,
    *START_LINES[1:],
    BASE_DIR_LINE,
    stage_line("PREINITIALIZATION complete"),
    stage_line("INITIALIZATION"),
    *LIFECYCLE_END_LINES,
)
assert START_LINES[-1] == stage_line("PREINITIALIZATION")
assert CONSOLE_LINES[-len(GAMEINFO_LINES) - 1] == GAMEINFO_LINES[0] and CONSOLE_LINES[-1] == SHUTDOWN_LINE
assert LIFECYCLE_CONSOLE_LINES[-1] == BACKGROUND_IMAGE and SHUTDOWN_LINE not in LIFECYCLE_CONSOLE_LINES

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


# run.txt of the lifecycle script (simulator_runtime.sh) for a start that ended by itself,
# in the vocabulary the script records. The values are synthetic.
RUN_RECORD = "".join(
    (
        "commit=0123456789abcdef0123456789abcdef01234567\n",
        "app=build/source-engine-ios-render-build/Payload/SourceEngine.app\n",
        "bundle_id=com.v0idx9.sourceengine.hl2\n",
        "autostart_args=-gl_dump_strings\n",
        "launch_started=2026-12-18 20:43:53\n",
        "wait ended after 20s: the process ended\n",
        "the process had ended before simctl terminate\n",
        "console_exit_status=0\n",
        "crash reports: 0\n",
        "launch attempts=1\n",
    )
)
ENDED = "the process had ended before simctl terminate"
TERMINATED = "the process was still running: terminating it"
WAIT_IDLE = "wait ended after 160s: console output stopped growing for 60 seconds\n"
# The record of a start the script had to terminate (run 50378640944 ended that way).
TERMINATED_RECORD = RUN_RECORD.replace(ENDED + "\n", TERMINATED + "\n").replace("wait ended after 20s: the process ended\n", WAIT_IDLE)
assert TERMINATED in TERMINATED_RECORD.splitlines() and ENDED not in TERMINATED_RECORD.splitlines()
GAMEINFO_SHA256 = "3f1a" * 16
LIFECYCLE_RECORD = (
    RUN_RECORD.replace("autostart_args=-gl_dump_strings\n", "autostart_args=-gl_dump_strings -nomessagebox -nominidumps -profile\n")
    .replace("wait ended after 20s: the process ended\n", "wait ended after 75s: the process ended\n")
    + f"gameinfo_fixture installed hl2/gameinfo.txt sha256={GAMEINFO_SHA256}\n"
)
# COM_TimestampedLog() writes "<elapsed> / <since last>:  <text>" into Documents/timestamped.log.
TIMESTAMPED_LOG = "    0.0120 /    0.0120:  ticker started\n    0.0331 /    0.0211:  CMaterialSystem::Init\n"
# What the gate keeps of it: every line stripped, blank lines left out.
TIMESTAMPED_LINES = tuple(line.strip() for line in TIMESTAMPED_LOG.splitlines())
assert TIMESTAMPED_LINES and all(line != source for line, source in zip(TIMESTAMPED_LINES, TIMESTAMPED_LOG.splitlines()))


def boot_text() -> str:
    """boot_diag.log of a start without gameinfo.txt that returned through LauncherMain()."""
    return "\n".join(BOOT_LINES + EXIT_LINES) + "\n"


def lifecycle_boot_text() -> str:
    """boot_diag.log of the lifecycle start of run 50409997806: Error() ended it (no return: _exit)."""
    return "\n".join(BOOT_LINES + (ERROR_LINE,)) + "\n"


def lifecycle_console_text() -> str:
    return "\n".join(LIFECYCLE_CONSOLE_LINES) + "\n"


def reexec_text() -> str:
    """The log of a build without patch_ios_skip_reexec.py had the call been handed back to main().

    Two entries of one start: the first is followed by the call only, the second by every
    marker such a build prints -- all of the gate's markers but the one that replaced the
    call -- and then by the return of the start, which the defect does not touch.
    """
    return "\n".join((BOOT_LINES[0], REEXEC_CALL_LINE, BOOT_LINES[0], *BOOT_LINES[2:], *EXIT_LINES)) + "\n"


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
    run_record: str | None = None,
    timestamped_log: str = "",
    profile: str = gate.CONTENT_FREE,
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
        RUN_RECORD if run_record is None else run_record,
        timestamped_log,
        profile=profile,
    )


def lifecycle(boot: str | None = None, console: str | None = None, run_record: str | None = None, **arguments) -> dict:
    """The lifecycle profile for the start of run 50409997806: ended by Error() at the missing background image."""
    return evaluate(
        boot=lifecycle_boot_text() if boot is None else boot,
        console=lifecycle_console_text() if console is None else console,
        run_record=LIFECYCLE_RECORD if run_record is None else run_record,
        profile=gate.LIFECYCLE,
        **arguments,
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
        self.assertEqual(report["profile"], gate.CONTENT_FREE)
        self.assertEqual(report["stages"], ["bundle", "boot", "angle", "order", "terminal", "exit", "stability"])
        for stage in gate.PROFILES[gate.CONTENT_FREE]:
            self.assertTrue(report[stage]["passed"], stage)
        self.assertEqual(report["bundle"]["platform"], "IOSSIMULATOR")
        self.assertEqual(report["terminal"]["message"], "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.")
        self.assertEqual(len(report["boot"]["markers"]), len(gate.BOOT_MARKERS))
        self.assertEqual(len(report["angle"]["markers"]), len(gate.CONSOLE_MARKERS))
        self.assertEqual(report["angle"]["unattended_start"], CONSOLE_LINES[UNATTENDED_LINE])
        self.assertEqual(report["inputs"]["boot_run_lines"], len(BOOT_LINES) + len(EXIT_LINES))
        # The start returned -1 for the missing gameinfo.txt and the stub ended the process.
        self.assertEqual(report["exit"]["run_return"], -1)
        self.assertEqual(report["exit"]["launcher_return"], 0)
        self.assertEqual(report["exit"]["fatal"], [])
        self.assertTrue(report["exit"]["ended_by_itself"])
        self.assertFalse(report["exit"]["terminated_by_script"])
        self.assertEqual(report["exit"]["console_exit_status"], 0)
        self.assertEqual(
            report["exit"]["reason"],
            "the process ended by itself: LauncherMain() returned 0 after steamApplication.Run() returned -1",
        )
        self.assertEqual(report["run"]["wait"], "wait ended after 20s: the process ended")
        self.assertEqual(report["run"]["autostart_args"], "-gl_dump_strings")
        # Every stage line of the console once, in the order of its first appearance: the
        # inner group repeats the names of the outer one.
        self.assertEqual(report["app_system_stages"], list(GROUP_STARTUP_LINES + (SHUTDOWN_LINE,)))
        self.assertEqual(report["timestamped_log"], [])
        text = gate.format_report(report)
        self.assertIn("Simulator runtime gate: PASSED\n", text)
        self.assertIn("  exit        PASS  the process ended by itself: LauncherMain() returned 0 after steamApplication.Run() returned -1\n", text)
        self.assertIn("  run:\n      wait ended after 20s: the process ended (console exit status 0)\n      autostart args: -gl_dump_strings\n", text)
        self.assertIn("  app system stages:\n" + "".join("      " + line + "\n" for line in GROUP_STARTUP_LINES + (SHUTDOWN_LINE,)), text)
        self.assertIn("  timestamped log:\n      (none)\n", text)
        self.assertNotIn("fatal text:", text)
        # The content-free start: the seven stages of the outer group, four of the inner one,
        # the complaint about gameinfo.txt, and the one SHUTDOWN (the outer group's).
        order = report["order"]
        self.assertTrue(order["passed"])
        self.assertEqual(order["expected"], list(GROUP_STARTUP + GROUP_STARTUP[:4] + ("gameinfo.txt missing", "SHUTDOWN")))
        self.assertEqual(order["expected"], list(gate.GROUP_STARTUP + gate.GROUP_STARTUP[:4] + (gate.GAMEINFO_MISSING, gate.SHUTDOWN)))
        self.assertEqual([event["event"] for event in order["events"]], order["expected"])
        self.assertEqual(
            [event["line"] for event in order["events"]],
            [*GROUP_STARTUP_LINES, *(stage_line(name) for name in GROUP_STARTUP[:4]), GAMEINFO_LINES[0], SHUTDOWN_LINE],
        )
        self.assertIsNone(order["first_difference"])
        self.assertNotIn("device", order)
        self.assertIn(
            "  order       PASS  13 events in order: "
            + ", ".join([*GROUP_STARTUP, *GROUP_STARTUP[:4], "gameinfo.txt missing", "SHUTDOWN"])
            + "\n",
            text,
        )
        self.assertNotIn("      console:\n", text)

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
        # The start behind the call came back: only the boot stage fails.
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["boot"])
        for stage in ("bundle", "angle", "order", "terminal", "exit", "stability"):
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
        for stage in ("bundle", "angle", "order", "terminal", "stability"):
            self.assertTrue(report[stage]["passed"], stage)
        # The log names no end of the process, so the exit stage has nothing to read either.
        self.assertFalse(report["exit"]["passed"])
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["boot", "exit"])
        text = gate.format_report(report)
        self.assertIn("About to call execve() to re-exec", text)
        self.assertIn("MISSING/BAD re-exec skipped on iOS -> not found after the previous marker", [line.strip() for line in text.splitlines()])

    def test_missing_boot_marker_fails_the_boot_stage(self) -> None:
        boot = "\n".join(line for line in boot_text().splitlines() if line != "SetShaderAPI() returned") + "\n"
        report = evaluate(boot=boot)
        self.assertFalse(report["passed"])
        self.assertFalse(report["boot"]["passed"])
        self.assertEqual(failing_markers(report["boot"]), ["SetShaderAPI() returned"])
        # The start came back all the same: its end is read although one marker is gone.
        self.assertEqual(report["inputs"]["boot_run_lines"], len(BOOT_LINES) - 1 + len(EXIT_LINES))
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["boot"])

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
                # The console ends behind the renderer start: the order stage names the first
                # event the process never reached.
                self.assertFalse(report["order"]["passed"])
                self.assertEqual(report["order"]["first_difference"], {"position": 9, "expected": "CONNECTION", "found": None})
                self.assertIn("  order       FAIL  event 9: expected CONNECTION, found nothing more\n      console:\n", gate.format_report(report))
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
        for stage in ("bundle", "boot", "angle", "terminal", "exit"):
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
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["boot", "angle", "order", "terminal", "exit", "stability"])
        # The console holds no stage and no event of the start either.
        self.assertEqual(report["order"]["events"], [])
        self.assertEqual(report["order"]["first_difference"], {"position": 1, "expected": "CREATION", "found": None})
        # Nothing of a start exists: every boot marker is missing, the process never reached main().
        self.assertEqual(failing_markers(report["boot"]), [marker for marker, _ in gate.BOOT_MARKERS])
        self.assertEqual(report["inputs"]["boot_run_lines"], 0)
        self.assertEqual(report["exit"]["reason"], "steamApplication.Run() returned nothing (expected -1: the missing gameinfo.txt ends the run)")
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
        angle_section = text.split("\n  angle", 1)[1].split("\n  order", 1)[0]
        self.assertTrue(angle_section.endswith("      unattended start: NOT FOUND\n      the console holds no marker of the engine: the process never reached CSDLMgr::Init()"), angle_section)
        self.assertIn("  order       FAIL  event 1: expected CREATION, found nothing more\n      console:\n      (no AppSystem stage and no event of this start)\n", text)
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
        for profile in (gate.CONTENT_FREE, gate.LIFECYCLE):
            with self.subTest(profile=profile):
                report = gate.evaluate("", "", "", "", "", "", profile=profile)
                self.assertFalse(report["passed"])
                self.assertEqual(report["profile"], profile)
                self.assertEqual(report["stages"], list(gate.PROFILES[profile]))
                # Nothing collected means nothing crashed as far as the evidence goes.
                for stage in gate.PROFILES[profile]:
                    self.assertEqual(report[stage]["passed"], stage == "stability", stage)
                self.assertEqual(report["order"]["first_difference"], {"position": 1, "expected": "CREATION", "found": None})
                # Only the lifecycle profile asks for the device line.
                self.assertEqual("device" in report["order"], profile == gate.LIFECYCLE)
                self.assertIsNone(report["order"].get("device"))
                self.assertEqual(report["inputs"]["boot_run_lines"], 0)
                self.assertEqual(report["inputs"]["run_record_lines"], 0)
                self.assertEqual(report["exit"]["reason"], "run.txt does not say how the process ended")
                text = gate.format_report(report)
                self.assertIn("FAILED", text)
                self.assertIn("unattended start: NOT FOUND", text)
                self.assertIn("(none)", text)
                self.assertEqual(text.count("FAIL "), len(gate.PROFILES[profile]) - 1)
                self.assertEqual(text.count("PASS "), 1)
        report = gate.evaluate("", "", "", "", "", "")
        self.assertEqual(report["profile"], gate.CONTENT_FREE)
        self.assertIsNone(report["terminal"]["message"])
        self.assertIn("gameinfo.txt requirement NOT reached", gate.format_report(report))
        report = gate.evaluate("", "", "", "", "", "", profile=gate.LIFECYCLE)
        self.assertIsNone(report["gameinfo"]["base_dir"])
        self.assertIn("the engine did not report its base directory: filesystem BaseDir: NOT FOUND", gate.format_report(report))
        self.assertIn("run.txt does not say whether a gameinfo.txt was installed", gate.format_report(report))
        with self.assertRaises(ValueError):
            gate.evaluate("", "", "", "", "", "", profile="unknown")

    def test_main_writes_the_report_and_returns_the_result(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            files = {
                "build-version.txt": BUILD_VERSION,
                "boot_diag.log": boot_text(),
                "console.log": console_text(),
                "system.log": SYSTEM_LOG,
                "crash-reports.txt": "",
                "run.txt": RUN_RECORD,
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
                "--run-record", str(root / "run.txt"),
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
                self.assertEqual(report["inputs"]["run_record"], "read")
                self.assertEqual(report["profile"], gate.CONTENT_FREE)
                # An optional input that was not written is reported, not fatal.
                self.assertEqual(report["inputs"]["timestamped_log"], "not provided")
                gate.sys.argv = ["check_simulator_runtime.py", *common, "--timestamped-log", str(root / "timestamped.log")]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(gate.main(), 0)
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(report["inputs"]["timestamped_log"], "missing")
                self.assertEqual(report["timestamped_log"], [])
                (root / "timestamped.log").write_text(TIMESTAMPED_LOG, encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(gate.main(), 0)
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(report["inputs"]["timestamped_log"], "read")
                # -profile is not part of the content-free start: the lines are kept, not judged.
                self.assertEqual(report["timestamped_log"], list(TIMESTAMPED_LINES))
                self.assertTrue(report["passed"])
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
                (root / "run.txt").unlink()
                gate.sys.argv = ["check_simulator_runtime.py", *common]
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                    self.assertEqual(gate.main(), 2)
                self.assertEqual(
                    errors.getvalue().splitlines(),
                    [f"ERROR: required input is missing: {root / 'console.log'}", f"ERROR: required input is missing: {root / 'run.txt'}"],
                )
                # Exit 2 writes no report: the verdict of the last evaluation that ran (the one
                # with the crash report) stays where it was written.
                final = json.loads(output.read_text(encoding="utf-8"))
                self.assertFalse(final["passed"])
                self.assertEqual([stage for stage in final["stages"] if not final[stage]["passed"]], ["stability"])
                self.assertEqual(final["stability"]["crash_reports"], [{"path": "hl2_launcher.ips", "process": None, "exception": None, "termination": None, "code_signing_flags": None}])
            finally:
                gate.sys.argv = original_argv

    def test_main_judges_a_start_the_kernel_ended_at_exec(self) -> None:
        # Run 50319061312 left no boot_diag.log, nothing in the device log and one crash
        # report. That is a failed run (exit 1) and not evidence that was never collected
        # (exit 2): the gate step of the workflow then prints the verdict.
        self.assertEqual(gate.REQUIRED_INPUTS, ("build_version", "console", "system_log", "crash_reports", "run_record"))
        self.assertEqual(gate.OPTIONAL_INPUTS, ("boot_diag", "engine_log", "host_system_log", "signature_probe", "timestamped_log"))
        # Every input of evaluate() is either required or optional, and none is both.
        self.assertEqual(len(set(gate.REQUIRED_INPUTS + gate.OPTIONAL_INPUTS)), 10)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, text in {
                "build-version.txt": BUILD_VERSION,
                "console.txt": DENIED_CONSOLE,
                "system-log.txt": "getpwuid_r did not find a match for uid 501\n",
                "crash-reports.txt": CRASH_REPORT,
                "host-system-log.txt": HOST_LOG,
                "signature-probe.txt": PROBE,
                "run.txt": RUN_RECORD,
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
                    "--run-record", str(root / "run.txt"),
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
                self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["boot", "angle", "order", "terminal", "exit", "stability"])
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
                # A kill at exec leaves boot_diag.log absent and that is allowed; every other
                # required input the script did not leave behind is missing evidence.
                (root / "crash-reports.txt").unlink()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
                    self.assertEqual(gate.main(), 2)
                self.assertEqual(errors.getvalue().splitlines(), [f"ERROR: required input is missing: {root / 'crash-reports.txt'}"])
            finally:
                gate.sys.argv = original_argv


class SimulatorRuntimeExitStageTest(unittest.TestCase):
    """The exit stage of both profiles: the process ends by itself and boot_diag.log names the end."""

    def test_a_start_the_script_terminated_fails_the_exit_stage(self) -> None:
        for profile, report in ((gate.CONTENT_FREE, evaluate(run_record=TERMINATED_RECORD)), (gate.LIFECYCLE, lifecycle(run_record=TERMINATED_RECORD))):
            with self.subTest(profile=profile):
                self.assertFalse(report["passed"])
                self.assertFalse(report["exit"]["passed"])
                self.assertTrue(report["exit"]["terminated_by_script"])
                self.assertFalse(report["exit"]["ended_by_itself"])
                self.assertEqual(report["exit"]["reason"], "the script had to terminate the process: it did not end by itself")
                self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["exit"])
                self.assertIn("  exit        FAIL  the script had to terminate the process: it did not end by itself\n", gate.format_report(report))
        # Run 50378640944: the build without the exit patch, its record. The process was alive
        # after every marker, so nothing names an end and the stage fails on the record first.
        report = evaluate(boot="\n".join(BOOT_LINES) + "\n", run_record=TERMINATED_RECORD)
        self.assertEqual(report["exit"]["reason"], "the script had to terminate the process: it did not end by itself")
        self.assertIsNone(report["exit"]["run_return"])
        self.assertIsNone(report["exit"]["launcher_return"])
        self.assertEqual(report["run"]["wait"], WAIT_IDLE.strip())
        self.assertFalse(evaluate(boot="\n".join(BOOT_LINES) + "\n")["exit"]["passed"])

    def test_run_record_without_an_end_line_fails_the_exit_stage(self) -> None:
        record = "\n".join(line for line in RUN_RECORD.splitlines() if not line.startswith("the process ")) + "\n"
        self.assertNotEqual(record, RUN_RECORD)
        report = evaluate(run_record=record)
        self.assertEqual(report["exit"]["reason"], "run.txt does not say how the process ended")
        self.assertFalse(report["exit"]["passed"])
        self.assertFalse(report["passed"])
        self.assertEqual(gate.evaluate_exit(gate.CONTENT_FREE, boot_text(), "")["reason"], "run.txt does not say how the process ended")
        self.assertFalse(gate.evaluate_exit(gate.LIFECYCLE, lifecycle_boot_text(), "")["passed"])
        # Only the line of the script counts, not a line that carries its words.
        for line in ("x" + ENDED, ENDED + " x", "# " + ENDED, ENDED.upper()):
            with self.subTest(line=line):
                self.assertFalse(gate.evaluate_exit(gate.CONTENT_FREE, boot_text(), line + "\n")["ended_by_itself"])
        # The last word of the script about the end is the one read.
        both = ENDED + "\n" + TERMINATED + "\n"
        self.assertEqual(gate.evaluate_exit(gate.CONTENT_FREE, boot_text(), both)["reason"], "the script had to terminate the process: it did not end by itself")

    def test_content_free_exit_needs_the_returned_values(self) -> None:
        # The process ended, and boot_diag.log names no end the profile accepts. The stage
        # reads the lines in the order the start wrote them: the fatal paths, the return of
        # the run, the return of launchermain().
        for boot, reason in (
            ("\n".join(BOOT_LINES) + "\n", "steamApplication.Run() returned nothing (expected -1: the missing gameinfo.txt ends the run)"),
            ("\n".join(BOOT_LINES + ("steamApplication.Run() returned -1",)) + "\n", "the process ended without the return of launchermain(): boot_diag.log names no end"),
            ("\n".join(BOOT_LINES + ("steamApplication.Run() returned 0", LAUNCHER_RETURN_LINE)) + "\n", "steamApplication.Run() returned 0 (expected -1: the missing gameinfo.txt ends the run)"),
            ("\n".join(BOOT_LINES + ("steamApplication.Run() returned -1", "launchermain() returned 3 -- ending the process")) + "\n", "the process ended by itself: LauncherMain() returned 3 after steamApplication.Run() returned -1"),
        ):
            with self.subTest(last=boot.splitlines()[-1]):
                report = evaluate(boot=boot)
                self.assertEqual(report["exit"]["reason"], reason)
                self.assertEqual(report["exit"]["passed"], reason.startswith("the process ended by itself: "))
                self.assertEqual(report["passed"], report["exit"]["passed"])
                self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], [] if report["exit"]["passed"] else ["exit"])
        # The last return of a restart loop (LauncherMain() runs the group again behind
        # INIT_RESTART/RUN_RESTART) is the one read: every marker of the second pass is found.
        restarted = "\n".join(BOOT_LINES + (RUN_RETURN_LINE, *BOOT_LINES[9:], "steamApplication.Run() returned 0", "launchermain() returned 1 -- ending the process")) + "\n"
        report = evaluate(boot=restarted)
        self.assertTrue(report["boot"]["passed"])
        self.assertEqual((report["exit"]["run_return"], report["exit"]["launcher_return"]), (0, 1))
        self.assertEqual(report["exit"]["reason"], "steamApplication.Run() returned 0 (expected -1: the missing gameinfo.txt ends the run)")
        # A fatal error in the content-free start is another path than the missing gameinfo.txt.
        report = evaluate(boot="\n".join(BOOT_LINES + (SYS_ERROR_LINE,)) + "\n")
        self.assertFalse(report["exit"]["passed"])
        self.assertEqual(report["exit"]["reason"], "a fatal error ended the start: Sys_Error: " + CLIENT_ERROR)
        # The stage does not depend on the crash reports: that is the stability stage.
        self.assertTrue(evaluate(crash="x.ips\n")["exit"]["passed"])
        self.assertFalse(evaluate(crash="x.ips\n")["passed"])

    def test_lifecycle_exit_needs_the_error_of_the_missing_background_image(self) -> None:
        # Run 50409997806: Error() in CVideoMode_Common::SetupStartupGraphic() ended the process
        # behind the game window; the spew hook of the launcher wrote its kind in front of the
        # text (patch_ios_fatal_error_markers.py). That is the one end the profile accepts:
        # every other fatal error is the end of another path.
        report = lifecycle()
        self.assertTrue(report["exit"]["passed"], report["exit"]["reason"])
        self.assertEqual(report["exit"]["reason"], "the process ended by itself: " + ERROR_LINE)
        self.assertEqual(report["exit"]["fatal"], [{"kind": "Error() ends the process", "lines": [BACKGROUND_IMAGE]}])
        self.assertIsNone(report["exit"]["launcher_return"])
        self.assertIsNone(report["exit"]["run_return"])
        self.assertTrue(report["passed"])
        # The message names the material it looked for: a 4:3 screen gets another one.
        square = ERROR_LINE.replace("background01_widescreen.vtf", "background01.vtf")
        self.assertNotEqual(square, ERROR_LINE)
        self.assertTrue(lifecycle(boot="\n".join(BOOT_LINES + (square,)) + "\n")["exit"]["passed"])
        for line in (SYS_ERROR_LINE, "Sys_Exit: quit", "Error() ends the process: no -defaultgamedir or -game specified.", "Sys_Error: " + BACKGROUND_IMAGE):
            with self.subTest(line=line):
                report = lifecycle(boot="\n".join(BOOT_LINES + (line,)) + "\n")
                self.assertFalse(report["exit"]["passed"])
                kind, text = line.split(": ", 1)
                self.assertEqual(report["exit"]["fatal"], [{"kind": kind, "lines": [text]}])
                self.assertEqual(report["exit"]["reason"], f"a fatal error other than the missing background image ended the start: {kind}: {text}")
                # The console of the run is the one of the run: the order stage reads it, not boot_diag.log.
                self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["exit"])
        # A return of any value without that error is a start that stopped somewhere else: a
        # failed ModInit() makes RunListenServer() return RUN_OK and LauncherMain() return 0.
        for value in (0, -1, 1, 100):
            boot = "\n".join(BOOT_LINES + (f"steamApplication.Run() returned {value}", f"launchermain() returned {value} -- ending the process")) + "\n"
            with self.subTest(value=value):
                report = lifecycle(boot=boot)
                self.assertFalse(report["exit"]["passed"])
                self.assertFalse(report["passed"])
                self.assertEqual((report["exit"]["launcher_return"], report["exit"]["run_return"]), (value, value))
                reason = (
                    f"LauncherMain() returned {value} without the fatal error of the missing background image: the start ended somewhere else"
                    if value
                    else "LauncherMain() returned 0 without a fatal error: without game content the engine cannot have run and quit, so this is a start that gave up and was reported as a clean end"
                )
                self.assertEqual(report["exit"]["reason"], reason)
                self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["exit"])
        # The return of the run alone does not count, and neither does an end without a marker.
        for boot in ("\n".join(BOOT_LINES + (RUN_RETURN_LINE,)) + "\n", "\n".join(BOOT_LINES) + "\n"):
            with self.subTest(last=boot.splitlines()[-1]):
                report = lifecycle(boot=boot)
                self.assertFalse(report["exit"]["passed"])
                self.assertEqual(report["exit"]["reason"], "the process ended without a marker: neither a fatal Sys_Error/Sys_Exit/Error() nor a return from launchermain()")
        # The fatal error wins over the return value behind it.
        report = lifecycle(boot="\n".join(BOOT_LINES + (ERROR_LINE, LAUNCHER_RETURN_LINE)) + "\n")
        self.assertTrue(report["exit"]["passed"])
        self.assertEqual(report["exit"]["reason"], "the process ended by itself: " + ERROR_LINE)
        self.assertTrue(report["passed"])

    def test_fatal_text_keeps_the_lines_it_continues_on(self) -> None:
        block = {"kind": "Sys_Error", "lines": ["Engine Error", "second line of the error", "third line"]}
        boot = "\n".join(BOOT_LINES + ("Sys_Error: Engine Error", "second line of the error", "third line")) + "\n"
        self.assertEqual(gate.fatal_blocks(boot), [block])
        # The message ends at its empty line.
        self.assertEqual(gate.fatal_blocks(boot + "\nwritten behind the message\n"), [block])
        # The entry of the next start ends the block, and so does a return line.
        self.assertEqual(gate.fatal_blocks(boot + "--- main() entered, pid=77 ---\n"), [block])
        self.assertEqual(gate.fatal_blocks("\n".join(BOOT_LINES + ("Sys_Error: Engine Error", LAUNCHER_RETURN_LINE)) + "\n"), [{"kind": "Sys_Error", "lines": ["Engine Error"]}])
        # fatal_blocks() reads one start: evaluate() hands it the last entry of the file, so the
        # fatal error of an older start is not the end of the start under test.
        stale = lifecycle_boot_text() + "--- main() entered, pid=77 ---\n"
        self.assertEqual(gate.fatal_blocks(stale), [{"kind": "Error() ends the process", "lines": [BACKGROUND_IMAGE]}])
        report = lifecycle(boot=stale)
        self.assertEqual(report["exit"]["fatal"], [])
        self.assertFalse(report["exit"]["passed"])
        self.assertEqual(report["exit"]["reason"], "the process ended without a marker: neither a fatal Sys_Error/Sys_Exit/Error() nor a return from launchermain()")
        # Two entries without a dialog between them belong to one start (a re-exec): the fatal
        # line behind the second entry is read.
        reexec = "--- main() entered, pid=77 ---\n" + REEXEC_CALL_LINE + "\n--- main() entered, pid=78 ---\nSys_Error: first\n"
        self.assertEqual(gate.fatal_blocks(gate.last_run(reexec)), [{"kind": "Sys_Error", "lines": ["first"]}])
        self.assertEqual(evaluate(boot=reexec)["exit"]["reason"], "a fatal error ended the start: Sys_Error: first")
        # The line is not cut at the first colon, and a marker in the middle of a line is none.
        self.assertEqual(gate.fatal_blocks("Sys_Error: a: b\n"), [{"kind": "Sys_Error", "lines": ["a: b"]}])
        self.assertEqual(gate.fatal_blocks(" ##### Sys_Error: printed by the minidump branch\n"), [])
        # Several fatal lines: the first names the end, the report lists them all, and the
        # second is not read as a continuation of the first.
        report = lifecycle(boot="\n".join(BOOT_LINES + ("Sys_Exit: first end", "Sys_Error: second end")) + "\n")
        self.assertEqual(report["exit"]["fatal"], [{"kind": "Sys_Exit", "lines": ["first end"]}, {"kind": "Sys_Error", "lines": ["second end"]}])
        self.assertEqual(report["exit"]["reason"], "a fatal error other than the missing background image ended the start: Sys_Exit: first end")
        self.assertIn("  fatal text:\n      Sys_Exit: first end\n      Sys_Error: second end\n", gate.format_report(report))
        # At most FATAL_LINES lines of continuation, each cut to TEXT_LIMIT.
        nine = "\n".join("line %d" % index for index in range(1, 10))
        self.assertEqual(len(gate.fatal_blocks("Error() ends the process: start\n" + nine + "\n")[0]["lines"]), 1 + gate.FATAL_LINES)
        self.assertEqual(len(gate.fatal_blocks("Sys_Error: " + "x" * 500)[0]["lines"][0]), gate.TEXT_LIMIT)
        self.assertEqual(gate.fatal_blocks(""), [])

    def test_console_exit_status_is_reported_not_judged(self) -> None:
        stage = evaluate(run_record=RUN_RECORD.replace("console_exit_status=0\n", "console_exit_status=100\n"))["exit"]
        self.assertEqual(stage["console_exit_status"], 100)
        self.assertTrue(stage["passed"])
        for value in ("", "unknown", "exit status"):
            with self.subTest(value=value):
                record = RUN_RECORD.replace("console_exit_status=0\n", "console_exit_status=" + value + "\n")
                self.assertIsNone(evaluate(run_record=record)["exit"]["console_exit_status"])
        self.assertIsNone(evaluate(run_record="")["exit"]["console_exit_status"])
        # The status is read from the record alone, whatever else the record says; a negative
        # one (the number of a signal) is a number as well, and the last value is the one read.
        self.assertEqual(evaluate(run_record="console_exit_status=0")["exit"]["console_exit_status"], 0)
        self.assertEqual(evaluate(run_record="console_exit_status=-15\n")["exit"]["console_exit_status"], -15)
        self.assertEqual(evaluate(run_record=RUN_RECORD + "console_exit_status=100\n")["exit"]["console_exit_status"], 100)


def without(lines: tuple[str, ...], *unwanted: str) -> str:
    """The console of ``lines`` without the lines named; each of them is there exactly once."""
    kept = list(lines)
    for line in unwanted:
        assert kept.count(line) == 1, line
        kept.remove(line)
    return "\n".join(kept) + "\n"


def replaced(lines: tuple[str, ...], old: str, new: str) -> str:
    """The console of ``lines`` with the one line ``old`` replaced by ``new``."""
    assert lines.count(old) == 1, old
    return "\n".join(new if line == old else line for line in lines) + "\n"


def swapped(lines: tuple[str, ...], first: int, second: int) -> str:
    """The console of ``lines`` with the lines at ``first`` and ``second`` exchanged."""
    changed = list(lines)
    assert changed[first] != changed[second], (first, second)
    changed[first], changed[second] = changed[second], changed[first]
    return "\n".join(changed) + "\n"


# Indexes into the consoles of the stage lines other tests single out.
INNER_PREINIT = len(START_LINES) - 1  # PREINITIALIZATION of the inner group: the last line both starts share
INNER_CREATION = START_LINES.index("SDL video target is 'uikit'") - 1  # behind the seven stages of the outer group
LIFECYCLE_BASE_DIR = LIFECYCLE_CONSOLE_LINES.index(BASE_DIR_LINE)


class SimulatorRuntimeOrderStageTest(unittest.TestCase):
    """The order stage: the AppSystem stages and the lines between them, as the console holds them."""

    def test_the_expected_sequences_follow_the_transitions_of_the_group(self) -> None:
        self.assertEqual(
            gate.GROUP_STARTUP,
            ("CREATION", "CONNECTION", "CONNECTION complete", "PREINITIALIZATION", "PREINITIALIZATION complete", "INITIALIZATION", "INITIALIZATION complete"),
        )
        self.assertEqual(GROUP_STARTUP_LINES, tuple(stage_line(name) for name in gate.GROUP_STARTUP))
        for name in (*gate.GROUP_STARTUP, gate.SHUTDOWN):
            self.assertEqual(gate.APP_SYSTEM_STAGE_PATTERN.findall(stage_line(name)), [name])
        # The name is captured whole; the form of engine.log (the seconds in front) is the
        # same stage, and anything else that mentions a stage is not one.
        self.assertEqual(gate.APP_SYSTEM_STAGE_PATTERN.findall("[7.3885] " + SHUTDOWN_LINE), ["SHUTDOWN"])
        self.assertEqual(gate.APP_SYSTEM_STAGE_PATTERN.findall(SHUTDOWN_LINE + "[cssource] AppSystem stage=CREATION"), ["SHUTDOWN", "CREATION"])
        for line in ("[cssource] AppSystem stage=creation", "[cssource] AppSystemStages=CREATION", "AppSystem stage=CREATION", "[cssource] AppSystem stage="):
            self.assertIsNone(gate.APP_SYSTEM_STAGE_PATTERN.search(line), line)
        # Two groups: the outer one through its seven stages, the inner one from CREATION; the
        # names between its stages are what the report calls the lines.
        self.assertEqual(gate.EXPECTED_EVENTS[gate.CONTENT_FREE], gate.GROUP_STARTUP + gate.GROUP_STARTUP[:4] + (gate.GAMEINFO_MISSING, gate.SHUTDOWN))
        self.assertEqual(
            gate.EXPECTED_EVENTS[gate.LIFECYCLE],
            gate.GROUP_STARTUP + gate.GROUP_STARTUP[:4] + (gate.BASE_DIR,) + gate.GROUP_STARTUP[4:] + (gate.GAME_WINDOW, gate.BACKGROUND_IMAGE),
        )
        self.assertEqual(gate.EXPECTED_EVENTS[gate.LIFECYCLE][11:16], (gate.BASE_DIR, "PREINITIALIZATION complete", "INITIALIZATION", "INITIALIZATION complete", gate.GAME_WINDOW))
        self.assertEqual(sorted(gate.ORDER_EVENTS), sorted(gate.PROFILES))
        self.assertEqual([name for name, _ in gate.ORDER_EVENTS[gate.CONTENT_FREE]], [gate.GAMEINFO_MISSING])
        self.assertEqual([name for name, _ in gate.ORDER_EVENTS[gate.LIFECYCLE]], [gate.BASE_DIR, gate.GAME_WINDOW, gate.BACKGROUND_IMAGE])
        # What tells the events apart: the lines that print them, and no line that merely
        # resembles them.
        base, window, image = [pattern for _, pattern in gate.ORDER_EVENTS[gate.LIFECYCLE]]
        self.assertEqual(base.search(BASE_DIR_LINE).group(0), gate.BASE_DIR_MARKER)
        self.assertIsNone(base.search("filesystem BaseDirectory: /x"))
        self.assertEqual(window.search(GAME_WINDOW_LINE).group(0), "DIAG: CSDLMgr::CreateGameWindow(")
        self.assertIsNone(window.search("DIAG: CreateHiddenGameWindow(1280x720) entered"))
        self.assertIsNone(window.search("DIAG: CreateGameWindow - Start"))
        self.assertEqual(image.search(BACKGROUND_IMAGE).group(0), gate.BACKGROUND_IMAGE_TEXT)
        self.assertIsNone(image.search("Can't find background image"))
        (complaint,) = [pattern for _, pattern in gate.ORDER_EVENTS[gate.CONTENT_FREE]]
        self.assertEqual(complaint, gate.TERMINAL_PATTERN)
        self.assertEqual(complaint.search(GAMEINFO_LINES[0]).group(0), GAMEINFO_LINES[0])
        self.assertIsNone(complaint.search(GAMEINFO_LINES[1]))

    def test_order_events_lists_every_event_with_its_console_line(self) -> None:
        events = gate.order_events(gate.CONTENT_FREE, console_text())
        self.assertEqual([name for name, _ in events], list(gate.EXPECTED_EVENTS[gate.CONTENT_FREE]))
        self.assertEqual(
            [line for _, line in events],
            [*GROUP_STARTUP_LINES, *(stage_line(name) for name in GROUP_STARTUP[:4]), GAMEINFO_LINES[0], SHUTDOWN_LINE],
        )
        events = gate.order_events(gate.LIFECYCLE, lifecycle_console_text())
        self.assertEqual([name for name, _ in events], list(gate.EXPECTED_EVENTS[gate.LIFECYCLE]))
        self.assertEqual(
            [line for _, line in events][10:],
            [stage_line("PREINITIALIZATION"), BASE_DIR_LINE, stage_line("PREINITIALIZATION complete"), stage_line("INITIALIZATION"), stage_line("INITIALIZATION complete"), GAME_WINDOW_LINE, BACKGROUND_IMAGE],
        )
        self.assertEqual(gate.order_events(gate.CONTENT_FREE, ""), [])
        self.assertEqual(gate.order_events(gate.LIFECYCLE, "nothing of the engine\n"), [])
        # The device line and the second line of the warning name no event.
        self.assertEqual(gate.order_events(gate.LIFECYCLE, DEVICE_LINE + "\n"), [])
        self.assertEqual(gate.order_events(gate.CONTENT_FREE, GAMEINFO_LINES[1] + "\n"), [])
        # A line is kept whole, up to the line limit of the report.
        long = "x" * 250 + GAMEINFO_LINES[0]
        self.assertEqual(gate.order_events(gate.CONTENT_FREE, long + "\n"), [("gameinfo.txt missing", long[: gate.TEXT_LIMIT])])
        self.assertLess(gate.TEXT_LIMIT, len(long))

    def test_first_difference_names_the_place_the_sequences_part(self) -> None:
        self.assertIsNone(gate.first_difference((), []))
        self.assertIsNone(gate.first_difference(("a", "b"), ["a", "b"]))
        self.assertEqual(gate.first_difference(("a", "b"), ["a"]), {"position": 2, "expected": "b", "found": None})
        self.assertEqual(gate.first_difference(("a",), ["a", "c"]), {"position": 2, "expected": None, "found": "c"})
        self.assertEqual(gate.first_difference((), ["a"]), {"position": 1, "expected": None, "found": "a"})
        self.assertEqual(gate.first_difference(("a", "b"), ["a", "d", "b"]), {"position": 2, "expected": "b", "found": "d"})

    def test_stages_out_of_order_fail_at_the_first_difference(self) -> None:
        self.assertEqual(CONSOLE_LINES[INNER_PREINIT], stage_line("PREINITIALIZATION"))
        self.assertEqual(CONSOLE_LINES[INNER_PREINIT - 1], stage_line("CONNECTION complete"))
        # The inner group: CONNECTION complete and PREINITIALIZATION exchanged.
        console = swapped(CONSOLE_LINES, INNER_PREINIT, INNER_PREINIT - 1)
        report = evaluate(console=console)
        self.assertFalse(report["passed"])
        self.assertEqual(report["order"]["first_difference"], {"position": 10, "expected": "CONNECTION complete", "found": "PREINITIALIZATION"})
        # Every other stage reads its own evidence: the lines are all there.
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])
        text = gate.format_report(report)
        self.assertIn("  order       FAIL  event 10: expected CONNECTION complete, found PREINITIALIZATION\n", text)
        # The report lists the console lines of the events it found, in their order.
        self.assertIn("      console:\n" + "".join("      " + line + "\n" for _, line in gate.order_events(gate.CONTENT_FREE, console)), text)
        self.assertNotIn("      device:", text)
        # The lifecycle start: the base directory behind PREINITIALIZATION complete.
        report = lifecycle(console=swapped(LIFECYCLE_CONSOLE_LINES, LIFECYCLE_BASE_DIR, LIFECYCLE_BASE_DIR + 1))
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "filesystem BaseDir:", "found": "PREINITIALIZATION complete"})
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])
        # The device line is there all the same, and the report says so.
        self.assertEqual(report["order"]["device"], DEVICE_LINE)
        self.assertIn("      device: " + DEVICE_LINE + "\n", gate.format_report(report))

    def test_the_shutdown_line_is_judged(self) -> None:
        # The content-free start ends with the one SHUTDOWN, that of the outer group, behind
        # the complaint: without it, in front of it, or twice, the console shows another start.
        report = evaluate(console=without(CONSOLE_LINES, SHUTDOWN_LINE))
        self.assertEqual(report["order"]["first_difference"], {"position": 13, "expected": "SHUTDOWN", "found": None})
        report = evaluate(console=swapped(CONSOLE_LINES, -1, -3))
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "gameinfo.txt missing", "found": "SHUTDOWN"})
        report = evaluate(console=console_text() + SHUTDOWN_LINE + "\n")
        self.assertEqual(report["order"]["first_difference"], {"position": 14, "expected": None, "found": "SHUTDOWN"})
        for report in (evaluate(console=without(CONSOLE_LINES, SHUTDOWN_LINE)), evaluate(console=swapped(CONSOLE_LINES, -1, -3)), evaluate(console=console_text() + SHUTDOWN_LINE + "\n")):
            self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])
        # The lifecycle start: Error() ends the process inside the run, no group shuts down.
        report = lifecycle(console=lifecycle_console_text() + SHUTDOWN_LINE + "\n")
        self.assertEqual(report["order"]["first_difference"], {"position": 18, "expected": None, "found": "SHUTDOWN"})
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])

    def test_the_lifecycle_order_needs_the_game_window_and_the_error(self) -> None:
        report = lifecycle(console=without(LIFECYCLE_CONSOLE_LINES, GAME_WINDOW_LINE))
        self.assertEqual(report["order"]["first_difference"], {"position": 16, "expected": "CSDLMgr::CreateGameWindow", "found": "Can't find background image"})
        report = lifecycle(console=without(LIFECYCLE_CONSOLE_LINES, BACKGROUND_IMAGE))
        self.assertEqual(report["order"]["first_difference"], {"position": 17, "expected": "Can't find background image", "found": None})
        # Another fatal error of the engine: console and boot_diag.log tell the same start,
        # and both stages name what is missing.
        console = replaced(LIFECYCLE_CONSOLE_LINES, BACKGROUND_IMAGE, CLIENT_ERROR)
        report = lifecycle(console=console, boot="\n".join(BOOT_LINES + (SYS_ERROR_LINE,)) + "\n")
        self.assertEqual(report["order"]["first_difference"], {"position": 17, "expected": "Can't find background image", "found": None})
        self.assertEqual(report["exit"]["reason"], "a fatal error other than the missing background image ended the start: Sys_Error: " + CLIENT_ERROR)
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order", "exit"])
        self.assertIn("  order       FAIL  event 17: expected Can't find background image, found nothing more\n", gate.format_report(report))

    def test_the_lifecycle_order_needs_the_device_line_wherever_it_arrived(self) -> None:
        report = lifecycle(console=without(LIFECYCLE_CONSOLE_LINES, DEVICE_LINE))
        order = report["order"]
        self.assertEqual([event["event"] for event in order["events"]], order["expected"])
        self.assertIsNone(order["first_difference"])
        self.assertIsNone(order["device"])
        self.assertFalse(order["passed"])
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])
        self.assertIn("  order       FAIL  17 events in order: ", gate.format_report(report))
        self.assertIn("      device: IDirect3DDevice9::Create: BackBufWidth: NOT FOUND in the console\n", gate.format_report(report))
        # The device line is stdout: first, last, or written in front of a stderr line -- its
        # place among the events is not judged.
        for console in (
            DEVICE_LINE + "\n" + lifecycle_console_text(),
            lifecycle_console_text() + DEVICE_LINE + "\n",
            replaced(LIFECYCLE_CONSOLE_LINES, GAME_WINDOW_LINE, DEVICE_LINE + GAME_WINDOW_LINE),
        ):
            with self.subTest(first=console.splitlines()[0][:60]):
                order = lifecycle(console=console)["order"]
                self.assertTrue(order["passed"])
                self.assertTrue(order["device"].startswith(DEVICE_LINE))
                self.assertEqual([event["event"] for event in order["events"]], order["expected"])
        # Only the content-free profile does not ask for the device.
        self.assertNotIn("device", evaluate(console=console_text())["order"])

    def test_a_console_without_the_stage_lines_fails_from_the_first_event(self) -> None:
        silent = "\n".join(line for line in CONSOLE_LINES if not line.startswith("[cssource] AppSystem stage=")) + "\n"
        self.assertNotEqual(silent, console_text())
        self.assertEqual(gate.order_events(gate.CONTENT_FREE, silent), [("gameinfo.txt missing", GAMEINFO_LINES[0])])
        report = evaluate(console=silent)
        self.assertEqual(report["order"]["first_difference"], {"position": 1, "expected": "CREATION", "found": "gameinfo.txt missing"})
        # The renderer markers are all there: only the order stage fails.
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])
        # A stage the engine printed twice is listed twice.
        doubled = "\n".join([*CONSOLE_LINES[:INNER_PREINIT], CONSOLE_LINES[INNER_PREINIT], *CONSOLE_LINES[INNER_PREINIT:]]) + "\n"
        report = evaluate(console=doubled)
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "gameinfo.txt missing", "found": "PREINITIALIZATION"})

    def test_stdout_in_front_of_a_stage_line_and_other_line_endings_keep_the_order(self) -> None:
        # stdout and stderr share the console file: a printf() line may end up in front of a
        # stage line without a line break between them.
        self.assertEqual(CONSOLE_LINES[INNER_CREATION], stage_line("CREATION"))
        glued = list(CONSOLE_LINES)
        glued[INNER_CREATION] = "GL_VENDOR: Google Inc." + glued[INNER_CREATION]
        report = evaluate(console="\n".join(glued) + "\n")
        self.assertTrue(report["order"]["passed"])
        self.assertEqual(report["order"]["events"][7], {"event": "CREATION", "line": glued[INNER_CREATION]})
        # Two stages the engine printed into one line keep their order.
        merged = [*CONSOLE_LINES[: INNER_PREINIT - 1], CONSOLE_LINES[INNER_PREINIT - 1] + CONSOLE_LINES[INNER_PREINIT], *CONSOLE_LINES[INNER_PREINIT + 1 :]]
        report = evaluate(console="\n".join(merged) + "\n")
        self.assertTrue(report["order"]["passed"])
        # The form of engine.log: the seconds of the debug logger in front of the stage.
        self.assertTrue(evaluate(console=replaced(CONSOLE_LINES, SHUTDOWN_LINE, "[7.3902] " + SHUTDOWN_LINE))["order"]["passed"])
        # End of line as a device that writes \r\n leaves it.
        for profile, console in ((gate.CONTENT_FREE, console_text()), (gate.LIFECYCLE, lifecycle_console_text())):
            with self.subTest(profile=profile):
                self.assertTrue(gate.evaluate_order(profile, console.replace("\n", "\r\n"))["passed"])

    def test_events_may_not_move_to_another_stage(self) -> None:
        # The complaint in front of PREINITIALIZATION of the inner group.
        report = evaluate(console=swapped(CONSOLE_LINES, INNER_PREINIT, INNER_PREINIT + 1))
        self.assertEqual(report["order"]["first_difference"], {"position": 11, "expected": "PREINITIALIZATION", "found": "gameinfo.txt missing"})
        # The second line of the warning alone is no event.
        report = evaluate(console=without(CONSOLE_LINES, GAMEINFO_LINES[0]))
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "gameinfo.txt missing", "found": "SHUTDOWN"})
        self.assertFalse(report["terminal"]["passed"])
        # The other message of a missing gameinfo.txt is the same event.
        self.assertTrue(evaluate(console=replaced(CONSOLE_LINES, GAMEINFO_LINES[0], "/Documents/hl2/gameinfo.txt is missing."))["order"]["passed"])
        # The lifecycle start: the base directory behind INITIALIZATION complete ...
        report = lifecycle(console=swapped(LIFECYCLE_CONSOLE_LINES, LIFECYCLE_BASE_DIR, LIFECYCLE_BASE_DIR + 3))
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "filesystem BaseDir:", "found": "PREINITIALIZATION complete"})
        # ... or reported twice.
        report = lifecycle(console=lifecycle_console_text() + BASE_DIR_LINE + "\n")
        self.assertEqual(report["order"]["first_difference"], {"position": 18, "expected": None, "found": "filesystem BaseDir:"})

    def test_the_order_stage_reads_the_console_alone(self) -> None:
        # The base directory in engine.log only satisfies the gameinfo stage.
        report = lifecycle(console=without(LIFECYCLE_CONSOLE_LINES, BASE_DIR_LINE), engine_log=BASE_DIR_LINE + "\n")
        self.assertTrue(report["gameinfo"]["passed"])
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])
        # The next event the console holds stands where the line should be.
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "filesystem BaseDir:", "found": "PREINITIALIZATION complete"})
        # Stage lines of engine.log, in any order, take no part.
        report = evaluate(engine_log="\n".join("[7.3885] " + line for line in reversed(GROUP_STARTUP_LINES)) + "\n")
        self.assertTrue(report["order"]["passed"])
        self.assertEqual(report["order"]["events"][0]["line"], GROUP_STARTUP_LINES[0])

    def test_a_console_that_ends_early_fails_at_the_first_event_it_lacks(self) -> None:
        window = LIFECYCLE_CONSOLE_LINES.index(GAME_WINDOW_LINE)
        report = lifecycle(console="\n".join(LIFECYCLE_CONSOLE_LINES[:window]) + "\n")
        self.assertEqual(report["order"]["first_difference"], {"position": 16, "expected": "CSDLMgr::CreateGameWindow", "found": None})
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])
        # The evidence of one start judged with the profile of the other: the console shows
        # another start, and the end is not the one the profile expects.
        report = lifecycle(boot=boot_text(), console=console_text(), run_record=RUN_RECORD)
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order", "gameinfo", "exit"])
        # The complaint is no event of this profile; the SHUTDOWN behind it is the next one.
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "filesystem BaseDir:", "found": "SHUTDOWN"})
        self.assertIsNone(report["gameinfo"]["base_dir"])
        self.assertEqual(report["exit"]["launcher_return"], 0)
        report = evaluate(boot=lifecycle_boot_text(), console=lifecycle_console_text(), run_record=LIFECYCLE_RECORD)
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order", "terminal", "exit"])
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "gameinfo.txt missing", "found": "PREINITIALIZATION complete"})
        self.assertIsNone(report["terminal"]["message"])
        self.assertEqual(report["exit"]["fatal"], [{"kind": "Error() ends the process", "lines": [BACKGROUND_IMAGE]}])


class SimulatorRuntimeLifecycleProfileTest(unittest.TestCase):
    def test_synthetic_lifecycle_evidence_matches_the_profile(self) -> None:
        self.assertEqual(
            gate.PROFILES,
            {
                gate.CONTENT_FREE: ("bundle", "boot", "angle", "order", "terminal", "exit", "stability"),
                gate.LIFECYCLE: ("bundle", "boot", "angle", "order", "gameinfo", "exit", "stability"),
            },
        )
        # Both consoles are the start of run 50409997806 up to PREINITIALIZATION of the inner
        # group (START_LINES, each behind its own unattended start); the lifecycle start goes
        # on behind the gameinfo.txt of the fixture, without the complaint.
        self.assertEqual(CONSOLE_LINES[: len(START_LINES)], START_LINES)
        self.assertEqual(LIFECYCLE_CONSOLE_LINES[1 : 1 + len(START_LINES) - 1], START_LINES[1:])
        self.assertNotIn("gameinfo.txt", lifecycle_console_text())
        self.assertEqual(lifecycle_console_text().count(gate.BASE_DIR_MARKER), 1)
        self.assertNotIn(gate.BASE_DIR_MARKER, console_text())
        self.assertEqual(lifecycle_console_text().count(GAME_WINDOW_LINE), 1)
        self.assertNotIn(GAME_WINDOW_LINE, console_text())
        self.assertEqual(lifecycle_console_text().count(gate.DEVICE_MARKER), 1)
        self.assertNotIn(gate.DEVICE_MARKER, console_text())
        # The end of the lifecycle start is in boot_diag.log as the spew hook wrote it.
        self.assertEqual(lifecycle_boot_text().splitlines()[-len(BOOT_LINES) - 1 :], [*BOOT_LINES, ERROR_LINE])
        self.assertNotIn(gate.MAIN_ENTRY, lifecycle_boot_text()[len(gate.MAIN_ENTRY):])
        self.assertEqual(LIFECYCLE_RECORD.count("gameinfo_fixture "), 1)
        self.assertEqual(gate.FATAL_MARKERS, ("Sys_Error: ", "Sys_Exit: ", "Error() ends the process: "))
        self.assertEqual(gate.LAUNCHER_FATAL, "Error() ends the process")
        self.assertTrue(ERROR_LINE.startswith(gate.FATAL_MARKERS[-1]))
        self.assertTrue(BACKGROUND_IMAGE.startswith(gate.BACKGROUND_IMAGE_TEXT))
        for marker in gate.FATAL_MARKERS:
            self.assertNotIn(marker, boot_text())

    def test_lifecycle_run_that_ended_at_the_background_image_passes(self) -> None:
        report = lifecycle(timestamped_log=TIMESTAMPED_LOG)
        self.assertTrue(report["passed"])
        self.assertEqual(report["profile"], gate.LIFECYCLE)
        self.assertEqual(report["stages"], ["bundle", "boot", "angle", "order", "gameinfo", "exit", "stability"])
        for stage in report["stages"]:
            self.assertTrue(report[stage]["passed"], stage)
        self.assertNotIn("terminal", report)
        fixture = f"gameinfo_fixture installed hl2/gameinfo.txt sha256={GAMEINFO_SHA256}"
        self.assertEqual(report["gameinfo"], {"base_dir": BASE_DIR_LINE[len(gate.BASE_DIR_MARKER):], "message": None, "fixture": fixture, "passed": True})
        self.assertEqual(report["exit"]["reason"], "the process ended by itself: " + ERROR_LINE)
        self.assertEqual(report["exit"]["fatal"], [{"kind": "Error() ends the process", "lines": [BACKGROUND_IMAGE]}])
        self.assertIsNone(report["exit"]["launcher_return"])
        self.assertIsNone(report["exit"]["run_return"])
        # Every stage line once: no SHUTDOWN, Error() ended the process inside the run.
        self.assertEqual(report["app_system_stages"], list(GROUP_STARTUP_LINES))
        self.assertEqual(report["timestamped_log"], list(TIMESTAMPED_LINES))
        self.assertEqual(report["run"]["autostart_args"], "-gl_dump_strings -nomessagebox -nominidumps -profile")
        self.assertEqual(report["run"]["wait"], "wait ended after 75s: the process ended")
        # The order the pinned sources prescribe: the base directory is reported behind
        # PREINITIALIZATION of the inner group, the game window and the Error() behind its
        # seven stages; the device line (stdout) has to be there, wherever it arrived.
        order = report["order"]
        self.assertEqual(order["expected"], list(gate.GROUP_STARTUP + gate.GROUP_STARTUP[:4] + (gate.BASE_DIR,) + gate.GROUP_STARTUP[4:] + (gate.GAME_WINDOW, gate.BACKGROUND_IMAGE)))
        self.assertEqual([event["event"] for event in order["events"]], order["expected"])
        self.assertEqual(
            [event["line"] for event in order["events"][10:]],
            [stage_line("PREINITIALIZATION"), BASE_DIR_LINE, stage_line("PREINITIALIZATION complete"), stage_line("INITIALIZATION"), stage_line("INITIALIZATION complete"), GAME_WINDOW_LINE, BACKGROUND_IMAGE],
        )
        self.assertIsNone(order["first_difference"])
        self.assertEqual(order["device"], DEVICE_LINE)
        # The renderer stage is the one of the content-free profile -- the same start -- behind
        # the unattended line of its own run.
        self.assertEqual(report["angle"]["markers"], evaluate()["angle"]["markers"])
        self.assertEqual(report["angle"]["unattended_start"], LIFECYCLE_UNATTENDED_LINE)
        self.assertEqual(report["boot"]["markers"], evaluate()["boot"]["markers"])
        text = gate.format_report(report)
        self.assertIn("Simulator runtime gate: PASSED\n", text)
        self.assertIn(f"  gameinfo    PASS  {BASE_DIR_LINE}\n      fixture: {fixture}\n", text)
        self.assertIn("  exit        PASS  the process ended by itself: " + ERROR_LINE + "\n", text)
        self.assertIn("  fatal text:\n      " + ERROR_LINE + "\n", text)
        self.assertIn("  app system stages:\n" + "".join("      " + line + "\n" for line in GROUP_STARTUP_LINES), text)
        self.assertIn("  timestamped log:\n" + "".join("      " + line + "\n" for line in TIMESTAMPED_LINES), text)
        self.assertIn("  order       PASS  17 events in order: " + ", ".join(order["expected"]) + "\n      device: " + DEVICE_LINE + "\n", text)
        self.assertNotIn("gameinfo.txt requirement", text)
        self.assertNotIn("      console:\n", text)
        # Without -profile there is no timestamped.log: reported as none, not judged.
        self.assertEqual(lifecycle()["timestamped_log"], [])

    def test_gameinfo_stage_needs_the_base_directory_and_no_missing_gameinfo_message(self) -> None:
        # No "filesystem BaseDir:" anywhere: the engine never got to load the search paths, and
        # the console ends at PREINITIALIZATION of the inner group.
        console = "\n".join(START_LINES) + "\n"
        self.assertNotIn(gate.BASE_DIR_MARKER, console)
        report = lifecycle(console=console)
        self.assertFalse(report["gameinfo"]["passed"])
        self.assertIsNone(report["gameinfo"]["base_dir"])
        self.assertIsNone(report["gameinfo"]["message"])
        self.assertFalse(report["passed"])
        for stage in ("bundle", "boot", "angle", "exit", "stability"):
            self.assertTrue(report[stage]["passed"], stage)
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order", "gameinfo"])
        self.assertIn("  gameinfo    FAIL  the engine did not report its base directory: filesystem BaseDir: NOT FOUND", gate.format_report(report))
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "filesystem BaseDir:", "found": None})
        # The line goes through the spew hook as well, so it may have reached engine.log only.
        report = lifecycle(console=console, engine_log=BASE_DIR_LINE + "\n")
        self.assertTrue(report["gameinfo"]["passed"])
        self.assertEqual(report["gameinfo"]["base_dir"], BASE_DIR_LINE[len(gate.BASE_DIR_MARKER):])
        # The order stage reads the console alone: the start it shows is not the expected one.
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order"])
        self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "filesystem BaseDir:", "found": None})
        # The complaint of the content-free start means the fixture was not found. The report
        # carries the part of the line the pattern matched: the message without its path.
        for line, message in (
            ("Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.", "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'."),
            ("/Documents/hl2/gameinfo.txt is missing.", "gameinfo.txt is missing."),
        ):
            with self.subTest(line=line):
                report = lifecycle(console=lifecycle_console_text() + line + "\n")
                self.assertFalse(report["gameinfo"]["passed"])
                self.assertEqual(report["gameinfo"]["message"], message)
                self.assertEqual(report["gameinfo"]["base_dir"], BASE_DIR_LINE[len(gate.BASE_DIR_MARKER):])
                self.assertEqual(report["gameinfo"]["fixture"], f"gameinfo_fixture installed hl2/gameinfo.txt sha256={GAMEINFO_SHA256}")
                self.assertIn("; " + message + "\n", gate.format_report(report))
                # The gameinfo stage names the complaint; for the order stage of the lifecycle
                # profile it is no event: the start it shows is the expected one all the same.
                self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["gameinfo"])
                self.assertIsNone(report["order"]["first_difference"])
        report = lifecycle(engine_log="Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.\n")
        self.assertFalse(report["gameinfo"]["passed"])
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["gameinfo"])
        # A line that merely mentions gameinfo.txt is not the complaint.
        report = lifecycle(console=lifecycle_console_text() + "Loading gameinfo.txt from hl2\n")
        self.assertTrue(report["gameinfo"]["passed"])
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], [])
        # The record of the fixture is information: the stage judges the engine, not the record.
        self.assertIsNone(lifecycle(run_record=RUN_RECORD)["gameinfo"]["fixture"])
        self.assertTrue(lifecycle(run_record=RUN_RECORD)["gameinfo"]["passed"])
        not_installed = "gameinfo_fixture not installed: Documents directory not present before the start"
        report = lifecycle(run_record=RUN_RECORD + not_installed + "\n")
        self.assertEqual(report["gameinfo"]["fixture"], not_installed)
        self.assertIn("      fixture: " + not_installed + "\n", gate.format_report(report))
        self.assertIn("      fixture: run.txt does not say whether a gameinfo.txt was installed\n", gate.format_report(lifecycle(run_record=RUN_RECORD)))

    def test_lifecycle_boot_and_renderer_defects_fail_their_stages(self) -> None:
        # The defects of the content-free profile fail the same stages here.
        report = lifecycle(boot=lifecycle_boot_text().replace("SetShaderAPI() returned\n", ""))
        self.assertFalse(report["boot"]["passed"])
        self.assertEqual(failing_markers(report["boot"]), ["SetShaderAPI() returned"])
        self.assertTrue(report["gameinfo"]["passed"])
        self.assertTrue(report["exit"]["passed"])
        report = lifecycle(console=lifecycle_console_text().replace("DIAG: SDL_GL_SwapWindow #2 returned\n", ""))
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["angle"])
        report = lifecycle(build_version=BUILD_VERSION.replace("platform IOSSIMULATOR", "platform IOS"))
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["bundle"])
        report = lifecycle(crash="hl2_launcher.ips\n")
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["stability"])
        # The unattended start is recorded in the console: the device log adds nothing here.
        report = lifecycle(system_log="")
        self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], [])
        self.assertIn(gate.UNATTENDED_MARKER, lifecycle_console_text())

    def test_main_evaluates_the_lifecycle_profile(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, text in {
                "build-version.txt": BUILD_VERSION,
                "boot_diag.log": lifecycle_boot_text(),
                "console.txt": lifecycle_console_text(),
                "system-log.txt": SYSTEM_LOG,
                "crash-reports.txt": "",
                "run.txt": LIFECYCLE_RECORD,
                "timestamped.log": TIMESTAMPED_LOG,
            }.items():
                (root / name).write_text(text, encoding="utf-8")
            output = root / "gate" / "report.json"
            arguments = ["check_simulator_runtime.py"]
            for option, name in (
                ("--build-version", "build-version.txt"),
                ("--boot-diag", "boot_diag.log"),
                ("--console", "console.txt"),
                ("--system-log", "system-log.txt"),
                ("--crash-reports", "crash-reports.txt"),
                ("--run-record", "run.txt"),
                ("--timestamped-log", "timestamped.log"),
                ("--output", str(output)),
            ):
                arguments += [option, str(root / name)]
            original_argv = gate.sys.argv
            try:
                gate.sys.argv = [*arguments[:1], "--profile", "lifecycle", *arguments[1:]]
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    self.assertEqual(gate.main(), 0)
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(report["profile"], gate.LIFECYCLE)
                self.assertTrue(report["passed"])
                self.assertEqual(report["inputs"]["timestamped_log"], "read")
                self.assertEqual(report["inputs"]["engine_log"], "not provided")
                self.assertIn("  gameinfo    PASS  " + BASE_DIR_LINE + "\n", printed.getvalue())
                self.assertIn("  order       PASS  17 events in order: ", printed.getvalue())
                # The same evidence judged as content-free (the default profile): the
                # gameinfo.txt requirement was not reported, the console shows another start
                # and a fatal error is not the end that profile expects.
                gate.sys.argv = [*arguments[:1], *arguments[1:]]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(gate.main(), 1)
                report = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(report["profile"], gate.CONTENT_FREE)
                self.assertFalse(report["terminal"]["passed"])
                self.assertFalse(report["exit"]["passed"])
                self.assertFalse(report["order"]["passed"])
                self.assertEqual(report["order"]["first_difference"], {"position": 12, "expected": "gameinfo.txt missing", "found": "PREINITIALIZATION complete"})
                self.assertEqual([stage for stage in report["stages"] if not report[stage]["passed"]], ["order", "terminal", "exit"])
                # --profile is a choice.
                gate.sys.argv = [*arguments[:1], "--profile", "other", *arguments[1:]]
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
                    gate.main()
                self.assertEqual(stopped.exception.code, 2)
            finally:
                gate.sys.argv = original_argv


if __name__ == "__main__":
    unittest.main()
