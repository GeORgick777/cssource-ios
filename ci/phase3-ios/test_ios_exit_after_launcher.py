#!/usr/bin/env python3
"""Regression tests for the end-of-launcher source transformation.

The tests export ``launcher_main/main.cpp`` from the pinned upstream commit, apply
``patch_ios_exit_after_launcher.py`` to a temporary copy and check that everything outside
the replaced block is byte-identical, that the desktop build keeps its single ``return`` and
that the iOS build ends the process with the return value of ``LauncherMain()`` after
writing it to boot_diag.log.

The process behaviour itself (the process is gone after the return, with that status) is not
executed here. The facts the transformation rests on are: the vendored SDL 2.0.17 keeps the
process alive behind ``SDL_main``, a failed startup stage returns from
``CAppSystemGroup::Run()`` without a shutdown, and the dialog of the same stub already ends
the process with ``exit()``. The ``simulator-runtime`` job of the renderer workflow compiles
and runs the transformed file.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import patch_ios_exit_after_launcher
import patch_ios_skip_reexec
from audit_renderer_backend import PINNED_THIRDPARTY

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

MAIN_CPP = patch_ios_exit_after_launcher.MAIN_CPP
PINNED_BLOCK = patch_ios_exit_after_launcher.PINNED_BLOCK
REPLACEMENT_BLOCK = patch_ios_exit_after_launcher.REPLACEMENT_BLOCK
EXIT_MARKER = patch_ios_exit_after_launcher.EXIT_MARKER
LAUNCHDIAG = "launcher_main/ios/Launchdiag.m"
APP_SYSTEM_GROUP = "appframework/AppSystemGroup.cpp"
POSIX_APP = "appframework/posixapp.cpp"
FILESYSTEM_INIT = "public/filesystem_init.cpp"
LAUNCHER_CPP = "launcher/launcher.cpp"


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


THIRDPARTY = UPSTREAM / "thirdparty"


def require_thirdparty() -> None:
    if not (THIRDPARTY / ".git").exists():
        if REQUIRE_UPSTREAM:
            raise RuntimeError(f"pinned thirdparty checkout is required: {THIRDPARTY}")
        raise unittest.SkipTest(f"pinned thirdparty checkout is not available: {THIRDPARTY}")
    head = subprocess.run(
        ["git", "-C", str(THIRDPARTY), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
    ).stdout.decode().strip()
    if head != PINNED_THIRDPARTY:
        raise RuntimeError(f"thirdparty checkout is at {head}, expected {PINNED_THIRDPARTY}")


def vendored(path: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(THIRDPARTY), "show", f"{PINNED_THIRDPARTY}:{path}"],
        check=True,
        capture_output=True,
    ).stdout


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


class ExitAfterLauncherPatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        cls.pristine = pinned("show", f"HEAD:{MAIN_CPP}")
        target = export(cls.root, MAIN_CPP, cls.pristine)
        cls.changed = patch_ios_exit_after_launcher.patch_main(cls.root)
        cls.patched = target.read_bytes()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def test_file_is_rewritten_once(self) -> None:
        self.assertTrue(self.changed)
        self.assertEqual(
            code_lines(PINNED_BLOCK),
            [
                b'\tBootDiag( "Calling launchermain() -- if boot_diag.log ends here, the crash/hang is inside liblauncher.dylib or deeper (engine.dylib etc), not in this launcher stub" );',
                b"\treturn launchermain( argc, argv );",
                b"}",
            ],
        )
        self.assertNotIn(EXIT_MARKER.encode(), self.pristine)
        self.assertNotIn(b"exit(", self.pristine)
        self.assertNotIn(b"_exit(", self.pristine)
        self.assertNotIn(b"launcherResult", self.pristine)

    def test_everything_outside_the_block_is_byte_identical(self) -> None:
        self.assertEqual(self.pristine.count(PINNED_BLOCK), 1)
        at = self.pristine.index(PINNED_BLOCK)
        before = self.pristine[:at]
        after = self.pristine[at + len(PINNED_BLOCK) :]
        self.assertEqual(self.patched, before + REPLACEMENT_BLOCK + after)
        self.assertEqual(len(self.patched), len(self.pristine) - len(PINNED_BLOCK) + len(REPLACEMENT_BLOCK))
        # The block is the end of main(): what follows is the #else/#error pair that closes
        # the WIN32 || POSIX branch of the file, and then the X360 launcher.
        self.assertEqual(after[: len(b"\n#else\n#error\n#endif // WIN32 || POSIX\n")], b"\n#else\n#error\n#endif // WIN32 || POSIX\n")

    def test_block_sits_behind_the_last_boot_marker_of_the_stub(self) -> None:
        block_at = self.patched.index(REPLACEMENT_BLOCK)
        marker = b'\tBootDiag( "Calling launchermain()'
        # The last boot marker of the stub opens the block, and it is the only one.
        self.assertEqual(self.patched.count(marker), 1)
        self.assertEqual(self.patched.index(marker), block_at + len(b"#ifdef IOS\n"))
        # The lines of the block in front of the #ifndef IOS are the pinned ones.
        self.assertTrue(
            REPLACEMENT_BLOCK.startswith(PINNED_BLOCK[: PINNED_BLOCK.index(b"\treturn launchermain( argc, argv );")])
        )

    def test_desktop_build_keeps_its_single_return(self) -> None:
        desktop = REPLACEMENT_BLOCK[REPLACEMENT_BLOCK.index(b"#ifndef IOS\n") : REPLACEMENT_BLOCK.index(b"#else\n")]
        self.assertEqual(code_lines(desktop), [b"\treturn launchermain( argc, argv );"])

    def test_ios_build_ends_the_process_with_the_launcher_result(self) -> None:
        ios = REPLACEMENT_BLOCK[REPLACEMENT_BLOCK.index(b"#else\n") : REPLACEMENT_BLOCK.index(b"#endif\n}\n")]
        self.assertEqual(
            code_lines(ios),
            [
                b"\tint launcherResult = launchermain( argc, argv );",
                b'\tBootDiag( "launchermain() returned %d -- ending the process", launcherResult );',
                b"\texit( launcherResult );",
            ],
        )
        # The directive pair separates the branches; the first #endif closes the boot marker
        # of both builds, the last one the iOS branch, and the closing brace ends main() once.
        self.assertEqual(REPLACEMENT_BLOCK.count(b"#ifndef IOS"), 1)
        self.assertEqual(REPLACEMENT_BLOCK.count(b"#else"), 1)
        self.assertEqual(REPLACEMENT_BLOCK.count(b"#endif"), 2)
        self.assertLess(REPLACEMENT_BLOCK.index(b"#ifndef IOS"), REPLACEMENT_BLOCK.index(b"#else"))
        self.assertLess(REPLACEMENT_BLOCK.index(b"#else"), REPLACEMENT_BLOCK.rindex(b"#endif"))
        self.assertTrue(REPLACEMENT_BLOCK.endswith(b"#endif\n}\n"))
        self.assertEqual(code_lines(REPLACEMENT_BLOCK)[-1], b"}")
        # Each build compiles exactly one call: the two calls of the file are the two branches.
        self.assertEqual(self.pristine.count(b"launchermain( argc, argv )"), 1)
        self.assertEqual(self.patched.count(b"launchermain( argc, argv )"), 2)
        self.assertEqual(REPLACEMENT_BLOCK.count(b"launchermain( argc, argv )"), 2)
        # The one exit() of the code of the file is this one (the comments name it too).
        self.assertEqual([line for line in code_lines(self.patched) if b"exit(" in line], [b"\texit( launcherResult );"])
        self.assertNotIn(b"_exit(", self.patched)

    def test_marker_carries_the_return_value_and_precedes_the_exit(self) -> None:
        ios = REPLACEMENT_BLOCK[REPLACEMENT_BLOCK.index(b"#else\n") :]
        call = ios.index(b"\tint launcherResult = launchermain( argc, argv );\n")
        marker = ios.index(b"\tBootDiag( \"" + EXIT_MARKER.encode() + b"%d -- ending the process\", launcherResult );\n")
        end = ios.index(b"\texit( launcherResult );\n")
        self.assertLess(call, marker)
        self.assertLess(marker, end)
        # The gate reads the number that follows the marker on the same line: the format
        # string is the whole text up to the conversion.
        self.assertEqual(REPLACEMENT_BLOCK.count(EXIT_MARKER.encode()), 1)

    def test_marker_is_written_by_the_boot_diagnostic_of_the_stub(self) -> None:
        # BootDiag() opens Documents/boot_diag.log and flushes after every line, so the
        # marker is on disk before exit() ends the process.
        dialog = self.pristine[self.pristine.index(b"#ifdef IOS\n// Diagnostics for the gap") : self.pristine.index(b"int main( int argc, char *argv[] )\n")]
        self.assertIn(b"static void BootDiag( const char *fmt, ... )\n", dialog)
        self.assertIn(b"\t\tsnprintf( path, sizeof(path), \"%s/boot_diag.log\", docsDir );\n", dialog)
        self.assertIn(b"\tfputc( \'\\n\', g_bootDiagFile );\n\tfflush( g_bootDiagFile );\n", dialog)
        self.assertIn(b"\tvfprintf( g_bootDiagFile, fmt, args );\n", dialog)
        self.assertIn(b'\tBootDiag( "launchermain() returned %d -- ending the process", launcherResult );\n', REPLACEMENT_BLOCK)

    def test_exit_is_declared_for_the_ios_build(self) -> None:
        # The iOS build goes through the POSIX branch of the file, which includes <stdlib.h>
        # (exit) next to the headers the stub already uses for setenv()/getenv().
        posix = self.pristine[self.pristine.index(b"#ifdef POSIX\n") : self.pristine.index(b"#ifdef IOS\n#include \"SDL2/SDL.h\"\n")]
        self.assertIn(b"#include <stdlib.h>\n", posix)
        self.assertIn(b"#elif POSIX\ntypedef int (*LauncherMain_t)( int argc, char **argv );\n", self.pristine)
        # ... and a build that is neither WIN32 nor POSIX does not compile the stub at all.
        self.assertIn(b"\n#else\n#error\n#endif // WIN32 || POSIX\n", self.pristine)

    def test_transformation_is_idempotent(self) -> None:
        self.assertFalse(patch_ios_exit_after_launcher.patch_main(self.root))
        self.assertEqual((self.root / MAIN_CPP).read_bytes(), self.patched)

    def test_changed_block_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = export(root, MAIN_CPP, self.pristine)
            # The block appears twice: refuse instead of picking one.
            target.write_bytes(self.pristine + PINNED_BLOCK)
            with self.assertRaisesRegex(RuntimeError, "expected exactly one launchermain\\(\\) return block"):
                patch_ios_exit_after_launcher.patch_main(root)
            # The call is gone: refuse.
            target.write_bytes(self.pristine.replace(PINNED_BLOCK, b"\treturn Sys_Exit( argc, argv );\n}\n"))
            with self.assertRaisesRegex(RuntimeError, "expected exactly one launchermain\\(\\) return block"):
                patch_ios_exit_after_launcher.patch_main(root)
            # The marker is present but the block around it differs: refuse too.
            target.write_bytes(self.pristine.replace(PINNED_BLOCK, REPLACEMENT_BLOCK.replace(b"exit( launcherResult );", b"exit( 0 );", 1)))
            self.assertIn(EXIT_MARKER.encode(), target.read_bytes())
            with self.assertRaisesRegex(RuntimeError, "expected exactly one replaced block"):
                patch_ios_exit_after_launcher.patch_main(root)
            # A line ending conversion of the checkout does not match the block: refuse.
            target.write_bytes(self.pristine.replace(b"\n", b"\r\n"))
            with self.assertRaisesRegex(RuntimeError, "expected exactly one launchermain\\(\\) return block"):
                patch_ios_exit_after_launcher.patch_main(root)

    def test_command_line_reports_the_file_once(self) -> None:
        script = str(Path(patch_ios_exit_after_launcher.__file__))
        result = subprocess.run([sys.executable, script, str(self.root)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"{MAIN_CPP}: the process already ends after LauncherMain() returns."])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = export(root, MAIN_CPP, self.pristine)
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), [f"{MAIN_CPP}: iOS build ends the process after LauncherMain() returns."])
            self.assertEqual(target.read_bytes(), self.patched)
        for arguments in ([], [str(self.root), "extra"]):
            result = subprocess.run([sys.executable, script, *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)

    def test_line_endings_are_preserved(self) -> None:
        self.assertNotIn(b"\r", self.pristine)
        self.assertNotIn(b"\r", self.patched)
        self.assertNotIn(b"\r", REPLACEMENT_BLOCK)
        self.assertNotIn(b"\r", PINNED_BLOCK)

    def test_both_transformations_of_the_stub_compose(self) -> None:
        # patch_ios_skip_reexec.py rewrites the environment update at the start of main();
        # this one the end of it. The two blocks do not overlap, so the result is the same
        # whichever runs first, and each transformation still recognises its own block.
        with tempfile.TemporaryDirectory() as directory:
            forward = Path(directory) / "forward"
            backward = Path(directory) / "backward"
            for root in (forward, backward):
                export(root, MAIN_CPP, self.pristine)
            self.assertTrue(patch_ios_skip_reexec.patch_main(forward))
            self.assertTrue(patch_ios_exit_after_launcher.patch_main(forward))
            self.assertTrue(patch_ios_exit_after_launcher.patch_main(backward))
            self.assertTrue(patch_ios_skip_reexec.patch_main(backward))
            both = (forward / MAIN_CPP).read_bytes()
            self.assertEqual(both, (backward / MAIN_CPP).read_bytes())
            self.assertIn(patch_ios_skip_reexec.SKIP_REEXEC_MARKER.encode(), both)
            self.assertIn(EXIT_MARKER.encode(), both)
            self.assertEqual(both.count(REPLACEMENT_BLOCK), 1)
            self.assertEqual(both.count(patch_ios_skip_reexec.REPLACEMENT_BLOCK), 1)
            self.assertFalse(patch_ios_skip_reexec.patch_main(forward))
            self.assertFalse(patch_ios_exit_after_launcher.patch_main(forward))


class ExitAfterLauncherFactsTest(unittest.TestCase):
    """Why the stub has to end the process itself: SDL does not, and the launcher returns."""

    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        require_thirdparty()
        cls.main = pinned("show", f"HEAD:{MAIN_CPP}")
        cls.launchdiag = pinned("show", f"HEAD:{LAUNCHDIAG}")
        cls.group = pinned("show", f"HEAD:{APP_SYSTEM_GROUP}")
        cls.posix_app = pinned("show", f"HEAD:{POSIX_APP}")
        cls.filesystem_init = pinned("show", f"HEAD:{FILESYSTEM_INIT}")
        cls.launcher = pinned("show", f"HEAD:{LAUNCHER_CPP}")
        cls.delegate = vendored("SDL-src/src/video/uikit/SDL_uikitappdelegate.m")

    def test_sdl_keeps_the_process_alive_behind_main(self) -> None:
        launch = self.delegate[self.delegate.index(b"- (void)postFinishLaunch\n") :]
        launch = launch[: launch.index(b"\n- (BOOL)application:")]
        self.assertIn(b"exit_status = forward_main(forward_argc, forward_argv);\n", launch)
        # The only exit() of postFinishLaunch is inside a comment.
        exits = [line for line in launch.split(b"\n") if b"exit(" in line]
        self.assertEqual(exits, [b"    /* exit(exit_status); */"])

    def test_a_failed_startup_stage_returns_without_a_shutdown(self) -> None:
        run = self.group[self.group.index(b"int CAppSystemGroup::Run()\n") :]
        self.assertRegex(
            run,
            rb"int nRetVal = OnStartup\(\);\n[ \t]*if \( m_nErrorStage != NONE \)\n[ \t]*return nRetVal;\n",
        )
        # The shutdown belongs to the path that reached Main(): it stands behind that call
        # and behind the early return.
        self.assertLess(run.index(b"if ( m_nErrorStage != NONE )"), run.index(b"nRetVal = Main();"))
        self.assertLess(run.index(b"nRetVal = Main();"), run.index(b"OnShutdown();"))

    def test_the_first_game_content_requirement_is_such_a_return(self) -> None:
        # CSteamApplication::Create() turns the fatal file system errors off before
        # CSourceAppSystemGroup::PreInit() looks for gameinfo.txt ...
        create = self.posix_app[self.posix_app.index(b"bool CSteamApplication::Create( )\n") :]
        self.assertIn(b"\tFileSystem_SetErrorMode( FS_ERRORMODE_NONE );\n", create[: create.index(b"\treturn true;\n}")])
        # ... so LocateGameInfoFile() only warns and returns FS_MISSING_GAMEINFO_FILE ...
        error = self.filesystem_init[self.filesystem_init.index(b"FSReturnCode_t SetupFileSystemError(") :]
        self.assertRegex(error, rb"g_FileSystemErrorMode == FS_ERRORMODE_AUTO \|\| g_FileSystemErrorMode == FS_ERRORMODE_VCONFIG \)\n[ \t]*\{\n[ \t]*Error\(")
        # ... and PreInit() returns false, which OnStartup() turns into the PREINITIALIZATION stage.
        preinit = self.launcher[self.launcher.index(b"bool CSourceAppSystemGroup::PreInit()\n") :]
        self.assertIn(
            b"\tif ( FileSystem_SetupSteamEnvironment( steamInfo ) != FS_OK )\n\t\treturn false;\n",
            preinit[: preinit.index(b"\treturn true;\n}")],
        )

    def test_the_launcher_loop_leaves_on_that_result(self) -> None:
        main_function = self.launcher[self.launcher.index(b"\tbool bRestart = true;\n") :]
        # (?s): the boot marker of the return value stands between the call and the if.
        self.assertRegex(
            main_function,
            rb"(?s)int nRetval = steamApplication\.Run\(\);\n"
            rb".*if \( steamApplication\.GetErrorStage\(\) == CSourceAppSystemGroup::INITIALIZATION \)\n"
            rb"[ \t]*\{\n[ \t]*bRestart = \(nRetval == INIT_RESTART\);\n"
            rb"[ \t]*\}\n"
            rb"[ \t]*else if \( nRetval == RUN_RESTART \)\n"
            rb"[ \t]*\{\n[ \t]*bRestart = true;\n",
        )

    def test_the_exit_button_of_the_dialog_already_ends_the_process(self) -> None:
        dialog = self.launchdiag[self.launchdiag.index(b"void IOS_LaunchDialog( void )\n") :]
        self.assertIn(b'\tif( button == bExit )\n\t{\n\t\tprintf("Exit selected\\n");\n\t\texit(0);\n\t}\n', dialog)

    def test_the_pinned_stub_returns_to_sdl(self) -> None:
        # main() of the POSIX branch is the one the iOS build compiles; it ends with the
        # return this transformation replaces. What follows closes the WIN32 || POSIX
        # branch of the file.
        start = self.main.index(b"int main( int argc, char *argv[] )\n{\n")
        # The typedef of LauncherMain_t has an #else/#error pair of its own: look behind main().
        end = self.main.index(b"\n#else\n#error\n#endif // WIN32 || POSIX\n", start)
        self.assertTrue(self.main[start:end].rstrip(b"\n").endswith(b"\treturn launchermain( argc, argv );\n}"))
        self.assertNotIn(b"exit(", self.main[start:end])
        self.assertIn(b'#include "SDL2/SDL.h"\n', self.main)


if __name__ == "__main__":
    unittest.main()
