#!/usr/bin/env python3
"""Regression tests for the unattended-start source transformation and the gate markers.

The tests export ``launcher_main/ios/Launchdiag.m``, ``appframework/sdlmgr.cpp``,
``launcher_main/main.cpp``, ``launcher/launcher.cpp``, ``togles/linuxwin/glentrypoints.cpp``
and ``public/filesystem_init.cpp`` from the pinned upstream commit, apply
``patch_ios_unattended.py`` (and, for the marker check, ``patch_ios_angle_bundle_load.py``)
to temporary copies and check that everything outside the inserted block is byte-identical.
Objective-C semantics are not executed here: the ``simulator-runtime`` job of the renderer
workflow compiles and runs the transformed file. The last tests tie the marker lists of
``check_simulator_runtime.py`` to the pinned sources and to the inserted blocks, so a
marker that the engine no longer prints is caught before a Simulator run is spent on it.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import check_simulator_runtime
import patch_ios_angle_bundle_load
import patch_ios_unattended

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

LAUNCHDIAG = patch_ios_unattended.LAUNCHDIAG
SDLMGR = patch_ios_angle_bundle_load.SDLMGR
GLENTRYPOINTS = "togles/linuxwin/glentrypoints.cpp"
ALERT_ANCHOR = patch_ios_unattended.ALERT_ANCHOR
AUTOSTART_BLOCK = patch_ios_unattended.AUTOSTART_BLOCK
AUTOSTART_VARIABLE = patch_ios_unattended.AUTOSTART_VARIABLE
HELPER_NAME = patch_ios_angle_bundle_load.HELPER_NAME

# Gate markers with a substituted value, mapped to the fragments that produce them: the printf
# format of the C source and the call site (or helper name) that substitutes it.
SUBSTITUTED_MARKERS = {
    "SDL video target is '": (
        b"SDL video target is '%s'",
        b"SDL_GetCurrentVideoDriver()",
    ),
    "DIAG: CreateHiddenGameWindow(1280x720) entered": (
        b"DIAG: CreateHiddenGameWindow(%dx%d) entered",
        b'CreateHiddenGameWindow( "", 1280, 720 )',
    ),
    'DIAG: IOS: dlopen("libEGL.framework/libEGL") = ': (
        patch_ios_angle_bundle_load.REPORT_FORMAT,
        b'IOS_OpenFrameworkLibrary("libEGL.framework/libEGL")',
    ),
    'DIAG: IOS: dlopen("libGLESv2.framework/libGLESv2") = ': (
        patch_ios_angle_bundle_load.REPORT_FORMAT,
        b'IOS_OpenFrameworkLibrary("libGLESv2.framework/libGLESv2")',
    ),
}
# boot_diag.log markers whose C source spells the quotes as \" escapes.
BOOT_SOURCE_FORMS = {
    'dlopen("': b'dlopen(\\"%s\\")',
    'dlsym("LauncherMain") returned ': b'dlsym(\\"LauncherMain\\") returned %p',
}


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


def without_comments(block: bytes) -> list[bytes]:
    """Non-empty lines of ``block`` that are not // comments, verbatim."""
    return [line for line in block.split(b"\n") if line.strip() and not line.strip().startswith(b"//")]


class UnattendedStartPatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        cls.pristine = pinned("show", f"HEAD:{LAUNCHDIAG}")
        target = cls.root / LAUNCHDIAG
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(cls.pristine)
        cls.changed = patch_ios_unattended.patch_launchdiag(target)
        cls.patched = target.read_bytes()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def test_file_is_rewritten_once(self) -> None:
        self.assertTrue(self.changed)
        self.assertNotIn(AUTOSTART_VARIABLE, self.pristine)
        self.assertNotIn(b"setvbuf", self.pristine)
        self.assertNotIn(b"autoStart", self.pristine)
        self.assertNotIn(b"unattended", self.pristine)

    def test_unattended_block_sits_between_the_window_and_the_alert(self) -> None:
        pristine = self.pristine
        index = pristine.index(ALERT_ANCHOR)
        before = pristine[:index]
        # Everything above the anchor already ran: exec_dir/APP_LIB_PATH, the window...
        self.assertTrue(before.rstrip(b"\t\n").endswith(b"IOS_PrepareView();"))
        self.assertIn(b'setenv("VALVE_GAME_PATH", IOS_GetDocsDir(), 1);', before)
        self.assertIn(b"char exec_dir[PATH_MAX];", before)
        self.assertIn(b'setenv("APP_LIB_PATH", exec_dir, 1);', before)
        # ... and the alert is created on the next line in the original file.
        self.assertTrue(pristine[index:].startswith(ALERT_ANCHOR + b"\n\tUIAlertView * alert = [[UIAlertView alloc] init];"))
        self.assertEqual(self.patched, before + AUTOSTART_BLOCK + pristine[index:])

    def test_dialog_path_is_untouched(self) -> None:
        pristine = self.pristine
        tail = pristine[pristine.index(ALERT_ANCHOR):]
        self.assertTrue(self.patched.endswith(tail))
        self.assertIn(b"[alert show];", tail)
        self.assertIn(b"while( button == -1 ) {", tail)
        self.assertIn(b'fopen( settingspath, "wb" )', tail)
        self.assertIn(b'fopen( settingspath, "rb" )', tail)

    def test_block_takes_the_same_steps_as_the_dialog_path(self) -> None:
        block = AUTOSTART_BLOCK
        for step in (
            b'const char *autoStartArgs = getenv("IOS_AUTOSTART_ARGS");',
            b"if( autoStartArgs )",
            b"const char *autoDocsDir = IOS_GetDocsDir();",
            b"[[NSFileManager defaultManager] changeCurrentDirectoryPath:autoWorkingDir];",
            b'componentsSeparatedByString:@" "',
            b"szArgv = calloc( autoCount + 2, sizeof( char* ) );",
            b"szArgc = autoCount + 1;",
            b"szArgv[autoCount + 1] = 0;",
            b"szArgv[autoIndex + 1] = strdup( [autoArgv[autoIndex] UTF8String] );",
        ):
            self.assertIn(step, block)
        # The dialog path builds argv the same way right after the alert is dismissed.
        dialog = self.pristine
        for step in (
            b"[[NSFileManager defaultManager] changeCurrentDirectoryPath:workingDir];",
            b'NSArray *argv = [ args.text componentsSeparatedByString:@" " ];',
            b"szArgv = calloc( count + 2, sizeof( char* ) );",
            b"szArgc = count + 1;",
            b"szArgv[count + 1] = 0;",
            b"szArgv[i + 1] = strdup( [argv[i] UTF8String] );",
        ):
            self.assertIn(step, dialog)

    def test_block_is_guarded_and_leaves_the_function_through_return(self) -> None:
        # After its explanatory comment the block is one getenv() and one if().
        statements = without_comments(AUTOSTART_BLOCK)
        self.assertEqual(
            statements[0:3],
            [b'\tconst char *autoStartArgs = getenv("IOS_AUTOSTART_ARGS");', b"\tif( autoStartArgs )", b"\t{"],
        )
        self.assertEqual(statements[-2:], [b"\t\treturn;", b"\t}"])
        self.assertTrue(AUTOSTART_BLOCK.endswith(b"\t\treturn;\n\t}\n\n"))
        self.assertEqual(AUTOSTART_BLOCK.count(b"{"), AUTOSTART_BLOCK.count(b"}"))
        # IOS_GetArgs() only returns a count once szArgv is set; both are set before the return.
        self.assertLess(AUTOSTART_BLOCK.index(b"szArgc = autoCount + 1;"), AUTOSTART_BLOCK.rindex(b"return;"))
        self.assertEqual(AUTOSTART_BLOCK.count(b"return;"), 2)
        self.assertIn(b"if(szArgv != NULL)", self.pristine)
        self.assertIn(b"\t*out = szArgv;\n\t\treturn szArgc;", self.pristine)

    def test_stdout_is_made_unbuffered_before_anything_else_in_the_branch(self) -> None:
        branch = AUTOSTART_BLOCK[AUTOSTART_BLOCK.index(b"\t{\n") + len(b"\t{\n"):]
        statements = without_comments(branch)
        self.assertEqual(statements[0], b"\t\tsetvbuf( stdout, NULL, _IONBF, 0 );")
        setvbuf = AUTOSTART_BLOCK.index(b"setvbuf( stdout, NULL, _IONBF, 0 );")
        self.assertLess(setvbuf, AUTOSTART_BLOCK.index(b"changeCurrentDirectoryPath:autoWorkingDir"))
        self.assertLess(setvbuf, AUTOSTART_BLOCK.index(b"componentsSeparatedByString"))
        self.assertLess(setvbuf, AUTOSTART_BLOCK.index(b"NSLog("))
        self.assertEqual(AUTOSTART_BLOCK.count(b"setvbuf("), 1)

    def test_argv_zero_outlives_the_frame_unlike_in_the_dialog_path(self) -> None:
        # The dialog path stores the address of the local exec_dir array; the block keeps a copy.
        self.assertIn(b"\tszArgv[0] = exec_dir;\n", self.pristine)
        self.assertIn(b"\t\tszArgv[0] = strdup( exec_dir );\n", AUTOSTART_BLOCK)

    def test_block_names_are_new_to_the_file(self) -> None:
        for name in (b"autoStartArgs", b"autoDocsDir", b"autoWorkingDir", b"autoArgv", b"autoCount", b"autoIndex"):
            self.assertNotIn(name, self.pristine)
            self.assertEqual(self.patched.count(name), AUTOSTART_BLOCK.count(name), name)

    def test_everything_the_block_uses_is_declared_above_it(self) -> None:
        patched = self.patched
        block_at = patched.index(AUTOSTART_BLOCK)
        for declaration in (
            b"#include <stdlib.h>",
            b"#include <limits.h>",
            b"#import <UIKit/UIKit.h>",
            b"int szArgc;",
            b"char **szArgv;",
            b"const char *IOS_GetDocsDir(void)",
            b"char exec_dir[PATH_MAX];",
        ):
            self.assertLess(patched.index(declaration), block_at, declaration)
        # The dialog path already uses the stdio/errno/string facilities the block relies on,
        # which proves <stdio.h>/<errno.h>/<string.h> reach this file.
        for used_by_dialog in (
            b'snprintf(settingspath, sizeof(settingspath), "%s/settings.bin", docsDir );',
            b"FILE *settingsfile;",
            b'NSLog(@"%s", strerror(errno));',
            b"szArgv[i + 1] = strdup( [argv[i] UTF8String] );",
        ):
            self.assertIn(used_by_dialog, self.pristine)
        self.assertEqual(patched.count(b"IOS_AUTOSTART_ARGS"), 2)

    def test_transformation_is_idempotent(self) -> None:
        self.assertFalse(patch_ios_unattended.patch_launchdiag(self.root / LAUNCHDIAG))
        self.assertEqual((self.root / LAUNCHDIAG).read_bytes(), self.patched)

    def test_changed_anchor_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / LAUNCHDIAG
            target.parent.mkdir(parents=True)
            # The anchor appears twice: refuse instead of picking one.
            target.write_bytes(self.pristine + ALERT_ANCHOR)
            with self.assertRaisesRegex(RuntimeError, "expected exactly one anchor"):
                patch_ios_unattended.patch_launchdiag(target)
            # The anchor is gone: refuse.
            target.write_bytes(self.pristine.replace(ALERT_ANCHOR, b"\tint changed = 0;"))
            with self.assertRaisesRegex(RuntimeError, "expected exactly one anchor"):
                patch_ios_unattended.patch_launchdiag(target)
            # The marker is present but the block around it differs: refuse too.
            target.write_bytes(self.pristine + AUTOSTART_BLOCK.replace(b"autoStartArgs", b"other"))
            with self.assertRaisesRegex(RuntimeError, "expected exactly one inserted block"):
                patch_ios_unattended.patch_launchdiag(target)

    def test_command_line_reports_the_file_once(self) -> None:
        script = str(Path(patch_ios_unattended.__file__))
        result = subprocess.run([sys.executable, script, str(self.root)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"{LAUNCHDIAG}: unattended start already present."])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / LAUNCHDIAG
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.pristine)
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), [f"{LAUNCHDIAG}: IOS_AUTOSTART_ARGS starts the engine without the alert."])
            self.assertEqual(target.read_bytes(), self.patched)
        for arguments in ([], [str(self.root), "extra"]):
            result = subprocess.run([sys.executable, script, *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)

    def test_line_endings_are_preserved(self) -> None:
        self.assertNotIn(b"\r", self.pristine)
        self.assertNotIn(b"\r", self.patched)
        self.assertNotIn(b"\r", AUTOSTART_BLOCK)
        self.assertEqual(len(self.patched), len(self.pristine) + len(AUTOSTART_BLOCK))


class GateMarkerSourceTest(unittest.TestCase):
    """The Simulator gate reads markers; these tests prove the pinned engine prints them."""

    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.main = pinned("show", "HEAD:launcher_main/main.cpp")
        cls.launcher = pinned("show", "HEAD:launcher/launcher.cpp")
        cls.glentrypoints = pinned("show", "HEAD:" + GLENTRYPOINTS)
        # Both patches are part of what the Simulator job compiles, so the marker check reads the
        # patched file, exactly as the build does.
        cls.sdlmgr = pinned("show", "HEAD:" + SDLMGR)
        cls.patched_sdlmgr = cls.sdlmgr
        for original, replacement, marker in patch_ios_angle_bundle_load.REPLACEMENTS:
            assert cls.patched_sdlmgr.count(original) == 1 and marker not in cls.patched_sdlmgr
            cls.patched_sdlmgr = cls.patched_sdlmgr.replace(original, replacement, 1)
        cls.filesystem_init = pinned("show", "HEAD:public/filesystem_init.cpp")
        cls.block = AUTOSTART_BLOCK

    def test_every_gate_marker_is_printed_by_the_pinned_engine_or_the_patches(self) -> None:
        boot = self.main + self.launcher
        angle = self.patched_sdlmgr + self.launcher + self.block
        for markers, source, group in (
            (check_simulator_runtime.BOOT_MARKERS, boot, "boot"),
            (check_simulator_runtime.CONSOLE_MARKERS, angle, "angle"),
        ):
            self.assertTrue(any(entry[1] == "pointer" for entry in markers))
            self.assertEqual(len({entry[0] for entry in markers}), len(markers))
            for marker, _ in markers:
                with self.subTest(marker=marker):
                    if marker in SUBSTITUTED_MARKERS:
                        for fragment in SUBSTITUTED_MARKERS[marker]:
                            self.assertIn(fragment, source, fragment)
                    elif marker in BOOT_SOURCE_FORMS:
                        self.assertIn(BOOT_SOURCE_FORMS[marker], source)
                    else:
                        # A marker is the fixed prefix of the printf format the engine prints.
                        self.assertIn(marker.encode(), source)
        # The runtime forms of the escaped boot markers follow from their C formats.
        self.assertNotIn(b'dlopen("', self.main)
        path = BOOT_SOURCE_FORMS['dlopen("'].replace(b"%s", b"/x/liblauncher.dylib").replace(b"\\", b"")
        self.assertEqual(path, b'dlopen("/x/liblauncher.dylib")')
        self.assertTrue(path.startswith('dlopen("'.encode()))
        symbol = BOOT_SOURCE_FORMS['dlsym("LauncherMain") returned '].replace(b"%p", b"0x0").replace(b"\\", b"")
        self.assertEqual(symbol, b'dlsym("LauncherMain") returned 0x0')
        self.assertTrue(symbol.startswith('dlsym("LauncherMain") returned '.encode()))
        for failure in check_simulator_runtime.BOOT_FAILURES:
            self.assertIn(failure.encode(), boot)
        self.assertIn(check_simulator_runtime.UNATTENDED_MARKER.encode(), self.block)
        self.assertNotIn(check_simulator_runtime.UNATTENDED_MARKER.encode(), boot + self.sdlmgr)
        # The dlopen() reports belong to the patch: the pinned file does not print them.
        self.assertNotIn(b"DIAG: IOS: dlopen", self.sdlmgr)
        self.assertIn(b"DIAG: IOS: dlopen", self.patched_sdlmgr)

    def test_console_markers_are_not_ordered_across_output_streams(self) -> None:
        # Only markers written through Msg()/fprintf(stderr) after the launcher installed its spew
        # hook are checked in order; stdout (printf) may lag behind when both are redirected.
        launcher = self.launcher
        hook = launcher.index(b"SpewOutputFunc( LauncherDefaultSpewFunc );")
        self.assertIn(b'\tfprintf( stderr, "%s", pMsg );\n', launcher[launcher.index(b"SpewRetval_t LauncherDefaultSpewFunc("): hook])
        for marker, _ in check_simulator_runtime.CONSOLE_MARKERS:
            self.assertNotIn(marker, ("SDL version", "GL_RENDERER", "GL_VENDOR", "GL_VERSION"))
        # The stdout lines: Msg() before the hook (the default spew function printf()s)...
        version = launcher.index(b'Msg("SDL version: %d.%d.%d rev: %s\\n"')
        self.assertLess(version, hook)
        # ...and Plat_DebugString (printf) for the -gl_dump_strings block.
        debug_printf = self.sdlmgr[self.sdlmgr.index(b"static void DebugPrintf( const char *pMsg, ... )"):]
        self.assertIn(b"\tPlat_DebugString( buf );\n}\n", debug_printf[: debug_printf.index(b"\n}\n") + len(b"\n}\n")])
        dump = self.sdlmgr[self.sdlmgr.index(b'if ( CommandLine()->FindParm( "-gl_dump_strings" ) )'):]
        for statement in (b'DebugPrintf("GL_RENDERER: %s\\n"', b'DebugPrintf("GL_VENDOR: %s\\n"', b'DebugPrintf("GL_VERSION: %s\\n"'):
            self.assertIn(statement, dump[: dump.index(b'DIAG: about to call glGenFramebuffers')])
        for line in check_simulator_runtime.INFORMATION_PATTERN.pattern.split("|"):
            self.assertIn(line.encode(), launcher + self.patched_sdlmgr + self.glentrypoints)

    def test_pinned_evidence_that_the_markers_precede_the_game_content_requirement(self) -> None:
        # CSDLMgr() calls Init() from its constructor, Init() loads the frameworks and creates the
        # hidden window, and the EGL/s swaps happen in CreateHiddenGameWindow before Create()
        # returns; PreInit() is the next stage and the first one that looks for gameinfo.txt.
        sdlmgr = self.patched_sdlmgr
        constructor = sdlmgr.index(b"CSDLMgr::CSDLMgr()\n{\n\tm_Window = NULL;\n\tInit();")
        helper = sdlmgr.index(HELPER_NAME)
        init = sdlmgr.index(b"InitReturnVal_t CSDLMgr::Init()\n{\n")
        call = sdlmgr.index(b'\tl_egl = IOS_OpenFrameworkLibrary("libEGL.framework/libEGL")')
        hidden = sdlmgr.index(b'if ( !CreateHiddenGameWindow( "", 1280, 720 ) )', init)
        window = sdlmgr.index(b"bool CSDLMgr::CreateHiddenGameWindow(")
        last = sdlmgr.index(b"DIAG: CreateHiddenGameWindow about to return true")
        for earlier, later in ((constructor, helper), (helper, init), (init, call), (call, hidden), (hidden, window), (window, last)):
            self.assertLess(earlier, later)
        for marker, _ in check_simulator_runtime.CONSOLE_MARKERS:
            if not marker.startswith("DIAG: ") or marker.startswith("DIAG: IOS: dlopen("):
                continue
            # The window size of the first marker is substituted by the call site checked above.
            printed = SUBSTITUTED_MARKERS[marker][0] if marker in SUBSTITUTED_MARKERS else marker.encode()
            at = sdlmgr.index(printed)
            # From the first line of the function up to and including its "return true" report.
            self.assertLess(window, at, marker)
            self.assertLessEqual(at, last, marker)
        # The two framework loads are reported from inside Init(), before the window exists.
        report = sdlmgr.index(patch_ios_angle_bundle_load.REPORT_FORMAT)
        self.assertLess(helper, report)
        self.assertLess(report, init)
        # SDL_GL_SwapWindow really presents through ANGLE in this file.
        self.assertIn(b"#if ANGLE\n#define SDL_GL_SwapWindow(x) eglSwapBuffers(native_display, surface)", sdlmgr)
        for number in (1, 2, 3):
            self.assertIn(b"\tSDL_GL_SwapWindow(m_Window);\n\tMsg( \"DIAG: SDL_GL_SwapWindow #%d returned\\n\"" % number, sdlmgr)
        launcher = self.launcher
        create = launcher.index(b"bool CSourceAppSystemGroup::Create()")
        preinit = launcher.index(b"bool CSourceAppSystemGroup::PreInit()")
        self.assertLess(create, launcher.index(b"AddSystem( (IAppSystem *)CreateSDLMgr(), SDLMGR_INTERFACE_VERSION );"))
        self.assertLess(launcher.index(b"Create() about to return true"), preinit)
        self.assertLess(preinit, launcher.index(b"FileSystem_SetupSteamEnvironment( steamInfo ) != FS_OK"))
        self.assertIn(b"steamInfo.m_bOnlyUseDirectoryName = true;", launcher[preinit:])
        # Without -game the directory is the hl2 default, so the missing gameinfo.txt message
        # names hl2.
        self.assertIn(b'return CommandLine()->ParmValue( "-defaultgamedir", DEFAULT_HL2_GAMEDIR );', launcher)

    def test_terminal_messages_exist_in_the_pinned_filesystem_setup(self) -> None:
        for fragment in (b'"gameinfo.txt"', b"Setup file '%s' doesn't exist in subdirectory '%s'.", b'"%s is missing."'):
            self.assertIn(fragment, self.filesystem_init)
        pattern = check_simulator_runtime.TERMINAL_PATTERN
        for message, matched in (
            ("Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.", "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'."),
            ("Setup file 'gameinfo.txt' doesn't exist in subdirectory 'cstrike'.", "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'cstrike'."),
            ("/Documents/hl2/gameinfo.txt is missing.", "gameinfo.txt is missing."),
        ):
            self.assertEqual(pattern.search(message).group(0), matched)
            self.assertTrue(message.endswith(matched))
        for message in (
            "Setup file 'GameInfo.txt' doesn't exist",
            "gameinfo.txt.bak is missing.",
            "gameinfo.txt",
            "Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'",
        ):
            self.assertIsNone(pattern.search(message), message)
        # Both messages end the process through Error(), which the launcher reports on stderr.
        self.assertIn(b"SetupFileSystemError( true, FS_MISSING_GAMEINFO_FILE, \"Setup file '%s' doesn't exist in subdirectory '%s'.", self.filesystem_init)
        self.assertIn(b'return SetupFileSystemError( true, FS_MISSING_GAMEINFO_FILE, "%s is missing.", gameinfoFilename );', self.filesystem_init)

    def test_boot_markers_come_from_the_two_append_only_writers(self) -> None:
        # BootDiag() (launcher stub) and BOOTDIAG2() (liblauncher) both open Documents/boot_diag.log
        # in append mode and flush after every line, which is why the gate reads the last start.
        for source in (self.main, self.launcher):
            self.assertIn(b'fopen( path, "a" );', source)
        self.assertIn(b'BootDiag( "--- main() entered, pid=%d ---", getpid() );', self.main)
        self.assertIn(b'snprintf( path, sizeof(path), "%s/boot_diag.log", docsDir );', self.main)
        self.assertIn(b'execve(argv[0], argv, environ);', self.main)
        self.assertIn(b'BootDiag( "execve() returned (this only happens on failure) -- continuing without re-exec" );', self.main)
        self.assertEqual(self.main.count(b'--- main() entered'), 1)


if __name__ == "__main__":
    unittest.main()
