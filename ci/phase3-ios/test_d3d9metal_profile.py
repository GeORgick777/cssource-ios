#!/usr/bin/env python3
"""Regression tests for the D3D9METAL profile: its patch, the order of its waf configuration,
the iOS version it is built for and the RENDERER switch of package-ipa.sh.

patch_d3d9metal_profile.py turns the pinned tree into the profile: shaderapidx9 keeps its
Windows Direct3D 9 path and talks to libd3d9metal (mtld3d) instead of ToGL. These tests run
the transformation on temporary copies of the pristine bytes of the pinned commit, so a
change that breaks an anchor, that drops the ToGL build or that lets --d3d9metal reach the
build without its iOS version fails here and not after a macOS runner has spent its time.

The order of the configuration is the point of the xcompile tests. xcompile's configure()
runs while conf.load('xcompile') does, in configure() of the root wscript; define_platform()
runs after that load. The minimum iOS version of the profile therefore reads
conf.env.D3D9METAL, which configure() sets from --d3d9metal first; a --d3d9metal that has not
arrived there stops the configuration. The tests call the patched iOS class against the
ConfigSet of the waf binary the pinned commit ships, decoded from the archive it embeds.

These tests pass instead of skipping only when the checkout of the pinned upstream is there
(``CSSOURCE_REQUIRE_UPSTREAM=1``): without it that is an error, not a skip.
"""

from __future__ import annotations

import bz2
import contextlib
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import types
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

import patch_d3d9metal_profile
import patch_ios_angle_bundle_load
# The way the behavioural tests of this suite reach bash: natively, or through WSL on Windows.
from test_simulator_runtime_script import TEMP_ROOT, BashRunner

HERE = Path(__file__).resolve().parent
PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

MODULE = patch_d3d9metal_profile.MODULE_TARGET
WSCRIPT = "wscript"
XCOMPILE = "scripts/waifulib/xcompile.py"
PACKAGE = "scripts/ios/package-ipa.sh"
PLIST = "launcher_main/ios/Info.plist"
WAF = "waf"
SDLMGR = "appframework/sdlmgr.cpp"
MESHDX8 = "materialsystem/shaderapidx9/meshdx8.cpp"
GETMODES = "engine/sys_getmodes.cpp"
WINDOWS_H = "win32/windows.h"
SHADERAPI = "materialsystem/shaderapidx9/shaderapidx8.cpp"

PROFILE_VERSION = "-mios-version-min=16.0"
DEFAULT_VERSION = "-mios-version-min=12.0"
TOGL_TOKENS = ("libEGL", "libGLESv2", "ANGLE", "--togles", "--angle")
PROFILE_TOKENS = ("libd3d9metal", "--d3d9metal")
# The two replacements of package-ipa.sh that select nothing: the comment at the top of the
# script and the text of an error message. Both name the two builds and guard no command.
UNGUARDED = (
    b"# Builds the engine for iOS (device, arm64, togles+ANGLE) via",
    b'echo "error: missing $f -- run fetch-angle.sh',
)
# The lines of the pinned script that name the ANGLE frameworks and act only on what the bundle
# holds: the ID of an embedded framework, and the reference of a binary to one. The profile's
# bundle embeds no such framework and none of its binaries refers to one, so these do nothing
# for it without a test of RENDERER; they are kept as the pinned script has them. The entry is
# the line that opens the loop with what makes the loop skip: its first line alone names it.
PRESENCE_DRIVEN = (
    'for fw in SDL2 libEGL libGLESv2; do\n\tfw_bin="$APP_DIR/Frameworks/$fw.framework/$fw"\n\t[ -f "$fw_bin" ] || continue\n',
    'for fw in SDL2 libEGL libGLESv2; do\n\t\told_ref="$(otool -L "$bin"',
)
# What the three restructured lines of the pinned script keep for the ToGL build.
RESTRUCTURED = {
    b'for f in "$FRAMEWORKS_DIR/SDL2.framework/SDL2" "$FRAMEWORKS_DIR/libEGL.framework/libEGL"'
    b' "$FRAMEWORKS_DIR/libGLESv2.framework/libGLESv2" "$ROOT_DIR/lib/darwin/aarch64/libz.a"; do\n': (
        b'REQUIRED_FILES=( "$FRAMEWORKS_DIR/SDL2.framework/SDL2" "$ROOT_DIR/lib/darwin/aarch64/libz.a" )\n',
        b'\tREQUIRED_FILES+=( "$FRAMEWORKS_DIR/libEGL.framework/libEGL" "$FRAMEWORKS_DIR/libGLESv2.framework/libGLESv2" )\n',
    ),
    b"\t--ios --togles --angle \\\n": (b'\tRENDERER_FLAGS="--togles --angle"\n', b"\t--ios $RENDERER_FLAGS \\\n"),
    b'echo "error: missing $f -- run fetch-angle.sh and build-deps.sh first" >&2\n': (),
}


def kind(path: str) -> str:
    """The language of an edited file: what its comments and its guards look like."""
    return "wscript" if Path(path).name == "wscript" else path.rsplit(".", 1)[-1]


BUILD_LIBRARY = HERE / "build_d3d9metal.sh"
# Where the profile links the library: the default of --d3d9metal-lib in the patched wscript, the
# file package-ipa.sh requires, and what build_d3d9metal.sh writes.
LIBRARY = "lib/darwin/aarch64/libd3d9metal.a"

FAKE_UNAME = r"""#!/usr/bin/env bash
echo "${FAKE_UNAME:-Darwin}"
"""

# Stand-ins for the tools build_d3d9metal.sh calls. Each answers the one call the script makes
# and nothing else, so a script that asks for something else fails the test.
FAKE_TOOLS = {
    "xcrun": r"""#!/usr/bin/env bash
case "$*" in
    "--sdk iphoneos --show-sdk-path") echo "/fake/iPhoneOS.sdk" ;;
    "lipo -archs "*) echo "${FAKE_ARCHS:-arm64}" ;;
    *) echo "fake xcrun: unexpected arguments: $*" >&2; exit 99 ;;
esac
""",
    "rustc": r"""#!/usr/bin/env bash
[ "$*" = "+stable --version" ] || { echo "fake rustc: unexpected arguments: $*" >&2; exit 99; }
echo "rustc 1.99.0 (fake)"
""",
    "rustup": r"""#!/usr/bin/env bash
[ "$*" = "target list --installed --toolchain stable" ] || { echo "fake rustup: unexpected arguments: $*" >&2; exit 99; }
echo "aarch64-apple-darwin"
echo "x86_64-apple-darwin"
[ "${FAKE_TARGET_INSTALLED:-1}" = 1 ] && echo "aarch64-apple-ios"
exit 0
""",
    "git": r"""#!/usr/bin/env bash
case "$*" in
    "-C "*" rev-parse HEAD") echo "${FAKE_HEAD:?}" ;;
    "-C "*" status --porcelain --untracked-files=no") [ -z "${FAKE_DIRTY:-}" ] || echo " M Makefile" ;;
    *) echo "fake git: unexpected arguments: $*" >&2; exit 99 ;;
esac
""",
    "make": r"""#!/usr/bin/env bash
# Records the call and writes the archive that native-ios would build, unless told not to.
echo "$*" >> "$FAKE_MAKE_LOG"
[ "$1" = -C ] && [ "$3" = native-ios ] && [ "$4" = "PROD=${4#PROD=}" ] || { echo "fake make: unexpected arguments: $*" >&2; exit 99; }
[ "${FAKE_MAKE_PRODUCES:-1}" = 1 ] || exit 0
profile=release
[ "${4#PROD=}" = 1 ] && profile=production
mkdir -p "$2/native/target/aarch64-apple-ios/$profile"
echo "fake archive" > "$2/native/target/aarch64-apple-ios/$profile/libd3d9metal.a"
""",
    "shasum": r"""#!/usr/bin/env bash
[ "$1" = -a ] && [ "$2" = 256 ] && [ $# = 3 ] || { echo "fake shasum: unexpected arguments: $*" >&2; exit 99; }
echo "0000000000000000000000000000000000000000000000000000000000000000  $3"
""",
}

WRAPPER = r"""#!/usr/bin/env bash
# Runs build_d3d9metal.sh with the stand-ins of the tools on PATH and what the start decides.
export PATH="@WORK@/bin:$PATH"
chmod +x "@WORK@"/bin/* 2>/dev/null || true
export FAKE_MAKE_LOG="@AREA@/make.log"
export FAKE_HEAD="@HEAD@" FAKE_DIRTY="@DIRTY@" FAKE_TARGET_INSTALLED="@TARGET@" FAKE_MAKE_PRODUCES="@PRODUCES@" FAKE_UNAME="@UNAME@"
export PROD="@PROD@"
bash "@SCRIPT@" @ARGS@
"""

COMPOSITION = HERE / "check_d3d9metal_composition.py"
PROFILE_CHECK = HERE / "check_d3d9metal_profile.py"
# Two of the six symbolic links of the export of the pinned commit, both under thirdparty/: one
# names a directory, the other a file. The small tree of the tests holds these two.
DIR_LINK = "thirdparty/SDL-src/android-project-ant/src"
DIR_TARGET = "../android-project/app/src/main/java"
BEHIND = "thirdparty/SDL-src/android-project/app/src/main/java/org/libsdl/app"
FILE_LINK = "thirdparty/protobuf-2.6.1/lib/libprotobuf.so"
FILE_TARGET = "libprotobuf.so.9.0.1"
LINK_CONSTANTS = {"dir_link": DIR_LINK, "dir_target": DIR_TARGET, "behind": BEHIND, "file_link": FILE_LINK,
                  "file_target": FILE_TARGET}
LINKS = {DIR_LINK: DIR_TARGET, FILE_LINK: FILE_TARGET, "dangling": "missing-target"}

# What runs under bash with python3: copy() and differing() of check_d3d9metal_composition.py
# and the tree a pass of check_d3d9metal_profile.py compiles, on that small tree. Every scenario
# is one copy of the tree with one change; the answer is what differing() names.
LINK_DRIVER = r'''#!/usr/bin/env python3
import contextlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

TOOLS, AREA = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(TOOLS))
import check_d3d9metal_composition as composition
import check_d3d9metal_profile as check

C = @CONSTANTS@
source = AREA / "source"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


write(source / "appframework/sdlmgr.cpp", "// the window\n")
for name in ("HIDDevice.java", "SDLActivity.java"):
    write(source / C["behind"] / name, "// " + name + "\n")
library = "thirdparty/protobuf-2.6.1/lib"
write(source / library / C["file_target"], "ELF\n")
(source / C["dir_link"]).parent.mkdir(parents=True)
os.symlink(C["dir_target"], source / C["dir_link"])
os.symlink(C["file_target"], source / C["file_link"])
os.symlink("missing-target", source / "dangling")
(source / "empty-dir").mkdir()

result = {"links": composition.links(source)}


def tree(name, change=None):
    """A copy of the source tree, by copy(), with the one change of a scenario if there is one."""
    target = AREA / name
    composition.copy(source, target)
    if change:
        change(target)
    return target


def faithful(target):
    pass


def drop(path):
    """What a copy left at the path of a link: the link, or the file or directory a copy that
    followed it put there."""
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def retarget(target):
    # The link to the directory names another directory.
    drop(target / C["dir_link"])
    os.symlink("../android-project", target / C["dir_link"])


def unmask(target):
    # What a copy that follows the links makes of the link to the directory: a directory with
    # the files it names.
    drop(target / C["dir_link"])
    shutil.copytree(target / C["behind"], target / C["dir_link"])


def materialize(target):
    # What such a copy makes of the link to the file: a file with the bytes it names.
    drop(target / C["file_link"])
    shutil.copyfile(target / library / C["file_target"], target / C["file_link"])


def edit(target):
    write(target / "appframework/sdlmgr.cpp", "// edited\n")


def remove(target):
    (target / C["behind"] / "HIDDevice.java").unlink()


def remove_empty_directory(target):
    (target / "empty-dir").rmdir()


result["links_of_a_copy"] = composition.links(tree("links"))
for change in (faithful, retarget, unmask, materialize, edit, remove, remove_empty_directory):
    result[change.__name__] = composition.differing(source, tree(change.__name__, change))

# Both tools depend on this copy path. An existing output is never replaced.
existing = AREA / "existing"
write(existing / "sentinel", "keep\n")
try:
    composition.copy(source, existing)
except FileExistsError:
    result["existing"] = (existing / "sentinel").read_text(encoding="utf-8")

# The tree a pass of the compile check compiles: --source-tree has it copied, then the profile
# patch refuses this tree, which is not the pinned one, and the pass ends as not compiled. With
# --work its tree stays where the driver can read it.
work = AREA / "check"
with contextlib.redirect_stdout(io.StringIO()):
    status = check.main(["--source-tree", str(source), "--work", str(work), "--compiler", "true", "--pass", "linux"])
kept = work / "linux"
result["check"] = {
    "status": status,
    "links": composition.links(kept),
    "dir_link_is_a_directory": (kept / C["dir_link"]).is_dir() and not (kept / C["dir_link"]).is_symlink(),
    "file_link_is_a_file": (kept / C["file_link"]).is_file() and not (kept / C["file_link"]).is_symlink(),
}
print(json.dumps(result, indent=1))
'''

LINK_WRAPPER = r"""#!/usr/bin/env bash
# Runs the driver with python3 where bash is, on a directory of that system's temporary
# directory: the symbolic links are made there.
command -v python3 >/dev/null || { echo "python3 is not available to bash" >&2; exit 97; }
area="$(mktemp -d "${TMPDIR:-/tmp}/cssource-d3d9metal-links.XXXXXX")" || exit 98
trap 'rm -rf "$area"' EXIT
python3 "@DRIVER@" "@TOOLS@" "$area"
"""


@dataclass
class Start:
    """One run of build_d3d9metal.sh: what the checkout and the host look like, and what make leaves."""

    name: str
    head: str = patch_d3d9metal_profile.MTLD3D_COMMIT  # what git reports for the checkout
    dirty: str = ""  # what git status reports; anything but empty is a local change
    target: str = "1"  # the iOS Rust target is installed for the stable toolchain
    produces: str = "1"  # make leaves the archive behind
    prod: str = "0"  # PROD: 1 selects the production profile
    uname: str = "Darwin"  # the host
    engine: str = "profile"  # "profile": with the profile applied; "unpatched": without it
    arguments: bool = True  # the script is given its two directories


def pinned(*arguments: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(UPSTREAM), *arguments],
        check=True,
        capture_output=True,
    ).stdout


def touched() -> set[str]:
    """Every file of the pinned tree the transformation writes into."""
    return {path for path, _, _, _ in patch_d3d9metal_profile.SIMPLE_EDITS} | {SHADERAPI}


def code_without_comments(replacement: bytes, path: str) -> bytes:
    """The replacement with its comments gone: // and /* */ in C++, the # lines of the build scripts."""
    text = replacement.decode("utf-8")
    if path.rsplit(".", 1)[-1] in ("cpp", "h", "mm"):
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        text = re.sub(r"//[^\n]*", "", text)
    else:
        text = "\n".join(line for line in text.split("\n") if not line.lstrip().startswith("#"))
    return text.encode("utf-8")


def mentions(line: str, tokens: tuple[str, ...]) -> bool:
    """A line of a shell script that is neither blank nor a comment and names one of the tokens."""
    stripped = line.strip()
    return bool(stripped) and not stripped.startswith("#") and any(token in line for token in tokens)


def render_guards(script: bytes) -> dict[int, tuple[bool, bool]]:
    """For every line of package-ipa.sh: does it run for RENDERER=d3d9metal only, for the ToGL
    renderer only.

    The script opens its blocks with ``if ...; then`` and closes them with ``fi`` at the
    indentation of their ``if``. The tests of RENDERER are ``[ "$RENDERER" = d3d9metal ]`` and
    ``[ "$RENDERER" != d3d9metal ]``; an ``else`` takes the other renderer.
    """
    # A frame: the indentation of its if, whether its if-branch is the one for d3d9metal (None
    # when the condition does not test RENDERER), and whether the lines at hand are that branch.
    frames: list[list] = []
    result: dict[int, tuple[bool, bool]] = {}
    for number, line in enumerate(script.decode("utf-8").split("\n"), 1):
        body = line.strip()
        indent = len(line) - len(line.lstrip("\t "))
        if "RENDERER" not in body:
            renderer_test = None
        elif re.search(r"!=\s*d3d9metal", body):
            renderer_test = False
        elif re.search(r"==?\s*d3d9metal", body):
            renderer_test = True
        else:
            renderer_test = None
        if body.startswith("fi"):
            while frames and frames[-1][0] >= indent:
                frames.pop()
        elif re.match(r"if .*; then$", body):
            while frames and frames[-1][0] >= indent:
                frames.pop()
            frames.append([indent, renderer_test, True])
        elif body == "else" and frames:
            frames[-1][2] = False
        elif re.match(r"elif .*; then$", body) and frames:
            frames[-1][1] = renderer_test
            frames[-1][2] = True
        result[number] = (
            any(test is True and taken or test is False and not taken for _, test, taken in frames),
            any(test is False and taken or test is True and not taken for _, test, taken in frames),
        )
    return result


class PinnedTreeCase(unittest.TestCase):
    """A class-level temporary tree with the pristine bytes of the files the transformation edits."""

    @classmethod
    def setUpClass(cls) -> None:
        if not (UPSTREAM / ".git").exists():
            if REQUIRE_UPSTREAM:
                raise RuntimeError(f"pinned upstream checkout is required: {UPSTREAM}")
            raise unittest.SkipTest(f"pinned upstream checkout is not available: {UPSTREAM}")
        head = pinned("rev-parse", "HEAD").decode().strip()
        if head != PINNED_UPSTREAM:
            raise RuntimeError(f"upstream checkout is at {head}, expected {PINNED_UPSTREAM}")
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        cls.before = {name: cls.export(name) for name in sorted(touched())}

    @staticmethod
    def pristine(name: str) -> bytes:
        return pinned("show", f"HEAD:{name}")

    @classmethod
    def export(cls, name: str) -> bytes:
        target = cls.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        data = cls.pristine(name)
        target.write_bytes(data)
        return data


class PatchedTreeCase(PinnedTreeCase):
    """The same tree with the transformation applied once."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.changed = patch_d3d9metal_profile.patch_tree(cls.root)
        cls.after = {name: (cls.root / name).read_bytes() for name in cls.before}


class TransformationTest(PatchedTreeCase):
    def test_ios_entity_handle_keeps_slot_and_serial_separate(self) -> None:
        path = "public/basehandle.h"
        header = self.after[path].decode()
        constants = pinned("show", "HEAD:public/const.h").decode(errors="replace")
        defines = "\n".join(re.findall(
            r"(?m)^#define\s+(?:MAX_EDICT_BITS|NUM_ENT_ENTRY_BITS|NUM_ENT_ENTRIES|INVALID_EHANDLE_INDEX|NUM_SERIAL_NUM_BITS|NUM_SERIAL_NUM_SHIFT_BITS|ENT_ENTRY_MASK)\b[^\n]*",
            constants,
        ))
        methods = "\n".join(re.search(pattern + r"[^{}]*\{[^{}]*\}", header)[0] for pattern in (
            r"inline void CBaseHandle::Init\(", r"inline int CBaseHandle::GetEntryIndex\(",
            r"inline int CBaseHandle::GetSerialNumber\(", r"inline int CBaseHandle::ToInt\(",
            r"inline bool CBaseHandle::IsValid\(",
        ))
        entity_list = self.after["game/shared/entitylist_base.cpp"].decode()
        remove = re.search(r"void CBaseEntityList::RemoveEntity\([^{}]*\{[^{}]*\}", entity_list)[0]
        props = self.after["engine/staticpropmgr.cpp"].decode(errors="replace")
        marker = re.search(r"enum\s*\{[^{}]*STATICPROP_EHANDLE_MASK\s*=[^{}]*\};", props)[0]
        prop_encode = re.search(r"m_EntHandle = CBaseHandle\( static_cast<uintp>\( STATICPROP_EHANDLE_MASK \| index \) \);", props)[0]
        prop_decode = re.search(r"return pHandleEntity->GetRefEHandle\(\).ToInt\(\) & ~STATICPROP_EHANDLE_MASK;", props)[0]
        prop_type = re.search(r"return \( handle.ToInt\(\) & ~ENT_ENTRY_MASK \) == STATICPROP_EHANDLE_MASK;", props)[0]
        runner = BashRunner.discover()
        if runner is None:
            self.skipTest("a POSIX shell and C++ compiler are required")
        TEMP_ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as directory:
            root = Path(directory)
            (root / "test.cpp").write_text(r'''
#include <cassert>
#include <cstdint>
using uintp = uintptr_t;
#define Assert assert
''' + defines + r'''
struct CBaseHandle {
    uintp m_Index = INVALID_EHANDLE_INDEX;
    CBaseHandle() = default;
    explicit CBaseHandle(uintp value) : m_Index(value) {}
    void Init(int entry, int serial);
    int GetEntryIndex() const;
    int GetSerialNumber() const;
    int ToInt() const;
    bool IsValid() const;
};
''' + methods + r'''
struct CBaseEntityList {
    int removedSlot = -1;
    void RemoveEntity(CBaseHandle handle);
    void RemoveEntityAtSlot(int slot) { assert(slot >= 0 && slot < NUM_ENT_ENTRIES); removedSlot = slot; }
};
''' + remove + "\n" + marker + r'''
struct Prop { CBaseHandle m_EntHandle; const CBaseHandle &GetRefEHandle() const { return m_EntHandle; } };
static CBaseHandle MakeProp(int index) {
    CBaseHandle m_EntHandle;
''' + prop_encode + r'''
    return m_EntHandle;
}
static int GetPropIndex(const Prop *pHandleEntity) {
''' + prop_decode + r'''
}
static bool IsProp(CBaseHandle handle) {
''' + prop_type + r'''
}
int main()
{
    CBaseHandle handle;
    CBaseEntityList entities;
    assert(!handle.IsValid() && handle.GetEntryIndex() == ENT_ENTRY_MASK && !IsProp(handle));
    entities.RemoveEntity(handle);
    assert(entities.removedSlot == -1);
    // The captured slot 57385 includes the lowest three bits of the serial.
    handle.Init(41, 7);
    assert(handle.ToInt() == 57385);
    assert(handle.GetEntryIndex() == 41 && handle.GetSerialNumber() == 7);
    entities.RemoveEntity(handle);
    assert(entities.removedSlot == 41);
    entities.RemoveEntity(CBaseHandle());
    assert(entities.removedSlot == 41);
    const int entries[] = {0, 1, 41, 2047, 2049, NUM_ENT_ENTRIES - 1};
    for (int entry : entries)
        for (int serial = 0; serial < (1 << NUM_SERIAL_NUM_BITS); ++serial) {
            handle.Init(entry, serial);
            assert(handle.IsValid() && handle.GetEntryIndex() == entry);
            assert(handle.GetSerialNumber() == serial && !IsProp(handle));
        }
    const int propIndices[] = {0, NUM_ENT_ENTRIES - 1, NUM_ENT_ENTRIES, 10000, ENT_ENTRY_MASK};
    for (int index : propIndices) {
        Prop prop = {MakeProp(index)};
        assert(IsProp(prop.m_EntHandle) && GetPropIndex(&prop) == index);
        assert(prop.m_EntHandle.ToInt() == (STATICPROP_EHANDLE_MASK | index));
    }
}
''', encoding="utf-8")
            script = root / "run.sh"
            script.write_text(f"set -eu\ncd {shlex.quote(runner.path(root))}\n"
                              '"${CXX:-c++}" -std=c++11 -DIOS=1 -DD3D9METAL=1 test.cpp -o test-handle\n'
                              './test-handle\n', encoding="utf-8", newline="\n")
            result = runner.run(script, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_ios_vcs_combo_indices_match_the_depot_layout(self) -> None:
        source = self.after["materialsystem/shaderapidx9/vertexshaderdx8.cpp"].decode(errors="replace")
        helpers = source.split("enum CSSourceComboLayout", 1)[1].split("#endif", 1)[0]
        runner = BashRunner.discover()
        if runner is None:
            self.skipTest("a POSIX shell and C++ compiler are required")
        TEMP_ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as directory:
            root = Path(directory)
            (root / "test.cpp").write_text(r'''
#include <cassert>
#include <cstdint>
#include <initializer_list>
#include <strings.h>
using uint32 = uint32_t;
#define Q_stricmp strcasecmp
struct ShaderHeader_t { int m_nVersion, m_nDynamicCombos; int32_t m_nTotalCombos; };
enum CSSourceComboLayout''' + helpers + r'''
int main()
{
    const char *vs = "vertexlit_and_unlit_generic_vs20";
    const char *ps = "vertexlit_and_unlit_generic_ps20b";
    const auto vertex = CSSourceFindComboLayout(vs, {6, 384, 589824});
    const auto pixel = CSSourceFindComboLayout(ps, {6, 72, static_cast<int32_t>(2264924160u)});
    assert(vertex == CSSOURCE_COMBOS_VS20_384 && pixel == CSSOURCE_COMBOS_PS2B_72);
    assert(CSSourceStaticCombo(vertex, 192 + 24576, 384) == 129);
    assert(CSSourceStaticCombo(pixel, 384, 72) == 64);
    assert(CSSourceDynamicCombo(vertex, 0, 0) == 0);
    assert(CSSourceDynamicCombo(vertex, 8 + 16 + 64 + 4, 0) == 16 + 32 + 128 + 4);
    assert(CSSourceDynamicCombo(pixel, 3, 1) == 10);
    assert(CSSourceFindComboLayout(vs, {6, 192, 98304}) == CSSOURCE_COMBOS_NATIVE);
    assert(CSSourceFindComboLayout(ps, {6, 6, 188743680}) == CSSOURCE_COMBOS_NATIVE);
    assert(CSSourceFindComboLayout(ps, {5, 72, static_cast<int32_t>(2264924160u)}) == CSSOURCE_COMBOS_NATIVE);
    assert(CSSourceFindComboLayout("other_shader", {6, 384, 589824}) == CSSOURCE_COMBOS_NATIVE);
    assert(CSSourceStaticCombo(CSSOURCE_COMBOS_NATIVE, 384, 6) == 64);
    assert(CSSourceDynamicCombo(CSSOURCE_COMBOS_NATIVE, 3, 1) == 3);
    assert(CSSourceFindComboLayout("vertexlit_and_unlit_generic_vs30", {6, 256, 393216}) == CSSOURCE_COMBOS_VS30_256);
    assert(CSSourceFindComboLayout("vertexlit_and_unlit_generic_ps30", {6, 72, 1132462080}) == CSSOURCE_COMBOS_PS30_72);
    const auto water = CSSourceFindComboLayout("water_ps20b", {6, 6, 768});
    const auto cheapWater = CSSourceFindComboLayout("watercheap_ps20b", {6, 6, 576});
    assert(water == CSSOURCE_COMBOS_WATER_PS2B_6);
    assert(cheapWater == CSSOURCE_COMBOS_WATER_CHEAP_PS2B_6);
    // REFRACT + ABOVEWATER with no REFLECT, and the blended cheap-water path.
    assert(CSSourceStaticCombo(water, 192, 6) == 48);
    assert(CSSourceStaticCombo(cheapWater, 112, 6) == 28);
    const int waterIds[] = {0, 1, 3, 4};
    for (int i = 0; i < 4; ++i) {
        assert(CSSourceDynamicCombo(water, i, 0) == waterIds[i]);
        assert(CSSourceDynamicCombo(cheapWater, i, 0) == i);
    }
    assert(CSSourceFindComboLayout("water_ps20b", {6, 4, 512}) == CSSOURCE_COMBOS_NATIVE);
    assert(CSSourceFindComboLayout("watercheap_ps20", {6, 4, 192}) == CSSOURCE_COMBOS_NATIVE);
    const char *lightmapped = "lightmappedgeneric_ps20b";
    const auto world = CSSourceFindComboLayout(lightmapped, {6, 288, static_cast<int32_t>(2717908992u)});
    assert(world == CSSOURCE_COMBOS_LIGHTMAPPED_PS2B_288);
    // The two misses in the iPhone log. Dividing by the file's stride gave 514 and 523.
    assert(CSSourceStaticCombo(world, 148224, 288) == 1544);
    assert(CSSourceStaticCombo(world, 150720, 288) == 1570);
    // Preserve fast-path flags, water fog, preview, and depth-to-alpha independently.
    assert(CSSourceDynamicCombo(world, 2, 1) == 2);
    assert(CSSourceDynamicCombo(world, 4 + 8 + 2 * 16 + 48, 0) == 4 + 8 + 2 * 24 + 72);
    assert(CSSourceDynamicCombo(world, 95, 1) == 135);
    assert(CSSourceFindComboLayout(lightmapped, {6, 96, 905969664}) == CSSOURCE_COMBOS_NATIVE);
    assert(CSSourceFindComboLayout("lightmappedgeneric_ps20", {6, 288, static_cast<int32_t>(2717908992u)}) == CSSOURCE_COMBOS_NATIVE);
    for (const char *bump : {"vertexlit_and_unlit_generic_bump_ps20b", "vertexlit_and_unlit_generic_bump_ps30"})
    {
        const auto layout = CSSourceFindComboLayout(bump, {6, 60, 1290240});
        assert(layout == CSSOURCE_COMBOS_BUMP_PS_60);
        assert(CSSourceStaticCombo(layout, 480, 60) == 24);
        assert(CSSourceDynamicCombo(layout, 19, 1) == 58);
    }
}
''', encoding="utf-8")
            script = root / "run.sh"
            script.write_text(f"set -eu\ncd {shlex.quote(runner.path(root))}\n"
                              '"${CXX:-c++}" -std=c++11 test.cpp -o test-combo\n'
                              './test-combo\n', encoding="utf-8", newline="\n")
            result = runner.run(script, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_ios_bc_fallback_decodes_color_alpha_and_small_mips(self) -> None:
        color = self.after["bitmap/colorconversion.cpp"].decode()
        decoder = color[color.index("#pragma pack(1)"):color.index(
            "template <class CDestPixel> \nstatic void ConvertFromDXT5IgnoreAlpha"
        )]
        texture = self.after["materialsystem/ctexture.cpp"]
        compute = texture.split(b"ImageFormat CTexture::ComputeActualFormat(", 1)[1].split(b"\n}", 1)[0]
        self.assertLess(compute.index(b"SupportsCompressedTextures()"), compute.index(b"case IMAGE_FORMAT_DXT5:"))
        self.assertIn(b"return g_pShaderAPI->GetNearestSupportedFormat( IMAGE_FORMAT_BGRA8888 );", compute)
        runner = BashRunner.discover()
        if runner is None:
            self.skipTest("a POSIX shell and C++ compiler are required")
        TEMP_ROOT.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as directory:
            root = Path(directory)
            (root / "test.cpp").write_text(r'''
#include <alloca.h>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstring>
using uint8 = uint8_t;
using BYTE = uint8_t;
using WORD = uint16_t;
using DWORD = uint32_t;
struct BGRA8888_t { uint8 b, g, r, a; };
struct BGR565_t { WORD b : 5, g : 6, r : 5; };
struct RGBA8888_t { uint8 r, g, b, a; };
struct RGB888_t { uint8 r, g, b; };
struct BGR888_t { uint8 b, g, r; };
struct BGRA5551_t { WORD value; };
struct BGRA4444_t { WORD value; };
static WORD LittleShort( WORD value ) { return value; }
#define Assert assert
#define _alloca alloca
''' + decoder + r'''
int main()
{
    // Blue then red in ascending RGB565 order, with color index 3 everywhere.
    const uint8 bc2[] = {0xf0, 0x21, 0xf0, 0x21, 0xf0, 0x21, 0xf0, 0x21,
                         0x1f, 0, 0, 0xf8, 0xff, 0xff, 0xff, 0xff};
    BGRA8888_t out[16] = {};
    ConvertFromDXT5<BGRA8888_t, true>(bc2, out, 4, 4);
    for (int i = 0; i < 16; ++i) {
        const int expectedAlpha[] = {0, 255, 17, 34};
        assert(out[i].r == 170 && out[i].b == 85 && out[i].g == 0);
        assert(out[i].a == expectedAlpha[i % 4]);
    }
    const uint8 bc3[] = {128, 32, 0, 0, 0, 0, 0, 0,
                         0x1f, 0, 0, 0xf8, 0xff, 0xff, 0xff, 0xff};
    BGRA8888_t small[2] = {{}, {1, 2, 3, 4}};
    ConvertFromDXT5(bc3, small, 1, 1);
    assert(small[0].r == 170 && small[0].b == 85 && small[0].a == 128);
    assert(small[1].r == 3 && small[1].a == 4);
    ConvertFromDXT1(bc2 + 8, out, 4, 4);
    assert(out[0].a == 0 && out[15].a == 0);
}
''', encoding="utf-8")
            script = root / "run.sh"
            script.write_text(f"set -eu\ncd {shlex.quote(runner.path(root))}\n"
                              '"${CXX:-c++}" -std=c++11 -DIOS=1 -DD3D9METAL=1 test.cpp -o test-bc\n'
                              './test-bc\n', encoding="utf-8", newline="\n")
            result = runner.run(script, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_pinned_tree_has_no_module_and_names_every_anchor_once(self) -> None:
        self.assertEqual(pinned("ls-tree", "HEAD", MODULE), b"")
        for path, original, _, marker in patch_d3d9metal_profile.SIMPLE_EDITS:
            with self.subTest(path=path, anchor=original[:48]):
                self.assertEqual(self.before[path].count(original), 1)
                self.assertNotIn(marker, self.before[path])

    def test_every_edit_is_behind_the_flag(self) -> None:
        # A build without --d3d9metal compiles what it compiled before: every replacement names
        # its guard in code, not in a comment alone. C++ is guarded by D3D9METAL (the one block
        # that is ToGL's by DX_TO_GL_ABSTRACTION, its own macro); the wscript files by the flag in
        # the environment; xcompile.py by the method that reads it; package-ipa.sh by RENDERER.
        guards = {"cpp": (b"D3D9METAL",), "h": (b"D3D9METAL",), "mm": (b"D3D9METAL",),
                  "wscript": (b"D3D9METAL",), "py": (b"version_min()",), "sh": (b"RENDERER",)}
        seen_unguarded = 0
        for path, original, replacement, _ in patch_d3d9metal_profile.SIMPLE_EDITS:
            if any(original.startswith(prefix) for prefix in UNGUARDED):
                seen_unguarded += 1
                continue
            code = code_without_comments(replacement, path)
            if path == SDLMGR and b"#if defined( DX_TO_GL_ABSTRACTION )" in code:
                continue
            with self.subTest(path=path, block=replacement[:48]):
                self.assertTrue(any(guard in code for guard in guards[kind(path)]), code)
        self.assertEqual(seen_unguarded, len(UNGUARDED))

    def test_the_first_run_rewrites_every_edited_file_and_the_second_none(self) -> None:
        self.assertTrue(self.changed)
        for name, data in self.after.items():
            self.assertNotEqual(data, self.before[name], name)
        self.assertFalse(patch_d3d9metal_profile.patch_tree(self.root))
        for name, data in self.after.items():
            self.assertEqual((self.root / name).read_bytes(), data, name)

    def test_stdshader_uses_only_the_profile_include_paths(self) -> None:
        import check_d3d9metal_profile as checker

        for enabled in (False, True):
            values = checker.profile_values(self.root)
            values["D3D9METAL"] = enabled
            target = checker.units_of(self.root, "stdshader_dx9", values)
            self.assertIn("cloak_dx9_helper.cpp", target["units"])
            self.assertEqual("D3D9METAL_API" in target["use"], enabled)
            self.assertNotIn("D3D9METAL", target["use"])

    def test_d3d9metal_uses_the_apple_memory_query_and_preserves_clamping(self) -> None:
        path = "materialsystem/shaderapidx9/shaderdevicedx8.cpp"
        function = self.after[path].split(b"int CShaderDeviceMgrDx8::GetVidMemBytes(", 1)[1].split(b"\n}", 1)[0]
        self.assertIn(b"#if defined( D3D9METAL )\n\tuint64 nBytes = D3D9Metal_GetRecommendedWorkingSetSize();", function)
        self.assertIn(b"#else\n\tuint64 nBytes = ::GetVidMemBytes();", function)
        self.assertIn(b"if ( nBytes > INT_MAX )", function)
        self.assertIn(b"device.recommendedMaxWorkingSetSize", (self.root / MODULE / "d3d9metal_apple.mm").read_bytes())
        device = self.after[path]
        self.assertLess(device.index(b"InvokeCreateDevice( pHWnd, nAdapter, deviceCreationFlags )"),
                        device.index(b"D3D9Metal_CommitWindowLayer();"))
        self.assertLess(device.index(b"D3D9Metal_CommitWindowLayer();"), device.index(b"DetectQuerySupport( pD3DDevice );"))
        apple = (self.root / MODULE / "d3d9metal_apple.mm").read_bytes().split(b"void D3D9Metal_CommitWindowLayer", 1)[1]
        self.assertIn(b"if ( [NSThread isMainThread] )", apple)
        self.assertIn(b"[CATransaction flush];", apple)
        srgb = device.split(b"// VTFs use BGRA8 on iPhones without BC.", 1)[1].split(b"#endif", 1)[0]
        profile, legacy = srgb.split(b"#else", 1)
        self.assertIn(b"D3DUSAGE_QUERY_SRGBREAD, D3DRTYPE_TEXTURE, D3DFMT_A8R8G8B8", profile)
        self.assertNotIn(b"D3DFMT_DXT1", profile)
        self.assertIn(b"D3DFMT_DXT1", legacy)
        present = device.split(b"void CShaderDeviceDx8::Present()", 1)[1].split(b"\n}", 1)[0]
        self.assertLess(present.index(b"D3D9Metal_TraceBackBuffer( Dx9Device(), attempt,"),
                        present.index(b"hr = Dx9Device()->Present("))
        self.assertIn(b"presentRequested && D3D9Metal_IsReadbackAttempt( attempt )", present)

    def test_gameui_trace_reads_viewport_and_panel_before_paint(self) -> None:
        source = self.after["engine/vgui_baseui_interface.cpp"]
        paint = source.split(b"void CEngineVGui::Paint( PaintMode_t mode )", 1)[1]
        viewport = paint.index(b"pRenderContext->GetViewport( x, y, w, h );")
        trace = paint.index(b"CSSOURCE_PAINT frame=")
        traverse = paint.index(b"vgui::surface()->PaintTraverseEx(pVPanel, true );")
        self.assertLess(viewport, trace)
        self.assertLess(trace, traverse)
        self.assertIn(b"paint <= 8 || paint == 120 || paint == 360", paint[:traverse])
        surface = self.after["vguimatsurface/MatSystemSurface.cpp"]
        end_paint = surface.split(b"m_flZPos = flOldZPos;", 1)[1].split(b"FinishDrawing();", 1)[0]
        red, green, blue = (end_paint.index(color) for color in (b" ), red );", b" ), green );", b" ), blue );"))
        self.assertIn(b'FindParm( "-cssource-metal-vgui-probe" )', surface[:surface.index(b'm_pShaderProbe.Init(')])
        self.assertIn(b"m_pShaderProbe.IsValid()", end_paint[:red])
        self.assertIn(b"SetStencilEnable( false );", end_paint[red:green])
        self.assertIn(b"LoadIdentity();", end_paint[green:blue])
        self.assertIn(b"InternalSetMaterial( m_pShaderProbe );", end_paint[green:blue])
        host = (self.root / MODULE / "host.cpp").read_bytes()
        self.assertIn(b"return attempt == 8 || attempt == 120 || attempt == 360;", host)
        self.assertLess(host.index(b"device->ColorFill( backBuffer"), host.index(b"device->GetRenderTargetData("))
        self.assertIn(b"colorProbe && desc.Width >= 248 && desc.Height >= 48", host)

    def test_vgui_shader_isolation_restores_device_state(self) -> None:
        host = (self.root / MODULE / "host.cpp").read_bytes()
        indexed, immediate = host.split(b"static HRESULT DrawImmediateProbe(", 1)
        self.assertLess(indexed.index(b"SetPixelShader( constant )"), indexed.index(b"DrawIndexedPrimitive("))
        self.assertLess(indexed.index(b"DrawIndexedPrimitive("), indexed.index(b"SetPixelShader( previous )"))
        self.assertLess(immediate.index(b"CreateStateBlock( D3DSBT_ALL"), immediate.index(b"SetFVF("))
        self.assertLess(immediate.index(b"DrawPrimitiveUP("), immediate.index(b"saved->Apply()"))
        self.assertLess(immediate.index(b"DrawImmediateProbe( device,"), immediate.index(b"GetRenderTargetData("))

    def test_base_vertex_is_updated_even_when_the_index_buffer_binding_is_cached(self) -> None:
        mesh = self.after[MESHDX8].split(b"void CMeshDX8::SetIndexStreamState(", 1)[1].split(b"\n}", 1)[0]
        profile = mesh.split(b"#if defined( D3D9METAL ) && defined( IOS )", 1)[1].split(b"#endif", 1)[0]
        self.assertIn(b"m_FirstIndex = firstVertexIdx;", profile)
        self.assertNotIn(b"SetIndices(", profile)
        self.assertLess(mesh.index(b"m_FirstIndex = firstVertexIdx;"), mesh.index(b"g_pLastIndexBuffer"))

    def test_the_module_is_installed_whole(self) -> None:
        for name, data in patch_d3d9metal_profile.module_files():
            with self.subTest(file=name):
                self.assertEqual((self.root / MODULE / name).read_bytes(), data)

    def test_the_engine_file_takes_its_win32_types_from_the_profile_module(self) -> None:
        patched = self.after[GETMODES].decode("utf-8")
        self.assertEqual(patched.count('#include "../materialsystem/shaderapidx9/d3d9metal/win32/windows.h"'), 1)
        self.assertIn("#elif defined( D3D9METAL )", patched)
        # The POSIX variant of the file declares LONG as signed long, 64 bits on LP64: not with the profile.
        self.assertEqual(self.before[GETMODES].count(b"#ifndef _WIN32\n\ntypedef unsigned char BYTE;"), 1)
        self.assertEqual(patched.count("#if !defined( _WIN32 ) && !defined( D3D9METAL )\n"), 1)
        self.assertNotIn("#ifndef _WIN32\n\ntypedef unsigned char BYTE;", patched)

    def apply_profile_edits(self, path: str, source: Path) -> None:
        """The edits the transformation makes to one file, on a copy of the pinned file."""
        for edited, original, replacement, marker in patch_d3d9metal_profile.SIMPLE_EDITS:
            if edited == path:
                patch_d3d9metal_profile.replace_once(source, original, replacement, marker)

    def test_the_window_manager_includes_egl_for_the_togl_build_only(self) -> None:
        patched = self.after[SDLMGR].decode("utf-8")
        self.assertEqual(patched.count('#include "EGL/'), self.before[SDLMGR].count(b'#include "EGL/'))
        # The #if IOS of the pinned file keeps its first two lines; what follows them is the profile's.
        head = "#if IOS\n#include <dlfcn.h>\n"
        self.assertEqual(self.before[SDLMGR].count(head.encode()), 1)
        self.assertEqual(patched.count(head), 1)
        profile = patched.index(head) + len(head)
        own = "#if defined( D3D9METAL )\n// D3D9METAL: the profile has no EGL"
        self.assertTrue(patched.startswith(own, profile), patched[profile : profile + 120])
        other = patched.index("#else\n", profile)
        self.assertNotIn("EGL/", patched[profile:other])
        for header in ("SDL_rect.h", "SDL_video.h", "SDL_syswm.h"):
            self.assertEqual(patched[profile:other].count(f'#include "{header}"\n'), 1)
        togl = '#include "EGL/egl.h"\n#include "EGL/eglext.h"\n#include "EGL/eglext_angle.h"\n#include "SDL2/SDL_rect.h"\n#include "SDL2/sdl_video.h"\n#include "SDL2/SDL_syswm.h"\n#endif\n'
        self.assertTrue(patched.startswith("#else\n" + togl + "#endif\n", other), patched[other : other + 80])

    def test_the_window_manager_edit_composes_with_the_angle_bundle_load_patch_in_either_order(self) -> None:
        # The renderer workflow applies ci/phase3-ios/patch_ios_angle_bundle_load.py to the same
        # file: behind <dlfcn.h>, inside the block the profile splits. Whichever is applied first,
        # the other has to find its anchors, and the file has to come out the same.
        work = Path(tempfile.mkdtemp(prefix="d3d9metal-compose-"))
        self.addCleanup(shutil.rmtree, work, ignore_errors=True)
        source = work / SDLMGR.rsplit("/", 1)[-1]
        steps = (lambda path: self.apply_profile_edits(SDLMGR, path), patch_ios_angle_bundle_load.patch_sdlmgr)
        head = b"#if IOS\n#include <dlfcn.h>\n#include <limits.h>\n#include <stdlib.h>\n#if defined( D3D9METAL )\n// D3D9METAL: the profile has no EGL"
        results = []
        for order in ("profile first", "ANGLE first"):
            with self.subTest(order=order):
                source.write_bytes(self.before[SDLMGR])
                for step in steps if order == "profile first" else steps[::-1]:
                    step(source)
                results.append(source.read_bytes())
                self.assertEqual(results[-1].count(b"IOS_OpenFrameworkLibrary("), 3)
                self.assertEqual(results[-1].count(head), 1)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0], results[1])

    def test_the_index_buffer_allocation_keeps_no_mac_os_9_trap_in_the_profile(self) -> None:
        before = self.before[MESHDX8].decode("utf-8")
        self.assertEqual(before.count("\n#ifdef APPLE\n\tDebugger();\n#endif\n"), 1)
        self.assertEqual(
            self.after[MESHDX8].decode("utf-8").count("\n#if defined( APPLE ) && !defined( D3D9METAL )\n"),
            1,
        )
        self.assertEqual(self.after[MESHDX8].count(b"\tDebugger();\n#endif"), 1)

    def test_the_dxabstract_blocks_are_retargeted_once(self) -> None:
        self.assertEqual(patch_d3d9metal_profile.count_dxabstract_sites(self.before[SHADERAPI]), (11, 0))
        self.assertEqual(patch_d3d9metal_profile.count_dxabstract_sites(self.after[SHADERAPI]), (0, 11))


class WafConfigurationOrderTest(PatchedTreeCase):
    """--d3d9metal is resolved into conf.env before the load that reaches xcompile."""

    def setUp(self) -> None:
        self.pristine_wscript = self.before[WSCRIPT].decode("utf-8")
        self.patched_wscript = self.after[WSCRIPT].decode("utf-8")

    def test_the_pinned_configure_loads_xcompile_before_define_platform(self) -> None:
        text = self.pristine_wscript
        self.assertLess(text.index("conf.load('subproject xcompile"), text.index("\tdefine_platform(conf)\n"))
        self.assertNotIn("D3D9METAL", text)

    def test_the_flag_is_in_the_environment_at_the_top_of_configure(self) -> None:
        text = self.patched_wscript
        assignment = "\tconf.env.D3D9METAL = conf.options.D3D9METAL\n"
        self.assertEqual(text.count(assignment), 1)
        at = text.index(assignment)
        self.assertLess(text.index("conf.load('fwgslib reconfigure compiler_optimizations')"), at)
        self.assertLess(at, text.index("conf.load('subproject xcompile"))
        self.assertLess(at, text.index("\tdefine_platform(conf)\n"))
        # No second place decides the flag: the environment holds what the command line said.
        self.assertEqual(len(re.findall(r"conf\.env\.D3D9METAL\s*=", text)), 1)

    def test_define_platform_stops_a_configuration_the_flag_cannot_hold(self) -> None:
        text = self.patched_wscript
        start = text.index("def define_platform(conf):\n")
        platform = text[start:text.index("\n\tarch32 = conf.run_test(", start)]
        self.assertIn("\tconf.env.GL = conf.options.GL and not conf.options.TESTS and not conf.options.DEDICATED"
                      " and not conf.options.D3D9METAL\n", platform)
        checks = platform[platform.index("\tif conf.options.D3D9METAL:\n"):]
        for condition in (
            "if conf.options.TOGLES or conf.options.ANGLE:",
            "if conf.env.DEST_OS != 'darwin':",
            "if conf.options.IOSSIM:",
            "if not conf.options.IOS:",
            "if conf.options.TESTS or conf.options.DEDICATED:",
        ):
            with self.subTest(condition=condition):
                self.assertIn("\t\t" + condition + "\n\t\t\tconf.fatal(", checks)
        self.assertEqual(checks.count("conf.fatal("), 5)


class ConfigurationStopped(Exception):
    """What conf.fatal raises in the tests."""


class FakeConf:
    """What the iOS class reads of the configuration context: env, options and fatal."""

    def __init__(self, env_type, option: bool, environment: bool | None) -> None:
        self.env = env_type()
        if environment is not None:
            self.env.D3D9METAL = environment
        self.options = types.SimpleNamespace(D3D9METAL=option)
        self.fatals: list[str] = []

    def fatal(self, message: str) -> None:
        self.fatals.append(message)
        raise ConfigurationStopped(message)


@contextlib.contextmanager
def waflib_of_the_pinned_waf():
    """The waflib the pinned waf binary embeds, importable for the duration of the block and
    gone from sys.modules afterwards."""
    lines = pinned("show", f"HEAD:{WAF}").split(b"\n")
    start = lines.index(b"#==>")
    if lines[start + 2] != b"#<==":
        raise ValueError("unexpected waf archive framing")
    encoded = lines[start + 1][1:].replace(b"#_", b"\n").replace(b"#V", b"\r").replace(b"#2", b"\x00")
    archive = tarfile.open(fileobj=io.BytesIO(bz2.decompress(encoded)))
    with tempfile.TemporaryDirectory() as tmp:
        for member in archive.getmembers():
            if member.isfile():
                target = Path(tmp) / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(member).read())
        try:
            with mock.patch.object(sys, "path", [tmp, *sys.path]):
                yield
        finally:
            for name in [name for name in sys.modules if name == "waflib" or name.startswith("waflib.")]:
                del sys.modules[name]


class IOSVersionMinTest(PatchedTreeCase):
    """The -mios-version-min of the iOS target: 16.0 for the profile, 12.0 for every other build."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        stack = contextlib.ExitStack()
        cls.addClassCleanup(stack.close)
        stack.enter_context(waflib_of_the_pinned_waf())
        from waflib.ConfigSet import ConfigSet  # the waflib of the pinned waf, on sys.path for this class

        spec = importlib.util.spec_from_file_location("d3d9metal_xcompile_under_test", cls.root / XCOMPILE)
        cls.xcompile = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(cls.xcompile)
        cls.ConfigSet = ConfigSet

    def device(self, option: bool, environment: bool | None):
        """The iOS target with the configuration context the arguments describe: what the command
        line said, and what conf.env.D3D9METAL holds (None: it was never set)."""
        device = self.xcompile.iOS.__new__(self.xcompile.iOS)
        device.ctx = FakeConf(self.ConfigSet, option, environment)
        device.sdkpath = "/not/a/real/sdk"
        device.target = "--target=aarch64-apple-ios"
        return device

    def test_a_key_the_environment_does_not_hold_reads_as_false(self) -> None:
        # What version_min() relies on for a build without the flag.
        self.assertEqual(self.ConfigSet().D3D9METAL, [])

    def test_the_pinned_class_hard_codes_12_0_for_compile_and_link(self) -> None:
        self.assertEqual(self.before[XCOMPILE].count(DEFAULT_VERSION.encode()), 2)
        self.assertNotIn(b"version_min", self.before[XCOMPILE])

    def test_the_profile_is_built_for_ios_16(self) -> None:
        device = self.device(option=True, environment=True)
        self.assertEqual(device.version_min(), PROFILE_VERSION)
        for flags in (device.cflags(), device.cflags(True), device.linkflags()):
            with self.subTest(flags=flags[0]):
                self.assertEqual(flags.count(PROFILE_VERSION), 1)
                self.assertNotIn(DEFAULT_VERSION, flags)
        self.assertEqual(device.ctx.fatals, [])

    def test_every_other_build_keeps_12_0(self) -> None:
        for option, environment in ((False, None), (False, False)):
            with self.subTest(option=option, environment=environment):
                device = self.device(option, environment)
                self.assertEqual(device.version_min(), DEFAULT_VERSION)
                self.assertEqual(device.linkflags().count(DEFAULT_VERSION), 1)
                self.assertNotIn(PROFILE_VERSION, device.cflags() + device.linkflags())
                self.assertEqual(device.ctx.fatals, [])

    def test_the_flag_is_read_from_the_environment_not_from_the_command_line(self) -> None:
        # The arrangement of a build file that sets the flag itself: it is honoured.
        device = self.device(option=False, environment=True)
        self.assertEqual(device.version_min(), PROFILE_VERSION)

    def test_a_flag_that_did_not_reach_the_environment_stops_the_configuration(self) -> None:
        for environment in (None, False):
            with self.subTest(environment=environment):
                device = self.device(option=True, environment=environment)
                for flags in (device.cflags, device.linkflags):
                    with self.assertRaises(ConfigurationStopped):
                        flags()
                    self.assertIn("conf.env.D3D9METAL", device.ctx.fatals[-1])


class PackageScriptTest(PatchedTreeCase):
    """RENDERER=d3d9metal builds and ships the profile; RENDERER=togles, the default, is the old path."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.pristine_package = cls.before[PACKAGE]
        cls.patched_package = cls.after[PACKAGE]
        cls.pristine_lines = cls.pristine_package.decode("utf-8").split("\n")
        cls.patched_lines = cls.patched_package.decode("utf-8").split("\n")
        cls.guards = render_guards(cls.patched_package)

    @classmethod
    def line_of(cls, fragment: str) -> int:
        """The number of the one patched line that holds the fragment."""
        numbers = [number for number, line in enumerate(cls.patched_lines, 1) if fragment in line]
        if len(numbers) != 1:
            raise AssertionError(f"{len(numbers)} lines hold {fragment!r}, expected one")
        return numbers[0]

    def test_the_pinned_script_is_the_togl_build_and_names_one_ios_version(self) -> None:
        self.assertEqual(self.pristine_package.count(b"\t--ios --togles --angle \\\n"), 1)
        self.assertNotIn(b"$RENDERER", self.pristine_package)
        self.assertNotIn(b"d3d9metal", self.pristine_package)
        plist = self.pristine(PLIST)
        self.assertEqual(plist.count(b"<key>MinimumOSVersion</key>"), 1)
        self.assertIn(b"<key>MinimumOSVersion</key>\n\t<string>12.0</string>", plist)

    def test_the_switch_defaults_to_the_togl_build(self) -> None:
        self.assertEqual(self.patched_package.count(b'RENDERER="${RENDERER:-togles}"'), 1)
        self.assertEqual(self.patched_package.count(b"\t--ios $RENDERER_FLAGS \\\n"), 1)
        self.assertNotIn(b"\t--ios --togles --angle \\\n", self.patched_package)
        self.assertEqual(self.guards[self.line_of('RENDERER_FLAGS="--togles --angle"')], (False, True))
        self.assertEqual(self.guards[self.line_of('RENDERER_FLAGS="--d3d9metal"')], (True, False))
        self.assertEqual(self.guards[self.line_of("\t--ios $RENDERER_FLAGS \\")], (False, False))
        # A RENDERER of any other name is the ToGL build, and says so nowhere else: every test
        # of the switch in the script is one of the two forms.
        tests = [line.strip() for line in self.patched_lines if line.strip().startswith('if [ "$RENDERER"')]
        self.assertEqual(len(tests), 7)
        for test in tests:
            with self.subTest(test=test):
                self.assertIn(test, ('if [ "$RENDERER" = d3d9metal ]; then', 'if [ "$RENDERER" != d3d9metal ]; then'))

    def test_every_angle_site_is_decided_by_the_renderer_or_by_what_the_bundle_holds(self) -> None:
        # The ToGL lines that install, configure or require run for the ToGL renderer only. The
        # presence-driven loops are the pinned ones, byte for byte, skip conditions included.
        checked = 0
        for number, line in enumerate(self.patched_lines, 1):
            if not mentions(line, TOGL_TOKENS):
                continue
            if any(line.strip() == fragment.split("\n")[0] for fragment in PRESENCE_DRIVEN):
                continue
            with self.subTest(line=line.strip()):
                self.assertEqual(self.guards[number], (False, True))
                checked += 1
        self.assertGreaterEqual(checked, 8)
        for fragment in PRESENCE_DRIVEN:
            with self.subTest(loop=fragment):
                encoded = fragment.encode("utf-8")
                self.assertEqual(self.pristine_package.count(encoded), 1)
                self.assertEqual(self.patched_package.count(encoded), 1)
        # What makes them no-ops for the profile: the bundle is made anew, and its only
        # framework is embedded by the line that is not behind RENDERER.
        self.assertLess(self.patched_package.index(b'rm -rf "$PAYLOAD_DIR"'), self.patched_package.index(b'cp -R "$FRAMEWORKS_DIR/SDL2.framework" "$APP_DIR/Frameworks/"'))
        self.assertLess(self.patched_package.index(b'cp -R "$FRAMEWORKS_DIR/SDL2.framework" "$APP_DIR/Frameworks/"'), self.patched_package.index(b"for fw in SDL2 libEGL libGLESv2; do"))
        self.assertEqual(self.guards[self.line_of('cp -R "$FRAMEWORKS_DIR/SDL2.framework" "$APP_DIR/Frameworks/"')], (False, False))
        # No framework of FRAMEWORKS_DIR that fetch-angle.sh left behind gets into the profile's bundle.
        extra = self.line_of('for extra in "$FRAMEWORKS_DIR"/*.framework; do')
        skip = self.line_of("\t\tcontinue")
        copy = self.line_of('\t\tcp -R "$extra" "$APP_DIR/Frameworks/"')
        self.assertTrue(extra < skip < copy)
        self.assertEqual(self.guards[skip], (True, False))

    def test_the_profile_lines_run_for_d3d9metal_only(self) -> None:
        checked = 0
        for number, line in enumerate(self.patched_lines, 1):
            if mentions(line, PROFILE_TOKENS):
                with self.subTest(line=line.strip()):
                    self.assertEqual(self.guards[number], (True, False))
                    checked += 1
        self.assertGreaterEqual(checked, 2)
        library = self.line_of('\tREQUIRED_FILES+=( "$ROOT_DIR/lib/darwin/aarch64/libd3d9metal.a" )')
        self.assertLess(library, self.line_of("for f in \"${REQUIRED_FILES[@]}\"; do"))
        self.assertLess(self.line_of("for f in \"${REQUIRED_FILES[@]}\"; do"), self.line_of('RENDERER_FLAGS="--d3d9metal"'))
        self.assertLess(self.line_of('RENDERER_FLAGS="--d3d9metal"'), self.line_of("./waf configure -T"))

    def test_every_angle_line_of_the_pinned_script_is_kept_for_the_togl_build(self) -> None:
        # Three lines were restructured; each keeps for the ToGL renderer what it held. Every
        # other command line of the pinned script is in the patched one as many times as before.
        kept = 0
        for line in self.pristine_lines:
            if not mentions(line, TOGL_TOKENS):
                continue
            encoded = line.encode("utf-8")
            restructured = [parts for key, parts in RESTRUCTURED.items() if key.rstrip(b"\n") == encoded]
            if restructured:
                with self.subTest(restructured=line.strip()):
                    self.assertEqual(len(restructured), 1)
                    self.assertEqual(self.pristine_package.count(encoded), 1)
                    self.assertEqual(self.patched_package.count(encoded), 0)
                continue
            with self.subTest(line=line.strip()):
                self.assertEqual(self.patched_package.count(encoded), self.pristine_package.count(encoded))
                kept += 1
        self.assertGreaterEqual(kept, 6)
        for original, parts in RESTRUCTURED.items():
            for part in parts:
                self.assertEqual(self.patched_package.count(part), 1, part)
                expected = (False, True) if b"libEGL" in part or b"--togles" in part else (False, False)
                self.assertEqual(self.guards[self.line_of(part.decode("utf-8").rstrip("\n"))], expected)

    def test_the_profile_bundle_requires_ios_16(self) -> None:
        expressions = re.findall(r"(?m)^\tPLIST_SED\+=\( -e '([^']+)' \)\n", self.patched_package.decode("utf-8"))
        self.assertEqual(len(expressions), 1)
        expression = expressions[0].replace("\\/", "/")
        self.assertIn("/<key>MinimumOSVersion</key>/", expression)
        self.assertIn("<string>16.0</string>", expression)
        self.assertEqual(self.guards[self.line_of("\tPLIST_SED+=( -e ")], (True, False))
        # The ToGL build writes the plist as the tree has it.
        self.assertEqual(self.patched_package.count(b"<string>16.0</string>"), 0)
        self.assertIn(b'sed "${PLIST_SED[@]}" "$ROOT_DIR/launcher_main/ios/Info.plist" > "$APP_DIR/Info.plist"', self.patched_package)
        self.assertIn(b'PLIST_SED=( -e "s/__BUNDLE_ID__/$BUNDLE_ID/g" -e "s/__BUNDLE_NAME__/$BUNDLE_NAME/g" )', self.patched_package)

    def test_waf_and_the_package_script_agree_on_where_the_library_is(self) -> None:
        # --d3d9metal-lib defaults to the path under the engine tree that package-ipa.sh requires
        # before it configures waf, and that ci/phase3-ios/build_d3d9metal.sh writes.
        wscript = self.after[WSCRIPT].decode("utf-8")
        option = re.search(r"grp\.add_option\('--d3d9metal-lib', action = 'store', dest = 'D3D9METAL_LIB', default = '([^']+)'", wscript)
        self.assertIsNotNone(option)
        self.assertEqual(option.group(1), LIBRARY)
        self.assertEqual(self.patched_package.count(f'"$ROOT_DIR/{LIBRARY}"'.encode()), 1)
        self.assertEqual(self.guards[self.line_of(f'"$ROOT_DIR/{LIBRARY}"')], (True, False))
        self.assertIn(f'LIBRARY="{LIBRARY}"\n'.encode(), BUILD_LIBRARY.read_bytes())


class BuildLibraryScriptTest(unittest.TestCase):
    """ci/phase3-ios/build_d3d9metal.sh with stand-ins for the tools it calls: it refuses what would
    make the library something else than the build of the pinned commit, and otherwise puts the
    archive where the profile links it. The stand-ins answer on any host: nothing here builds the
    real library, which needs macOS."""

    @classmethod
    def setUpClass(cls) -> None:
        runner = BashRunner.discover()
        if runner is None:
            raise unittest.SkipTest("bash is not available (on Windows: the WSL distribution)")
        cls.runner = runner
        cls.work = Path(tempfile.mkdtemp(prefix="cssource-d3d9metal-", dir=TEMP_ROOT)).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.work, ignore_errors=True)
        write(cls.work / "bin" / "uname", FAKE_UNAME)
        for tool, text in FAKE_TOOLS.items():
            write(cls.work / "bin" / tool, text)
        # The script under test is the repository's file, byte for byte, where bash reaches it.
        shutil.copyfile(BUILD_LIBRARY, cls.work / BUILD_LIBRARY.name)

    def start(self, **changes) -> tuple[subprocess.CompletedProcess, Path]:
        """Lay out one run of the script with what it is given, run it, return what it left."""
        start = Start(name=self._testMethodName.removeprefix("test_"), **changes)
        area = self.work / start.name
        engine = area / "engine"
        mtld3d = area / "mtld3d"
        if start.engine == "profile":
            write(engine / "materialsystem/shaderapidx9/d3d9metal/d3d9metal_d3d9.h", "/* the profile is applied */\n")
        elif start.engine == "unpatched":
            engine.mkdir(parents=True)
        write(mtld3d / "Makefile", "# kanapitsas/mtld3d\n")
        write(mtld3d / "native/d3d9metal/Cargo.toml", "[package]\nname = \"d3d9metal\"\n")
        arguments = f'"{self.runner.path(engine)}" "{self.runner.path(mtld3d)}"' if start.arguments else ""
        text = WRAPPER
        for name, value in {
            "@WORK@": self.runner.path(self.work),
            "@AREA@": self.runner.path(area),
            "@SCRIPT@": self.runner.path(self.work / BUILD_LIBRARY.name),
            "@ARGS@": arguments,
            "@HEAD@": start.head,
            "@DIRTY@": start.dirty,
            "@TARGET@": start.target,
            "@PRODUCES@": start.produces,
            "@UNAME@": start.uname,
            "@PROD@": start.prod,
        }.items():
            text = text.replace(name, value)
        self.assertNotIn("@", text.replace("@@", ""))
        wrapper = area / "run.sh"
        write(wrapper, text)
        return self.runner.run(wrapper), area

    def test_the_script_is_lf_and_builds_the_commit_the_profile_is_checked_against(self) -> None:
        raw = BUILD_LIBRARY.read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertTrue(raw.startswith(b"#!/usr/bin/env bash\n"))
        text = raw.decode("utf-8")
        self.assertEqual(text.count(f"MTLD3D_COMMIT={patch_d3d9metal_profile.MTLD3D_COMMIT}\n"), 1)
        for needle in ("make -C \"$MTLD3D_DIR\" native-ios", "aarch64-apple-ios", "rustup target add --toolchain stable aarch64-apple-ios",
                       f'LIBRARY="{LIBRARY}"', "patch_d3d9metal_profile.py"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_library_is_built_from_the_pinned_commit_and_put_where_the_profile_links_it(self) -> None:
        run, area = self.start()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual((area / "engine" / LIBRARY).read_text(encoding="utf-8"), "fake archive\n")
        self.assertTrue((area / "mtld3d/native/target/aarch64-apple-ios/release/libd3d9metal.a").is_file())
        self.assertFalse((area / "mtld3d/native/target/aarch64-apple-ios/production").exists())
        # make got the checkout and the target, and the release profile: what `make native-ios` builds by default.
        self.assertEqual((area / "make.log").read_text(encoding="utf-8"), f"-C {self.runner.path(area / 'mtld3d')} native-ios PROD=0\n")
        self.assertIn("=== libd3d9metal.a: " + self.runner.path(area / "engine") + "/" + LIBRARY + " ===\n", run.stdout)
        self.assertIn("arm64\n", run.stdout)

    def test_prod_selects_the_production_profile(self) -> None:
        run, area = self.start(prod="1")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue((area / "mtld3d/native/target/aarch64-apple-ios/production/libd3d9metal.a").is_file())
        self.assertFalse((area / "mtld3d/native/target/aarch64-apple-ios/release").exists())
        self.assertEqual((area / "engine" / LIBRARY).read_text(encoding="utf-8"), "fake archive\n")

    def refuse(self, message: str, **changes) -> None:
        run, area = self.start(**changes)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertRegex(run.stderr, r"(?m)^error: [^\n]*" + re.escape(message))
        # Nothing was built and the engine tree was not touched.
        self.assertFalse((area / "make.log").exists(), "make ran")
        self.assertFalse((area / "engine" / "lib").exists())

    def test_another_commit_of_the_library_is_refused(self) -> None:
        self.refuse(f"is at {'0' * 40}; the profile is written against {patch_d3d9metal_profile.MTLD3D_COMMIT}", head="0" * 40)

    def test_a_checkout_with_local_changes_is_refused(self) -> None:
        self.refuse("has local changes", dirty=" M Makefile")

    def test_a_host_without_the_ios_rust_target_is_told_what_to_install(self) -> None:
        self.refuse("rustup target add --toolchain stable aarch64-apple-ios", target="0")

    def test_a_build_that_produced_no_archive_is_refused(self) -> None:
        run, area = self.start(produces="0")
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("produced no", run.stderr)
        self.assertTrue((area / "make.log").exists())
        self.assertFalse((area / "engine" / "lib").exists())

    def test_a_host_that_is_not_a_mac_is_refused(self) -> None:
        self.refuse("this script builds on macOS", uname="Linux")

    def test_an_engine_tree_without_the_profile_is_refused(self) -> None:
        self.refuse("apply ci/phase3-ios/patch_d3d9metal_profile.py first", engine="unpatched")

    def test_without_arguments_the_script_prints_its_usage(self) -> None:
        run, area = self.start(arguments=False)
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertIn("usage:", run.stderr)


class PatchCommandTest(unittest.TestCase):
    """The command of patch_d3d9metal_profile.py: one argument, a directory. The module is installed
    before the first anchor is read, and installing it makes the directories of its target, so a
    wrong argument would leave the module's thirteen files in a directory of that name."""

    def command(self, *arguments: str) -> tuple[int, str]:
        """What main() answers to the command line, with nothing of the tree it names in reach."""
        stderr = io.StringIO()
        argv = ["patch_d3d9metal_profile.py", *arguments]
        with mock.patch.object(sys, "argv", argv), contextlib.redirect_stderr(stderr):
            code = patch_d3d9metal_profile.main()
        return code, stderr.getvalue()

    def test_an_option_is_answered_with_the_usage(self) -> None:
        for option in ("--help", "-h"):
            with self.subTest(option=option):
                code, stderr = self.command(option)
                self.assertEqual(code, 2, stderr)
                self.assertIn("usage:", stderr)

    def test_without_arguments_it_prints_its_usage(self) -> None:
        code, stderr = self.command()
        self.assertEqual(code, 2, stderr)
        self.assertIn("usage:", stderr)

    def test_a_path_that_is_no_tree_is_refused_before_anything_is_written(self) -> None:
        work = Path(tempfile.mkdtemp(prefix="cssource-d3d9metal-", dir=TEMP_ROOT)).resolve()
        self.addCleanup(shutil.rmtree, work, ignore_errors=True)
        code, stderr = self.command(str(work / "no-such-tree"))
        self.assertEqual(code, 1, stderr)
        self.assertIn("is not a directory", stderr)
        self.assertEqual(list(work.iterdir()), [])


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


class Win32BaseTest(unittest.TestCase):
    """The Win32 base of the dx9sdk headers, ci/phase3-ios/d3d9metal/win32/windows.h."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.header = (Path(patch_d3d9metal_profile.MODULE_SOURCE) / WINDOWS_H).read_bytes()

    def test_the_win32_scalars_are_32_bits_whatever_the_data_model(self) -> None:
        for declaration in (b"typedef int BOOL;", b"typedef int LONG;", b"typedef unsigned int ULONG;",
                            b"typedef unsigned int DWORD;", b"typedef int32_t HRESULT;", b"typedef uint32_t UINT32;"):
            with self.subTest(declaration=declaration):
                self.assertIn(declaration, self.header)
        # INT32 is not the profile's to declare: public/jpeglib/jmorecfg.h declares it as long, and
        # engine/sys_getmodes.cpp includes both.
        self.assertNotIn(b"typedef int32_t INT32;", self.header)
        for declaration in (b"long LONG;", b"long ULONG;", b"long DWORD;"):
            self.assertNotIn(declaration, self.header)

    def test_the_header_is_guarded(self) -> None:
        self.assertIn(b"#ifndef D3D9METAL_WINDOWS_H\n#define D3D9METAL_WINDOWS_H\n", self.header)
        self.assertTrue(self.header.rstrip().endswith(b"#endif /* D3D9METAL_WINDOWS_H */"))
        self.assertEqual(self.header.count(b"#ifndef D3D9METAL_WINDOWS_H\n"), 1)


class TreeCopyTest(unittest.TestCase):
    """The copies of an exported tree that the two D3D9METAL tools make keep its symbolic links.

    The export of the pinned commit holds six, all under thirdparty/. One of them,
    thirdparty/SDL-src/android-project-ant/src, names a directory of Java files: a copy that
    follows the links turns it into that directory, and check_d3d9metal_composition.py then
    names these files among the ones the workflow's scripts changed. The functions run under
    bash with python3 (WSL on Windows): a Windows host without the right to make a symbolic
    link cannot lay the tree out.
    """

    @classmethod
    def setUpClass(cls) -> None:
        runner = BashRunner.discover()
        if runner is None:
            raise unittest.SkipTest("bash is not available (on Windows: the WSL distribution)")
        cls.work = Path(tempfile.mkdtemp(prefix="cssource-d3d9metal-", dir=TEMP_ROOT)).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.work, ignore_errors=True)
        # The tools under test are the repository's files, byte for byte, where python3 reaches
        # them; the compile check runs the profile patch next to its own file.
        for tool in (COMPOSITION, PROFILE_CHECK, HERE / "patch_d3d9metal_profile.py"):
            shutil.copyfile(tool, cls.work / tool.name)
        write(cls.work / "driver.py", LINK_DRIVER.replace("@CONSTANTS@", json.dumps(LINK_CONSTANTS)))
        write(cls.work / "run.sh", LINK_WRAPPER.replace("@DRIVER@", runner.path(cls.work / "driver.py"))
              .replace("@TOOLS@", runner.path(cls.work)))
        run = runner.run(cls.work / "run.sh")
        if run.returncode != 0:
            raise AssertionError(f"the driver ended with {run.returncode}:\n{run.stderr}")
        cls.result = json.loads(run.stdout)

    def test_the_tree_holds_a_link_to_a_directory_and_one_to_a_file(self) -> None:
        # What the other tests rest on: links() lists both by their targets.
        self.assertEqual(self.result["links"], LINKS)

    def test_a_copy_keeps_the_links_and_does_not_differ_from_its_source(self) -> None:
        self.assertEqual(self.result["links_of_a_copy"], LINKS)
        self.assertEqual(self.result["faithful"], [])

    def test_a_link_that_names_another_path_or_became_what_it_named_is_a_difference(self) -> None:
        self.assertEqual(self.result["retarget"], [DIR_LINK])
        self.assertEqual(self.result["unmask"], [DIR_LINK, f"{DIR_LINK}/HIDDevice.java", f"{DIR_LINK}/SDLActivity.java"])
        self.assertEqual(self.result["materialize"], [FILE_LINK])

    def test_an_edited_or_a_missing_file_is_a_difference(self) -> None:
        self.assertEqual(self.result["edit"], ["appframework/sdlmgr.cpp"])
        self.assertEqual(self.result["remove"], [f"{BEHIND}/HIDDevice.java"])

    def test_a_missing_empty_directory_is_a_difference(self) -> None:
        self.assertEqual(self.result["remove_empty_directory"], ["empty-dir"])

    def test_an_existing_output_is_not_replaced(self) -> None:
        self.assertEqual(self.result["existing"], "keep\n")

    def test_the_tree_a_pass_of_the_compile_check_compiles_keeps_the_links(self) -> None:
        # The pass was not compiled (status 2): the profile patch refused the small tree.
        self.assertEqual(self.result["check"], {"status": 2, "links": LINKS, "dir_link_is_a_directory": False,
                                                "file_link_is_a_file": False})


if __name__ == "__main__":
    unittest.main()
