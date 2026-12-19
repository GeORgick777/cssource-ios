#!/usr/bin/env python3
"""Regression tests for the unattended-start source transformation and the gate markers.

The tests export ``launcher_main/ios/Launchdiag.m``, ``appframework/sdlmgr.cpp``,
``launcher_main/main.cpp``, ``launcher/launcher.cpp``, ``togles/linuxwin/glentrypoints.cpp``,
``public/filesystem_init.cpp`` and the application framework sources behind the start of the
engine (``appframework/posixapp.cpp``, ``appframework/AppSystemGroup.cpp``,
``public/appframework/IAppSystemGroup.h``, ``public/appframework/AppFramework.h``,
``public/appframework/IAppSystem.h``, ``public/filesystem_init.h``,
``common/engine_launcher_api.h``, ``launcher/reslistgenerator.cpp``, ``tier0/dbg.cpp``) from the
pinned upstream commit, and the UIKit message box of the vendored SDL (and the SDL headers and
sources its block relies on) from the pinned ``thirdparty`` commit, apply
``patch_ios_unattended.py`` (and, for the marker check, ``patch_ios_angle_bundle_load.py`` and
``patch_ios_skip_reexec.py``) to temporary copies and check that everything outside the inserted
blocks is byte-identical. Objective-C semantics are not executed here: the ``simulator-runtime``
job of the renderer workflow compiles and runs the transformed files. The last tests tie the
marker lists of ``check_simulator_runtime.py`` to the pinned sources and to the inserted blocks,
so a marker that the engine no longer prints is caught before a Simulator run is spent on it,
and follow the start of the engine far enough to tell a missing ``gameinfo.txt`` (a warning,
the run returns -1) from an ``Error()`` (a message box, then ``_exit(1)``). The order stage of
the gate is tied to the sources the same way: ``apply_phase3_patches.py`` is applied to a copy
of ``appframework/AppSystemGroup.cpp``, and the events it expects between the stage lines are
followed through the pinned ``launcher/launcher.cpp``, ``engine/sys_dll2.cpp``,
``engine/common.cpp``, ``engine/sys_getmodes.cpp``, ``engine/sys_mainwind.cpp`` and ``togles/``.
The background ``Error()`` the lifecycle start ends with is followed back through the mode
change the same way: the pinned code prints it only behind ``SetMode()`` calls that returned
true down to ``Create()`` of the device of the GL abstraction (``materialsystem/cmaterialsystem.cpp``,
``materialsystem/shaderapidx9/shaderapidx8.cpp``, ``materialsystem/shaderapidx9/shaderdevicedx8.cpp``),
so the line proves that the device was made.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import apply_phase3_patches
import check_simulator_runtime
import patch_ios_angle_bundle_load
import patch_ios_skip_reexec
import patch_ios_unattended
from audit_renderer_backend import PINNED_THIRDPARTY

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
SDL_MESSAGEBOX = patch_ios_unattended.SDL_MESSAGEBOX
MESSAGEBOX_ANCHOR = patch_ios_unattended.MESSAGEBOX_ANCHOR
MESSAGEBOX_BLOCK = patch_ios_unattended.MESSAGEBOX_BLOCK
MESSAGEBOX_SKIP = patch_ios_unattended.MESSAGEBOX_SKIP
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


THIRDPARTY = UPSTREAM / "thirdparty"


def vendored(path: str) -> bytes:
    """A file of the ``thirdparty`` submodule, read straight from the pinned commit.

    ``path`` is given either relative to the submodule or to the upstream source directory,
    where the submodule is checked out as ``thirdparty/`` (the form the patch scripts use).
    The revision is part of every call on purpose: ``git show <path>`` without one prints the
    commit that last touched the file, and such a diff satisfies every ``assertIn`` below.
    """
    relative = path.removeprefix("thirdparty/")
    return subprocess.run(
        ["git", "-C", str(THIRDPARTY), "show", f"{PINNED_THIRDPARTY}:{relative}"],
        check=True,
        capture_output=True,
    ).stdout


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


def function(source: bytes, signature: bytes) -> bytes:
    """The definition that starts at ``signature``, up to and including its closing brace line.

    Source files of the engine keep their braces at column zero for functions only, so the first
    such brace behind the signature ends the definition.
    """
    start = source.index(signature)
    return source[start : source.index(b"\n}\n", start) + len(b"\n}\n")]


def without_comments(block: bytes) -> list[bytes]:
    """Non-empty lines of ``block`` that are not // comments, verbatim."""
    return [line for line in block.split(b"\n") if line.strip() and not line.strip().startswith(b"//")]


def phase3_patched(source: bytes) -> bytes:
    """``appframework/AppSystemGroup.cpp`` with apply_phase3_patches.py applied.

    The patch script rewrites the file it is given by path, as the build does, so it runs on a
    temporary copy of the exported file. The result is read back as text: the line endings are
    the ones of the repository whatever the host writes.
    """
    directory = tempfile.TemporaryDirectory()
    try:
        target = Path(directory.name) / "appframework/AppSystemGroup.cpp"
        target.parent.mkdir(parents=True)
        target.write_bytes(source)
        arguments = sys.argv
        try:
            sys.argv = ["apply_phase3_patches.py", directory.name]
            if apply_phase3_patches.main() != 0:
                raise AssertionError("apply_phase3_patches.py did not apply to the pinned AppSystemGroup.cpp")
        finally:
            sys.argv = arguments
        return target.read_text(encoding="utf-8").encode()
    finally:
        directory.cleanup()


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

    def test_command_line_reports_each_file_once(self) -> None:
        # main() rewrites both files of the transformation and names each exactly once.
        require_thirdparty()
        script = str(Path(patch_ios_unattended.__file__))
        messagebox_pristine = vendored(SDL_MESSAGEBOX)
        messagebox_patched = messagebox_pristine.replace(MESSAGEBOX_ANCHOR, MESSAGEBOX_BLOCK + MESSAGEBOX_ANCHOR, 1)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative, content in ((LAUNCHDIAG, self.pristine), (SDL_MESSAGEBOX, messagebox_pristine)):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    f"{LAUNCHDIAG}: IOS_AUTOSTART_ARGS starts the engine without the alert.",
                    f"{SDL_MESSAGEBOX}: message boxes are not shown during an unattended start.",
                ],
            )
            self.assertEqual((root / LAUNCHDIAG).read_bytes(), self.patched)
            self.assertEqual((root / SDL_MESSAGEBOX).read_bytes(), messagebox_patched)
            rewritten = [(root / relative).read_bytes() for relative in (LAUNCHDIAG, SDL_MESSAGEBOX)]
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [f"{LAUNCHDIAG}: unattended start already present.", f"{SDL_MESSAGEBOX}: message boxes are already skipped."],
            )
            self.assertEqual([(root / relative).read_bytes() for relative in (LAUNCHDIAG, SDL_MESSAGEBOX)], rewritten)
        # A file the transformation does not find is an error, not a silent success ...
        result = subprocess.run([sys.executable, script, str(self.root)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr.strip(), f"ERROR: {self.root / SDL_MESSAGEBOX} not found")
        # ... and so is a wrong number of arguments.
        for arguments in ([], [str(self.root), "extra"]):
            result = subprocess.run([sys.executable, script, *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)

    def test_line_endings_are_preserved(self) -> None:
        self.assertNotIn(b"\r", self.pristine)
        self.assertNotIn(b"\r", self.patched)
        self.assertNotIn(b"\r", AUTOSTART_BLOCK)
        self.assertEqual(len(self.patched), len(self.pristine) + len(AUTOSTART_BLOCK))


class UnattendedMessageBoxPatchTest(unittest.TestCase):
    """The message box of the vendored SDL is not shown during an unattended start.

    ``patch_ios_unattended.patch_messagebox()`` inserts one guarded ``return`` at the top of
    ``UIKit_ShowMessageBox()`` (``thirdparty/SDL-src``, at ``PINNED_THIRDPARTY``). Whether the
    process really goes on past a box is not executed here; the facts the block rests on are:
    both implementations of the box run the main run loop until a button is tapped,
    ``SDL_getenv()`` reads the process environment on iOS, and ``SDL_ShowMessageBox()`` has no
    further message system to try on iOS.
    """

    @classmethod
    def setUpClass(cls) -> None:
        require_thirdparty()
        cls.pristine = vendored(SDL_MESSAGEBOX)
        cls.patched = cls.pristine.replace(MESSAGEBOX_ANCHOR, MESSAGEBOX_BLOCK + MESSAGEBOX_ANCHOR, 1)
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.target = Path(cls.directory.name) / SDL_MESSAGEBOX
        cls.target.parent.mkdir(parents=True)
        cls.target.write_bytes(cls.pristine)
        cls.changed = patch_ios_unattended.patch_messagebox(cls.target)

    def test_file_is_rewritten_once(self) -> None:
        self.assertTrue(self.changed)
        self.assertEqual(self.target.read_bytes(), self.patched)
        for new in (AUTOSTART_VARIABLE, b"SDL_getenv", b"unattended", MESSAGEBOX_SKIP):
            self.assertNotIn(new, self.pristine)
        self.assertNotIn(b"\r", self.pristine)
        self.assertNotIn(b"\r", MESSAGEBOX_BLOCK)
        self.assertEqual(len(self.patched), len(self.pristine) + len(MESSAGEBOX_BLOCK))

    def test_block_is_the_first_statement_of_the_entry_point(self) -> None:
        # The function begins with the autorelease pool; the block is inserted right inside it,
        # in front of the first line that tries to show something.
        pristine = self.pristine
        self.assertEqual(pristine.count(MESSAGEBOX_ANCHOR), 1)
        head = (
            b"int\nUIKit_ShowMessageBox(const SDL_MessageBoxData *messageboxdata, int *buttonid)\n"
            b"{\n    BOOL success = NO;\n\n    @autoreleasepool {\n"
        )
        self.assertEqual(pristine.count(head), 1)
        index = pristine.index(MESSAGEBOX_ANCHOR)
        self.assertEqual(pristine[pristine.index(head) : index], head)
        self.assertEqual(self.target.read_bytes(), pristine[:index] + MESSAGEBOX_BLOCK + pristine[index:])

    def test_block_returns_before_anything_is_shown(self) -> None:
        # After its comment the block is one if() with a single return.
        body = MESSAGEBOX_BLOCK[MESSAGEBOX_BLOCK.index(b"*/") + 2 :]
        self.assertEqual(
            body,
            b'\n        if (SDL_getenv("IOS_AUTOSTART_ARGS")) {\n'
            b'            return SDL_SetError("Message box not shown: unattended start.");\n'
            b"        }\n\n",
        )
        self.assertEqual(MESSAGEBOX_BLOCK.count(b"{"), MESSAGEBOX_BLOCK.count(b"}"))
        # No Objective-C message is sent and neither implementation is called.
        self.assertNotIn(b"[", MESSAGEBOX_BLOCK)
        self.assertNotIn(b"UIKit_WaitUntilMessageBoxClosed", MESSAGEBOX_BLOCK)
        self.assertNotIn(b"_exit", MESSAGEBOX_BLOCK)
        # The guard is the variable of the unattended start, read by the dialog patch.
        self.assertIn(b'SDL_getenv("' + AUTOSTART_VARIABLE + b'")', MESSAGEBOX_BLOCK)
        self.assertIn(b'getenv("' + AUTOSTART_VARIABLE + b'")', AUTOSTART_BLOCK)

    def test_both_implementations_still_wait_for_a_tap(self) -> None:
        # The entry point is the last function of the file and the block goes into it, so both
        # implementations above stay byte-identical: an interactive start shows the same box.
        # Each of them presents its alert and then ends in UIKit_WaitUntilMessageBoxClosed(),
        # which runs the main run loop until the tap handler changes the index.
        pristine = self.pristine
        index = pristine.index(MESSAGEBOX_ANCHOR)
        prefix = pristine[:index]
        self.assertTrue(self.patched.startswith(prefix))
        self.assertTrue(self.patched.endswith(pristine[index:]))
        wait = b"    UIKit_WaitUntilMessageBoxClosed(messageboxdata, &clickedindex);\n"
        self.assertEqual(prefix.count(wait), 2)
        self.assertEqual(pristine.count(wait), 2)
        # UIAlertController ...
        self.assertIn(
            b"    [window.rootViewController presentViewController:alert animated:YES completion:nil];\n" + wait,
            prefix,
        )
        # ... and, behind the deployment target guard, UIAlertView: the same two steps.
        self.assertIn(b"#if __IPHONE_OS_VERSION_MIN_REQUIRED < 80000\n", prefix[: prefix.index(b"    [alert show];\n")])
        self.assertIn(b"    [alert show];\n\n" + wait, prefix)
        # The wait itself is the main run loop, left only when the index differs from its
        # initial value ...
        closed = function(pristine, b"UIKit_WaitUntilMessageBoxClosed(const SDL_MessageBoxData *messageboxdata, int *clickedindex)\n")
        self.assertIn(b"    *clickedindex = messageboxdata->numbuttons;\n", closed)
        loop = (
            b"        while ((*clickedindex) == messageboxdata->numbuttons) {\n"
            b"            [[NSRunLoop currentRunLoop] runMode:NSDefaultRunLoopMode beforeDate:[NSDate distantFuture]];\n"
            b"        }\n"
        )
        self.assertEqual(pristine.count(loop), 1)
        self.assertIn(loop, closed)
        self.assertLess(closed.index(b"    *clickedindex = messageboxdata->numbuttons;\n"), closed.index(loop))
        # ... and the only assignment that does so is the body of the tap handler.
        handler = b"                                handler:^(UIAlertAction *action) {\n"
        tapped = b"                                    clickedindex = (int)(sdlButton - messageboxdata->buttons);\n"
        self.assertEqual(pristine.count(tapped), 1)
        at = pristine.index(tapped)
        self.assertEqual(pristine[at - len(handler) : at], handler)
        self.assertTrue(pristine[at + len(tapped) :].startswith(b"                                }];\n"))

    def test_everything_the_block_uses_is_declared_for_this_file(self) -> None:
        # The file includes SDL.h; SDL_stdinc.h declares SDL_getenv() and SDL_error.h
        # SDL_SetError(), and SDL.h includes both. SDL_SetError() returns int, the return type
        # of UIKit_ShowMessageBox().
        self.assertIn(b'#include "SDL.h"\n', self.pristine)
        stdinc = vendored("SDL-src/include/SDL_stdinc.h")
        error = vendored("SDL-src/include/SDL_error.h")
        header = vendored("SDL-src/include/SDL.h")
        self.assertIn(b"extern DECLSPEC char *SDLCALL SDL_getenv(const char *name);\n", stdinc)
        self.assertIn(
            b"extern DECLSPEC int SDLCALL SDL_SetError(SDL_PRINTF_FORMAT_STRING const char *fmt, ...) SDL_PRINTF_VARARG_FUNC(1);\n",
            error,
        )
        self.assertLess(header.index(b'#include "SDL_stdinc.h"\n'), header.index(b'#include "SDL_error.h"\n'))
        self.assertIn(b"int\nUIKit_ShowMessageBox(const SDL_MessageBoxData *messageboxdata, int *buttonid)\n{\n", self.pristine)

    def test_sdl_getenv_reads_the_process_environment_on_ios(self) -> None:
        config = vendored("SDL-src/include/SDL_config_iphoneos.h")
        source = vendored("SDL-src/src/stdlib/SDL_getenv.c")
        self.assertIn(b"#define HAVE_GETENV 1\n", config)
        start = source.index(b"#if defined(HAVE_GETENV)\nchar *\nSDL_getenv(const char *name)\n")
        body = source[start:]
        body = body[: body.index(b"#elif defined(__WIN32__)\n")]
        self.assertIn(b"    return getenv(name);\n", body)

    def test_the_caller_goes_on_as_after_a_box_no_driver_could_show(self) -> None:
        # The UIKit driver sets no ShowMessageBox of its own, so SDL_ShowMessageBox() reaches
        # UIKit_ShowMessageBox() through its fallback for the UIKit window type ...
        video = vendored("SDL-src/src/video/SDL_video.c")
        config = vendored("SDL-src/include/SDL_config_iphoneos.h")
        self.assertNotIn(b"ShowMessageBox", vendored("SDL-src/src/video/uikit/SDL_uikitvideo.m"))
        self.assertNotIn(b"ShowMessageBox", vendored("SDL-src/src/video/dummy/SDL_nullvideo.c"))
        function = video[video.index(b"SDL_ShowMessageBox(const SDL_MessageBoxData *messageboxdata, int *buttonid)\n") :]
        driver = function.index(b"        retval = _this->ShowMessageBox(_this, messageboxdata, buttonid);\n")
        uikit = (
            b"        SDL_MessageboxValidForDriver(messageboxdata, SDL_SYSWM_UIKIT) &&\n"
            b"        UIKit_ShowMessageBox(messageboxdata, buttonid) == 0) {\n"
            b"        retval = 0;\n"
        )
        fallback = function.index(uikit)
        self.assertLess(driver, fallback)
        self.assertIn(b"#if SDL_VIDEO_DRIVER_UIKIT\n", function[:fallback])
        # ... and every fallback behind it is guarded by a video driver the iOS configuration
        # does not build, so -1 stays -1 and the function ends in its own error.
        rest = function[fallback + len(uikit) : function.index(b'        SDL_SetError("No message system available");\n')]
        guards = re.findall(rb"#if (SDL_VIDEO_DRIVER_[A-Z0-9_]+)\n", rest)
        self.assertEqual(guards, [b"SDL_VIDEO_DRIVER_X11", b"SDL_VIDEO_DRIVER_WAYLAND", b"SDL_VIDEO_DRIVER_HAIKU", b"SDL_VIDEO_DRIVER_OS2", b"SDL_VIDEO_DRIVER_VITA"])
        built = re.findall(rb"#define (SDL_VIDEO_DRIVER_[A-Z0-9_]+)\s+1\n", config)
        self.assertEqual(built, [b"SDL_VIDEO_DRIVER_UIKIT", b"SDL_VIDEO_DRIVER_DUMMY"])
        # A box that no driver showed returns -1; the engine does not look at the result.
        end = function[function.index(b'        SDL_SetError("No message system available");\n') :]
        self.assertIn(b"\n    return retval;\n}\n", end)

    def test_transformation_is_idempotent(self) -> None:
        self.assertFalse(patch_ios_unattended.patch_messagebox(self.target))
        self.assertEqual(self.target.read_bytes(), self.patched)

    def test_changed_anchor_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "box.m"
            # The anchor appears twice: refuse instead of picking one.
            target.write_bytes(self.pristine + MESSAGEBOX_ANCHOR)
            with self.assertRaisesRegex(RuntimeError, "expected exactly one anchor"):
                patch_ios_unattended.patch_messagebox(target)
            # The anchor is gone: refuse.
            target.write_bytes(self.pristine.replace(MESSAGEBOX_ANCHOR, b"        success = NO;\n"))
            with self.assertRaisesRegex(RuntimeError, "expected exactly one anchor"):
                patch_ios_unattended.patch_messagebox(target)
            # The marker is present but the block around it differs: refuse too.
            target.write_bytes(self.pristine + MESSAGEBOX_BLOCK.replace(b"SDL_SetError", b"other"))
            with self.assertRaisesRegex(RuntimeError, "expected exactly one inserted block"):
                patch_ios_unattended.patch_messagebox(target)
            # No file at all: refuse before anything is read.
            target.unlink()
            with self.assertRaisesRegex(RuntimeError, "not found"):
                patch_ios_unattended.patch_messagebox(target)


class GateMarkerSourceTest(unittest.TestCase):
    """The Simulator gate reads markers; these tests prove the pinned engine prints them."""

    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.main = pinned("show", "HEAD:launcher_main/main.cpp")
        # The Simulator job compiles main.cpp behind patch_ios_skip_reexec.py, so the marker
        # check reads the transformed file, exactly as the build does; the failure lines of the
        # gate are read from the pinned file, which is the only one that prints the re-exec call.
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        target = Path(directory.name) / "launcher_main/main.cpp"
        target.parent.mkdir(parents=True)
        target.write_bytes(cls.main)
        assert patch_ios_skip_reexec.patch_main(Path(directory.name))
        cls.patched_main = target.read_bytes()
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
        cls.filesystem_h = pinned("show", "HEAD:public/filesystem_init.h")
        cls.posix_app = pinned("show", "HEAD:appframework/posixapp.cpp")
        cls.app_system_group = pinned("show", "HEAD:appframework/AppSystemGroup.cpp")
        cls.iappsystem_group = pinned("show", "HEAD:public/appframework/IAppSystemGroup.h")
        cls.framework_h = pinned("show", "HEAD:public/appframework/AppFramework.h")
        cls.launcher_api = pinned("show", "HEAD:common/engine_launcher_api.h")
        cls.iappsystem = pinned("show", "HEAD:public/appframework/IAppSystem.h")
        cls.reslist = pinned("show", "HEAD:launcher/reslistgenerator.cpp")
        cls.dbg = pinned("show", "HEAD:tier0/dbg.cpp")
        cls.wscript = pinned("show", "HEAD:wscript")
        cls.package = pinned("show", "HEAD:scripts/ios/package-ipa.sh")
        cls.block = AUTOSTART_BLOCK
        # The order stage of the gate (EXPECTED_EVENTS) follows the calls of these files; the
        # stage lines are read from the file as the Simulator job compiles it.
        cls.patched_group = phase3_patched(cls.app_system_group)
        cls.engine_api = pinned("show", "HEAD:engine/sys_dll2.cpp")
        cls.common = pinned("show", "HEAD:engine/common.cpp")
        cls.getmodes = pinned("show", "HEAD:engine/sys_getmodes.cpp")
        cls.mainwind = pinned("show", "HEAD:engine/sys_mainwind.cpp")
        cls.igame_h = pinned("show", "HEAD:engine/igame.h")
        cls.launcher_mgr_h = pinned("show", "HEAD:public/appframework/ilaunchermgr.h")
        cls.dxabstract = pinned("show", "HEAD:togles/linuxwin/dxabstract.cpp")
        cls.glmgr = pinned("show", "HEAD:togles/linuxwin/glmgr.cpp")
        cls.togles_wscript = pinned("show", "HEAD:togles/wscript")
        # The background Error() of the lifecycle start is printed only behind a mode that was
        # set: the chain of that proof leads through the material system and the shader API to
        # Create() of the device of the GL abstraction.
        cls.materialsystem = pinned("show", "HEAD:materialsystem/cmaterialsystem.cpp")
        cls.shaderapidx8 = pinned("show", "HEAD:materialsystem/shaderapidx9/shaderapidx8.cpp")
        cls.shaderdevicedx8 = pinned("show", "HEAD:materialsystem/shaderapidx9/shaderdevicedx8.cpp")

    def test_every_gate_marker_is_printed_by_the_pinned_engine_or_the_patches(self) -> None:
        # The boot markers are read from main.cpp as the Simulator job compiles it.
        boot = self.patched_main + self.launcher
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
        # The marker behind the entry belongs to the no-re-exec transformation alone.
        self.assertIn(check_simulator_runtime.SKIP_REEXEC.encode(), self.patched_main)
        self.assertNotIn(check_simulator_runtime.SKIP_REEXEC.encode(), self.main + self.launcher)
        # A failure line is printed by a build that stopped early. Three of them come from the
        # stub (launcher_main/main.cpp) and one from liblauncher, as every build compiles them;
        # the re-exec call only from the pinned stub: a build without the transformation.
        for failure in check_simulator_runtime.BOOT_FAILURES:
            with self.subTest(failure=failure):
                self.assertIn(failure.encode(), self.main + self.launcher)
                if failure == check_simulator_runtime.BOOT_FAILURES[0]:
                    self.assertIn(failure.encode(), self.main)
                    self.assertNotIn(failure.encode(), self.patched_main)
                    self.assertNotIn(failure.encode(), boot)
                else:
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
        # Both are raised with bRunVConfig = true; the next test shows what that does in the
        # error mode the launcher selects.
        self.assertIn(b"SetupFileSystemError( true, FS_MISSING_GAMEINFO_FILE, \"Setup file '%s' doesn't exist in subdirectory '%s'.", self.filesystem_init)
        self.assertIn(b'return SetupFileSystemError( true, FS_MISSING_GAMEINFO_FILE, "%s is missing.", gameinfoFilename );', self.filesystem_init)

    def test_missing_gameinfo_is_a_warning_and_the_start_returns_through_the_caller(self) -> None:
        # A missing gameinfo.txt does not end the process: the run returns -1 and LauncherMain()
        # returns 0, so what ends the process is the exit of the stub (patch_ios_exit_after_launcher.py).
        # SetupFileSystemError() always warns; vconfig and Error() depend on the error mode ...
        self.assertIn(b"static FSErrorMode_t g_FileSystemErrorMode = FS_ERRORMODE_VCONFIG;\n", self.filesystem_init)
        modes = self.filesystem_h[self.filesystem_h.index(b"enum FSErrorMode_t\n{\n"):]
        self.assertEqual(
            re.findall(rb"(FS_ERRORMODE_[A-Z]+),", modes[: modes.index(b"\n};\n")]),
            [b"FS_ERRORMODE_AUTO", b"FS_ERRORMODE_VCONFIG", b"FS_ERRORMODE_NONE"],
        )
        self.assertIn(
            b"// See FSErrorMode_t. If you don't specify one here, then the default is FS_ERRORMODE_VCONFIG.\n"
            b"void FileSystem_SetErrorMode( FSErrorMode_t errorMode = FS_ERRORMODE_VCONFIG );\n",
            self.filesystem_h,
        )
        self.assertIn(b"void FileSystem_SetErrorMode( FSErrorMode_t errorMode )\n{\n\tg_FileSystemErrorMode = errorMode;\n}\n", self.filesystem_init)
        setup = function(self.filesystem_init, b"FSReturnCode_t SetupFileSystemError(")
        ordered = (
            b'\tWarning( "%s\\n", g_FileSystemError );\n',
            b"\tif ( bRunVConfig && g_FileSystemErrorMode == FS_ERRORMODE_VCONFIG && !CommandLine()->FindParm( CMDLINEOPTION_NOVCONFIG ) && !GetVProjectCmdLineValue() )\n",
            b"\t\tLaunchVConfig();\n",
            b"\tif ( g_FileSystemErrorMode == FS_ERRORMODE_AUTO || g_FileSystemErrorMode == FS_ERRORMODE_VCONFIG )\n",
            b'\t\tError( "%s\\n", g_FileSystemError );\n',
            b"\treturn retVal;\n",
        )
        self.assertEqual([setup.index(line) for line in ordered], sorted(setup.index(line) for line in ordered))
        # ... and the launcher selects NONE: the first statement of the first startup stage.
        create = function(self.posix_app, b"bool CSteamApplication::Create( )\n")
        self.assertTrue(
            create.startswith(b"bool CSteamApplication::Create( )\n{\n\tFileSystem_SetErrorMode( FS_ERRORMODE_NONE );\n"),
            create[:100],
        )
        # Run() is not virtual: it starts the steam application (Create() above, ConnectSystems,
        # PreInit, InitSystems) and only then calls Main(), which runs the child group.
        group = self.app_system_group
        interface = self.iappsystem_group
        self.assertIn(b"\tint Run( );\n", interface)
        run = function(group, b"int CAppSystemGroup::Run()\n")
        for earlier, later in (
            (b"\tint nRetVal = OnStartup();\n", b"if ( m_nErrorStage != NONE )\n\t\treturn nRetVal;\n"),
            (b"if ( m_nErrorStage != NONE )\n\t\treturn nRetVal;\n", b"\tnRetVal = Main();\n"),
            (b"\tnRetVal = Main();\n", b"\tOnShutdown();\n"),
        ):
            self.assertLess(run.index(earlier), run.index(later), later)
        on_startup = function(group, b"int CAppSystemGroup::OnStartup()\n")
        for earlier, later in (
            (b"\tif ( !Create() )\n", b"\tif ( !ConnectSystems() )\n"),
            (b"\tif ( !ConnectSystems() )\n", b"\tif ( !PreInit() )\n"),
            (b"\tif ( !PreInit() )\n", b"\tint nRetVal = InitSystems();\n"),
        ):
            self.assertLess(on_startup.index(earlier), on_startup.index(later), later)
        self.assertIn(b"\tif ( !PreInit() )\n\t{\n\t\tm_nErrorStage = PREINITIALIZATION;\n\t\treturn -1;\n\t}\n", on_startup)
        main = function(self.posix_app, b"int CSteamApplication::Main( )\n")
        self.assertIn(b"\tm_pChildAppSystemGroup->Setup( m_pFileSystem, this );\n\treturn m_pChildAppSystemGroup->Run( );\n", main)
        # PreInit() of the child group is the first stage that looks for the game directory ...
        launcher = self.launcher
        preinit = launcher.index(b"bool CSourceAppSystemGroup::PreInit()\n")
        game_directory = launcher.index(b"if ( FileSystem_SetupSteamEnvironment( steamInfo ) != FS_OK )\n\t\treturn false;\n")
        self.assertLess(preinit, game_directory)
        self.assertLess(game_directory, launcher.index(b"\treturn true;\n", preinit))
        self.assertIn(b"\tsteamInfo.m_bOnlyUseDirectoryName = true;\n\tsteamInfo.m_pDirectoryName = DetermineDefaultMod();\n", launcher[preinit:game_directory])
        self.assertIn(b'return CommandLine()->ParmValue( "-game", DEFAULT_HL2_GAMEDIR );', launcher)
        # ... in <game>/gameinfo.txt, a path relative to the working directory: the game
        # directory is a bare name, and the base directory of the launcher stays empty outside
        # WIN32, so the _chdir() at the top of LauncherMain() names nothing.
        environment = function(self.filesystem_init, b"FSReturnCode_t FileSystem_SetupSteamEnvironment( CFSSteamSetupInfo &fsInfo )\n")
        self.assertIn(
            b"\tFSReturnCode_t ret = LocateGameInfoFile( fsInfo, fsInfo.m_GameInfoPath, sizeof( fsInfo.m_GameInfoPath ) );\n"
            b"\tif ( ret != FS_OK )\n\t\treturn ret;\n",
            environment,
        )
        locate = self.filesystem_init[self.filesystem_init.index(b"FSReturnCode_t LocateGameInfoFile( const CFSSteamSetupInfo &fsInfo, char *pOutDir, int outDirLen )\n"):]
        locate = locate[: locate.index(b"\n\t// First, check for overrides on the command line or environment variables.\n")]
        self.assertIn(b"\tif ( fsInfo.m_bOnlyUseDirectoryName )\n\t{\n", locate)
        self.assertIn(b"\t\tbool bExists = DoesFileExistIn( fsInfo.m_pDirectoryName, GAMEINFO_FILENAME );\n", locate)
        self.assertIn(b"return SetupFileSystemError( true, FS_MISSING_GAMEINFO_FILE, \"Setup file '%s' doesn't exist in subdirectory '%s'.", locate)
        self.assertIn(b"\t_chdir( GetBaseDirectory() );\n", launcher)
        executable_name = function(launcher, b"bool GetExecutableName( char *out, int outSize )\n")
        self.assertIn(b"#else\n\treturn false;\n#endif\n}\n", executable_name)
        self.assertIn(
            b"char *GetBaseDirectory( void )\n{\n#ifdef ANDROID\n\treturn getenv(\"VALVE_GAME_PATH\");\n#else\n\treturn g_szBasedir;\n#endif\n}\n",
            function(launcher, b"char *GetBaseDirectory( void )\n"),
        )
        # g_szBasedir stays empty: the only writer outside WIN32 and X360 needs -basedir.
        compute = function(launcher, b"void UTIL_ComputeBaseDir()\n")
        self.assertIn(b'\tif ( !g_szBasedir[0] && GetExecutableName( g_szBasedir, sizeof( g_szBasedir ) ) )\n', compute)
        # -1 is neither restart code (INIT_RESTART = INIT_LAST_VAL, RUN_RESTART = RUN_FIRST_VAL + 1),
        # GetErrorStage() is the stage of the steam application, which started up without one, the
        # reslist generator was never initialised, and the IOS branch of LauncherMain() has no
        # relaunch: one run, then return 0.
        self.assertIn(b"enum InitReturnVal_t\n{\n\tINIT_FAILED = 0,\n\tINIT_OK,\n\n\tINIT_LAST_VAL,\n};\n", self.iappsystem)
        self.assertIn(b"enum\n{\n\tINIT_RESTART = INIT_LAST_VAL,\n\tRUN_FIRST_VAL,\n};\n", self.launcher_api)
        self.assertIn(b"enum\n{\n\tRUN_OK = RUN_FIRST_VAL,\n\tRUN_RESTART,\n};\n", self.launcher_api)
        self.assertIn(b"\tAppSystemGroupStage_t GetErrorStage() const;\n", interface)
        self.assertIn(b"CSteamApplication : public CAppSystemGroup\n{\n\ttypedef CAppSystemGroup BaseClass;\n", self.framework_h)
        start = launcher.index(b"\tbool bRestart = true;\n")
        loop = launcher[start : launcher.index(b"\treturn 0;\n", start) + len(b"\treturn 0;\n")]
        self.assertIn(b"\t\tint nRetval = steamApplication.Run();\n", loop)
        self.assertIn(
            b"\t\tif ( steamApplication.GetErrorStage() == CSourceAppSystemGroup::INITIALIZATION )\n"
            b"\t\t{\n\t\t\tbRestart = (nRetval == INIT_RESTART);\n\t\t}\n"
            b"\t\telse if ( nRetval == RUN_RESTART )\n\t\t{\n\t\t\tbRestart = true;\n\t\t}\n",
            loop,
        )
        self.assertIn(b"\t\t\tbReslistCycle = reslistgenerator->ShouldContinue();\n\t\t\tbRestart = bReslistCycle;\n", loop)
        self.assertIn(b"CResListGenerator::CResListGenerator() :\n\tm_bInitialized( false ),\n\tm_bActive( false ),\n", self.reslist)
        self.assertIn(b"bool CResListGenerator::ShouldContinue()\n{\n\tif ( !m_bActive )\n\t\treturn false;\n", self.reslist)
        self.assertIn(b"#elif defined( _X360 ) || defined( IOS )\n#else\n#error\n#endif\n\n\treturn 0;\n", launcher)

    def test_error_reaches_stderr_and_the_log_before_a_message_box_holds_the_process(self) -> None:
        # The missing gameinfo.txt is no Error() (previous test). An Error() of a startup stage is,
        # for example, the file system module CSteamApplication::Create() cannot load, or the game
        # window CSDLMgr::Init() cannot create: the text leaves the process first, then the spew
        # hook of the launcher shows a box and runs the main run loop until a button is tapped.
        create = function(self.posix_app, b"bool CSteamApplication::Create( )\n")
        self.assertIn(b'\t\tError( "Unable to load %s", pFileSystemDLL );\n\t\treturn false;\n', create)
        # Error() hands the text to the debug logger and then to the spew hook of the launcher;
        # the logger is opened on engine.log by PreInit(), before it looks for the game directory,
        # and the hook is installed before the AppSystem group runs.
        error_function = self.dbg[self.dbg.index(b"void Error( const tchar *pMsgFormat, ... )\n"):]
        self.assertIn(b"\t_SpewMessage( SPEW_ERROR, pMsgFormat, args );\n", error_function[: error_function.index(b"\n}\n")])
        spew_message = self.dbg[self.dbg.index(b"static SpewRetval_t _SpewMessage( SpewType_t spewType, const char *pGroupName, int nLevel, const Color *pColor, const tchar* pMsgFormat, va_list args )\n"):]
        spew_message = spew_message[: spew_message.index(b"\n}\n")]
        self.assertLess(spew_message.index(b"\tg_DbgLogger.Write( pTempBuffer );\n"), spew_message.index(b"\tret = s_SpewOutputFunc( spewType, pTempBuffer );\n"))
        launcher = self.launcher
        hook = launcher.index(b"SpewOutputFunc( LauncherDefaultSpewFunc );")
        preinit = launcher.index(b"bool CSourceAppSystemGroup::PreInit()\n")
        log = launcher.index(b'\t\tDebugLogger()->Init("engine.log");\n')
        game_directory = launcher.index(b"FileSystem_SetupSteamEnvironment( steamInfo ) != FS_OK")
        self.assertLess(hook, launcher.index(b'BOOTDIAG2( "About to call steamApplication.Run()" );'))
        self.assertLess(preinit, log)
        self.assertLess(log, game_directory)
        # The hook writes the text to stderr first; for SPEW_ERROR it shows a message box and
        # leaves through _exit(1) only after the box is closed. During an unattended start the box
        # is not shown at all (UnattendedMessageBoxPatchTest), so the _exit(1) follows at once.
        hook_function = launcher[launcher.index(b"SpewRetval_t LauncherDefaultSpewFunc( SpewType_t spewType, char const *pMsg )\n"):]
        hook_function = hook_function[: hook_function.index(b"\n}\n")]
        to_stderr = hook_function.index(b'\tfprintf( stderr, "%s", pMsg );\n')
        fatal = hook_function.index(b"\tcase SPEW_ERROR:\n\tdefault:\n")
        box = hook_function.index(b'\t\t::MessageBox( NULL, pMsg, "Error!", MB_OK | MB_SYSTEMMODAL | MB_ICONERROR );\n')
        leaves = hook_function.index(b"\t\t_exit( 1 );\n")
        self.assertLess(to_stderr, fatal)
        self.assertLess(fatal, box)
        self.assertLess(box, leaves)
        # The box is the one of SDL: USE_SDL is defined whenever --dedicated is not given, and
        # package-ipa.sh configures the build without it.
        self.assertIn(b"\tgrp.add_option('--use-sdl', action = 'store', dest = 'SDL', type = 'int', default = sys.platform != 'win32',\n", self.wscript)
        self.assertIn(b"\tif conf.options.SDL and not conf.options.TESTS:\n\t\tconf.env.SDL = 1\n\t\tconf.define('USE_SDL', 1)\n", self.wscript)
        self.assertEqual(self.wscript.count(b"\t\tconf.options.SDL = False\n"), 1)
        self.assertIn(b"\tif conf.options.DEDICATED:\n\t\tconf.options.SDL = False\n", self.wscript)
        for option in (b"--dedicated", b"--use-sdl"):
            self.assertNotIn(option, self.package)
        self.assertIn(
            b"#if defined( USE_SDL ) && !defined( _WIN32 )\n\nint MessageBox( HWND hWnd, const char *message, const char *header, unsigned uType )\n{\n\tSDL_ShowSimpleMessageBox( 0, header, message, GetAssertDialogParent() );\n",
            launcher,
        )
        # A box nobody showed makes SDL_ShowMessageBox() return -1; the hook does not look at
        # the result before _exit(1).
        self.assertNotIn(b"MessageBox(", hook_function[box + len(b'\t\t::MessageBox( NULL, pMsg, "Error!", MB_OK | MB_SYSTEMMODAL | MB_ICONERROR );\n') : leaves])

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

    def test_the_phase3_patch_prints_the_stages_of_every_group_in_the_order_the_gate_expects(self) -> None:
        # apply_phase3_patches.py prints a stage line at every transition of CAppSystemGroup::OnStartup()
        # and at the start of OnShutdown(); the gate takes the names from the lines.
        stage_line = re.compile(rb'Msg\( "\[cssource\] AppSystem stage=([A-Z]+(?: complete)?)\\n" \);\n')
        group = self.patched_group
        names = (*check_simulator_runtime.GROUP_STARTUP, check_simulator_runtime.SHUTDOWN)
        self.assertEqual(stage_line.findall(group), [name.encode() for name in names])
        on_startup = function(group, b"int CAppSystemGroup::OnStartup()\n")
        self.assertEqual(stage_line.findall(on_startup), [name.encode() for name in check_simulator_runtime.GROUP_STARTUP])
        for name in names:
            self.assertEqual(check_simulator_runtime.APP_SYSTEM_STAGE_PATTERN.findall("[cssource] AppSystem stage=" + name), [name])
        # Each line stands between the statements of its transition: CREATION behind the reset of
        # the error stage, CONNECTION in front of ConnectSystems(), CONNECTION complete behind
        # it, PREINITIALIZATION in front of PreInit(), PREINITIALIZATION complete and
        # INITIALIZATION in front of InitSystems(), INITIALIZATION complete in front of the return.
        printed = [on_startup.index(('Msg( "[cssource] AppSystem stage=%s\\n" );\n' % name).encode()) for name in check_simulator_runtime.GROUP_STARTUP]
        none, create, connect, preinit, systems, returned = (
            on_startup.index(statement)
            for statement in (
                b"\tm_nErrorStage = NONE;\n",
                b"\tif ( !Create() )\n",
                b"\tif ( !ConnectSystems() )\n",
                b"\tif ( !PreInit() )\n",
                b"\tint nRetVal = InitSystems();\n",
                b"\treturn nRetVal;\n",
            )
        )
        chain = (none, printed[0], create, printed[1], connect, printed[2], printed[3], preinit, printed[4], printed[5], systems, printed[6], returned)
        self.assertEqual(chain, tuple(sorted(chain)))
        self.assertTrue(
            function(group, b"void CAppSystemGroup::OnShutdown()\n").startswith(
                b'void CAppSystemGroup::OnShutdown()\n{\n\tMsg( "[cssource] AppSystem stage=SHUTDOWN\\n" );\n'
            )
        )
        # Both groups of the start run this one OnStartup(): it is a private, non-virtual member of
        # CAppSystemGroup, and none of the classes up to CSourceAppSystemGroup declares another.
        self.assertIn(b"private:\n\tint OnStartup();\n\tvoid OnShutdown();\n", self.iappsystem_group)
        for source, head in (
            (self.iappsystem_group, b"class CSteamAppSystemGroup : public CAppSystemGroup\n"),
            (self.framework_h, b"class CSteamApplication : public CAppSystemGroup\n"),
            (self.launcher, b"class CSourceAppSystemGroup : public CSteamAppSystemGroup\n"),
        ):
            declaration = source[source.index(head):]
            with self.subTest(group=head):
                self.assertNotIn(b"OnStartup", declaration[: declaration.index(b"\n};\n")])
        self.assertEqual(
            re.findall(rb"virtual [^;]+;", self.launcher[self.launcher.index(b"class CSourceAppSystemGroup : public CSteamAppSystemGroup\n"):].split(b"\n};\n")[0]),
            [b"virtual bool Create();", b"virtual bool PreInit();", b"virtual int Main();", b"virtual void PostShutdown();", b"virtual void Destroy();"],
        )
        # The outer group is the CSteamApplication of LauncherMain(); its Main() runs the inner one,
        # CSourceAppSystemGroup, through Run(), whose OnStartup() prints the same lines again.
        loop = self.launcher[self.launcher.index(b"\t\tCSourceAppSystemGroup sourceSystems;\n"):]
        self.assertIn(b"\t\tCSteamApplication steamApplication( &sourceSystems );\n", loop[: loop.index(b"\t\tint nRetval = steamApplication.Run();\n")])
        self.assertIn(b"\tCSteamAppSystemGroup *m_pChildAppSystemGroup;\n", self.framework_h)
        self.assertIn(
            b"\tm_pChildAppSystemGroup->Setup( m_pFileSystem, this );\n\treturn m_pChildAppSystemGroup->Run( );\n",
            function(self.posix_app, b"int CSteamApplication::Main( )\n"),
        )
        # Run() of a group: OnStartup(), back at once on an error stage, otherwise Main() and
        # OnShutdown(): the seven stages of the outer group come first, then those of the inner one.
        run = function(self.app_system_group, b"int CAppSystemGroup::Run()\n")
        for earlier, later in (
            (b"\tint nRetVal = OnStartup();\n", b"if ( m_nErrorStage != NONE )\n\t\treturn nRetVal;\n"),
            (b"if ( m_nErrorStage != NONE )\n\t\treturn nRetVal;\n", b"\tnRetVal = Main();\n"),
            (b"\tnRetVal = Main();\n", b"\tOnShutdown();\n"),
        ):
            self.assertLess(run.index(earlier), run.index(later), later)
        self.assertEqual(check_simulator_runtime.EXPECTED_EVENTS[check_simulator_runtime.LIFECYCLE][:11], check_simulator_runtime.GROUP_STARTUP + check_simulator_runtime.GROUP_STARTUP[:4])
        self.assertEqual(check_simulator_runtime.EXPECTED_EVENTS[check_simulator_runtime.CONTENT_FREE][:11], check_simulator_runtime.GROUP_STARTUP + check_simulator_runtime.GROUP_STARTUP[:4])


    def test_the_content_free_start_prints_the_complaint_behind_four_stages_of_the_inner_group(self) -> None:
        gate = check_simulator_runtime
        # The inner group stops in OnStartup() at PreInit(): the error stage is set and the function
        # returns before the line of PREINITIALIZATION complete, so Run() returns without Main()
        # and without OnShutdown() of the inner group.
        on_startup = function(self.app_system_group, b"int CAppSystemGroup::OnStartup()\n")
        self.assertIn(b"\tif ( !PreInit() )\n\t{\n\t\tm_nErrorStage = PREINITIALIZATION;\n\t\treturn -1;\n\t}\n", on_startup)
        self.assertLess(on_startup.index(b"\tif ( !PreInit() )\n"), on_startup.index(b"\tint nRetVal = InitSystems();\n"))
        # PreInit() of the inner group looks for gameinfo.txt first and returns false right behind
        # the warning of SetupFileSystemError() (the earlier tests); Warning() is a spew message as
        # Msg() is, so the hook of the launcher writes both to stderr, in the order of the calls.
        preinit = function(self.launcher, b"bool CSourceAppSystemGroup::PreInit()\n")
        directory = preinit.index(b"\tif ( FileSystem_SetupSteamEnvironment( steamInfo ) != FS_OK )\n\t\treturn false;\n")
        self.assertLess(preinit.index(b"\tsteamInfo.m_pDirectoryName = DetermineDefaultMod();\n"), directory)
        for signature, kind in ((b"void Msg( const tchar* pMsgFormat, ... )\n", "SPEW_MESSAGE"), (b"void Warning( const tchar *pMsgFormat, ... )\n", "SPEW_WARNING")):
            self.assertIn(("\t_SpewMessage( %s, pMsgFormat, args );\n" % kind).encode(), function(self.dbg, signature))
        # Back in Run() of the outer group: Main() returned, OnShutdown() prints the one SHUTDOWN.
        run = function(self.app_system_group, b"int CAppSystemGroup::Run()\n")
        self.assertLess(run.index(b"\tnRetVal = Main();\n"), run.index(b"\tOnShutdown();\n"))
        expected = gate.EXPECTED_EVENTS[gate.CONTENT_FREE]
        self.assertEqual(expected, gate.GROUP_STARTUP + gate.GROUP_STARTUP[:4] + (gate.GAMEINFO_MISSING, gate.SHUTDOWN))
        self.assertEqual(expected[-2:], (gate.GAMEINFO_MISSING, gate.SHUTDOWN))
        self.assertEqual(expected.count(gate.SHUTDOWN), 1)
        self.assertEqual([name for name, _ in gate.ORDER_EVENTS[gate.CONTENT_FREE]], [gate.GAMEINFO_MISSING])

    def test_the_lifecycle_start_prints_its_events_where_the_order_stage_expects_them(self) -> None:
        gate = check_simulator_runtime
        expected = gate.EXPECTED_EVENTS[gate.LIFECYCLE]
        # Behind gameinfo.txt PreInit() of the inner group goes on to SetStartupInfo(), which loads
        # the search paths: the line of the base directory is printed before PreInit() returns,
        # that is between PREINITIALIZATION and PREINITIALIZATION complete.
        preinit = function(self.launcher, b"bool CSourceAppSystemGroup::PreInit()\n")
        directory = preinit.index(b"\tif ( FileSystem_SetupSteamEnvironment( steamInfo ) != FS_OK )\n\t\treturn false;\n")
        startup_info = preinit.index(b"\tg_pEngineAPI->SetStartupInfo( info );\n")
        self.assertLess(directory, startup_info)
        self.assertLess(startup_info, preinit.index(b"\treturn true;\n"))
        set_startup_info = function(self.engine_api, b"void CEngineAPI::SetStartupInfo( StartupInfo_t &info )\n")
        self.assertIn(
            b"\tTRACEINIT( COM_InitFilesystem( m_StartupInfo.m_pInitialMod ), COM_ShutdownFileSystem() );\n",
            set_startup_info,
        )
        init_filesystem = function(self.common, b"void COM_InitFilesystem( const char *pFullModPath )\n")
        self.assertIn(b"\tFileSystem_LoadSearchPaths( initInfo );\n", init_filesystem)
        load = function(self.filesystem_init, b"FSReturnCode_t FileSystem_LoadSearchPaths( CFSSearchPathsInit &initInfo )\n")
        base_dir = load.index(b'\tMsg("filesystem BaseDir: %s\\n", baseDir);\n')
        self.assertLess(
            load.index(b"\tFSReturnCode_t retVal = LoadGameInfoFile( initInfo.m_pDirectoryName, pMainFile, pFileSystemInfo, pSearchPaths );\n"),
            base_dir,
        )
        self.assertIn(('\tMsg("' + gate.BASE_DIR_MARKER + '%s\\n", baseDir);').encode(), load)
        # Behind the seven stages of both groups Main() of the inner group runs the engine:
        # ModInit() creates the game window before the mod's own group runs.
        self.assertIn(b"\treturn g_pEngineAPI->Run();\n", function(self.launcher, b"int CSourceAppSystemGroup::Main()\n"))
        self.assertIn(b"\t\treturn RunListenServer();\n", function(self.engine_api, b"int CEngineAPI::Run()\n"))
        listen = function(self.engine_api, b"int CEngineAPI::RunListenServer()\n")
        mod_init = listen.index(b"\tif ( ModInit( m_StartupInfo.m_pInitialMod, m_StartupInfo.m_pInitialGame ) )\n")
        self.assertLess(mod_init, listen.index(b"\t\tnRunResult = modAppSystemGroup.Run();\n"))
        mod = function(self.engine_api, b"bool CEngineAPI::ModInit( const char *pModName, const char *pGameDir )\n")
        window = mod.index(
            b"\tif ( !videomode || !videomode->CreateGameWindow( g_pMaterialSystemConfig->m_VideoMode.m_Width, "
            b"g_pMaterialSystemConfig->m_VideoMode.m_Height, bWindowed ) )\n"
        )
        self.assertLess(mod.index(b"\t// Create the game window now that we have a search path\n"), window)
        create = function(self.getmodes, b"bool CVideoMode_Common::CreateGameWindow( int nWidth, int nHeight, bool bWindowed )\n")
        game_window = create.index(b"        if ( !game->CreateGameWindow() )\n")
        set_mode = create.index(b"        if ( !SetMode( GetModeWidth(), GetModeHeight(), IsWindowedMode() ) )\n")
        graphic = create.index(b"        DrawStartupGraphic();\n")
        self.assertLess(game_window, set_mode)
        self.assertLess(set_mode, graphic)
        # game is the IGame of the engine; under SDL its implementation hands the window over to the
        # launcher manager with width and height 0, which is where CSDLMgr reports the call.
        self.assertIn(b"extern IGame *game;\n", self.igame_h)
        self.assertIn(b"\tvirtual bool\tCreateGameWindow( void ) = 0;\n", self.igame_h)
        game = function(self.mainwind, b"bool CGame::CreateGameWindow( void )\n")
        self.assertIn(b"\tif ( !g_pLauncherMgr->CreateGameWindow( windowName, windowed, 0, 0 ) )\n", game[game.index(b"#elif defined( USE_SDL )\n"):])
        self.assertIn(b"\tvirtual bool CreateGameWindow( const char *pTitle, bool bWindowed, int width, int height ) = 0;\n", self.launcher_mgr_h)
        self.assertIn(b"extern ILauncherMgr *g_pLauncherMgr;\n", self.launcher_mgr_h)
        window_report = function(self.patched_sdlmgr, b"bool CSDLMgr::CreateGameWindow( const char *pTitle, bool bWindowed, int width, int height )\n")
        self.assertIn(('Msg( "DIAG: ' + gate.GAME_WINDOW + '(%dx%d) entered\\n", width, height );').encode(), window_report)
        # The window made, CreateGameWindow() sets the mode and draws the startup graphic: the
        # material of the background is the first Valve content the start needs, and a missing one
        # is an Error(), which ends the process inside Main() before any group reaches OnShutdown().
        self.assertRegex(function(self.getmodes, b"void CVideoMode_Common::DrawStartupGraphic()\n"), rb"\n[ \t]+SetupStartupGraphic\(\);\n")
        startup_graphic = function(self.getmodes, b"void CVideoMode_Common::SetupStartupGraphic()\n")
        background_error = b'Error( "Can\'t find background image \'%s\'\\n", material );'
        self.assertTrue(background_error.startswith(('Error( "' + gate.BACKGROUND_IMAGE_TEXT).encode()))
        self.assertEqual(startup_graphic.count(background_error), 1)
        background = startup_graphic.index(background_error)
        self.assertLess(
            startup_graphic.index(
                b'm_pBackgroundTexture = LoadVTF( buf, ( aspectRatio >= 1.6f ) ? "materials/console/background01_widescreen.vtf" : "materials/console/background01.vtf" );'
            ),
            background,
        )
        self.assertEqual(expected, gate.GROUP_STARTUP + gate.GROUP_STARTUP[:4] + (gate.BASE_DIR,) + gate.GROUP_STARTUP[4:] + (gate.GAME_WINDOW, gate.BACKGROUND_IMAGE))
        self.assertEqual(expected[11:16], (gate.BASE_DIR, "PREINITIALIZATION complete", "INITIALIZATION", "INITIALIZATION complete", gate.GAME_WINDOW))
        self.assertEqual(expected[-2:], (gate.GAME_WINDOW, gate.BACKGROUND_IMAGE))
        self.assertNotIn(gate.SHUTDOWN, expected)
        # The patterns tell the lines apart in the console, and the formats above fill them: what
        # run 50409997806 printed is what these statements print.
        for (name, pattern), line in zip(
            gate.ORDER_EVENTS[gate.LIFECYCLE],
            (
                "filesystem BaseDir: /var/mobile/Containers/Data/Application/1/Documents",
                "DIAG: CSDLMgr::CreateGameWindow(0x0) entered",
                "Can't find background image 'materials/console/background01_widescreen.vtf'",
            ),
        ):
            with self.subTest(event=name):
                self.assertTrue(line.startswith(pattern.search(line).group(0)), name)
        self.assertEqual([name for name, _ in gate.ORDER_EVENTS[gate.LIFECYCLE]], [gate.BASE_DIR, gate.GAME_WINDOW, gate.BACKGROUND_IMAGE])

    def test_the_device_line_is_a_printf_of_the_shader_api_the_ios_build_compiles(self) -> None:
        # IDirect3DDevice9::Create() of the GL abstraction reports the back buffer through
        # GLMDebugPrintf(), which is vprintf(): stdout, so the gate requires the line and does not
        # place it among the events.
        marker = check_simulator_runtime.DEVICE_MARKER
        report = ('GLMDebugPrintf( "' + marker + '%u, BackBufHeight: %u, D3DFMT: %u, BackBufCount: %u, MultisampleType: %u, MultisampleQuality: %u\\n",').encode()
        self.assertEqual(self.dxabstract.count(report), 1)
        debug_printf = function(self.glmgr, b"void GLMDebugPrintf( const char *pMsg, ... )\n")
        self.assertIn(b"\tvprintf( pMsg, args );\n", debug_printf)
        self.assertNotIn(b"fprintf", debug_printf)
        # The iOS build compiles togles/ as the library named togl: package-ipa.sh configures
        # --togles, and the Simulator job passes the same flag (patch_ios_simulator.py, its own tests).
        self.assertIn(b"\t--ios --togles --angle \\\n", self.package)
        self.assertIn(b"if conf.env.TOGLES:\n\t\tprojects['game'] += ['togles']\n\telif conf.env.GL:\n\t\tprojects['game'] += ['togl']\n", self.wscript)
        self.assertIn(b"PROJECT_NAME = 'togl'\n", self.togles_wscript)
        self.assertIn(b"\t\t'linuxwin/dxabstract.cpp',\n\t\t'linuxwin/glentrypoints.cpp',\n\t\t'linuxwin/glmgr.cpp',\n", self.togles_wscript)
        # The line of the run is no event of the order stage: it names none of the patterns.
        line = marker + "1311, BackBufHeight: 603, D3DFMT: 3, BackBufCount: 1, MultisampleType: 0, MultisampleQuality: 0"
        for profile, events in check_simulator_runtime.ORDER_EVENTS.items():
            for name, pattern in events:
                self.assertIsNone(pattern.search(line), (profile, name))
        self.assertIsNone(check_simulator_runtime.APP_SYSTEM_STAGE_PATTERN.search(line))
        self.assertEqual(check_simulator_runtime.order_events(check_simulator_runtime.LIFECYCLE, line + "\n"), [])

    def test_the_background_image_error_is_printed_only_behind_a_mode_that_was_set(self) -> None:
        # The lifecycle start of run 50409997806 ended with the background Error(). By the pinned
        # code that line is printed only when the mode was set all the way down: the line comes
        # behind a SetMode() of the video mode that returned true, which comes only when the
        # material system's SetMode() did, which comes only when the shader API's did, which
        # needs the device of the GL abstraction, which is handed out only when its Create()
        # returned S_OK. The line IDirect3DDevice9::Create by itself proves nothing of the kind:
        # it is printed at the entry of Create(), before the context is made.
        gate = check_simulator_runtime
        calls = re.findall(rb"(?m)^[ \t]+(SetupStartupGraphic|DrawStartupGraphic)\(\);\n", self.getmodes)
        self.assertEqual(calls, [b"DrawStartupGraphic", b"SetupStartupGraphic"])
        self.assertIn(b"    videomode = new CVideoMode_MaterialSystem;\n", self.getmodes)
        create_window = function(self.getmodes, b"bool CVideoMode_Common::CreateGameWindow( int nWidth, int nHeight, bool bWindowed )\n")
        refused = b"\n            return false;\n"
        mode_set = create_window.index(b"        if ( !SetMode( GetModeWidth(), GetModeHeight(), IsWindowedMode() ) )" + refused)
        self.assertLess(mode_set, create_window.index(b"        DrawStartupGraphic();\n"))
        self.assertNotIn(b"SetupStartupGraphic();", create_window)
        draw = function(self.getmodes, b"void CVideoMode_Common::DrawStartupGraphic()\n")
        self.assertRegex(draw, rb"\n[ \t]+SetupStartupGraphic\(\);\n")
        startup = function(self.getmodes, b"void CVideoMode_Common::SetupStartupGraphic()\n")
        background = gate.BACKGROUND_IMAGE_TEXT.encode()
        self.assertEqual(self.getmodes.count(background), startup.count(background))
        self.assertEqual(startup.count(background), 2)
        # The video mode returns true only behind materials->SetMode().
        videomode = function(self.getmodes, b"bool CVideoMode_MaterialSystem::SetMode( int nWidth, int nHeight, bool bWindowed )\n")
        self.assertIn(
            b"        if ( !materials->SetMode( (void*)game->GetMainDeviceWindow(), config ) )" + refused
            + b"\n        m_bSetModeOnce = true;\n\n        InitStartupScreen();\n        return true;\n",
            videomode,
        )
        # The material system returns false when the shader API could not set the mode, and
        # ends in true otherwise.
        material_system = function(self.materialsystem, b"bool CMaterialSystem::SetMode( void* hwnd, const MaterialSystem_Config_t &config )\n")
        self.assertIn(
            b"\tbool bOk = g_pShaderAPI->SetMode( hwnd, m_nAdapter, info );\n\tif ( !bOk )\n\t\treturn false;\n",
            material_system,
        )
        self.assertTrue(material_system.endswith(b"\treturn true;\n}\n"))
        self.assertIn(b"\t\t\tTextureManager()->RestoreNonRenderTargetTextures();\n", material_system)
        # The shader API returns false without a device or when the device could not be
        # initialized, and ends in true otherwise.
        shader_api = function(self.shaderapidx8, b"bool CShaderAPIDx8::SetMode( void* VD3DHWND, int nAdapter, const ShaderDeviceInfo_t &info )\n")
        self.assertIn(
            b"\tbool bOk = InitDevice( VD3DHWND, nAdapter, actualInfo );\n\tif ( !bOk )\n\t\treturn false;\n\n"
            b"\tif ( !OnDeviceInit() )\n\t\treturn false;\n",
            shader_api,
        )
        self.assertTrue(shader_api.endswith(b"\treturn true;\n}\n"))
        # No device, no mode: behind the device the hardware caps are set up.
        create_device = function(self.shaderdevicedx8, b"bool CShaderDeviceDx8::CreateD3DDevice( void* pHWnd, int nAdapter, const ShaderDeviceInfo_t &info )\n")
        self.assertIn(
            b"\tIDirect3DDevice9 *pD3DDevice = InvokeCreateDevice( pHWnd, nAdapter, deviceCreationFlags );\n\n"
            b"\tif ( !pD3DDevice )\n\t\treturn false;\n",
            create_device,
        )
        self.assertLess(
            create_device.index(b"\tif ( !pD3DDevice )\n\t\treturn false;\n"),
            create_device.index(b"\tg_pHardwareConfig->SetupHardwareCaps( info, g_ShaderDeviceMgrDx8.GetHardwareCaps( nAdapter ) );\n"),
        )
        invoke = function(self.shaderdevicedx8, b"IDirect3DDevice9* CShaderDeviceDx8::InvokeCreateDevice( void* hWnd, int nAdapter, DWORD deviceCreationFlags )\n")
        self.assertIn(
            b"\tHRESULT hr = D3D()->CreateDevice( nAdapter, devType,\n"
            b"\t\t(VD3DHWND)hWnd, deviceCreationFlags, &m_PresentParameters, &pD3DDevice );\n\n"
            b"\tif ( !FAILED( hr ) && pD3DDevice )\n\t\treturn pD3DDevice;\n",
            invoke,
        )
        self.assertTrue(invoke.endswith(b"\treturn NULL;\n}\n"))
        # The GL abstraction hands the device out only when its Create() returned S_OK, and
        # Create() prints the line of the run before it makes the context, without which it
        # returns an error.
        create_device = function(
            self.dxabstract,
            b"HRESULT IDirect3D9::CreateDevice(UINT Adapter,D3DDEVTYPE DeviceType,VD3DHWND hFocusWindow,"
            b"DWORD BehaviorFlags,D3DPRESENT_PARAMETERS* pPresentationParameters,IDirect3DDevice9** ppReturnedDeviceInterface)\n",
        )
        self.assertIn(b"\t*ppReturnedDeviceInterface = NULL;\n", create_device)
        made = create_device.index(b"\t\tresult = dev->Create( &devparams );\n")
        self.assertLess(made, create_device.index(b"\t\tif ( result == S_OK )\n\t\t{\n\t\t\t*ppReturnedDeviceInterface = dev;\n\t\t}\n"))
        device_create = function(self.dxabstract, b"HRESULT\tIDirect3DDevice9::Create( IDirect3DDevice9Params *params )\n")
        report = ('GLMDebugPrintf( "' + gate.DEVICE_MARKER + '%u, BackBufHeight: %u, D3DFMT: %u, BackBufCount: %u, MultisampleType: %u, MultisampleQuality: %u\\n",').encode()
        context = device_create.index(
            b"\tm_ctx = GLMgr::aGLMgr()->NewContext( this, &glmParams );\n"
            b"\tif (!m_ctx)\n"
            b"\t{\n"
            b'\t\tGLMPRINTF(("<-X- IDirect3DDevice9::Create (error out)"));\n'
            b"\t\treturn (HRESULT) -1;\n"
            b"\t}\n"
        )
        self.assertLess(device_create.index(report), context)
        # What the gate reads of it: the window and the background image are the last two events
        # of the lifecycle start, behind the stages of both groups.
        self.assertEqual(gate.EXPECTED_EVENTS[gate.LIFECYCLE][-2:], (gate.GAME_WINDOW, gate.BACKGROUND_IMAGE))


class LaunchLifecycleFactsTest(unittest.TestCase):
    """The unattended start runs inside the UIKit application that SDL's own entry point creates.

    ``IOS_LaunchDialog()`` is reached from ``main()`` of ``launcher_main/main.cpp``, and the
    Simulator lifecycle assumes that this ``main()`` is ``SDL_main``: started by SDL through
    ``UIApplicationMain``, on the main thread, with ``SDL_SetMainReady()`` already called and the
    process kept alive afterwards. The facts come from the pinned launcher and from the vendored
    SDL 2.0.17 sources of the ``thirdparty`` submodule; they are why the patches need no second
    ``main()``, no event loop and no ``SDL_SetMainReady()`` call of their own.
    """

    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        require_thirdparty()
        cls.wscript = pinned("show", "HEAD:launcher_main/wscript")
        cls.uikit_main = pinned("show", "HEAD:launcher_main/SDL_uikit_main.c")
        cls.main = pinned("show", "HEAD:launcher_main/main.cpp")
        cls.sdl_h = vendored("SDL-src/include/SDL.h")
        cls.sdl_main_h = vendored("SDL-src/include/SDL_main.h")
        cls.sdl_version_h = vendored("SDL-src/include/SDL_version.h")
        cls.sdl_config = vendored("SDL-src/include/SDL_config_iphoneos.h")
        cls.delegate = vendored("SDL-src/src/video/uikit/SDL_uikitappdelegate.m")

    def test_the_vendored_sdl_is_the_one_the_facts_are_taken_from(self) -> None:
        # Whole files rather than the diff of the commit that added them (see vendored()), at the
        # version this class names, with the video driver the delegate is compiled under.
        for content in (self.sdl_h, self.sdl_main_h, self.sdl_version_h, self.sdl_config, self.delegate):
            self.assertTrue(content.startswith(b"/*\n  Simple DirectMedia Layer\n"), content[:80])
        self.assertIn(
            b"#define SDL_MAJOR_VERSION   2\n#define SDL_MINOR_VERSION   0\n#define SDL_PATCHLEVEL      17\n",
            self.sdl_version_h,
        )
        self.assertIn(b"#define SDL_VIDEO_DRIVER_UIKIT  1\n", self.sdl_config)
        self.assertIn(b"#if SDL_VIDEO_DRIVER_UIKIT\n", self.delegate)

    def test_the_ios_launcher_links_the_renamed_main_with_the_entry_point_of_sdl(self) -> None:
        # One executable, two translation units: main.cpp defines main() and SDL_uikit_main.c
        # holds the entry point that hands the arguments of the process over to it.
        self.assertIn(b"\tsource = ['main.cpp']\n", self.wscript)
        self.assertIn(b"if bld.env.IOS:\n\t\tsource += ['SDL_uikit_main.c', 'ios/Launchdiag.m']\n", self.wscript)
        self.assertIn(b"int main(int argc, char *argv[])\n{\n    return SDL_UIKitRunApp(argc, argv, SDL_main);\n}\n", self.uikit_main)
        # main.cpp includes SDL.h, and with it SDL_main.h, before it defines main().
        include = self.main.index(b'#include "SDL2/SDL.h"\n')
        self.assertLess(include, self.main.index(b"int main( int argc, char *argv[] )\n"))
        self.assertNotIn(b"SDL_MAIN_HANDLED", self.main)
        self.assertIn(b'#include "SDL_main.h"\n', self.sdl_h)

    def test_sdl_renames_main_to_sdl_main_on_ios(self) -> None:
        header = self.sdl_main_h
        # The iPhone OS branch of the chain inside the SDL_MAIN_HANDLED guard sets SDL_MAIN_NEEDED...
        handled = header.index(b"#ifndef SDL_MAIN_HANDLED\n")
        ios = header.index(b"#elif defined(__IPHONEOS__)\n")
        needed = header.index(b"#define SDL_MAIN_NEEDED\n", ios)
        self.assertLess(handled, ios)
        self.assertLess(ios, needed)
        guarded_end = header.index(b"#endif /* SDL_MAIN_HANDLED */\n")
        self.assertLess(needed, guarded_end)
        # ...and main is renamed to SDL_main on that macro, outside the guard.
        rename = b"#if defined(SDL_MAIN_NEEDED) || defined(SDL_MAIN_AVAILABLE)\n#define main    SDL_main\n#endif\n"
        self.assertEqual(header.count(b"#define main    SDL_main\n"), 1)
        self.assertLess(guarded_end, header.index(rename))
        # What SDL_SetMainReady() is for, in the words of the header.
        self.assertIn(
            b" * Circumvent failure of SDL_Init() when not using SDL_main() as an entry\n * point.\n",
            header,
        )

    def test_sdl_runs_the_renamed_main_inside_the_uikit_application(self) -> None:
        delegate = self.delegate
        self.assertIn(b"UIApplicationMain(argc, argv, nil, [SDLUIKitDelegate getAppDelegateClassName]);\n", delegate)
        self.assertIn(b"+ (NSString *)getAppDelegateClassName\n{\n", delegate)
        self.assertIn(b'    return @"SDLUIKitDelegate";\n', delegate)
        # SDL_main gets the arguments of the process and is called straight from postFinishLaunch(),
        # a callout of the run loop of UIApplicationMain(): nothing in the file moves the call to
        # a queue or a thread, so the engine starts on the main thread.
        forward = b"exit_status = forward_main(forward_argc, forward_argv);\n"
        post = delegate.index(b"- (void)postFinishLaunch\n")
        self.assertLess(post, delegate.index(forward))
        self.assertEqual(delegate.count(forward), 1)
        for elsewhere in (b"dispatch_", b"NSThread", b"InBackground"):
            self.assertNotIn(elsewhere, delegate)
        # didFinishLaunchingWithOptions() makes the resource path of the bundle the working
        # directory, then calls SDL_SetMainReady() and schedules postFinishLaunch(): IOS_LaunchDialog()
        # and LauncherMain() change the working directory only after SDL_main has begun.
        resource = delegate.index(b"    [[NSFileManager defaultManager] changeCurrentDirectoryPath:[bundle resourcePath]];\n")
        launch = delegate.index(b"- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions\n")
        ready = delegate.index(b"    SDL_SetMainReady();\n")
        scheduled = delegate.index(b"    [self performSelector:@selector(postFinishLaunch) withObject:nil afterDelay:0.0];\n")
        self.assertLess(launch, resource)
        self.assertLess(resource, ready)
        self.assertLess(ready, scheduled)
        self.assertLess(scheduled, delegate.index(b"- (UIWindow *)window\n"))
        # A return from SDL_main does not end the process (the exit is commented out): after
        # LauncherMain() returns the application stays on its run loop, which is why the lifecycle
        # reads the markers of the engine instead of waiting for an exit code.
        self.assertIn(b"    /* exit(exit_status); */\n", delegate)
        self.assertEqual([line for line in delegate.splitlines() if line.strip().startswith(b"exit(")], [])


if __name__ == "__main__":
    unittest.main()
