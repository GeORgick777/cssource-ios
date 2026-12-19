#!/usr/bin/env python3
"""Evaluate the Simulator runtime gates of the pinned iOS engine from collected evidence.

The renderer workflow builds the engine a second time for the iOS Simulator
(``simulator-runtime`` job), starts it there without the launch alert and copies everything a
run produced into an evidence directory (``simulator_runtime.sh``). This script reads those
files and decides whether the run passed; it never runs the engine itself. No run has game
content, so the gates check what the engine must do *before* it needs any. Every marker comes
from the pinned sources, from the project transformations (``patch_ios_angle_bundle_load.py``,
``patch_ios_skip_reexec.py``, ``patch_ios_exit_after_launcher.py``,
``patch_ios_fatal_error_markers.py``, ``patch_ios_unattended.py``, ``apply_phase3_patches.py``)
or from the run record of the lifecycle script.

Two profiles, one per start of the job (``--profile``). Both starts were recorded in run
50409997806: its consoles show how each start ended, and the order the ``order`` stage
requires is the one the pinned sources prescribe (``test_ios_unattended.py`` ties it to them).

``content-free``  the start of runs 50378640944 and 50409997806: the engine gets no
                  gameinfo.txt, so the start ends at its first game content requirement and
                  returns through LauncherMain().
    bundle        hl2_launcher was built for the iOS Simulator platform.
    boot          launcher_main/main.cpp and launcher/launcher.cpp wrote the
                  Documents/boot_diag.log markers of the last start up to ``DebugLogger
                  initialized``: the launcher stub stayed in its own process (no re-exec),
                  started unattended, liblauncher.dylib loaded, every AppSystem dylib of
                  CSourceAppSystemGroup::Create() loaded and SetShaderAPI() returned.
    angle         CSDLMgr::Init() loaded both embedded ANGLE frameworks, created the hidden
                  1280x720 window, the EGL display, context and window surface on the Metal
                  layer, resolved the GL entry points and returned from its three
                  eglSwapBuffers calls (SDL_GL_SwapWindow is a macro there).
    order        the console holds the AppSystem stages in this order: the outer group
                 (CSteamApplication) through all seven, CSourceAppSystemGroup through
                 CREATION, CONNECTION and PREINITIALIZATION, the missing gameinfo.txt that
                 PreInit() reports there, and one SHUTDOWN behind it. It is the outer
                 group's: CAppSystemGroup::Run() returns without OnShutdown() when the
                 startup of a group fails.
    terminal      PreInit() reached its first game content requirement (gameinfo.txt).
    exit          the process ended by itself, and boot_diag.log names the end: the run
                  returned -1 and the stub ended the process with the return value of
                  launchermain().
    stability     no crash report was written for the process.

``lifecycle``    the start with a gameinfo.txt of this project (``GAMEINFO_FILE`` of the
                  lifecycle script, no game data), so PreInit() gets past that requirement
                  and the start goes on until the engine itself ends the process. As of run
                  50409997806 that end is behind the game window.
    bundle, boot, angle, stability   as above.
    order        both groups through all seven stages, with ``filesystem BaseDir:`` between
                 PREINITIALIZATION and PREINITIALIZATION complete (CEngineAPI::
                 SetStartupInfo() loads the search paths at the end of PreInit()); behind
                 INITIALIZATION complete Main() took the engine to ``DIAG:
                 CSDLMgr::CreateGameWindow(`` and to the fatal ``Can't find background
                 image``, the first Valve content requirement behind the device. No
                 SHUTDOWN: Error() ends the process inside Main(). ``IDirect3DDevice9::
                 Create:`` must be in the console as well; it is a printf() line, so its
                 place is not judged.
    gameinfo      the engine accepted the fixture: it reported its base directory
                  (``filesystem BaseDir:``) and did not report a missing gameinfo.txt.
    exit          the process ended by itself, and boot_diag.log names that end:
                  ``Error() ends the process: Can't find background image ...``. Any other
                  end fails the stage: another fatal error, or a return of launchermain()
                  (LauncherMain() returning 0 is a start that gave up without a fatal
                  error: a failed ModInit() returns RUN_OK).

A process the host kernel kills at exec (run 50319061312: ``SIGKILL (Code Signature
Invalid)`` before dyld ran) writes no boot_diag.log and nothing to the log of the device.
That is a failed boot and a crash report, not a missing input: the boot stage fails, the
stability stage names the exception, the termination and the code signing flags of the
report, and the report repeats what the host kernel and amfid printed around it
(``host-system-log.txt``) and which ad-hoc signature forms the probe of the lifecycle script
started in.

Only lines written to stderr are checked in order. After LauncherMain() installs its spew
hook (``LauncherDefaultSpewFunc()``), every Msg(), Warning() and Error() is written to stderr
unbuffered, so the console keeps their order. stdout carries printf() and everything the
default spew function printed before the hook, and when both streams share one redirected
file stdout may arrive late. Lines such as ``SDL version:`` and the ``GL_*`` strings of
``-gl_dump_strings`` are therefore kept as information only, and ``IDirect3DDevice9::Create:``
is looked for without a place.

The exit status is 0 only when every stage of the profile passed, 1 when a stage failed and
2 when the lifecycle script left no evidence of a start at all (no run record, no console, no
build version, no crash report list). ``--output`` receives the full report as JSON.
``ci/phase3-ios/test_check_simulator_runtime.py`` covers the evaluation with synthetic logs.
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
# launcher_main/main.cpp after patch_ios_skip_reexec.py; the pinned file calls execve() here.
SKIP_REEXEC = "re-exec skipped on iOS"

# Markers the pinned sources write through BootDiag()/BOOTDIAG2() into
# Documents/boot_diag.log, in the order main.cpp and launcher.cpp emit them. The second
# element names the value that follows the marker on the same line; "pointer" means it must not
# be null.
BOOT_MARKERS: tuple[tuple[str, str | None], ...] = (
    (MAIN_ENTRY, None),
    (SKIP_REEXEC, None),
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
# boot_diag.log lines that mean the run stopped early, wherever they appear. The first one
# belongs to the pinned launcher stub, which re-execs itself before it prepares the
# environment of the engine; run 50354278638 ended there (see patch_ios_skip_reexec.py).
BOOT_FAILURES = (
    "About to call execve() to re-exec",
    "Failed to load the launcher",
    "Failed to resolve LauncherMain entry point",
    "AddSystems() returned false",
)
# Lines behind the boot markers that say how the start ended. The first two carry the return
# value of the run and of launchermain() (patch_ios_exit_after_launcher.py); the last three are
# the fatal paths (patch_ios_fatal_error_markers.py): Sys_Error_Internal() writes the first
# two, the spew hook of the launcher the third.
RUN_RETURN = "steamApplication.Run() returned "
LAUNCHER_RETURN = "launchermain() returned "
LAUNCHER_END = " -- ending the process"
FATAL_MARKERS = ("Sys_Error: ", "Sys_Exit: ", "Error() ends the process: ")
# The kind fatal_blocks() gives the third: the spew hook of the launcher behind Error().
LAUNCHER_FATAL = "Error() ends the process"

# simulator_runtime.sh records how the wait for the process ended; only one of the two can
# be there.
ENDED_LINE = "the process had ended before simctl terminate"
TERMINATED_LINE = "the process was still running: terminating it"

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
# FileSystem_LoadSearchPaths() (public/filesystem_init.cpp) prints this through Msg() once the
# gameinfo.txt was read and the search paths are about to be loaded: the base directory of the
# engine follows.
BASE_DIR_MARKER = "filesystem BaseDir: "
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
# The startup stages of every AppSystem group the engine runs, as apply_phase3_patches.py
# prints them through Msg() at the transitions of CAppSystemGroup::OnStartup() and
# OnShutdown() (appframework/AppSystemGroup.cpp); the name of the stage is captured.
APP_SYSTEM_STAGE_PATTERN = re.compile(r"\[cssource\] AppSystem stage=([A-Z]+(?: complete)?)")
GROUP_STARTUP = (
    "CREATION",
    "CONNECTION",
    "CONNECTION complete",
    "PREINITIALIZATION",
    "PREINITIALIZATION complete",
    "INITIALIZATION",
    "INITIALIZATION complete",
)
SHUTDOWN = "SHUTDOWN"
# GLMDebugPrintf() of the shader API (togles/linuxwin/dxabstract.cpp through vprintf() of
# togles/linuxwin/glmgr.cpp) reports the device: proof that IDirect3DDevice9::Create() ran
# behind the game window. It goes to stdout, so only its presence is required.
DEVICE_MARKER = "IDirect3DDevice9::Create: BackBufWidth: "
# The text of the fatal error that ended the lifecycle start of run 50409997806: the first
# Valve content requirement behind the device.
BACKGROUND_IMAGE_TEXT = "Can't find background image '"
CONTENT_FREE = "content-free"
LIFECYCLE = "lifecycle"
# Lines the two starts wrote to stderr between the stages, by the name the report gives them
# and by what tells them apart. They go through the spew hook as the stage lines do, so the
# console keeps their place among the stages.
GAMEINFO_MISSING = "gameinfo.txt missing"  # Warning() of SetupFileSystemError() (public/filesystem_init.cpp)
BASE_DIR = "filesystem BaseDir:"  # Msg() of FileSystem_LoadSearchPaths() (public/filesystem_init.cpp)
GAME_WINDOW = "CSDLMgr::CreateGameWindow"  # Msg() of CSDLMgr::CreateGameWindow() (appframework/sdlmgr.cpp)
BACKGROUND_IMAGE = "Can't find background image"  # Error() of CVideoMode_Common::SetupStartupGraphic() (engine/sys_getmodes.cpp)
ORDER_EVENTS: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
    CONTENT_FREE: ((GAMEINFO_MISSING, TERMINAL_PATTERN),),
    LIFECYCLE: (
        (BASE_DIR, re.compile(re.escape(BASE_DIR_MARKER))),
        (GAME_WINDOW, re.compile(r"DIAG: CSDLMgr::CreateGameWindow\(")),
        (BACKGROUND_IMAGE, re.compile(re.escape(BACKGROUND_IMAGE_TEXT))),
    ),
}
# What the console must show, in this order. LauncherMain() runs CSteamApplication, whose
# Main() runs CSourceAppSystemGroup (launcher/launcher.cpp, appframework/posixapp.cpp).
EXPECTED_EVENTS: dict[str, tuple[str, ...]] = {
    # PreInit() of the inner group fails at gameinfo.txt: its Run() returns -1 without
    # OnShutdown(), and the one SHUTDOWN is the outer group's.
    CONTENT_FREE: GROUP_STARTUP + GROUP_STARTUP[:4] + (GAMEINFO_MISSING, SHUTDOWN),
    # SetStartupInfo() at the end of the inner PreInit() loads the search paths; behind the
    # seven stages of both groups Main() runs the engine to the game window, where SetMode()
    # ends the process in Error(): no SHUTDOWN follows.
    LIFECYCLE: GROUP_STARTUP + GROUP_STARTUP[:4] + (BASE_DIR,) + GROUP_STARTUP[4:] + (GAME_WINDOW, BACKGROUND_IMAGE),
}
PROFILES: dict[str, tuple[str, ...]] = {
    CONTENT_FREE: ("bundle", "boot", "angle", "order", "terminal", "exit", "stability"),
    LIFECYCLE: ("bundle", "boot", "angle", "order", "gameinfo", "exit", "stability"),
}
# Written by simulator_runtime.sh whenever it reached the start of the application.
REQUIRED_INPUTS = ("build_version", "console", "system_log", "crash_reports", "run_record")
# May be absent. boot_diag.log and engine.log exist only when the process got that far (no
# boot_diag.log fails the boot stage); timestamped.log only behind -profile; the host log and
# the probe exist when the host kept a log store and the probe could be built.
OPTIONAL_INPUTS = ("boot_diag", "engine_log", "host_system_log", "signature_probe", "timestamped_log")
# Line limits of the report.
TEXT_LIMIT = 300
FATAL_LINES = 8
STAGE_LINES = 40
TIMESTAMPED_LINES = 40

# simulator_runtime.sh copies every crash report behind a "===== <path> =====" line, the
# first 150 lines of the .ips file. Below the .ips header line the fields the verdict
# names are single-line JSON values.
CRASH_HEADER = re.compile(r"^===== (.+) =====$", re.MULTILINE)
# cs_blobs.h of the host kernel (xnu-11215.81.4): the code signing flags of a crash report,
# every CS_* flag of a process (the composites and the old alias are left out).
CS_FLAGS = (
    (0x00000001, "CS_VALID"),
    (0x00000002, "CS_ADHOC"),
    (0x00000004, "CS_GET_TASK_ALLOW"),
    (0x00000008, "CS_INSTALLER"),
    (0x00000010, "CS_FORCED_LV"),
    (0x00000020, "CS_INVALID_ALLOWED"),
    (0x00000100, "CS_HARD"),
    (0x00000200, "CS_KILL"),
    (0x00000400, "CS_CHECK_EXPIRATION"),
    (0x00000800, "CS_RESTRICT"),
    (0x00001000, "CS_ENFORCEMENT"),
    (0x00002000, "CS_REQUIRE_LV"),
    (0x00004000, "CS_ENTITLEMENTS_VALIDATED"),
    (0x00008000, "CS_NVRAM_UNRESTRICTED"),
    (0x00010000, "CS_RUNTIME"),
    (0x00020000, "CS_LINKER_SIGNED"),
    (0x00100000, "CS_EXEC_SET_HARD"),
    (0x00200000, "CS_EXEC_SET_KILL"),
    (0x00400000, "CS_EXEC_SET_ENFORCEMENT"),
    (0x00800000, "CS_EXEC_INHERIT_SIP"),
    (0x01000000, "CS_KILLED"),
    (0x02000000, "CS_NO_UNTRUSTED_HELPERS"),
    (0x04000000, "CS_PLATFORM_BINARY"),
    (0x08000000, "CS_PLATFORM_PATH"),
    (0x10000000, "CS_DEBUGGED"),
    (0x20000000, "CS_SIGNED"),
    (0x40000000, "CS_DEV_CODE"),
    (0x80000000, "CS_DATAVAULT_CONTROLLER"),
)
# What the host kernel and amfid print when a signature is rejected: the MACF failure of
# the main binary, a blob that does not match the signature, the amfid verdicts.
HOST_SIGNATURE_PATTERN = re.compile(
    r"failed fatally|through MACF policy|load code signature error"
    r"|embedded signature doesn't match attached|Invalidated flags"
    r"|AppleMobileFileIntegrityError|AMFI:"
)
# A line of ``log show --style compact`` starts with its timestamp; a kernel message of
# several lines continues on lines without one.
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}")
# One ``probe_<field>=<value>`` pair of signature-probe.txt; a value ends at the next pair.
PROBE_FIELD = re.compile(r"probe_([a-z_0-9]+)=((?:(?! probe_).)*)")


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

    BootDiag()/BootDiag2() open the file in append mode, and the pinned main() writes its entry a
    second time when its execve() succeeds (the iOS build no longer re-execs:
    patch_ios_skip_reexec.py). Walk back from the last ``--- main() entered``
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


def line_values(text: str, marker: str) -> list[str]:
    """What follows ``marker`` on every line that starts with it, in order."""
    return [line[len(marker):] for line in text.splitlines() if line.startswith(marker)]


def leading_int(value: str) -> int | None:
    """The integer a marker line carries in front of its text (``%d`` of a boot marker)."""
    match = re.match(r"\s*(-?\d+)", value)
    return int(match.group(1)) if match else None


def run_record_line(run_record: str, prefix: str) -> str | None:
    """The last line of run.txt that starts with ``prefix``."""
    found = [line.strip()[:TEXT_LIMIT] for line in run_record.splitlines() if line.startswith(prefix)]
    return found[-1] if found else None


def run_record_value(run_record: str, key: str) -> str | None:
    """The value of the last ``key=value`` line of run.txt."""
    line = run_record_line(run_record, key + "=")
    return line[len(key) + 1 :] if line else None


def fatal_blocks(boot_run: str) -> list[dict]:
    """Every fatal line of the start with the lines its message continues on.

    The text of Sys_Error()/Error() can hold newlines; the message ends at the empty line
    that follows it or at the next line of the start that belongs to no message: the entry
    of a start, the return values, another fatal line (which opens its own block).
    """
    blocks: list[dict] = []
    lines = boot_run.splitlines()
    for index, line in enumerate(lines):
        for marker in FATAL_MARKERS:
            if not line.startswith(marker):
                continue
            text = [line[len(marker):].strip()[:TEXT_LIMIT]]
            for continuation in lines[index + 1 : index + 1 + FATAL_LINES]:
                if not continuation.strip() or continuation.startswith(FATAL_MARKERS + (RUN_RETURN, LAUNCHER_RETURN, MAIN_ENTRY)):
                    break
                text.append(continuation.strip()[:TEXT_LIMIT])
            blocks.append({"kind": marker.rstrip(": "), "lines": text})
    return blocks


def matching_lines(text: str, pattern: re.Pattern[str], limit: int = 40) -> list[str]:
    lines: list[str] = []
    for line in text.splitlines():
        if pattern.search(line) and line not in lines:
            lines.append(line.strip()[:400])
            if len(lines) >= limit:
                break
    return lines


def crash_field(block: str, key: str):
    """Return the JSON value of the report line ``"key" : value``; None when there is none."""
    match = re.search(r'"' + re.escape(key) + r'"\s*:\s*(\{[^\n]*?\}|"[^"\n]*"|-?\d+)', block)
    if match is None:
        return None
    try:
        return json.loads(match.group(1))
    except ValueError:
        return None


def parse_crash_reports(text: str) -> list[dict]:
    """Return one entry per crash report of crash-reports.txt.

    A report starts with its ``===== <path> =====`` line and holds the first lines of
    the .ips file; ``process``, ``exception``, ``termination`` and ``code_signing_flags``
    come from its fields. A file that only names reports, one path per line, is read
    as such, and so is a report whose fields were cut off or cannot be parsed.
    """
    headers = list(CRASH_HEADER.finditer(text))
    reports: list[dict] = []
    if not headers:
        for line in text.splitlines():
            if line.strip():
                reports.append({"path": line.strip()[:300], "process": None, "exception": None, "termination": None, "code_signing_flags": None})
        return reports
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(text)
        block = text[header.end() : end]
        reports.append(
            {
                "path": header.group(1).strip(),
                "process": crash_field(block, "procName"),
                "exception": crash_field(block, "exception"),
                "termination": crash_field(block, "termination"),
                "code_signing_flags": crash_field(block, "codeSigningFlags"),
            }
        )
    return reports


def killed_by_signature(report: dict) -> bool:
    """True for a process the kernel killed for its code signature (namespace CODESIGNING)."""
    termination = report.get("termination")
    return isinstance(termination, dict) and termination.get("namespace") == "CODESIGNING"


def describe_crash(report: dict) -> str:
    """Name a crash report the way its .ips file does."""
    parts = [str(report.get("path") or report.get("process") or "crash report")]
    exception = report.get("exception")
    if isinstance(exception, dict):
        parts.append(f"{exception.get('type')} {exception.get('signal')}")
    termination = report.get("termination")
    if isinstance(termination, dict):
        parts.append(f"termination {termination.get('namespace')} code {termination.get('code')} {termination.get('indicator')}")
    flags = report.get("code_signing_flags")
    if isinstance(flags, int):
        names = [name for bit, name in CS_FLAGS if flags & bit]
        parts.append(f"codeSigningFlags {flags:#x} ({', '.join(names) or 'no flag of cs_blobs.h'})")
    return "; ".join(parts)


def matching_passages(text: str, pattern: re.Pattern[str], limit: int = 20, following: int = 2) -> list[str]:
    """Return the lines matching ``pattern``, each with up to ``following`` continuation lines.

    The reason behind ``code signature validation failed fatally:`` is printed as the
    next line of the same kernel message; it is kept with the line that introduces it.
    """
    lines = text.splitlines()
    passages: list[str] = []
    seen: set[str] = set()
    for index, line in enumerate(lines):
        if not pattern.search(line) or line in seen:
            continue
        seen.add(line)
        passage = [" ".join(line.split())]
        for continuation in lines[index + 1 : index + 1 + following]:
            if not continuation.strip() or TIMESTAMP.match(continuation):
                break
            passage.append(" ".join(continuation.split()))
        passages.append("\n      ".join(passage)[:700])
        if len(passages) >= limit:
            break
    return passages


def parse_probe(text: str) -> list[dict]:
    """Return the ``probe_<field>=<value>`` lines of signature-probe.txt, one record per form.

    The keys are the field names without ``probe_``: variant, signature, error, exit,
    stopped_after_120s, main_ran, crash.
    """
    records: list[dict] = []
    for line in text.splitlines():
        fields = dict(PROBE_FIELD.findall(line))
        if fields.get("variant"):
            records.append(fields)
    return records


def probe_termination(value: str) -> str:
    """Name how a probe process ended, from its ``probe_crash`` value.

    The lifecycle script copies the ``"termination" : {...}`` line of the crash report
    behind ``probe_crash=``, or ``none`` when no report was written.
    """
    if not value or value == "none":
        return "no crash report"
    start = value.find("{")
    try:
        termination = json.loads(value[start:]) if start >= 0 else None
    except ValueError:
        termination = None
    if not isinstance(termination, dict):
        return "crash report without a parsable termination"
    indicator = termination.get("indicator")
    return f"{indicator} ({termination.get('namespace')} code {termination.get('code')})" if indicator else str(termination)


def describe_probe(records: list[dict]) -> list[str]:
    """One line per probe form, then what the forms tell apart, when they do."""
    lines = []
    ran: dict[str, bool] = {}
    for item in records:
        variant = item["variant"]
        if item.get("error"):
            lines.append(f"{variant}: could not be started ({item['error']})")
            continue
        ran[variant] = item.get("main_ran") == "yes"
        lines.append(
            f"{variant}: main() {'ran' if ran[variant] else 'did not run'}, "
            f"simctl exit {item.get('exit') or '?'}, {probe_termination(item.get('crash', ''))}, "
            f"signature {item.get('signature') or 'unknown'}"
        )
    # Run 50319061312 started hl2_launcher in the adhoc-entitlements form and the kernel
    # killed it at exec; the Simulator bundle now takes the adhoc form. When the probe
    # started one of them and not the other on this host, that difference is measured here.
    for started, rejected in (("adhoc", "adhoc-entitlements"), ("adhoc-entitlements", "adhoc"), ("linker", "adhoc-entitlements")):
        if ran.get(started) and ran.get(rejected) is False:
            killed = next((item for item in records if item.get("variant") == rejected), {})
            lines.append(
                f"probe comparison: {started} started on this host and {rejected} did not "
                f"({probe_termination(killed.get('crash', ''))})"
            )
    return lines


def evaluate_exit(profile: str, boot_run: str, run_record: str) -> dict:
    """How the process ended, and whether boot_diag.log names that end (both profiles)."""
    lines = run_record.splitlines()
    ended = ENDED_LINE in lines
    terminated = TERMINATED_LINE in lines
    run_returns = [leading_int(value) for value in line_values(boot_run, RUN_RETURN)]
    launcher_returns = [leading_int(value) for value in line_values(boot_run, LAUNCHER_RETURN)]
    fatal = fatal_blocks(boot_run)
    status = run_record_value(run_record, "console_exit_status")
    stage = {
        "ended_by_itself": ended,
        "terminated_by_script": terminated,
        "run_return": run_returns[-1] if run_returns else None,
        "launcher_return": launcher_returns[-1] if launcher_returns else None,
        "fatal": fatal,
        "console_exit_status": int(status) if status is not None and status.lstrip("-").isdigit() else None,
        "reason": None,
    }
    passed = False
    if terminated:
        stage["reason"] = "the script had to terminate the process: it did not end by itself"
    elif not ended:
        stage["reason"] = "run.txt does not say how the process ended"
    elif profile == CONTENT_FREE:
        # The missing gameinfo.txt ends the run with -1 and LauncherMain() with 0; the stub
        # ends the process with that value. Any fatal error is another path.
        if fatal:
            stage["reason"] = f"a fatal error ended the start: {fatal[0]['kind']}: {fatal[0]['lines'][0]}"
        elif stage["run_return"] != -1:
            returned = stage["run_return"] if stage["run_return"] is not None else "nothing"
            stage["reason"] = f"steamApplication.Run() returned {returned} (expected -1: the missing gameinfo.txt ends the run)"
        elif stage["launcher_return"] is None:
            stage["reason"] = "the process ended without the return of launchermain(): boot_diag.log names no end"
        else:
            passed = True
            stage["reason"] = f"the process ended by itself: LauncherMain() returned {stage['launcher_return']} after steamApplication.Run() returned -1"
    else:
        # Run 50409997806: the engine itself ended the process in Error() behind the game
        # window, at the first Valve content requirement. Any other end is a start that
        # stopped somewhere else and has to be looked at.
        kind, text = (fatal[0]["kind"], fatal[0]["lines"][0]) if fatal else (None, None)
        if kind == LAUNCHER_FATAL and text.startswith(BACKGROUND_IMAGE_TEXT):
            passed = True
            stage["reason"] = f"the process ended by itself: {kind}: {text}"
        elif fatal:
            stage["reason"] = f"a fatal error other than the missing background image ended the start: {kind}: {text}"
        elif stage["launcher_return"] not in (None, 0):
            stage["reason"] = (
                f"LauncherMain() returned {stage['launcher_return']} without the fatal error of the missing background "
                "image: the start ended somewhere else"
            )
        elif stage["launcher_return"] == 0:
            stage["reason"] = (
                "LauncherMain() returned 0 without a fatal error: without game content the engine cannot have run and "
                "quit, so this is a start that gave up and was reported as a clean end"
            )
        else:
            stage["reason"] = "the process ended without a marker: neither a fatal Sys_Error/Sys_Exit/Error() nor a return from launchermain()"
    stage["passed"] = passed
    return stage


def evaluate_gameinfo(console: str, engine_log: str, run_record: str) -> dict:
    """Whether the engine got past the gameinfo.txt requirement of the lifecycle start."""
    base_dirs = [line[line.index(BASE_DIR_MARKER) + len(BASE_DIR_MARKER):].strip()[:TEXT_LIMIT] for line in (console + "\n" + engine_log).splitlines() if BASE_DIR_MARKER in line]
    terminal = TERMINAL_PATTERN.search(console + "\n" + engine_log)
    stage = {
        "base_dir": base_dirs[0] if base_dirs else None,
        "message": terminal.group(0) if terminal else None,
        "fixture": run_record_line(run_record, "gameinfo_fixture"),
    }
    stage["passed"] = stage["base_dir"] is not None and terminal is None
    return stage


def order_events(profile: str, console: str) -> list[tuple[str, str]]:
    """The AppSystem stages and the events of ``profile`` as the console holds them, in order.

    Every console line is searched for every pattern: a stage keeps its place when stdout
    was written in front of it on the same line, and a line the engine printed twice is
    listed twice.
    """
    events: list[tuple[str, str]] = []
    for line in console.splitlines():
        found = [(match.start(), 0, match.group(1)) for match in APP_SYSTEM_STAGE_PATTERN.finditer(line)]
        for index, (name, pattern) in enumerate(ORDER_EVENTS[profile], 1):
            match = pattern.search(line)
            if match:
                found.append((match.start(), index, name))
        events.extend((name, line.strip()[:TEXT_LIMIT]) for _, _, name in sorted(found))
    return events


def first_difference(expected: tuple[str, ...], found: list[str]) -> dict | None:
    """Where two sequences part: the position, what was expected there and what is there.

    ``expected`` or ``found`` is None at a position only one of the two sequences reaches.
    The result is None when the sequences are the same.
    """
    for index in range(max(len(expected), len(found))):
        want = expected[index] if index < len(expected) else None
        have = found[index] if index < len(found) else None
        if want != have:
            return {"position": index + 1, "expected": want, "found": have}
    return None


def evaluate_order(profile: str, console: str) -> dict:
    """Whether the console holds the start of ``profile`` in the order the pinned sources prescribe."""
    events = order_events(profile, console)
    difference = first_difference(EXPECTED_EVENTS[profile], [name for name, _ in events])
    stage: dict = {
        "expected": list(EXPECTED_EVENTS[profile]),
        "events": [{"event": name, "line": line} for name, line in events],
        "first_difference": difference,
    }
    stage["passed"] = difference is None
    if profile == LIFECYCLE:
        # A printf() line: whether it arrived between the stderr lines is not the engine's doing.
        stage["device"] = next((line.strip()[:TEXT_LIMIT] for line in console.splitlines() if DEVICE_MARKER in line), None)
        stage["passed"] = stage["passed"] and stage["device"] is not None
    return stage


def evaluate(
    build_version: str,
    boot_diag: str,
    console: str,
    system_log: str,
    engine_log: str,
    crash_reports: str,
    host_system_log: str = "",
    signature_probe: str = "",
    run_record: str = "",
    timestamped_log: str = "",
    profile: str = CONTENT_FREE,
) -> dict:
    """Evaluate every stage of ``profile`` from the collected log texts."""
    if profile not in PROFILES:
        raise ValueError(f"unknown profile {profile!r}")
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
    report: dict = {"profile": profile, "stages": list(PROFILES[profile]), "bundle": bundle, "boot": boot, "angle": angle}
    report["order"] = evaluate_order(profile, console)
    if profile == CONTENT_FREE:
        terminal = TERMINAL_PATTERN.search(combined)
        terminal_stage = {"message": terminal.group(0) if terminal else None}
        terminal_stage["passed"] = terminal is not None
        report["terminal"] = terminal_stage
    else:
        report["gameinfo"] = evaluate_gameinfo(console, engine_log, run_record)
    report["exit"] = evaluate_exit(profile, boot_run, run_record)

    reports = parse_crash_reports(crash_reports)
    loader_errors = matching_lines(console + "\n" + system_log, LOADER_ERROR_PATTERN)
    stability = {"crash_reports": reports, "loader_errors": loader_errors}
    stability["passed"] = not reports
    # A crash report and no "--- main() entered" in boot_diag.log: the process died
    # before main() could write anything, at exec or in the dynamic loader.
    stability["before_main"] = bool(reports) and MAIN_ENTRY not in boot_diag
    stability["killed_by_signature"] = any(killed_by_signature(report) for report in reports)

    signature = {
        "host_log": matching_passages(host_system_log, HOST_SIGNATURE_PATTERN),
        "probe": parse_probe(signature_probe),
    }

    report["stability"] = stability
    report["signature"] = signature
    report["information"] = matching_lines(combined, INFORMATION_PATTERN)
    report["app_system_stages"] = matching_lines(combined + "\n" + system_log, APP_SYSTEM_STAGE_PATTERN, STAGE_LINES)
    # What the run recorded about itself and what -profile wrote (COM_TimestampedLog(), the
    # working directory of the process): reported, never required.
    report["run"] = {
        "wait": run_record_line(run_record, "wait ended after "),
        "autostart_args": run_record_value(run_record, "autostart_args"),
    }
    report["timestamped_log"] = [line.strip()[:200] for line in timestamped_log.splitlines() if line.strip()][:TIMESTAMPED_LINES]
    report["inputs"] = {
        "boot_diag_lines": len(boot_diag.splitlines()),
        "boot_run_lines": len(boot_run.splitlines()),
        "console_lines": len(console.splitlines()),
        "system_log_lines": len(system_log.splitlines()),
        "engine_log_lines": len(engine_log.splitlines()),
        "host_system_log_lines": len(host_system_log.splitlines()),
        "run_record_lines": len(run_record.splitlines()),
        "timestamped_log_lines": len(timestamped_log.splitlines()),
    }
    report["passed"] = all(report[stage]["passed"] for stage in report["stages"])
    return report


def format_report(report: dict) -> str:
    lines = ["Simulator runtime gate: " + ("PASSED" if report["passed"] else "FAILED")]
    for stage in report["stages"]:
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
            if good == 0:
                # Not one marker exists, so the per-marker list would repeat one fact; the
                # fact is where the process stopped.
                where, reached = ("boot_diag.log", "main()") if stage == "boot" else ("the console", "CSDLMgr::Init()")
                if stage == "boot" and detail.get("log") in ("missing", "not provided"):
                    lines.append(f"      {where} was not collected: no marker of this start exists")
                else:
                    lines.append(f"      {where} holds no marker of the engine: the process never reached {reached}")
                continue
            for entry in detail["markers"]:
                if entry["ok"]:
                    continue
                problem = entry["value"] if entry["value"] is not None else "not found after the previous marker"
                lines.append(f"      MISSING/BAD {entry['marker']} -> {problem}")
        elif stage == "terminal":
            lines.append(f"  {stage:<11} {status}  {detail['message'] or 'gameinfo.txt requirement NOT reached'}")
        elif stage == "order":
            difference = detail["first_difference"]
            if difference is None:
                header = f"{len(detail['events'])} events in order: " + ", ".join(event["event"] for event in detail["events"])
            else:
                header = f"event {difference['position']}: expected {difference['expected'] or 'nothing more'}, found {difference['found'] or 'nothing more'}"
            lines.append(f"  {stage:<11} {status}  {header}")
            if difference is not None:
                lines.append("      console:")
                if detail["events"]:
                    lines.extend(f"      {event['line']}" for event in detail["events"])
                else:
                    lines.append("      (no AppSystem stage and no event of this start)")
            if "device" in detail:
                lines.append(f"      device: {detail['device'] or 'IDirect3DDevice9::Create: BackBufWidth: NOT FOUND in the console'}")
        elif stage == "gameinfo":
            base = f"filesystem BaseDir: {detail['base_dir']}" if detail["base_dir"] is not None else "the engine did not report its base directory: filesystem BaseDir: NOT FOUND"
            message = f"; {detail['message']}" if detail["message"] else ""
            lines.append(f"  {stage:<11} {status}  {base}{message}")
            lines.append(f"      fixture: {detail['fixture'] or 'run.txt does not say whether a gameinfo.txt was installed'}")
        elif stage == "exit":
            lines.append(f"  {stage:<11} {status}  {detail['reason']}")
        else:
            lines.append(f"  {stage:<11} {status}  crash reports: {len(detail['crash_reports'])}")
            for item in detail["crash_reports"]:
                lines.append("      " + describe_crash(item))
            if detail.get("killed_by_signature"):
                lines.append("      killed by the kernel at exec: the signature of the main executable was rejected")
            if detail.get("before_main"):
                lines.append('      the process never reached main(): boot_diag.log holds no "--- main() entered"')
            for item in detail["loader_errors"]:
                lines.append(f"      {item}")
    exit_stage = report["exit"]
    if exit_stage["fatal"]:
        lines.append("  fatal text:")
        for block in exit_stage["fatal"]:
            lines.append(f"      {block['kind']}: " + block["lines"][0])
            lines.extend(f"      {text}" for text in block["lines"][1:])
    lines.append("  app system stages:")
    lines.extend(f"      {item}" for item in report["app_system_stages"] or ["(none)"])
    lines.append("  run:")
    status = exit_stage["console_exit_status"]
    lines.append(f"      {report['run']['wait'] or 'run.txt does not say how the wait for the process ended'} (console exit status {status if status is not None else 'unknown'})")
    lines.append(f"      autostart args: {report['run']['autostart_args'] or '(not recorded)'}")
    lines.append("  timestamped log:")
    lines.extend(f"      {item}" for item in report["timestamped_log"] or ["(none)"])
    signature = report["signature"]
    lines.append("  host signature log:")
    if signature["host_log"]:
        lines.extend(f"      {item}" for item in signature["host_log"])
    else:
        lines.append("      (none)")
    lines.append("  signature probe:")
    probe = describe_probe(signature["probe"])
    lines.extend(f"      {item}" for item in probe or ["(none)"])
    lines.append("  information:")
    information = report["information"]
    lines.extend(f"      {item}" for item in information)
    if not information:
        lines.append("      (none)")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--profile", choices=tuple(PROFILES), default=CONTENT_FREE, help="which start of the job the evidence holds (default: content-free)")
    parser.add_argument("--build-version", type=Path, required=True, help="vtool -show-build output of hl2_launcher")
    parser.add_argument("--boot-diag", type=Path, required=True, help="Documents/boot_diag.log of the app; absent when the process never reached main()")
    parser.add_argument("--console", type=Path, required=True, help="output of simctl launch --console")
    parser.add_argument("--system-log", type=Path, required=True, help="output of simctl spawn log show for the process")
    parser.add_argument("--engine-log", type=Path, help="Documents/engine.log of the app, if it was written")
    parser.add_argument("--crash-reports", type=Path, required=True, help="crash reports written during the run")
    parser.add_argument("--host-system-log", type=Path, help="unified log of the host kernel and amfid (log show)")
    parser.add_argument("--signature-probe", type=Path, help="probe_variant=... lines of the signature probe")
    parser.add_argument("--run-record", type=Path, required=True, help="run.txt of simulator_runtime.sh")
    parser.add_argument("--timestamped-log", type=Path, help="Documents/timestamped.log of the app (-profile start), if it was written")
    parser.add_argument("--output", type=Path, help="write the JSON report here")
    arguments = parser.parse_args()

    # A missing required file means the lifecycle script did not reach the start of the
    # application at all: that is not an evaluation of the engine, so report it and do
    # not write a gate report. boot_diag.log is not among them: a process that the kernel
    # kills at exec writes none, and that is a failed boot with a crash report.
    missing = [str(getattr(arguments, name)) for name in REQUIRED_INPUTS if not getattr(arguments, name).is_file()]
    if missing:
        for path in missing:
            print(f"ERROR: required input is missing: {path}", file=sys.stderr)
        return 2

    # The order of evaluate()'s parameters.
    names = ("build_version", "boot_diag", "console", "system_log", "engine_log", "crash_reports", "host_system_log", "signature_probe", "run_record", "timestamped_log")
    assert set(names) == set(REQUIRED_INPUTS) | set(OPTIONAL_INPUTS)
    texts = {name: read_text(getattr(arguments, name)) for name in names}
    report = evaluate(*(texts[name][0] for name in names), profile=arguments.profile)
    report["inputs"].update({name: texts[name][1] for name in names})
    # Whether boot_diag.log was collected at all (read, missing, not provided).
    report["boot"]["log"] = texts["boot_diag"][1]
    output = format_report(report)
    if arguments.output:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(output)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
