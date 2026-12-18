#!/usr/bin/env python3
"""Regression tests for the fatal-error markers of boot_diag.log.

The tests export ``engine/sys_dll.cpp`` and ``launcher/launcher.cpp`` from the pinned upstream
commit, apply ``patch_ios_fatal_error_markers.py`` to temporary copies and check that
everything outside the two inserted blocks is byte-identical, that the engine helper is
compiled for the iOS build only, that the line is written before anything else in
``Sys_Error_Internal()`` can fail and before the message box of the launcher's spew hook, and
that the markers of ``check_simulator_runtime.py`` follow from the C formats.

Whether the lines really reach the file when the process ends is not executed here. The facts
the transformation rests on come from the pinned sources: both paths end in ``_exit()``, which
flushes nothing, and the text has reached no file by then without ``-dev`` or an active server
log. The ``simulator-runtime`` job of the renderer workflow compiles and runs the transformed
files.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import check_simulator_runtime
import patch_ios_fatal_error_markers

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

SYS_DLL = patch_ios_fatal_error_markers.SYS_DLL
LAUNCHER = patch_ios_fatal_error_markers.LAUNCHER
HELPER_ANCHOR = patch_ios_fatal_error_markers.HELPER_ANCHOR
HELPER_BLOCK = patch_ios_fatal_error_markers.HELPER_BLOCK
HELPER_NAME = patch_ios_fatal_error_markers.HELPER_NAME
CALL_ANCHOR = patch_ios_fatal_error_markers.CALL_ANCHOR
CALL_BLOCK = patch_ios_fatal_error_markers.CALL_BLOCK
SPEW_ERROR_ANCHOR = patch_ios_fatal_error_markers.SPEW_ERROR_ANCHOR
SPEW_ERROR_BLOCK = patch_ios_fatal_error_markers.SPEW_ERROR_BLOCK
FATAL_ERROR_MARKER = patch_ios_fatal_error_markers.FATAL_ERROR_MARKER
FATAL_EXIT_MARKER = patch_ios_fatal_error_markers.FATAL_EXIT_MARKER
ERROR_MARKER = patch_ios_fatal_error_markers.ERROR_MARKER
WSCRIPT = "wscript"
STRTOOLS_H = "public/tier1/strtools.h"
SV_LOG_CPP = "engine/sv_log.cpp"


def pinned(*arguments: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(UPSTREAM), *arguments],
        check=True,
        capture_output=True,
    ).stdout


def require_upstream() -> None:
    if not (UPSTREAM / ".git").exists():
        if REQUIRE_UPSTREAM:
            raise RuntimeError(f"pinned upstream checkout is required: {UPSTREAM}")
        raise unittest.SkipTest(f"pinned upstream checkout is not available: {UPSTREAM}")
    head = pinned("rev-parse", "HEAD").decode().strip()
    if head != PINNED_UPSTREAM:
        raise RuntimeError(f"upstream checkout is at {head}, expected {PINNED_UPSTREAM}")


def code_lines(block: bytes) -> list[bytes]:
    """Lines of ``block`` that are neither preprocessor directives, comments nor blank."""
    return [
        line
        for line in block.split(b"\n")
        if line.strip() and not line.startswith(b"#") and not line.lstrip().startswith(b"//")
    ]


def export(directory: Path, path: str, data: bytes) -> Path:
    target = directory / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return target


def function(source: bytes, signature: bytes) -> bytes:
    """The definition that starts at ``signature``, up to and including its closing brace line."""
    start = source.index(signature)
    return source[start : source.index(b"\n}\n", start) + len(b"\n}\n")]


class FatalErrorMarkerPatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.root = Path(cls.directory.name)
        cls.pristine = {path: pinned("show", f"HEAD:{path}") for path in (SYS_DLL, LAUNCHER)}
        for path, data in cls.pristine.items():
            export(cls.root, path, data)
        cls.changed = {
            SYS_DLL: patch_ios_fatal_error_markers.patch_sys_dll(cls.root / SYS_DLL),
            LAUNCHER: patch_ios_fatal_error_markers.patch_launcher(cls.root / LAUNCHER),
        }
        cls.patched = {path: (cls.root / path).read_bytes() for path in (SYS_DLL, LAUNCHER)}

    def test_both_files_are_rewritten_once(self) -> None:
        self.assertEqual(self.changed, {SYS_DLL: True, LAUNCHER: True})
        for path in (SYS_DLL, LAUNCHER):
            with self.subTest(path=path):
                self.assertNotEqual(self.patched[path], self.pristine[path])
                # None of the names and lines of the transformation exists in the pinned files
                # ("Sys_Error: " alone does: in the " ##### Sys_Error: %s" of the minidump branch).
                for new in (HELPER_NAME, b"Sys_Exit: ", ERROR_MARKER.encode()):
                    self.assertNotIn(new, self.pristine[path], new)

    def test_everything_outside_the_blocks_is_byte_identical(self) -> None:
        for path in (SYS_DLL, LAUNCHER):
            with self.subTest(path=path):
                expected = self.pristine[path]
                grown = len(expected)
                for anchor, replacement in patch_ios_fatal_error_markers.REPLACEMENTS[path]:
                    self.assertEqual(expected.count(anchor), 1)
                    expected = expected.replace(anchor, replacement, 1)
                    grown += len(replacement) - len(anchor)
                self.assertEqual(self.patched[path], expected)
                self.assertEqual(len(self.patched[path]), grown)

    def test_helper_sits_in_front_of_sys_error_internal(self) -> None:
        patched = self.patched[SYS_DLL]
        at = patched.index(HELPER_BLOCK)
        # In front of the helper: the global it follows in the pinned file, nothing of a function.
        self.assertTrue(patched[:at].endswith(b"bool g_bUpdateMinidumpComment = true;\n"))
        # Behind it: the forward declaration the function below calls, then the function, as
        # pinned, from its signature -- so the helper is defined before its only caller.
        self.assertTrue(patched[at + len(HELPER_BLOCK) :].startswith(HELPER_ANCHOR + b"\tchar\t\ttext[1024];\n"))
        self.assertEqual(patched.count(HELPER_ANCHOR), 1)
        self.assertEqual(self.pristine[SYS_DLL].count(HELPER_ANCHOR), 1)
        self.assertLess(patched.index(HELPER_NAME), patched.index(b"void Sys_Error_Internal( bool bMinidump"))

    def test_helper_appends_one_complete_line(self) -> None:
        self.assertEqual(
            code_lines(HELPER_BLOCK),
            [
                b"static void IOS_BootDiagFatal( const char *kind, const char *text )",
                b"{",
                b'\tconst char *home = getenv( "HOME" );',
                b"\tchar path[1024];",
                b"\tFILE *file;",
                b"\tif ( !home )",
                b"\t{",
                b"\t\treturn;",
                b"\t}",
                b'\tQ_snprintf( path, sizeof( path ), "%s/Documents/boot_diag.log", home );',
                b'\tfile = fopen( path, "a" );',
                b"\tif ( !file )",
                b"\t{",
                b"\t\treturn;",
                b"\t}",
                b'\tfprintf( file, "%s: %s\\n", kind, text );',
                b"\tfclose( file );",
                b"}",
            ],
        )
        # Append, like the two boot diagnostics of the launcher; closed before the function
        # returns, so nothing is left for _exit() to flush.
        self.assertEqual(HELPER_BLOCK.count(b"fopen("), 1)
        self.assertIn(b'fopen( path, "a" )', HELPER_BLOCK)
        self.assertLess(HELPER_BLOCK.index(b"fopen("), HELPER_BLOCK.index(b"fprintf("))
        self.assertLess(HELPER_BLOCK.index(b"fprintf("), HELPER_BLOCK.index(b"fclose("))
        self.assertNotIn(b"fflush", HELPER_BLOCK)
        self.assertEqual(HELPER_BLOCK.count(b"{"), HELPER_BLOCK.count(b"}"))

    def test_helper_writes_to_the_file_of_the_launcher_diagnostics(self) -> None:
        # BootDiag2() of liblauncher derives the same path from $HOME; the stub's BootDiag()
        # writes next to it (IOS_GetDocsDir()). One file, three writers, all in append mode.
        launcher = self.pristine[LAUNCHER]
        boot_diag2 = function(launcher, b"static void BootDiag2( const char *fmt, ... )\n")
        self.assertIn(b'snprintf( path, sizeof(path), "%s/Documents/boot_diag.log", home ? home : "." );\n', boot_diag2)
        self.assertIn(b'g_bootDiagFile2 = fopen( path, "a" );\n', boot_diag2)
        self.assertIn(b"%s/Documents/boot_diag.log", HELPER_BLOCK)

    def test_call_is_the_first_statement_behind_the_reentry_guard(self) -> None:
        self.assertEqual(
            code_lines(CALL_BLOCK),
            [b"\tbReentry = true;", b'\tIOS_BootDiagFatal( bMinidump ? "Sys_Error" : "Sys_Exit", text );', b"\tif ( s_bIsDedicated )"],
        )
        internal = function(self.patched[SYS_DLL], b"void Sys_Error_Internal( bool bMinidump, const char *error, va_list argsList )\n")
        # The text is formatted first, then comes the guard; the line is written before the
        # console, the log, the video mode, the message box, the minidump and _exit().
        ordered = (
            b"\tQ_vsnprintf( text, sizeof( text ), error, argsList );\n",
            b"\tif ( bReentry )\n",
            b"\tbReentry = true;\n",
            b'\tIOS_BootDiagFatal( bMinidump ? "Sys_Error" : "Sys_Exit", text );\n',
            b"\t\tSys_Printf( \"%s\\n\", text );\n",
            b'\tg_Log.Printf( "Engine error: %s\\n", text );\n',
            b"\t\tvideomode->Shutdown();\n",
            b'\t\tSys_MessageBox( "Engine Error", text, false );\n',
            b"\t\tDebuggerBreakIfDebugging();\n",
            b'\t\tprintf("\\n ##### Sys_Error: %s", text );\n',
            b"\t\traise(SIGTRAP);\n",
            b"\t_exit( 100 );\n",
        )
        positions = [internal.index(line) for line in ordered]
        self.assertEqual(positions, sorted(set(positions)))
        self.assertEqual(internal.count(HELPER_NAME), 1)

    def test_helper_and_call_are_compiled_for_the_ios_build_only(self) -> None:
        self.assertTrue(HELPER_BLOCK.startswith(b"#if defined( IOS )\n"))
        self.assertTrue(HELPER_BLOCK.endswith(b"}\n#endif\n\n"))
        self.assertEqual(HELPER_BLOCK.count(b"#if"), 1)
        self.assertEqual(HELPER_BLOCK.count(b"#endif"), 1)
        self.assertTrue(CALL_BLOCK.endswith(b'#if defined( IOS )\n\tIOS_BootDiagFatal( bMinidump ? "Sys_Error" : "Sys_Exit", text );\n#endif\n\n\tif ( s_bIsDedicated )\n'))
        self.assertEqual(CALL_BLOCK.count(b"#if"), 1)
        self.assertEqual(CALL_BLOCK.count(b"#endif"), 1)
        # IOS is a definition of the whole build, not of a file: the engine source itself
        # already branches on it.
        wscript = pinned("show", f"HEAD:{WSCRIPT}")
        self.assertIn(b"\t\t\t\t'IOS=1', '_IOS=1'\n\t\t\t])\n", wscript)
        self.assertIn(b"#elif defined(PLATFORM_BSD) || defined(IOS)\n", self.pristine[SYS_DLL])

    def test_everything_the_helper_uses_is_available_in_the_file(self) -> None:
        pristine = self.pristine[SYS_DLL]
        # _exit() is <stdlib.h> (getenv()), printf()/fprintf()/fflush() are <stdio.h>
        # (fopen()/fclose()), and Q_snprintf/Q_vsnprintf come from strtools.h.
        self.assertIn(b"\t_exit( 100 );\n", pristine)
        self.assertIn(b'\t\tprintf("\\n ##### Sys_Error: %s", text );\n', pristine)
        self.assertIn(b'\t\tfprintf( stderr, "%s\\n", text );\n', pristine)
        self.assertIn(b"\tQ_snprintf( quoted_appname_with_arg, sizeof( quoted_appname_with_arg ),", pristine)
        self.assertIn(b"\tQ_vsnprintf( text, sizeof( text ), error, argsList );\n", pristine)
        strtools = pinned("show", f"HEAD:{STRTOOLS_H}")
        self.assertIn(b"#include <stdlib.h>\n", strtools)
        self.assertIn(b"#define Q_snprintf\t\t\t\tV_snprintf\n", strtools)
        self.assertIn(b"#define Q_vsnprintf\t\t\t\tV_vsnprintf\n", strtools)

    def test_markers_follow_from_the_call_sites(self) -> None:
        # Sys_Error() asks for the minidump, Sys_Exit() does not; the helper prints the kind
        # it is given in front of the text.
        pristine = self.pristine[SYS_DLL]
        self.assertIn(b"\tSys_Error_Internal( true, error, argptr );\n", function(pristine, b"void Sys_Error(const char *error, ...)"))
        self.assertIn(b"\tSys_Error_Internal( false, error, argptr );\n", function(pristine, b"void Sys_Exit(const char *error, ...)"))
        self.assertIn(b'\tfprintf( file, "%s: %s\\n", kind, text );\n', HELPER_BLOCK)
        self.assertIn(b'\tIOS_BootDiagFatal( bMinidump ? "Sys_Error" : "Sys_Exit", text );\n', CALL_BLOCK)
        self.assertEqual(FATAL_ERROR_MARKER, "Sys_Error: ")
        self.assertEqual(FATAL_EXIT_MARKER, "Sys_Exit: ")
        self.assertIn(b'\t\tBOOTDIAG2( "Error() ends the process: %s", pMsg );\n', SPEW_ERROR_BLOCK)
        self.assertEqual(ERROR_MARKER, "Error() ends the process: ")
        # The gate looks for these lines.
        self.assertEqual(check_simulator_runtime.FATAL_MARKERS, (FATAL_ERROR_MARKER, FATAL_EXIT_MARKER, ERROR_MARKER))

    def test_spew_error_branch_writes_the_marker_in_front_of_the_box(self) -> None:
        patched = self.patched[LAUNCHER]
        at = patched.index(SPEW_ERROR_BLOCK)
        # The anchor held "default:" directly in front of the #if; the marker line goes
        # between them, so the anchor exists once in the pinned file and no longer after.
        self.assertEqual(self.pristine[LAUNCHER].count(SPEW_ERROR_ANCHOR), 1)
        self.assertEqual(patched.count(SPEW_ERROR_ANCHOR), 0)
        box = (
            b"#if defined( WIN32 ) || defined( USE_SDL )\n"
            b'\t\t::MessageBox( NULL, pMsg, "Error!", MB_OK | MB_SYSTEMMODAL | MB_ICONERROR );\n'
        )
        self.assertEqual(patched.count(box), 1)
        # The branch is the last of the switch of LauncherDefaultSpewFunc(); the box and the
        # _exit(1) behind it are the pinned ones.
        self.assertEqual(
            code_lines(SPEW_ERROR_BLOCK),
            [
                b"\tcase SPEW_ERROR:",
                b"\tdefault:",
                b'\t\tBOOTDIAG2( "Error() ends the process: %s", pMsg );',
                b'\t\t::MessageBox( NULL, pMsg, "Error!", MB_OK | MB_SYSTEMMODAL | MB_ICONERROR );',
            ],
        )
        self.assertTrue(patched[at + len(SPEW_ERROR_BLOCK) :].startswith(b"#endif\n\t\t_exit( 1 );\n\t}\n"))
        hook = function(patched, b"SpewRetval_t LauncherDefaultSpewFunc( SpewType_t spewType, char const *pMsg )\n")
        self.assertIn(SPEW_ERROR_BLOCK, hook)
        self.assertLess(hook.index(SPEW_ERROR_BLOCK), hook.index(b"\t\t_exit( 1 );\n"))

    def test_bootdiag2_writes_the_line_for_ios_and_is_empty_elsewhere(self) -> None:
        launcher = self.pristine[LAUNCHER]
        # The block opens with #if IOS and a comment; the declaration follows the include.
        self.assertIn(b"#if IOS\n", launcher[: launcher.index(b"static FILE *g_bootDiagFile2 = NULL;")])
        definition = (
            b"#include <stdarg.h>\n"
            b"static FILE *g_bootDiagFile2 = NULL;\n"
            b"static void BootDiag2( const char *fmt, ... )\n"
        )
        self.assertIn(definition, launcher)
        macros = (
            b"#define BOOTDIAG2(...) BootDiag2(__VA_ARGS__)\n"
            b"#else\n"
            b"#define BOOTDIAG2(...)\n"
            b"#endif\n"
        )
        self.assertIn(macros, launcher)
        # Defined at the top of the file, before the spew hook that now uses it.
        self.assertLess(launcher.index(macros), launcher.index(b"SpewRetval_t LauncherDefaultSpewFunc("))
        boot_diag2 = function(launcher, b"static void BootDiag2( const char *fmt, ... )\n")
        self.assertIn(b"\tvfprintf( g_bootDiagFile2, fmt, args );\n", boot_diag2)
        self.assertIn(b"\tfflush( g_bootDiagFile2 );\n", boot_diag2)

    def test_transformation_is_idempotent(self) -> None:
        self.assertFalse(patch_ios_fatal_error_markers.patch_sys_dll(self.root / SYS_DLL))
        self.assertFalse(patch_ios_fatal_error_markers.patch_launcher(self.root / LAUNCHER))
        self.assertEqual({path: (self.root / path).read_bytes() for path in (SYS_DLL, LAUNCHER)}, self.patched)

    def test_changed_anchor_fails_loudly(self) -> None:
        for path, replacements in patch_ios_fatal_error_markers.REPLACEMENTS.items():
            patch = getattr(patch_ios_fatal_error_markers, "patch_sys_dll" if path == SYS_DLL else "patch_launcher")
            anchor, replacement = replacements[0]
            with self.subTest(path=path), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                target = export(root, path, self.pristine[path])
                # The anchor appears twice: refuse instead of picking one.
                target.write_bytes(self.pristine[path] + anchor)
                with self.assertRaisesRegex(RuntimeError, "expected exactly one anchor"):
                    patch(root / path)
                # The anchor is gone: refuse.
                target.write_bytes(self.pristine[path].replace(anchor, b"\tint changed = 0;\n"))
                with self.assertRaisesRegex(RuntimeError, "expected exactly one anchor"):
                    patch(root / path)
                # The block is present but differs around its marker: refuse too (a file with
                # two blocks says so through its intact second one).
                target.write_bytes(self.patched[path].replace(replacement, replacement.replace(b"boot_diag.log", b"other.log")))
                self.assertIn(HELPER_NAME if path == SYS_DLL else ERROR_MARKER.encode(), target.read_bytes())
                with self.assertRaisesRegex(RuntimeError, "expected exactly one of every inserted block" if len(replacements) > 1 else "expected exactly one anchor"):
                    patch(root / path)
                # Only one of the two blocks of a file: refuse.
                if len(replacements) > 1:
                    second_anchor, second_replacement = replacements[1]
                    target.write_bytes(self.pristine[path].replace(second_anchor, second_replacement, 1))
                    with self.assertRaisesRegex(RuntimeError, "expected exactly one of every inserted block"):
                        patch(root / path)
                # A line ending conversion of the checkout does not match the anchor: refuse.
                target.write_bytes(self.pristine[path].replace(b"\n", b"\r\n"))
                with self.assertRaisesRegex(RuntimeError, "expected exactly one anchor"):
                    patch(root / path)

    def test_command_line_reports_each_file_once(self) -> None:
        script = str(Path(patch_ios_fatal_error_markers.__file__))
        # main() rewrites both files and names each exactly once.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path, data in self.pristine.items():
                export(root, path, data)
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    f"{SYS_DLL}: Sys_Error()/Sys_Exit() append their text to boot_diag.log.",
                    f"{LAUNCHER}: Error() appends its text to boot_diag.log.",
                ],
            )
            self.assertEqual({path: (root / path).read_bytes() for path in (SYS_DLL, LAUNCHER)}, self.patched)
            rewritten = [(root / path).read_bytes() for path in (SYS_DLL, LAUNCHER)]
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    f"{SYS_DLL}: the fatal text is already written to boot_diag.log.",
                    f"{LAUNCHER}: the Error() text is already written to boot_diag.log.",
                ],
            )
            self.assertEqual([(root / path).read_bytes() for path in (SYS_DLL, LAUNCHER)], rewritten)
        # A file the transformation does not find is an error, not a silent success ...
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            export(root, LAUNCHER, self.pristine[LAUNCHER])
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertEqual(result.stderr.strip(), f"ERROR: {root / SYS_DLL} not found")
        # ... and so is a wrong number of arguments.
        for arguments in ([], [str(self.root), "extra"]):
            result = subprocess.run([sys.executable, script, *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)

    def test_line_endings_are_preserved(self) -> None:
        for path in (SYS_DLL, LAUNCHER):
            self.assertNotIn(b"\r", self.pristine[path], path)
            self.assertNotIn(b"\r", self.patched[path], path)
        for block in (HELPER_BLOCK, CALL_BLOCK, SPEW_ERROR_BLOCK):
            self.assertNotIn(b"\r", block)


class FatalErrorMarkerFactsTest(unittest.TestCase):
    """Why the text has to be written by the two functions themselves."""

    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.sys_dll = pinned("show", f"HEAD:" + SYS_DLL)
        cls.sv_log = pinned("show", f"HEAD:" + SV_LOG_CPP)
        cls.launcher = pinned("show", f"HEAD:" + LAUNCHER)

    def test_sys_error_text_reaches_stderr_only_behind_dev(self) -> None:
        print_function = function(self.sys_dll, b"void Sys_Printf(char *fmt, ...)\n")
        self.assertIn(b"\tif ( developer.GetInt() )\n", print_function)
        self.assertIn(b'\t\tfprintf( stderr, "%s", text );\n', print_function[print_function.index(b"\tif ( developer.GetInt() )\n") :])
        self.assertIn(b"\tif ( s_bIsDedicated )\n\t{\n\t\tprintf( \"%s\", text );\n", print_function)

    def test_the_server_log_writes_only_while_it_is_active(self) -> None:
        log_printf = function(self.sv_log, b"void CLog::Printf( const char *fmt, ... )\n")
        self.assertIn(b"\tif ( !IsActive() )\n\t{\n\t\treturn;\n\t}\n", log_printf)

    def test_sys_error_internal_leaves_through__exit(self) -> None:
        internal = function(self.sys_dll, b"void Sys_Error_Internal( bool bMinidump, const char *error, va_list argsList )\n")
        self.assertTrue(internal.endswith(b"\t_exit( 100 );\n#endif\n}\n"))
        self.assertEqual([line for line in code_lines(internal) if b"exit(" in line], [b"\t_exit( 100 );"])
        # The console output of the function needs developer; the stdout line of the minidump
        # branch needs both the flag and the absence of -nominidumps ...
        self.assertIn(b'\tif ( bMinidump && !Plat_IsInDebugSession() && !CommandLine()->FindParm( "-nominidumps") )\n', internal)
        self.assertIn(b'\t\tprintf("\\n ##### Sys_Error: %s", text );\n\t\tfflush(stdout );\n\n\t\traise(SIGTRAP);\n', internal)
        # ... and the message box is skipped by a flag as well.
        self.assertIn(b'\t\t!CommandLine()->FindParm( "-nomessagebox" ) &&\n', internal)
        self.assertNotIn(b"getenv", internal)
        self.assertNotIn(b"fopen", internal)

    def test_error_of_the_launcher_hook_ends_in__exit_behind_a_box(self) -> None:
        hook = function(self.launcher, b"SpewRetval_t LauncherDefaultSpewFunc( SpewType_t spewType, char const *pMsg )\n")
        self.assertIn(
            b"\tcase SPEW_ERROR:\n"
            b"\tdefault:\n"
            b"#if defined( WIN32 ) || defined( USE_SDL )\n"
            b'\t\t::MessageBox( NULL, pMsg, "Error!", MB_OK | MB_SYSTEMMODAL | MB_ICONERROR );\n'
            b"#endif\n"
            b"\t\t_exit( 1 );\n",
            hook,
        )
        self.assertNotIn(b"BOOTDIAG2", hook)

    def test_the_engine_spew_hook_routes_error_into_sys_error(self) -> None:
        # Sys_InitGame() replaces the hook of the launcher with Sys_SpewFunc(); an Error() that
        # arrives there is passed to Sys_Error(), so the line Sys_Error_Internal() writes covers
        # both phases of a start.
        hook = function(self.sys_dll, b"SpewRetval_t Sys_SpewFunc( SpewType_t spewType, const char *pMsg )\n")
        self.assertIn(b'\tif (spewType == SPEW_ERROR)\n\t{\n\t\tSys_Error( "%s", pMsg );\n\t\treturn SPEW_ABORT;\n\t}\n', hook)
        self.assertIn(b"\tSpewOutputFunc( Sys_SpewFunc );\n", self.sys_dll)
        self.assertIn(b"\tSpewOutputFunc( LauncherDefaultSpewFunc );\n", self.launcher)


if __name__ == "__main__":
    unittest.main()
