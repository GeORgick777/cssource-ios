"""Mutation check for ci/phase3-ios/test_d3d9metal_profile.py: each defect put back into a patched
tree must fail at least one test. Nothing in the repository is written: the defects go into the
temporary trees of the test classes.

    py -X utf8 ci/phase3-ios/mutation_check_d3d9metal.py
    python3 ci/phase3-ios/mutation_check_d3d9metal.py
"""

from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import patch_d3d9metal_profile as profile  # noqa: E402
import test_d3d9metal_profile as tests  # noqa: E402

REAL_PATCH_TREE = profile.patch_tree
REAL_MODULE_SOURCE = profile.MODULE_SOURCE


def after_patch(rewrite, testcase: type) -> tuple[list[type], object]:
    """The test class re-rooted and the patch_tree that leaves the defect in its tree. The
    caller keeps that function in place while the class builds its tree (setUpClass)."""

    def patched(root: Path) -> bool:
        changed = REAL_PATCH_TREE(root)
        rewrite(root)
        return changed

    return [type(testcase.__name__ + "_mutant", (testcase,), {})], patched


def replace_in(root: Path, name: str, old: bytes, new: bytes) -> None:
    path = root / name
    data = path.read_bytes()
    if data.count(old) != 1:
        raise RuntimeError(f"{name}: expected one occurrence of {old[:60]!r}, found {data.count(old)}")
    path.write_bytes(data.replace(old, new))


MUTATIONS: dict[str, tuple[type, object]] = {}


def mutation(testcase: type):
    def register(rewrite) -> None:
        MUTATIONS[rewrite.__name__] = (testcase, rewrite)
    return register


@mutation(tests.WafConfigurationOrderTest)
def early_assignment_removed(root: Path) -> None:
    replace_in(root, tests.WSCRIPT, b"\tconf.env.D3D9METAL = conf.options.D3D9METAL\n", b"")


@mutation(tests.WafConfigurationOrderTest)
def flag_decided_a_second_time(root: Path) -> None:
    replace_in(root, tests.WSCRIPT, b"\tif arch64:\n", b"\tconf.env.D3D9METAL = conf.env.D3D9METAL and not conf.options.TESTS\n\tif arch64:\n")


@mutation(tests.WafConfigurationOrderTest)
def togl_left_on_with_the_profile(root: Path) -> None:
    replace_in(root, tests.WSCRIPT, b" and not conf.options.D3D9METAL\n", b"\n")


@mutation(tests.WafConfigurationOrderTest)
def tests_flag_quietly_drops_the_renderer(root: Path) -> None:
    replace_in(root, tests.WSCRIPT, b"\t\tif conf.options.TESTS or conf.options.DEDICATED:\n", b"\t\tif False:\n")


@mutation(tests.IOSVersionMinTest)
def linker_forgets_the_profile_version(root: Path) -> None:
    replace_in(root, tests.XCOMPILE, b"self.target, self.version_min(), '-liconv'", b"self.target, '-mios-version-min=12.0', '-liconv'")


@mutation(tests.IOSVersionMinTest)
def missing_flag_falls_back_to_12_0(root: Path) -> None:
    replace_in(root, tests.XCOMPILE, b"\t\tif self.ctx.options.D3D9METAL and not self.ctx.env.D3D9METAL:\n", b"\t\tif False:\n")


@mutation(tests.IOSVersionMinTest)
def flag_read_from_the_command_line_again(root: Path) -> None:
    replace_in(root, tests.XCOMPILE, b"\t\tif self.ctx.env.D3D9METAL:\n\t\t\treturn", b"\t\tif self.ctx.options.D3D9METAL:\n\t\t\treturn")


@mutation(tests.TransformationTest)
def egl_included_for_the_profile(root: Path) -> None:
    # No #else between the two branches: the EGL includes are the profile's too.
    replace_in(root, tests.SDLMGR, b'#include "SDL_syswm.h"\n#else\n#include "EGL/egl.h"\n', b'#include "SDL_syswm.h"\n#include "EGL/egl.h"\n')
    replace_in(root, tests.SDLMGR, b'#include "SDL2/SDL_syswm.h"\n#endif\n#endif\n', b'#include "SDL2/SDL_syswm.h"\n#endif\n')


@mutation(tests.PackageScriptTest)
def angle_frameworks_embedded_for_the_profile(root: Path) -> None:
    replace_in(root, tests.PACKAGE, b'if [ "$RENDERER" != d3d9metal ]; then\ncp -R "$FRAMEWORKS_DIR/libEGL.framework" "$APP_DIR/Frameworks/"', b'cp -R "$FRAMEWORKS_DIR/libEGL.framework" "$APP_DIR/Frameworks/"')


@mutation(tests.PackageScriptTest)
def left_over_angle_frameworks_shipped(root: Path) -> None:
    replace_in(root, tests.PACKAGE, b'\tif [ "$RENDERER" = d3d9metal ]; then\n\t\t# The D3D9METAL profile ships SDL2 alone: ANGLE frameworks left by fetch-angle.sh stay out.\n\t\tcontinue\n\tfi\n', b"")


@mutation(tests.PackageScriptTest)
def profile_bundle_claims_ios_12(root: Path) -> None:
    replace_in(root, tests.PACKAGE, b"<string>16.0<\\/string>", b"<string>12.0<\\/string>")


@mutation(tests.PackageScriptTest)
def togl_build_loses_its_angle_flags(root: Path) -> None:
    replace_in(root, tests.PACKAGE, b'\tRENDERER_FLAGS="--togles --angle"\n', b'\tRENDERER_FLAGS="--togles"\n')


def int32_back_in_the_win32_base() -> list[type]:
    directory = Path(tempfile.mkdtemp(prefix="d3d9metal-mutant-"))
    shutil.copytree(REAL_MODULE_SOURCE, directory, dirs_exist_ok=True)
    header = directory / tests.WINDOWS_H
    header.write_bytes(header.read_bytes().replace(b"typedef uint32_t UINT32;", b"typedef int32_t INT32;\ntypedef uint32_t UINT32;"))
    profile.MODULE_SOURCE = directory
    return [type("Win32BaseTest_mutant", (tests.Win32BaseTest,), {})]


REAL_BUILD_LIBRARY = tests.BUILD_LIBRARY
SCRIPT_MUTATIONS: dict[str, tuple[type, bytes, bytes]] = {}


def script_mutation(old: bytes, new: bytes):
    def register(function):
        SCRIPT_MUTATIONS[function.__name__] = (tests.BuildLibraryScriptTest, old, new)
        return function
    return register


@script_mutation(b'[[ "$commit" = "$MTLD3D_COMMIT" ]] \\\n  || fail "$MTLD3D_DIR is at $commit; the profile is written against $MTLD3D_COMMIT"\n', b"")
def library_of_another_commit() -> None:
    pass


@script_mutation(b'[[ -z "$(git -C "$MTLD3D_DIR" status --porcelain --untracked-files=no)" ]] \\\n  || fail "$MTLD3D_DIR has local changes: the library would not be the build of $MTLD3D_COMMIT"\n', b"")
def library_of_a_changed_checkout() -> None:
    pass


@script_mutation(b'rustup target list --installed --toolchain stable | grep -qx "$RUST_TARGET" \\\n  || fail "the Rust target $RUST_TARGET is not installed: rustup target add --toolchain stable $RUST_TARGET"\n', b"")
def missing_ios_target_not_caught() -> None:
    pass


@script_mutation(b'[[ -s "$BUILT" ]] || fail "make native-ios produced no $BUILT"\n', b"")
def missing_archive_not_caught() -> None:
    pass


@script_mutation(b'[[ "${PROD:-0}" = 1 ]] && PROFILE_DIR="production"\n', b"")
def prod_ignored() -> None:
    pass


@script_mutation(b'LIBRARY="lib/darwin/aarch64/libd3d9metal.a"', b'LIBRARY="lib/darwin/libd3d9metal.a"')
def library_somewhere_else() -> None:
    pass


@script_mutation(b"MTLD3D_COMMIT=101f37d3d45c760e95e20176f758b9d309c23885", b"MTLD3D_COMMIT=101f37d3d45c760e95e20176f758b9d309c23884f")
def another_commit_than_the_profile() -> None:
    pass


@script_mutation(b'[[ -f "$ENGINE_DIR/materialsystem/shaderapidx9/d3d9metal/d3d9metal_d3d9.h" ]] \\\n  || fail "$ENGINE_DIR is not the D3D9METAL profile: apply ci/phase3-ios/patch_d3d9metal_profile.py first"\n', b"")
def unpatched_engine_accepted() -> None:
    pass


@script_mutation(b'[[ "$(uname -s)" = Darwin ]] || fail "this script builds on macOS: it needs Xcode and the iOS SDK"\n', b"")
def other_host_accepted() -> None:
    pass


# The regression of the composition with the renderer workflow: an anchor that covers the first
# two lines of the IOS block again, where patch_ios_angle_bundle_load.py inserts its includes. The
# defect is in the source of the transformation, not in a tree: the mutated source is loaded as the
# module the test class applies.
SOURCE_MUTATIONS: dict[str, tuple[type, bytes, bytes]] = {}


def source_mutation(testcase: type, old: bytes, new: bytes):
    def register(function):
        SOURCE_MUTATIONS[function.__name__] = (testcase, old, new)
        return function
    return register


@source_mutation(
    tests.TransformationTest,
    b"        b'''#include \"EGL/egl.h\"\n#include \"EGL/eglext.h\"\n#include \"EGL/eglext_angle.h\"\n#include \"SDL2/SDL_rect.h\"\n#include \"SDL2/sdl_video.h\"\n#include \"SDL2/SDL_syswm.h\"\n#endif\n''',\n"
    b"        b'''#if defined( D3D9METAL )\n// D3D9METAL: the profile has no EGL",
    b"        b'''#if IOS\n#include <dlfcn.h>\n#include \"EGL/egl.h\"\n#include \"EGL/eglext.h\"\n#include \"EGL/eglext_angle.h\"\n#include \"SDL2/SDL_rect.h\"\n#include \"SDL2/sdl_video.h\"\n#include \"SDL2/SDL_syswm.h\"\n#endif\n''',\n"
    b"        b'''#if IOS\n#include <dlfcn.h>\n#if defined( D3D9METAL )\n// D3D9METAL: the profile has no EGL",
)
def sdlmgr_anchor_covers_the_head_again() -> None:
    pass


# The command of the patch without the guard of its argument: a path that is not a directory
# gets the module written into it before the first anchor stops the run.
@source_mutation(tests.PatchCommandTest, b"    if not root.is_dir():\n", b"    if False:\n")
def a_path_that_is_no_tree_is_patched() -> None:
    pass


def source_mutants() -> list[str]:
    survived = []
    source = (Path(profile.__file__)).read_bytes()
    directory = Path(tempfile.mkdtemp(prefix="d3d9metal-source-mutant-"))
    for name, (testcase, old, new) in SOURCE_MUTATIONS.items():
        if source.count(old) != 1:
            raise RuntimeError(f"{name}: the source holds {source.count(old)} occurrences of the replaced text")
        target = directory / (name + ".py")
        target.write_bytes(source.replace(old, new))
        spec = importlib.util.spec_from_file_location(name, target)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        module.MODULE_SOURCE = REAL_MODULE_SOURCE
        suite = unittest.TestSuite()
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(type(testcase.__name__ + "_mutant_" + name, (testcase,), {})))
        result = unittest.TestResult()
        tests.patch_d3d9metal_profile = module
        try:
            suite.run(result)
        finally:
            tests.patch_d3d9metal_profile = profile
        bad = len(result.failures) + len(result.errors)
        print(f"{name:44s} ran={result.testsRun:2d} failed={bad:2d}")
        if not result.testsRun or not bad:
            survived.append(name)
    return survived


def script_mutants() -> list[str]:
    survived = []
    original = REAL_BUILD_LIBRARY.read_bytes()
    directory = Path(tempfile.mkdtemp(prefix="d3d9metal-script-mutant-"))
    for name, (testcase, old, new) in SCRIPT_MUTATIONS.items():
        if original.count(old) != 1:
            raise RuntimeError(f"{name}: the script holds {original.count(old)} occurrences of the replaced text")
        tests.BUILD_LIBRARY = directory / (name + ".sh")
        tests.BUILD_LIBRARY.write_bytes(original.replace(old, new))
        suite = unittest.TestSuite()
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(type("BuildLibraryScriptTest_mutant_" + name, (testcase,), {})))
        result = unittest.TestResult()
        suite.run(result)
        bad = len(result.failures) + len(result.errors)
        print(f"{name:44s} ran={result.testsRun:2d} failed={bad:2d}")
        if not result.testsRun or not bad:
            survived.append(name)
    tests.BUILD_LIBRARY = REAL_BUILD_LIBRARY
    return survived


def main() -> int:
    failures = []
    for name, (testcase, rewrite) in MUTATIONS.items():
        classes, patched = after_patch(rewrite, testcase)
        suite = unittest.TestSuite()
        for cls in classes:
            suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
        result = unittest.TestResult()
        profile.patch_tree = patched
        try:
            suite.run(result)
        finally:
            profile.patch_tree = REAL_PATCH_TREE
        bad = len(result.failures) + len(result.errors)
        print(f"{name:44s} ran={result.testsRun:2d} failed={bad:2d}")
        if not result.testsRun or not bad:
            failures.append(name)
    suite = unittest.TestSuite()
    for cls in int32_back_in_the_win32_base():
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
    result = unittest.TestResult()
    suite.run(result)
    bad = len(result.failures) + len(result.errors)
    print(f"{'int32_back_in_the_win32_base':44s} ran={result.testsRun:2d} failed={bad:2d}")
    if not result.testsRun or not bad:
        failures.append("int32_back_in_the_win32_base")
    failures.extend(source_mutants())
    failures.extend(script_mutants())
    print("MUTANTS SURVIVED:", failures or "none")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
