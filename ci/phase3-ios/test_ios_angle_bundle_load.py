#!/usr/bin/env python3
"""Regression tests for the bundle-first ANGLE framework load of ``CSDLMgr::Init()``.

The tests export ``appframework/sdlmgr.cpp`` and the files that carry the root cause from the
pinned upstream commit, apply ``patch_ios_angle_bundle_load.py`` to a temporary copy and check
that exactly three edits were made, that non-iOS ANGLE builds still compile the original two
lines, and that the facts the fix relies on are true for the pinned tree. Objective-C and C++
semantics are not executed here: the ``renderer-build`` job of the renderer workflow compiles
the transformed file and the Simulator runtime gate (``check_simulator_runtime.py``) reads the
message the new helper prints.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import patch_ios_angle_bundle_load

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

SDLMGR = patch_ios_angle_bundle_load.SDLMGR
HELPER = patch_ios_angle_bundle_load.HELPER
HELPER_NAME = patch_ios_angle_bundle_load.HELPER_NAME
REPORT_FORMAT = patch_ios_angle_bundle_load.REPORT_FORMAT
REPLACEMENTS = patch_ios_angle_bundle_load.REPLACEMENTS
REGION_START = b"#ifdef TOGLES\n\t#ifndef ANGLE\n"
# A corrupted patched block that still carries its marker (so the "already patched" path is taken).
MUTATIONS = (
    (b"#include <limits.h>", b"#include <limits_x.h>"),
    (b'"APP_LIB_PATH"', b'"XPP_LIB_PATH"'),
    (b"libGLESv2.framework/libGLESv2", b"libGLESv2.framework/libGLESv3"),
)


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


def directive_region(lines: list[bytes], start: int) -> list[bytes]:
    """Return the conditional block that begins at ``lines[start]`` up to its matching #endif."""
    depth = 0
    for index in range(start, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith(b"#if"):
            depth += 1
        elif stripped.startswith(b"#endif"):
            depth -= 1
            if depth == 0:
                return lines[start: index + 1]
    raise ValueError("unbalanced conditional block")


def active_lines(lines: list[bytes], defined: set[bytes]) -> list[bytes]:
    """Keep the lines a compiler sees for ``defined``; supports if(n)def/elif/else/endif only."""
    stack: list[tuple[bool, bool]] = []
    result: list[bytes] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(b"#"):
            words = stripped.split(None, 1)
            name = words[0]
            argument = words[1].strip() if len(words) > 1 else b""
            parent = all(active for active, _ in stack)
            if name in (b"#ifdef", b"#ifndef"):
                value = argument in defined
                if name == b"#ifndef":
                    value = not value
                stack.append((parent and value, value))
            elif name == b"#elif":
                value = argument in defined
                _, taken = stack[-1]
                parent = all(active for active, _ in stack[:-1])
                stack[-1] = (parent and value and not taken, taken or value)
            elif name == b"#else":
                _, taken = stack[-1]
                parent = all(active for active, _ in stack[:-1])
                stack[-1] = (parent and not taken, True)
            elif name == b"#endif":
                stack.pop()
            else:
                raise ValueError(f"unsupported directive {stripped!r}")
            continue
        if all(active for active, _ in stack):
            result.append(line)
    if stack:
        raise ValueError("unbalanced conditional block")
    return result


class AngleBundleLoadPatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        cls.pristine = pinned("show", f"HEAD:{SDLMGR}")
        target = cls.root / SDLMGR
        target.parent.mkdir(parents=True)
        target.write_bytes(cls.pristine)
        cls.changed = patch_ios_angle_bundle_load.patch_sdlmgr(target)
        cls.patched = target.read_bytes()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def test_exactly_the_three_edits_changed_the_file(self) -> None:
        self.assertTrue(self.changed)
        self.assertNotIn(b"IOS_OpenFrameworkLibrary", self.pristine)
        self.assertNotIn(b"#include <stdlib.h>", self.pristine)
        expected = self.pristine
        for original, replacement, _ in REPLACEMENTS:
            self.assertEqual(self.pristine.count(original), 1, original[:48])
            expected = expected.replace(original, replacement, 1)
        self.assertEqual(self.patched, expected)
        self.assertEqual(self.patched.count(HELPER_NAME), 1)
        self.assertEqual(self.patched.count(b"IOS_OpenFrameworkLibrary("), 3)

    def test_headers_for_getenv_and_path_max_are_included_in_the_ios_block(self) -> None:
        self.assertNotIn(b"#include <limits.h>", self.pristine)
        self.assertNotIn(b"PATH_MAX", self.pristine)
        self.assertIn(b"#if IOS\n#include <dlfcn.h>\n#include <limits.h>\n#include <stdlib.h>\n", self.patched)
        self.assertEqual(self.patched.count(b"#include <limits.h>\n"), 1)
        self.assertEqual(self.patched.count(b"#include <stdlib.h>\n"), 1)

    def test_helper_is_defined_between_the_constructor_and_init(self) -> None:
        self.assertIn(
            b"CSDLMgr::CSDLMgr()\n{\n\tm_Window = NULL;\n\tInit();\n}\n\n" + HELPER + b"\nInitReturnVal_t CSDLMgr::Init()\n{\n",
            self.patched,
        )
        helper_at = self.patched.index(HELPER)
        call_at = self.patched.index(b"\tl_egl = IOS_OpenFrameworkLibrary(")
        self.assertLess(helper_at, call_at)
        self.assertLess(call_at, self.patched.index(b"bool CSDLMgr::CreateHiddenGameWindow("))

    def test_everything_the_helper_uses_is_declared_above_it(self) -> None:
        # The helper is inserted in the middle of the file; each facility it uses must already be
        # declared above it. Headers prove the libc/tier1 facilities through code that uses them
        # earlier in the pinned file; the two includes added by the patch prove the rest.
        head = self.patched[: self.patched.index(HELPER)]
        for proof, facility in (
            (b"#if IOS\n#include <dlfcn.h>\n#include <limits.h>\n#include <stdlib.h>\n", "dlopen()/dlerror(), PATH_MAX, getenv()"),
            (b"V_vsnprintf( buf, sizeof( buf ), pMsg, args );", "tier1/strtools.h (V_snprintf)"),
            (b'Msg( "SetWindowGrab( %s )\\n", bGrab ? "true" : "false" );', "Msg()"),
        ):
            self.assertIn(proof, head, facility)
        # V_vsnprintf and V_snprintf are declared side by side in the pinned header.
        strtools = pinned("show", "HEAD:public/tier1/strtools.h")
        self.assertLess(strtools.index(b"int V_vsnprintf("), strtools.index(b"int V_snprintf("))
        self.assertEqual(strtools.count(b"int V_snprintf("), 1)
        self.assertIn(b"int V_snprintf( OUT_Z_CAP(maxLenInChars) char *pDest, int maxLenInChars, PRINTF_FORMAT_STRING const char *pFormat, ... ) FMTFUNCTION( 3, 4 );", strtools)

    def test_helper_calls_the_bundle_copy_first_and_the_bare_name_after(self) -> None:
        self.assertTrue(HELPER.startswith(b"#ifdef IOS\n"))
        self.assertTrue(HELPER.endswith(b"\treturn handle;\n}\n#endif\n"))
        self.assertNotIn(b"\r", HELPER)
        bundle_call = HELPER.index(b"handle = dlopen( path, RTLD_LAZY );")
        bare_call = HELPER.index(b"handle = dlopen( name, RTLD_LAZY );")
        self.assertLess(bundle_call, bare_call)
        self.assertIn(b'const char *bundlePath = getenv( "APP_LIB_PATH" );\n', HELPER)
        self.assertIn(b'V_snprintf( path, sizeof( path ), "%s/Frameworks/%s", bundlePath, name );', HELPER)
        # The bare name is only tried when the bundle copy did not load.
        self.assertLess(HELPER.index(b"\tif( !handle )\n\t{\n\t\thandle = dlopen( name"), bare_call)
        self.assertNotIn(b"l_egl", HELPER)
        self.assertNotIn(b"l_gles", HELPER)

    def test_dlerror_is_read_right_after_a_failed_call_only(self) -> None:
        # dlerror() describes the most recent failed call and returns nothing afterwards, so it
        # must follow the failed dlopen() directly and must not be called after a successful one.
        self.assertEqual(HELPER.count(b"dlerror()"), 2)
        self.assertIn(b'bundleError = handle ? "(loaded from the bundle)" : dlerror();', HELPER)
        self.assertIn(b'bareError = handle ? "(loaded by the bare name)" : dlerror();', HELPER)

    def test_report_line_matches_the_printf_format(self) -> None:
        # Msg() is declared with PRINTF_FORMAT_STRING in the pinned sources, so clang checks every
        # conversion against its argument.
        statements = re.findall(rb'Msg\(\s*"((?:[^"\\]|\\.)*)"\s*,(.*)\);\n', HELPER)
        self.assertEqual(len(statements), 1)
        formatted, arguments = statements[0]
        conversions = re.findall(rb"%(?:%|[a-z])", formatted)
        values = [value.strip() for value in re.findall(rb'(?:"[^"]*"|[^,])+', arguments)]
        self.assertEqual(conversions, [b"%s", b"%p", b"%s", b"%s", b"%s"])
        self.assertEqual(values, [b"name", b"handle", b"bundleError", b'bareError ? ", bare name: " : ""', b'bareError ? bareError : ""'])
        # The gate reads this prefix; %p follows it directly.
        self.assertEqual(REPORT_FORMAT, formatted[: len(REPORT_FORMAT)])
        self.assertEqual(formatted[len(REPORT_FORMAT):], b"%s%s%s\\n")
        self.assertNotIn(b"\\r", formatted)

    def test_call_site_keeps_the_original_lines_for_other_platforms(self) -> None:
        pristine_lines = self.pristine.splitlines(keepends=True)
        patched_lines = self.patched.splitlines(keepends=True)
        self.assertEqual(self.pristine.count(REGION_START), 1)
        region_pristine = directive_region(pristine_lines, next(i for i in range(len(pristine_lines)) if b"".join(pristine_lines[i: i + 2]) == REGION_START))
        start = next(i for i in range(len(patched_lines)) if b"".join(patched_lines[i: i + 2]) == REGION_START)
        region_patched = directive_region(patched_lines, start)

        desktop = {b"TOGLES", b"ANGLE"}
        self.assertEqual(active_lines(region_patched, desktop), active_lines(region_pristine, desktop))
        self.assertIn(b'\tl_egl = dlopen("libEGL.framework/libEGL", RTLD_LAZY); // for ANGLE support\n', active_lines(region_patched, desktop))

        device = desktop | {b"IOS"}
        ios_lines = active_lines(region_patched, device)
        self.assertIn(b'\tl_egl = IOS_OpenFrameworkLibrary("libEGL.framework/libEGL"); // for ANGLE support\n', ios_lines)
        self.assertIn(b'\tl_gles = IOS_OpenFrameworkLibrary("libGLESv2.framework/libGLESv2");\n', ios_lines)
        self.assertNotIn(b'dlopen("lib', b"".join(ios_lines))
        without_fix = active_lines(region_pristine, device)
        self.assertEqual(
            [line for line in ios_lines if b"IOS_OpenFrameworkLibrary" not in line],
            [line for line in without_fix if b'dlopen("lib' not in line],
        )
        # Without TOGLES the whole block stays inactive, and the Android paths are untouched.
        self.assertEqual(active_lines(region_patched, set()), active_lines(region_pristine, set()))
        android = {b"TOGLES", b"ANDROID"}
        self.assertEqual(active_lines(region_patched, android), active_lines(region_pristine, android))
        plain_gles = {b"TOGLES"}
        self.assertEqual(active_lines(region_patched, plain_gles), active_lines(region_pristine, plain_gles))

    def test_conditional_directives_stay_balanced_and_the_rest_is_byte_identical(self) -> None:
        # The pinned file carries a "#endif*/" inside a block comment (line 122), so a textual walk
        # ends at -1 for both files; what must hold is that the patch adds as many #if as #endif
        # lines and that the textual balance of the file does not change.
        def directive_counts(data: bytes) -> tuple[int, int, int, int]:
            lines = [line.strip() for line in data.splitlines()]
            return (
                sum(line.startswith(b"#if") for line in lines),
                sum(line.startswith(b"#else") for line in lines),
                sum(line.startswith(b"#endif") for line in lines),
                sum(line.startswith(b"#if") for line in lines) - sum(line.startswith(b"#endif") for line in lines),
            )

        pristine_counts = directive_counts(self.pristine)
        patched_counts = directive_counts(self.patched)
        self.assertEqual(patched_counts, (pristine_counts[0] + 2, pristine_counts[1] + 1, pristine_counts[2] + 2, pristine_counts[3]))
        self.assertEqual(directive_counts(HELPER), (1, 0, 1, 0))
        self.assertEqual(directive_counts(patch_ios_angle_bundle_load.DLOPEN_PATCHED), (1, 1, 1, 0))
        marker = b"\tif( l_egl )\n\t{\n\t\t_glGetProcAddress = (t_glGetProcAddress)dlsym(l_egl, \"eglGetProcAddress\");\n"
        self.assertEqual(self.pristine.count(marker), 1)
        self.assertEqual(self.pristine[self.pristine.index(marker):], self.patched[self.patched.index(marker):])

    def test_transformation_is_idempotent(self) -> None:
        self.assertFalse(patch_ios_angle_bundle_load.patch_sdlmgr(self.root / SDLMGR))
        self.assertEqual((self.root / SDLMGR).read_bytes(), self.patched)

    def test_changed_anchor_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / SDLMGR
            target.parent.mkdir(parents=True)
            for (original, replacement, marker), (before, after) in zip(REPLACEMENTS, MUTATIONS):
                with self.subTest(marker=marker):
                    self.assertNotIn(marker, self.pristine)
                    # The anchor text is gone or changed: refuse instead of guessing.
                    target.write_bytes(self.pristine.replace(original, b"changed\n" * original.count(b"\n")))
                    with self.assertRaisesRegex(RuntimeError, "expected exactly one occurrence"):
                        patch_ios_angle_bundle_load.replace_once(target, original, replacement, marker)
                    # The marker is present but the block around it differs: refuse too.
                    self.assertNotIn(after, replacement)
                    self.assertIn(before, replacement)
                    self.assertIn(marker, replacement.replace(before, after))
                    target.write_bytes(self.pristine.replace(original, replacement.replace(before, after), 1))
                    with self.assertRaisesRegex(RuntimeError, "expected exactly one patched block"):
                        patch_ios_angle_bundle_load.replace_once(target, original, replacement, marker)
                    target.write_bytes(self.pristine)
                    self.assertTrue(patch_ios_angle_bundle_load.replace_once(target, original, replacement, marker))
                    self.assertEqual(target.read_bytes(), self.pristine.replace(original, replacement, 1))
                    self.assertFalse(patch_ios_angle_bundle_load.replace_once(target, original, replacement, marker))

    def test_command_line_reports_the_file_once(self) -> None:
        script = str(Path(patch_ios_angle_bundle_load.__file__))
        result = subprocess.run([sys.executable, script, str(self.root)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"{SDLMGR}: bundle-first ANGLE load already present."])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / SDLMGR
            target.parent.mkdir(parents=True)
            target.write_bytes(self.pristine)
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), [f"{SDLMGR}: ANGLE frameworks are loaded from <APP_LIB_PATH>/Frameworks before the bare name."])
            self.assertEqual(target.read_bytes(), self.patched)
        for arguments in ([], [str(self.root), "extra"]):
            result = subprocess.run([sys.executable, script, *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)

    def test_line_endings_are_preserved(self) -> None:
        self.assertNotIn(b"\r", self.pristine)
        self.assertNotIn(b"\r", self.patched)
        self.assertNotIn(b"\r", HELPER)
        added = sum(len(replacement) - len(original) for original, replacement, _ in REPLACEMENTS)
        # Two includes, the helper with its blank line, and the #ifdef IOS/#else/#endif around the call site.
        self.assertEqual(
            added,
            len(patch_ios_angle_bundle_load.INCLUDE_ADDED) + len(HELPER) + len(b"\n")
            + len(patch_ios_angle_bundle_load.DLOPEN_PATCHED) - len(patch_ios_angle_bundle_load.DLOPEN_ORIGINAL),
        )
        self.assertEqual(len(self.patched), len(self.pristine) + added)


class RootCauseFactsTest(unittest.TestCase):
    """The pinned sources that make the bare-name load fail on iOS, and the facts the fix uses."""

    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.sdlmgr = pinned("show", f"HEAD:{SDLMGR}")
        cls.launchdiag = pinned("show", "HEAD:launcher_main/ios/Launchdiag.m")
        cls.launcher = pinned("show", "HEAD:launcher/launcher.cpp")
        cls.package = pinned("show", "HEAD:scripts/ios/package-ipa.sh")
        cls.interface = pinned("show", "HEAD:tier1/interface.cpp")
        cls.filesystem_init = pinned("show", "HEAD:public/filesystem_init.cpp")
        cls.wscript = pinned("show", "HEAD:wscript")
        cls.platform = pinned("show", "HEAD:public/tier0/platform.h")

    def test_the_loader_needs_the_egl_handle(self) -> None:
        sdlmgr = self.sdlmgr
        lookup = sdlmgr.index(b"void *VoidFnPtrLookup_GlMgr(const char *fn, bool &okay, const bool bRequired, void *fallback)")
        body = sdlmgr[lookup: sdlmgr.index(b"class CSDLMgr : public ILauncherMgr")]
        self.assertIn(b"#if defined ANDROID || defined TOGLES && ( !defined IOS || defined ANGLE )\n", body)
        self.assertIn(
            b"\tif( _glGetProcAddress )\n\t{\n\t\tretval = _glGetProcAddress(fn);\n\n\t\tif( !retval && l_gles )\n\t\t\tretval = dlsym( l_gles, fn );\n\t}\n",
            body,
        )
        self.assertIn(b"#ifdef TOGLES // TODO(nillerusr): remove this hack\n\tokay = retval != NULL;\n#else\n\tokay = (okay && (retval != NULL));\n#endif\n\tif (bRequired && !okay)\n\t{\n", body)
        self.assertIn(b"\t\tError( \"Could not find required OpenGL entry point '%s'!", body)
        # On the IOS+ANGLE path the only compiled assignment of the callback is guarded by l_egl...
        lines = sdlmgr.splitlines(keepends=True)
        region = directive_region(lines, next(i for i in range(len(lines)) if b"".join(lines[i: i + 2]) == REGION_START))
        ios = b"".join(active_lines(region, {b"TOGLES", b"ANGLE", b"IOS"}))
        self.assertEqual(ios.count(b"_glGetProcAddress = "), 1)
        self.assertIn(b"\tif( l_egl )\n\t{\n\t\t_glGetProcAddress = (t_glGetProcAddress)dlsym(l_egl, \"eglGetProcAddress\");\n\t}\n", ios)
        # ...and the other assignments of the file sit in branches that IOS+ANGLE does not compile.
        others = [m.start() for m in re.finditer(rb"_glGetProcAddress = \(t_glGetProcAddress\)dlsym\(", sdlmgr)]
        self.assertEqual(len(others), 4)
        guarded = b"#if (defined ANDROID || defined IOS) && !defined TOGLES\n\tif( l_gl4es )\n\t{\n\t\t_glGetProcAddress = (t_glGetProcAddress)dlsym(l_gl4es, \"gl4es_GetProcAddress\" );"
        self.assertIn(guarded, sdlmgr)
        # l_egl itself comes from the bare-name dlopen() the patch replaces: the other two
        # assignments load libEGL.so in the non-ANGLE TOGLES branch and in the ANDROID branch.
        self.assertIn(b'\tl_egl = dlopen("libEGL.framework/libEGL", RTLD_LAZY); // for ANGLE support\n', sdlmgr)
        self.assertEqual(sdlmgr.count(b"l_egl = dlopen("), 3)
        self.assertEqual(sdlmgr.count(b'l_egl = dlopen("libEGL.so", RTLD_LAZY);'), 2)
        # Only a loaded libEGL yields the callback; a null handle leaves it at its initial value.
        self.assertIn(b"t_glGetProcAddress _glGetProcAddress;\n", sdlmgr)

    def test_create_hidden_window_needs_the_entry_points_before_any_game_directory(self) -> None:
        sdlmgr = self.sdlmgr
        constructor = sdlmgr.index(b"CSDLMgr::CSDLMgr()\n{\n\tm_Window = NULL;\n\tInit();")
        init = sdlmgr.index(b"InitReturnVal_t CSDLMgr::Init()")
        hidden = sdlmgr.index(b'if ( !CreateHiddenGameWindow( "", 1280, 720 ) )', init)
        self.assertLess(constructor, init)
        self.assertLess(init, hidden)
        window = sdlmgr.index(b"bool CSDLMgr::CreateHiddenGameWindow(")
        self.assertLess(hidden, window)
        self.assertLess(window, sdlmgr.index(b"gGL = GetOpenGLEntryPoints(VoidFnPtrLookup_GlMgr);"))
        self.assertIn(b"\nconst int kBogusSwapInterval = INT_MAX;\n", sdlmgr[:constructor])

    def test_the_working_directory_of_the_engine_does_not_hold_the_frameworks(self) -> None:
        # IOS_LaunchDialog() makes Documents of the app container the working directory.
        self.assertIn(b"[[NSFileManager defaultManager] changeCurrentDirectoryPath:workingDir];", self.launchdiag)
        self.assertIn(b"NSString *workingDir = [NSString stringWithUTF8String:docsDir];", self.launchdiag)
        self.assertIn(b"NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES)", self.launchdiag)
        # LauncherMain() then calls _chdir( GetBaseDirectory() ) before the AppSystem group (and with
        # it CSDLMgr::Init()) starts, but that changes nothing on iOS: GetBaseDirectory() returns
        # g_szBasedir, which UTIL_ComputeBaseDir() leaves empty, because GetExecutableName() has no
        # implementation outside WIN32 and the iOS starts pass no -basedir. chdir() receives an empty
        # path, the working directory stays Documents, and that is the directory of the bare name.
        launcher = self.launcher
        chdir = b"\t_chdir( GetBaseDirectory() );\n"
        run = b'BOOTDIAG2( "About to call steamApplication.Run()" );'
        self.assertEqual(launcher.count(chdir), 1)
        self.assertLess(launcher.index(b"DLL_EXPORT int LauncherMain( int argc, char **argv )\n"), launcher.index(chdir))
        self.assertLess(launcher.index(chdir), launcher.index(run))
        self.assertIn(
            b"char *GetBaseDirectory( void )\n{\n#ifdef ANDROID\n\treturn getenv(\"VALVE_GAME_PATH\");\n#else\n\treturn g_szBasedir;\n#endif\n}\n",
            launcher,
        )
        self.assertIn(b"void UTIL_ComputeBaseDir()\n{\n\tg_szBasedir[0] = 0;\n", launcher)
        self.assertEqual(launcher.count(b"\tUTIL_ComputeBaseDir();\n"), 1)
        self.assertLess(launcher.index(b"\tUTIL_ComputeBaseDir();\n"), launcher.index(chdir))
        self.assertIn(
            b"bool GetExecutableName( char *out, int outSize )\n{\n#ifdef WIN32\n"
            b"\tif ( !::GetModuleFileName( ( HINSTANCE )GetModuleHandle( NULL ), out, outSize ) )\n"
            b"\t{\n\t\treturn false;\n\t}\n\treturn true;\n#else\n\treturn false;\n#endif\n}\n",
            launcher,
        )
        self.assertIn(b"#define _chdir chdir\n", self.platform)
        # APP_LIB_PATH is the bundle directory and is exported before the engine starts.
        self.assertIn(b"strcpy(exec_dir, IOS_GetExecDir());\n\tsetenv(\"APP_LIB_PATH\", exec_dir, 1);\n", self.launchdiag)
        self.assertIn(b"dir = [[[NSBundle mainBundle] bundleURL] fileSystemRepresentation];", self.launchdiag)
        # The frameworks are copied into the bundle and get relocatable install names: that is
        # how the engine binaries link to them, and why the bare dlopen() name never reaches them.
        self.assertIn(b'cp -R "$FRAMEWORKS_DIR/libEGL.framework" "$APP_DIR/Frameworks/"\n', self.package)
        self.assertIn(b'cp -R "$FRAMEWORKS_DIR/libGLESv2.framework" "$APP_DIR/Frameworks/"\n', self.package)
        self.assertIn(b'mkdir -p "$APP_DIR/Frameworks"\n', self.package)
        self.assertIn(b'\tinstall_name_tool -id "@rpath/$fw.framework/$fw" "$fw_bin"\n', self.package)
        self.assertIn(b'install_name_tool -change "$old_ref" "@rpath/$fw.framework/$fw" "$bin"', self.package)
        self.assertIn(b'install_name_tool -add_rpath "@executable_path/Frameworks" "$bin"', self.package)

    def test_a_failed_load_hands_a_null_handle_to_dlsym(self) -> None:
        # After the guarded assignment of the callback, Init() resolves three EGL functions through
        # l_egl unguarded: a bare-name load that failed leaves them a NULL handle. The bundle-first
        # load is what keeps the IOS+ANGLE path from reaching them without a library.
        sdlmgr = self.sdlmgr
        lines = sdlmgr.splitlines(keepends=True)
        region = directive_region(lines, next(i for i in range(len(lines)) if b"".join(lines[i: i + 2]) == REGION_START))
        ios = b"".join(active_lines(region, {b"TOGLES", b"ANGLE", b"IOS"}))
        callback = b"\t_glGetProcAddress = (t_glGetProcAddress)dlsym(l_egl, \"eglGetProcAddress\");\n\t}\n"
        self.assertIn(callback, ios)
        after = ios[ios.index(callback) + len(callback):]
        for declaration in (b"_eglInitialize = (t_eglInitialize)dlsym(l_egl, \"eglInitialize\");", b"_eglGetDisplay = (t_eglGetDisplay)dlsym(l_egl, \"eglGetDisplay\");", b"_eglQueryString = (t_eglQueryString)dlsym(l_egl, \"eglQueryString\");"):
            self.assertEqual(ios.count(declaration), 1)
            self.assertIn(declaration, after)
        self.assertNotIn(b"if( l_egl )", after)

    def test_app_lib_path_is_the_bundle_directory_for_the_engine_too(self) -> None:
        self.assertIn(b'char *libPath = getenv("APP_LIB_PATH");', self.interface)
        self.assertIn(b'Q_snprintf( exedir, exeDirLen, "%s", getenv("APP_LIB_PATH") );', self.filesystem_init)

    def test_ios_macro_is_defined_with_a_value_and_unused_functions_are_not_errors(self) -> None:
        self.assertIn(b"'IOS=1', '_IOS=1'", self.wscript)
        self.assertIn(b"'-Wno-unused-function',", self.wscript)
        self.assertNotIn(b"'-Werror'", self.wscript)


if __name__ == "__main__":
    unittest.main()
