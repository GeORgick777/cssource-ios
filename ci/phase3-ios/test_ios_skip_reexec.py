#!/usr/bin/env python3
"""Regression tests for the no-re-exec source transformation.

The tests export ``launcher_main/main.cpp`` from the pinned upstream commit, apply
``patch_ios_skip_reexec.py`` to a temporary copy and check that everything outside the
replaced block is byte-identical, that the desktop build keeps its statements and that the
iOS build keeps no ``execve`` call. The process behaviour itself (a re-exec'd UIKit
application is never handed to ``SDL_main`` again) is not executed here: the facts are the
evidence of run 50354278638 and the vendored SDL sources, and the ``simulator-runtime`` job
of the renderer workflow compiles and runs the transformed file.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import patch_ios_skip_reexec
from audit_renderer_backend import PINNED_THIRDPARTY

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

MAIN_CPP = patch_ios_skip_reexec.MAIN_CPP
PINNED_BLOCK = patch_ios_skip_reexec.PINNED_BLOCK
REPLACEMENT_BLOCK = patch_ios_skip_reexec.REPLACEMENT_BLOCK
STALE_MARKER = patch_ios_skip_reexec.STALE_REEXEC_MARKER
SKIP_MARKER = patch_ios_skip_reexec.SKIP_REEXEC_MARKER
WSCRIPT = "launcher_main/wscript"
UIKIT_MAIN = "launcher_main/SDL_uikit_main.c"
LAUNCHDIAG = "launcher_main/ios/Launchdiag.m"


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


class SkipReexecPatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        cls.pristine = pinned("show", f"HEAD:{MAIN_CPP}")
        target = cls.root / MAIN_CPP
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(cls.pristine)
        cls.changed = patch_ios_skip_reexec.patch_main(cls.root)
        cls.patched = target.read_bytes()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def test_file_is_rewritten_once(self) -> None:
        self.assertTrue(self.changed)
        self.assertIn(b"\t\texecve(argv[0], argv, environ);\n", self.pristine)
        self.assertIn(STALE_MARKER.encode(), self.pristine)
        self.assertNotIn(SKIP_MARKER.encode(), self.pristine)
        self.assertNotIn(b"No re-exec on iOS", self.pristine)

    def test_everything_outside_the_block_is_byte_identical(self) -> None:
        self.assertEqual(self.pristine.count(PINNED_BLOCK), 1)
        at = self.pristine.index(PINNED_BLOCK)
        before = self.pristine[:at]
        after = self.pristine[at + len(PINNED_BLOCK) :]
        self.assertEqual(self.patched, before + REPLACEMENT_BLOCK + after)
        self.assertEqual(len(self.patched), len(self.pristine) - len(PINNED_BLOCK) + len(REPLACEMENT_BLOCK))

    def test_block_sits_between_the_environment_update_and_the_dialog(self) -> None:
        pristine = self.pristine
        at = pristine.index(PINNED_BLOCK)
        update = pristine[:at].rstrip(b"\n").split(b"\n")[-1]
        self.assertEqual(update, b'\tsetenv("LD_LIBRARY_PATH", path, 1);')
        # The dialog call of the iOS branch is the next statement after the block, in the file
        # as in the patched copy; the function goes on to dlopen() right after it.
        following = self.patched[self.patched.index(REPLACEMENT_BLOCK) + len(REPLACEMENT_BLOCK) :]
        self.assertTrue(following.lstrip(b"\n").split(b"\n")[0].endswith(b"#ifndef IOS"), following[:80])
        self.assertIn(b'\tBootDiag( "Calling IOS_LaunchDialog()" );\n\tIOS_LaunchDialog();\n', following)

    def test_desktop_build_keeps_every_statement_in_order(self) -> None:
        desktop = REPLACEMENT_BLOCK[: REPLACEMENT_BLOCK.index(b"#else")]
        self.assertEqual(
            code_lines(desktop),
            [
                b"\textern char** environ;",
                b'\tif( getenv("NO_EXECVE_AGAIN") == NULL )',
                b"\t{",
                b'\t\tsetenv("NO_EXECVE_AGAIN", "1", 1);',
                b"\t\texecve(argv[0], argv, environ);",
                b"\t}",
            ],
        )
        # The same six statements, in the same order, are the code of the pinned block once its
        # two IOS-only marker lines are left out.
        pinned_code = [line for line in code_lines(PINNED_BLOCK) if not line.lstrip().startswith(b"BootDiag(")]
        self.assertEqual(code_lines(desktop), pinned_code)
        self.assertTrue(desktop.startswith(b"#ifndef IOS\n"))
        self.assertEqual(desktop.count(b"{"), desktop.count(b"}"))

    def test_ios_build_makes_no_execve_call(self) -> None:
        ios = REPLACEMENT_BLOCK[REPLACEMENT_BLOCK.index(b"#else") :]
        self.assertEqual(code_lines(ios), [b'\tBootDiag( "re-exec skipped on iOS" );'])
        # The directive pair closes the desktop branch before the marker and ends the block.
        self.assertEqual(REPLACEMENT_BLOCK.count(b"#ifndef IOS"), 1)
        self.assertEqual(REPLACEMENT_BLOCK.count(b"#else"), 1)
        self.assertEqual(REPLACEMENT_BLOCK.count(b"#endif"), 1)
        self.assertLess(REPLACEMENT_BLOCK.index(b"#ifndef IOS"), REPLACEMENT_BLOCK.index(b"#else"))
        self.assertLess(REPLACEMENT_BLOCK.index(b"#else"), REPLACEMENT_BLOCK.index(b"#endif"))
        self.assertTrue(REPLACEMENT_BLOCK.endswith(b"#endif\n"))
        # The only execve() left in the file is the one of the desktop branch, and no
        # statement of the file uses environ outside that branch.
        self.assertEqual(self.patched.count(b"execve("), 1)
        block_at = self.patched.index(REPLACEMENT_BLOCK)
        desktop = self.patched[block_at : block_at + REPLACEMENT_BLOCK.index(b"#else")]
        self.assertIn(b"\t\texecve(argv[0], argv, environ);\n", desktop)
        self.assertEqual(self.patched.count(b"environ"), 2)  # the declaration and the call
        self.assertNotIn(STALE_MARKER.encode(), self.patched)
        self.assertNotIn(b"execve() returned", self.patched)

    def test_ios_branch_keeps_the_environment_update_it_might_need(self) -> None:
        # setenv() before the block still runs for iOS; only the process replacement is gone.
        block_at = self.patched.index(REPLACEMENT_BLOCK)
        update = self.patched.rindex(b'\tsetenv("LD_LIBRARY_PATH", path, 1);\n', 0, block_at)
        self.assertLess(self.patched.rindex(b'\tchar *path = "bin/";\n', 0, block_at), update)

    def test_ios_branch_needs_no_process_replacement_to_find_the_library(self) -> None:
        patched = self.patched
        after = patched[patched.index(REPLACEMENT_BLOCK) + len(REPLACEMENT_BLOCK) :]
        # Right behind the block one #ifndef IOS separates the relative load of the desktop
        # launchers, which is what LD_LIBRARY_PATH serves...
        start = after.index(b"\t#ifndef IOS\n")
        middle = after.index(b"\t#else\n", start)
        end = after.index(b"\t#endif\n", middle)
        self.assertIn(b'\tvoid *launcher = dlopen( "bin/liblauncher" DLL_EXT_STRING, RTLD_NOW );\n', after[start:middle])
        # ... from the iOS branch: the dialog, then the library by absolute path.
        ios = after[middle:end]
        for statement in (
            b'\tBootDiag( "Calling IOS_LaunchDialog()" );\n',
            b"\tIOS_LaunchDialog();\n",
            b"\targc = IOS_GetArgs(&argv);\n",
            b"\tchar basePath[PATH_MAX];\n",
            b"\tstrncpy(basePath, IOS_GetExecDir(), sizeof(basePath));\n",
            b'\tstrcat(basePath, "/liblauncher.dylib");\n',
            b"\tvoid *launcher = dlopen( basePath, RTLD_NOW );\n",
        ):
            self.assertIn(statement, ios)
        self.assertIn(b'\tchar *path = "bin/";\n', patched[: patched.index(REPLACEMENT_BLOCK)])

    def test_marker_is_written_by_the_boot_diagnostic_of_the_stub(self) -> None:
        self.assertIn(b"static void BootDiag( const char *fmt, ... )\n", self.pristine)
        self.assertIn(b'\tfputc( \'\\n\', g_bootDiagFile );\n\tfflush( g_bootDiagFile );\n', self.pristine)
        self.assertIn(b'\tBootDiag( "re-exec skipped on iOS" );\n', REPLACEMENT_BLOCK)
        # The line the gate reads as a marker is the whole format string.
        self.assertEqual(REPLACEMENT_BLOCK.count(b"re-exec"), 2)
        self.assertIn(SKIP_MARKER.encode(), REPLACEMENT_BLOCK)

    def test_transformation_is_idempotent(self) -> None:
        self.assertFalse(patch_ios_skip_reexec.patch_main(self.root))
        self.assertEqual((self.root / MAIN_CPP).read_bytes(), self.patched)

    def test_changed_block_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / MAIN_CPP
            target.parent.mkdir(parents=True)
            # The block appears twice: refuse instead of picking one.
            target.write_bytes(self.pristine + PINNED_BLOCK)
            with self.assertRaisesRegex(RuntimeError, "expected exactly one re-exec block"):
                patch_ios_skip_reexec.patch_main(Path(directory))
            # The block is gone: refuse.
            target.write_bytes(self.pristine.replace(PINNED_BLOCK, b"\tif( getenv(\"CHANGED\") == NULL )\n\t{\n\t}\n"))
            with self.assertRaisesRegex(RuntimeError, "expected exactly one re-exec block"):
                patch_ios_skip_reexec.patch_main(Path(directory))
            # The marker is present but the block around it differs: refuse too.
            target.write_bytes(self.pristine.replace(PINNED_BLOCK, REPLACEMENT_BLOCK.replace(b"#ifndef IOS\n", b"#ifndef IOSX\n", 1)))
            self.assertIn(b"re-exec skipped on iOS", target.read_bytes())
            with self.assertRaisesRegex(RuntimeError, "expected exactly one replaced block"):
                patch_ios_skip_reexec.patch_main(Path(directory))
            # A line ending conversion of the checkout does not match the block: refuse.
            target.write_bytes(self.pristine.replace(b"\n", b"\r\n"))
            with self.assertRaisesRegex(RuntimeError, "expected exactly one re-exec block"):
                patch_ios_skip_reexec.patch_main(Path(directory))

    def test_command_line_reports_the_file_once(self) -> None:
        script = str(Path(patch_ios_skip_reexec.__file__))
        result = subprocess.run([sys.executable, script, str(self.root)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"{MAIN_CPP}: re-exec already skipped on iOS."])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / MAIN_CPP
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.pristine)
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), [f"{MAIN_CPP}: iOS build no longer re-execs the launcher stub."])
            self.assertEqual(target.read_bytes(), self.patched)
        for arguments in ([], [str(self.root), "extra"]):
            result = subprocess.run([sys.executable, script, *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)

    def test_line_endings_are_preserved(self) -> None:
        self.assertNotIn(b"\r", self.pristine)
        self.assertNotIn(b"\r", self.patched)
        self.assertNotIn(b"\r", REPLACEMENT_BLOCK)
        self.assertNotIn(b"\r", PINNED_BLOCK)


class ReexecFactsTest(unittest.TestCase):
    """Why the replaced image never reaches main() again: the stub is SDL_main of a UIKit app.

    The facts come from the pinned launcher and from the vendored SDL 2.0.17 sources of the
    ``thirdparty`` submodule. The measured behaviour of the second image (RunningBoard
    ``Specified target process 47148 does not exist``, an interrupted scene handshake every
    100 ms, no second entry in boot_diag.log) is the evidence of run 50354278638 and is not
    repeated here.
    """

    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        require_thirdparty()
        cls.main = pinned("show", f"HEAD:{MAIN_CPP}")
        cls.wscript = pinned("show", f"HEAD:{WSCRIPT}")
        cls.uikit_main = pinned("show", f"HEAD:{UIKIT_MAIN}")
        cls.launchdiag = pinned("show", f"HEAD:{LAUNCHDIAG}")
        cls.sdl_main_h = vendored("SDL-src/include/SDL_main.h")
        cls.delegate = vendored("SDL-src/src/video/uikit/SDL_uikitappdelegate.m")

    def test_the_stub_main_is_the_sdl_main_of_a_uikit_application(self) -> None:
        self.assertIn(b"\tsource = ['main.cpp']\n", self.wscript)
        self.assertIn(b"if bld.env.IOS:\n\t\tsource += ['SDL_uikit_main.c', 'ios/Launchdiag.m']\n", self.wscript)
        self.assertIn(b"int main(int argc, char *argv[])\n{\n    return SDL_UIKitRunApp(argc, argv, SDL_main);\n}\n", self.uikit_main)
        include = self.main.index(b'#include "SDL2/SDL.h"\n')
        self.assertLess(include, self.main.index(b"int main( int argc, char *argv[] )\n"))
        self.assertNotIn(b"SDL_MAIN_HANDLED", self.main)
        self.assertIn(
            b"#define main    SDL_main\n",
            self.sdl_main_h[self.sdl_main_h.index(b"#elif defined(__IPHONEOS__)\n") :],
        )

    def test_sdl_hands_the_process_to_main_from_inside_the_launch_of_the_application(self) -> None:
        delegate = self.delegate
        self.assertIn(b"UIApplicationMain(argc, argv, nil, [SDLUIKitDelegate getAppDelegateClassName]);\n", delegate)
        self.assertIn(b"- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions\n", delegate)
        self.assertIn(b"exit_status = forward_main(forward_argc, forward_argv);\n", delegate[delegate.index(b"- (void)postFinishLaunch\n") :])
        # A process that is replaced keeps its pid: the second image starts in UIApplicationMain
        # again, and main() runs only when the launch of the application completes.
        self.assertIn(b"    [self performSelector:@selector(postFinishLaunch) withObject:nil afterDelay:0.0];\n", delegate)

    def test_the_pinned_stub_re_execs_before_it_prepares_the_environment_of_the_engine(self) -> None:
        # The window and the environment of the engine (APP_LIB_PATH, ...) are prepared by
        # IOS_LaunchDialog(), which the stub calls after the block; a second image that never
        # reaches main() prepares neither.
        self.assertLess(self.main.index(b"execve(argv[0], argv, environ);"), self.main.index(b"\tIOS_LaunchDialog();\n"))
        dialog = self.launchdiag[self.launchdiag.index(b"void IOS_LaunchDialog( void )\n") :]
        self.assertIn(b'\tsetenv("APP_LIB_PATH", exec_dir, 1);\n', dialog)
        self.assertIn(b"\tIOS_PrepareView();\t\n", dialog)
        self.assertIn(b"[[NSFileManager defaultManager] changeCurrentDirectoryPath:workingDir];\n", dialog)


if __name__ == "__main__":
    unittest.main()
