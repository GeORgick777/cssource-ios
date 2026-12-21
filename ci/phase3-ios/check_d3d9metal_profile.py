#!/usr/bin/env python3
"""Compile check of the D3D9METAL profile with clang on an LP64 host, Apple SDK not required.

The profile (``ci/phase3-ios/patch_d3d9metal_profile.py``) builds the Windows D3D9 path of
``materialsystem/shaderapidx9`` off Windows, on ``libd3d9metal``. This repository cannot build
that for iOS arm64 without macOS, so this script does what a Linux, WSL or macOS host can do
without the iOS SDK: it exports the pinned tree, applies the profile and compiles its
translation units with the host's ``clang++`` for an LP64 target, where ``long`` and pointers are
64 bits wide, as on arm64. This exercises selected iOS preprocessor branches with a host
compiler; its objects are not iPhoneOS objects, including on an arm64 macOS host.

The translation units are the ones the build files name: every ``wscript`` is executed with a
recording stand-in for waf's ``bld``/``conf``, configured for the iOS profile, so that the check
compiles what ``./waf build --d3d9metal`` would compile, with the include paths and defines that
target would get: every unit of ``shaderapidx9``, ``materialsystem``, ``bitmap`` and
``appframework``, and of ``engine`` the units that name the graphics API or are edited by the
profile (``--engine all`` takes the whole target). Two passes cover the two POSIX dialects the
engine tells apart:

* ``linux``: the defines of the Linux build plus ``D3D9METAL``;
* ``ios``: the defines of the iOS build (``APPLE``, ``IOS``) plus ``D3D9METAL``. The compiler's
  own ``__APPLE__`` and Apple's frameworks are absent off macOS: a unit that needs a header of
  the SDK is reported as ``apple-sdk``, which is not a pass. Off Darwin the passes named ``ios``
  get one stand-in for a header of the SDK, ``malloc/malloc.h``, holding the one declaration the
  engine takes from it (``malloc_size``, ``public/tier0/platform.h``); the report says so.

With ``--baseline`` the same units are compiled from the unpatched tree with the defines of the
ToGL build (``DX_TO_GL_ABSTRACTION``, ``TOGLES``, ``ANGLE``), the one ``scripts/ios/package-ipa.sh``
configures by default. A unit that fails in both trees fails because of the host, not because of
the profile, and the report names the status of the unpatched unit next to every failure.

The objects are kept, so the undefined symbols of the D3D9 units can be listed: what the engine's
D3D9 path asks of ``libd3d9metal``, of SDL and of the Win32 base. The ABI checks of the module
(``d3d9metal/abi/abi_check.cpp``) are compiled in the profile passes.

The profile narrows ``ULONG`` to the 32 bits of the Win32 ABI in every translation unit of the
process, where the POSIX build has it 64 bits wide. Each unit that compiles in a profile pass is
compiled a second time, syntax only, with clang's ``-Wshorten-64-to-32`` and format checks on,
and what they say about ``ULONG`` is listed: a 64-bit value stored in a ``ULONG``, or a ``%lu``
given one, is a site where the profile differs from the POSIX build, and each one is to be read.

usage: check_d3d9metal_profile.py [--upstream DIR] [--source-tree DIR] [--work DIR] [--pass linux|ios|all]
                                  [--target NAME ...] [--engine graphics|all] [--jobs N] [--baseline]
                                  [--symbols] [--verbose]

Exit status 0 when every unit that the host can compile produced an object, 1 when a unit
failed, 2 when a pass was not compiled at all (its tree, patch or build files did not answer).
The report is printed in every case, with the passes that did run.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
PINNED_THIRDPARTY = "c5b901ecef515ea068fa8b8a19ca5cd5353905cb"
DEFAULT_UPSTREAM = HERE.parents[1] / "research/upstream/source-engine-ios-render-build"

# What conf.env and bld.env hold for an iOS build of the profile. The keys the build files read
# are all here: a key they read that is not here is an error of the check, as it is of waf.
PROFILE_ENV = {
    "DEST_OS": "darwin",
    "DEST_CPU": "aarch64",
    "IOS": True,
    "IOSSIM": False,
    "D3D9METAL": True,
    "GL": False,
    "TOGLES": False,
    "ANGLE": False,
    "SDL": True,
    "DEDICATED": False,
    "TESTS": False,
    "OPUS": False,
    "GAMES": "cstrike",
    "LIBDIR": "",
    "MSVC_SUBSYSTEM": "",
    "COMPILER_CC": "clang",
}

# The global defines of the root wscript (define_platform), per pass, and the ToGL build's.
POSIX_DEFINES = ["POSIX=1", "_POSIX=1", "PLATFORM_POSIX=1", "GNUC", "NO_HOOK_MALLOC", "PLATFORM_64BITS=1",
                 "NO_MEMOVERRIDE_NEW_DELETE=1", "NDEBUG", "COMPILER_GCC=1", "USE_SDL=1"]
PASS_DEFINES = {
    "linux": POSIX_DEFINES + ["_DLL_EXT=.so", "LINUX=1", "_LINUX=1", "D3D9METAL=1"],
    "ios": POSIX_DEFINES + ["_DLL_EXT=.dylib", "APPLE=1", "_APPLE=1", "IOS=1", "_IOS=1", "D3D9METAL=1"],
    "linux-baseline": POSIX_DEFINES + ["_DLL_EXT=.so", "LINUX=1", "_LINUX=1", "DX_TO_GL_ABSTRACTION=1",
                                       "GL_GLEXT_PROTOTYPES=1", "BINK_VIDEO=1", "TOGLES=1", "ANGLE=1"],
    "ios-baseline": POSIX_DEFINES + ["_DLL_EXT=.dylib", "APPLE=1", "_APPLE=1", "IOS=1", "_IOS=1",
                                     "DX_TO_GL_ABSTRACTION=1", "GL_GLEXT_PROTOTYPES=1", "BINK_VIDEO=1",
                                     "TOGLES=1", "ANGLE=1"],
}
# The include paths the root wscript adds for every target. On darwin it adds thirdparty/angle/include
# as well, a directory the pinned tree does not ship (the iOS pipeline's fetch-angle.sh fills it).
# The profile includes no ANGLE header, so the path is left out of its passes; the ToGL build
# needs it, so the baseline of the iOS pass does not run without it.
POSIX_INCLUDES = ["common", "thirdparty/SDL", "thirdparty/curl/include", "thirdparty/fontconfig",
                  "thirdparty/freetype/include"]
PASS_INCLUDES = {
    "linux": POSIX_INCLUDES,
    "ios": POSIX_INCLUDES,
    "linux-baseline": POSIX_INCLUDES,
    "ios-baseline": POSIX_INCLUDES + ["thirdparty/angle/include"],
}

# The targets of the profile and why each one is compiled.
TARGETS = {
    "shaderapidx9": "the D3D9 path itself: every unit of the target, plus the profile's module",
    "materialsystem": "cmatrendercontext.cpp includes rendermechanism.h; the rest shares its types",
    "stdshader_dx9": "standard shaders consuming the D3D9 headers",
    "bitmap": "imageformat.cpp converts between ImageFormat and the real D3DFORMAT",
    "appframework": "sdlmgr.cpp creates the window the Metal view lives in",
}
# engine is one target with hundreds of units; these are the ones that name the graphics API.
ENGINE_MARKERS = (b"DX_TO_GL_ABSTRACTION", b"rendermechanism", b"dxabstract", b"togl/", b"D3DFMT", b"D3D",
                  b"IsOpenGL", b"IsPlatformOpenGL", b"IsEmulatingGL", b"Direct3D")
# The engine's sys_getmodes.cpp and sys_mainwind.cpp are named by the profile's edits.
ENGINE_EXTRA = ["sys_getmodes.cpp", "sys_mainwind.cpp"]
MODULE_ABI_CHECK = "materialsystem/shaderapidx9/d3d9metal/abi/abi_check.cpp"

# <malloc/malloc.h> is Apple's, and public/tier0/platform.h includes it under APPLE for
# malloc_size, which mallocsize() is defined to. A host without an Apple SDK gets this stand-in for
# the compile check of the iOS passes: the one declaration the engine needs of it, over the host's
# own malloc.h. It stands for a system header of the target, which the iOS build takes from its
# SDK; no decision of the profile is made in it, and it is not used on a Darwin host.
# It carries an include guard, as the header it stands for does: public/filesystem.h includes
# memdbgon.h, and with it this file, a second time inside a class body (CMemoryFileBacking), where
# the extern "C" block would not compile. The guard is the stand-in's own name, not Apple's: on a
# host that has the real header the stand-in is never included at all.
APPLE_LIBC_STANDIN = """/* Stand-in for Apple's <malloc/malloc.h>, written by check_d3d9metal_profile.py for a host that
 * has no Apple SDK. The engine includes the real header in public/tier0/platform.h, under APPLE,
 * for malloc_size alone. */
#ifndef CSSOURCE_IOS_CHECK_MALLOC_MALLOC_H
#define CSSOURCE_IOS_CHECK_MALLOC_MALLOC_H
#include <malloc.h>
#ifdef __cplusplus
extern "C" {
#endif
size_t malloc_size(const void *ptr);
#ifdef __cplusplus
}
#endif
#endif
"""

# clang's message for a header this host lacks: of the Apple SDK (its frameworks, the Objective-C
# runtime, Mach, its own libc additions such as copyfile.h, sys/sysctl.h and os/log.h, and the
# OpenAL framework its builds include as OpenAL/ or by the AL/ of its headers) or of GL and EGL.
# The ToGL build includes the GL ones; the profile does not.
APPLE_HEADERS = ("objc/", "ObjectiveC/", "Foundation/", "UIKit/", "AppKit/", "Metal/", "MetalFX/", "MetalKit/",
                 "QuartzCore/", "CoreAnimation/", "CoreVideo/", "CoreGraphics/", "CoreText/", "CoreMedia/",
                 "CoreAudio/", "AudioToolbox/", "AudioUnit/", "AVFoundation/", "CoreFoundation/", "CFNetwork/",
                 "CoreServices/", "ApplicationServices/", "Carbon/", "Cocoa/", "IOKit/", "SystemConfiguration/",
                 "IOSurface/", "OpenGLES/", "GL/", "mach/", "copyfile.h", "sys/sysctl.h", "os/log.h", "OpenAL/", "AL/")
GL_HEADERS = ("EGL/", "GLES/", "GLES2/", "GLES3/", "KHR/")

# The stand-in is for this one header of the SDK; the passes report that they had it.
STANDIN_NAME = "malloc/malloc.h"

# What the second compile of a unit looks for: a 64-bit value narrowed into the profile's 32-bit
# ULONG, and a printf format that takes it for the 64-bit one of the POSIX build.
ULONG_DIAGNOSTICS = (
    re.compile(r"warning: implicit conversion loses integer precision: .* to 'ULONG'( \(aka .*?\))? \[-Wshorten-64-to-32\]"),
    re.compile(r"warning: format specifies type .* but the argument has type 'ULONG'( \(aka .*?\))? \[-Wformat\]"),
)
AUDIT_FLAGS = ["-fsyntax-only", "-Wshorten-64-to-32", "-Wformat"]


def missing_header(prefixes: tuple[str, ...]) -> re.Pattern[str]:
    return re.compile(r"fatal error: ['<](?:" + "|".join(re.escape(prefix) for prefix in prefixes) + ")")


# What a pass may leave out for want of a header of the host. The profile passes name none of the
# GL ones: there such a header is a unit of the profile reaching for the API of ToGL, a failure.
HOST_HEADERS = {
    "linux": missing_header(APPLE_HEADERS),
    "ios": missing_header(APPLE_HEADERS),
    "linux-baseline": missing_header(APPLE_HEADERS + GL_HEADERS),
    "ios-baseline": missing_header(APPLE_HEADERS + GL_HEADERS),
}


def run(*arguments: str, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(list(arguments), cwd=str(cwd) if cwd else None, check=check, capture_output=True)


def git(repository: Path, *arguments: str) -> bytes:
    return run("git", "-c", "core.autocrlf=false", "-C", str(repository), "--no-optional-locks", *arguments).stdout


def require_upstream(upstream: Path) -> None:
    if not (upstream / ".git").exists():
        raise RuntimeError(f"pinned upstream checkout is required: {upstream}")
    head = git(upstream, "rev-parse", "HEAD").decode().strip()
    if head != PINNED_UPSTREAM:
        raise RuntimeError(f"upstream checkout is at {head}, expected {PINNED_UPSTREAM}")
    submodule = upstream / "thirdparty"
    if not (submodule / ".git").exists():
        raise RuntimeError(f"the thirdparty submodule of the pinned tree is required: {submodule}")
    head = git(submodule, "rev-parse", "HEAD").decode().strip()
    if head != PINNED_THIRDPARTY:
        raise RuntimeError(f"thirdparty submodule is at {head}, expected {PINNED_THIRDPARTY}")


def copy_tree(source: Path, target: Path) -> None:
    """Copy into a new directory, preserving even dangling symbolic links."""
    if target.resolve().is_relative_to(source.resolve()):
        raise ValueError(f"cannot copy {source} into itself: {target}")
    shutil.copytree(source, target, symlinks=True, copy_function=shutil.copyfile)


def export_tree(upstream: Path, destination: Path) -> None:
    """Write the pinned tree and its thirdparty submodule to ``destination`` as LF blobs."""
    destination.mkdir(parents=True)
    for repository, path in ((upstream, destination), (upstream / "thirdparty", destination / "thirdparty")):
        archive = destination.parent / (destination.name + ".tar")
        try:
            with open(archive, "wb") as stream:
                subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(repository), "archive",
                                "--format=tar", "HEAD"], check=True, stdout=stream)
            path.mkdir(parents=True, exist_ok=True)
            subprocess.run(["tar", "-xf", str(archive), "-C", str(path)], check=True)
            for entry in git(repository, "ls-tree", "-rz", "HEAD").split(b"\0"):
                if not entry.startswith(b"120000 blob "):
                    continue
                meta, name = entry.split(b"\t", 1)
                link = path / os.fsdecode(name)
                target = os.fsdecode(git(repository, "cat-file", "blob", meta.split()[-1].decode("ascii")))
                if not link.is_symlink() or os.readlink(link) != target:
                    raise RuntimeError(f"export did not preserve Git symlink {link}; use a WSL/Linux filesystem")
        finally:
            archive.unlink(missing_ok=True)


class FakeEnv:
    """What the wscripts read from conf.env and bld.env, with waf's rule for a missing key."""

    def __init__(self, values: dict) -> None:
        self._values = {name: list(value) if isinstance(value, (list, tuple)) else value
                        for name, value in values.items()}
        self.read = set()

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)
        self.read.add(name)
        try:
            return self._values[name]
        except KeyError:
            raise AttributeError(f"env has no {name}") from None

    def append_unique(self, name: str, value) -> None:
        items = [value] if isinstance(value, str) else list(value)
        target = self._values.setdefault(name, [])
        for item in items:
            if item not in target:
                target.append(item)


class FakeConf:
    """conf for a subproject's configure(): records the defines and the libraries it asks for."""

    def __init__(self, env: FakeEnv) -> None:
        self.env = env
        self.checks = []
        # conf.options is the command line; the profile's values are its outcome.
        self.options = types.SimpleNamespace(**dict(env._values))

    def define(self, name: str, value=1) -> None:
        self.env.append_unique("DEFINES", [f"{name}={value}"])

    def check(self, *args, **kwargs) -> None:
        self.checks.append(kwargs.get("uselib_store", kwargs.get("lib", kwargs.get("framework", "?"))))

    def check_cfg(self, *args, **kwargs) -> None:
        self.check(*args, **kwargs)

    def check_cc(self, *args, **kwargs) -> None:
        self.check(*args, **kwargs)

    def check_cxx(self, *args, **kwargs) -> None:
        self.check(*args, **kwargs)

    def load(self, *args, **kwargs) -> None:
        pass

    def fatal(self, message: str) -> None:
        raise RuntimeError(f"configure: {message}")

    def start_msg(self, *args, **kwargs) -> None:
        pass

    def end_msg(self, *args, **kwargs) -> None:
        pass


class FakeBuild:
    """bld for a subproject's build(): records the targets it declares."""

    def __init__(self, env: FakeEnv) -> None:
        self.env = env
        self.targets = []
        self._count = 0

    def get_taskgen_count(self) -> int:
        self._count += 1
        return self._count

    def add_subproject(self, *args, **kwargs) -> None:
        pass

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)

        def declare(*args, **kwargs) -> None:
            self.targets.append({"kind": name, "args": args, **kwargs})

        return declare


def read_wscript(path: Path, values: dict) -> tuple[FakeEnv, list[dict]]:
    """Run configure() and build() of one wscript against the recording stand-ins."""
    if "waflib" not in sys.modules:
        waflib = types.ModuleType("waflib")
        waflib.__path__ = []
        waflib.Utils = types.ModuleType("waflib.Utils")
        waflib.TaskGen = types.ModuleType("waflib.TaskGen")
        sys.modules["waflib"] = waflib
        sys.modules["waflib.Utils"] = waflib.Utils
        sys.modules["waflib.TaskGen"] = waflib.TaskGen
    env = FakeEnv(values)
    namespace = {"__file__": str(path), "__name__": "wscript_" + path.parent.name}
    exec(compile(path.read_bytes(), str(path), "exec"), namespace)
    conf = FakeConf(env)
    if "configure" in namespace:
        namespace["configure"](conf)
    bld = FakeBuild(env)
    namespace["build"](bld)
    return env, bld.targets


def profile_values(tree: Path) -> dict:
    """PROFILE_ENV for one tree, with the paths the build files hold absolute made absolute:
    sdl2.py (INCLUDES_SDL2) and configure_d3d9metal in the root wscript (INCLUDES_D3D9METAL*)."""
    values = dict(PROFILE_ENV)
    module = tree / "materialsystem/shaderapidx9/d3d9metal"
    values["INCLUDES_SDL2"] = [str(tree / "thirdparty/SDL")]
    # The engine includes the module as "d3d9metal/...", so the include path is its parent.
    values["INCLUDES_D3D9METAL_API"] = [str(module.parent), str(module / "win32"), str(tree / "dx9sdk/include")]
    values["INCLUDES_D3D9METAL"] = list(values["INCLUDES_D3D9METAL_API"])
    return values


def units_of(root: Path, name: str, values: dict, engine_units: str = "graphics") -> dict:
    """The compilation units of one target with the include paths and defines it is built with."""
    directory = {"shaderapidx9": "materialsystem/shaderapidx9", "materialsystem": "materialsystem",
                 "stdshader_dx9": "materialsystem/stdshaders",
                 "bitmap": "bitmap", "appframework": "appframework", "engine": "engine"}[name]
    env, targets = read_wscript(root / directory / "wscript", values)
    if len(targets) != 1:
        raise RuntimeError(f"{directory}/wscript declares {len(targets)} targets, expected one")
    target = targets[0]
    sources = [str(source) for source in target["source"]]
    if name == "engine" and engine_units == "graphics":
        sources = [source for source in sources if source.endswith(".cpp") and source not in ENGINE_EXTRA and any(
            marker in (root / directory / source).read_bytes() for marker in ENGINE_MARKERS)]
        sources = sorted(set(sources) | {extra for extra in ENGINE_EXTRA
                                         if (root / directory / extra).is_file()})
    # waf keeps two kinds of include paths apart. The taskgen's includes are relative to the
    # directory of its wscript; conf.env.INCLUDES and the INCLUDES_<name> of every uselib in
    # ``use`` go on the command line as given, relative to the root the compiler runs in.
    use = [str(item) for item in target.get("use", [])]
    env_includes = [str(item) for item in env._values.get("INCLUDES", [])]
    for uselib in use:
        env_includes += [str(item) for item in env._values.get("INCLUDES_" + uselib, [])]
    return {
        "name": name,
        "directory": directory,
        "units": sources,
        "includes": [str(item) for item in target.get("includes", [])],
        "env_includes": env_includes,
        "defines": [str(item) for item in target.get("defines", [])] + env._values.get("DEFINES", []),
        "use": use,
    }


def profile_units(root: Path, values: dict, with_module: bool = True, engine_units: str = "graphics") -> list[dict]:
    """The units of the targets: those of the profile, with the ABI checks of its module, or those
    of the unpatched tree, which has no module."""
    units = [units_of(root, name, values) for name in TARGETS]
    if with_module:
        units[0]["units"].append(str(Path(MODULE_ABI_CHECK).relative_to("materialsystem/shaderapidx9")))
    units.append(units_of(root, "engine", values, engine_units))
    return units


def baseline_values(tree: Path) -> dict:
    """The values of the ToGL build of the unpatched tree: scripts/ios/package-ipa.sh configures
    it with ``--ios --togles --angle`` and no ``--gl``."""
    values = profile_values(tree)
    values.update({"TOGLES": True, "ANGLE": True, "GL": False, "D3D9METAL": False})
    return values


def host_standins(directory: Path, pass_name: str) -> list[str]:
    """Include paths this check gives the pass instead of the target's SDK, off Darwin only.

    The path goes last, after every include path of the build: on a host that has the header it is
    never reached, and here nothing else answers to it.
    """
    if not pass_name.startswith("ios") or sys.platform == "darwin":
        return []
    path = directory / "host-standins" / STANDIN_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(APPLE_LIBC_STANDIN)
    return [str(directory / "host-standins")]


def existing(base: Path, include: str, target: dict) -> str:
    path = Path(include)
    if not path.is_absolute():
        path = base / path
    if not path.is_dir():
        raise RuntimeError(f"{target['name']}: include path {include!r} is not a directory ({path})")
    return str(path)


def include_arguments(tree: Path, target: dict, pass_name: str, standins: list[str] = ()) -> list[str]:
    """The -I arguments of every unit of the target, each one checked to be a directory.

    Every include path has to exist: a wrong one is an error of the build files or of this check,
    and is not to be found out from a header that happens to be missing. They are the same for
    every unit of a target, so they are checked once, before the first unit is compiled.

    waf keeps two kinds of include paths apart. The taskgen's includes are relative to the
    directory of its wscript; conf.env.INCLUDES and the INCLUDES_<name> of every uselib in
    ``use`` go on the command line as given, relative to the root the compiler runs in. The
    stand-ins of the check come last.
    """
    arguments = ["-I" + existing(tree, include, target) for include in PASS_INCLUDES[pass_name] + target["env_includes"]]
    arguments += ["-I" + existing(tree / target["directory"], include, target) for include in target["includes"]]
    return arguments + ["-I" + path for path in standins]


def compile_command(compiler: str, unit: str, obj: Path, target: dict, pass_name: str, includes: list[str],
                    audit: bool = False) -> list[str]:
    """The command of one unit: the compile, whose warnings are off as in the build, or the
    syntax-only compile of the ULONG audit, which keeps the two checks it reads on."""
    common = [f"-D{define}" for define in PASS_DEFINES[pass_name] + target["defines"]] + includes
    base = [compiler, "-std=c++11", "-fpermissive", "-fPIC", "-pthread", "-fsigned-char"]
    if audit:
        return base + AUDIT_FLAGS + [unit] + common
    return base + ["-w", "-fno-crash-diagnostics", "-c", unit, "-o", str(obj)] + common


def ulong_audit(command: list[str], cwd: Path) -> list[str]:
    """What clang's narrowing and format checks say about ULONG in one unit, each line once."""
    try:
        process = subprocess.run(command, cwd=str(cwd), capture_output=True)
    except OSError:
        return []
    found: list[str] = []
    for line in process.stderr.decode("utf-8", "replace").splitlines():
        if " warning: " in line and any(pattern.search(line) for pattern in ULONG_DIAGNOSTICS):
            if line.strip() not in found:
                found.append(line.strip())
    return found[:20]


def compile_unit(job: tuple[str, Path, Path, str, dict, str, list[str], bool, bool]) -> dict:
    compiler, tree, obj, unit, target, pass_name, includes, verbose, audit = job
    command = compile_command(compiler, unit, obj, target, pass_name, includes)
    try:
        process = subprocess.run(command, cwd=str(tree / target["directory"]), capture_output=True)
    except OSError as error:
        return {"target": target["name"], "unit": unit, "status": "failed", "errors": [str(error)], "command": command}
    text = process.stderr.decode("utf-8", "replace")
    errors = [line for line in text.splitlines() if " error:" in line or "fatal error:" in line]
    status = "compiled" if process.returncode == 0 and obj.is_file() else "failed"
    if status == "failed" and errors and all(HOST_HEADERS[pass_name].search(line) for line in errors):
        status = "apple-sdk"
    result = {"target": target["name"], "unit": unit, "status": status, "errors": errors, "command": command}
    # The audit reads a unit the host compiled; one that stopped at a header of the SDK would
    # report on its first part alone.
    if audit and status == "compiled":
        result["ulong_diagnostics"] = ulong_audit(
            compile_command(compiler, unit, obj, target, pass_name, includes, audit=True), tree / target["directory"])
    if verbose:
        print(f"[{status}] {target['name']}/{unit}", flush=True)
    return result


def nm_names(objects: list[Path]) -> tuple[set[str], set[str]]:
    """The symbol names of the objects, as (defined somewhere among them, undefined everywhere).

    nm lists every symbol with a type letter: ``U`` is a reference the object leaves to the link,
    and every other letter is a definition, a common block or a weak default, all of which the
    link resolves among these objects."""
    defined: set[str] = set()
    undefined: set[str] = set()
    for obj in objects:
        output = subprocess.run(["nm", str(obj)], capture_output=True, check=False).stdout.decode()
        for line in output.splitlines():
            fields = line.split()
            if len(fields) < 2:
                continue
            (undefined if fields[-2] in ("U", "u") else defined).add(fields[-1])
    return defined, undefined - defined


def undefined_symbols(objects: list[Path]) -> list[str]:
    """What the objects ask for and none of them has: what the link has to find elsewhere."""
    return sorted(nm_names(objects)[1])


def demangle(names: list[str]) -> dict[str, str]:
    if not names:
        return {}
    output = subprocess.run(["c++filt"], input="\n".join(names).encode(), capture_output=True, check=False).stdout
    return dict(zip(names, output.decode("utf-8", "replace").splitlines()))


def summarize(names: dict[str, str]) -> dict[str, list[str]]:
    """What the D3D9 units ask for, by who serves it. The module's Win32 calls and its Apple file
    are compiled in the same pass, so what they serve is defined; the library is not linked here,
    and its exports are the ones to read the list for."""
    groups = {"library exports": [], "D3DX": [], "Win32 calls": [], "module Apple file": [], "SDL": [], "other": []}
    for raw, name in names.items():
        if "Direct3DCreate9" in name or name.startswith("d3d9metal_") or name.startswith("D3DPERF_"):
            groups["library exports"].append(name)
        elif name.startswith("D3DX"):
            groups["D3DX"].append(name)
        elif name.startswith(("D3D9Metal_GetCacheDirectory", "D3D9Metal_GetScreenMode",
                              "D3D9Metal_GetRecommendedWorkingSetSize", "IOS_GetScreenPixelSize")):
            groups["module Apple file"].append(name)
        elif any(word in name for word in ("GetClientRect", "ClientToScreen", "IsIconic", "Sleep", "GlobalMemoryStatus",
                                          "GetCurrentThread", "SetThreadAffinityMask", "GUID::", "GetDC", "ReleaseDC")):
            groups["Win32 calls"].append(name)
        elif "SDL_" in name:
            groups["SDL"].append(name)
        else:
            groups["other"].append(name)
    return {group: items for group, items in groups.items() if items}


def compile_pass(compiler: str, tree: Path, objects: Path, targets: list[dict], pass_name: str, workers: int,
                 symbols: bool, verbose: bool, standins: list[str]) -> dict:
    """Compile the units of the targets in one pass; return what came out of it."""
    # The include paths first, once per target: one that is not there ends the pass before any
    # unit is compiled, as a missing tree or a wrong build file, not as a unit that failed.
    includes = {target["name"]: include_arguments(tree, target, pass_name, standins) for target in targets}
    # The ULONG audit is of the profile; the unpatched tree has the POSIX ULONG.
    audit = not pass_name.endswith("-baseline")
    jobs = [(compiler, tree, objects / target["name"] / (unit + ".o"), unit, target, pass_name,
             includes[target["name"]], verbose, audit)
            for target in targets for unit in target["units"]]
    for job in jobs:
        job[2].parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(jobs)))) as pool:
        results = list(pool.map(compile_unit, jobs))
    counts = {"compiled": 0, "failed": 0, "apple-sdk": 0}
    for result in results:
        counts[result["status"]] += 1
    summary = {"targets": {target["name"]: len(target["units"]) for target in targets}, "units": len(results),
               **counts, "failures": [], "unit_status": {}}
    if standins:
        summary["host_standins"] = [STANDIN_NAME]
    for result in results:
        summary["unit_status"].setdefault(result["target"], {})[result["unit"]] = result["status"]
        if result["status"] == "failed":
            summary["failures"].append({"target": result["target"], "unit": result["unit"], "errors": result["errors"][:12]})
    if audit:
        # Per unit of the profile that compiled: what the two checks said about ULONG, empty when
        # nothing. Units that did not compile are not in it.
        summary["ulong_narrowing"] = {f"{result['target']}/{result['unit']}": result["ulong_diagnostics"]
                                      for result in results if result["status"] == "compiled"}
    if symbols and not pass_name.endswith("-baseline"):
        # The reference the target leaves to the link: asked for by its objects and defined by
        # none. A unit that failed to compile leaves its definitions out, so its names are read
        # as requests until it compiles.
        shaderapi = next((target for target in targets if target["name"] == "shaderapidx9"), None)
        if shaderapi is not None:
            d3d = [objects / "shaderapidx9" / (unit + ".o") for unit in shaderapi["units"]]
            d3d = [obj for obj in d3d if obj.is_file() and "abi_check" not in obj.name]
            names = demangle(undefined_symbols(d3d))
            summary["shaderapidx9_undefined"] = summarize(names) if names else {}
    return summary


def attribute_failures(report: dict) -> None:
    # Says next to every failure of a profile pass what the same unit did in the unpatched tree.
    # One that failed there as well fails because of the host: the same compiler, the same
    # missing header. One that compiled there fails because of the profile.
    for pass_name, summary in report.get("passes", {}).items():
        baseline = report["passes"].get(pass_name + "-baseline", {}).get("unit_status", {})
        for failure in summary.get("failures", []):
            failure["baseline"] = baseline.get(failure["target"], {}).get(failure["unit"], "not compiled")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--upstream", type=Path, default=Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)))
    parser.add_argument("--work", type=Path, help="keep and reuse the tree here (default: a temporary directory)")
    parser.add_argument("--source-tree", type=Path, help="an exported, unpatched tree to copy instead of git archive")
    parser.add_argument("--pass", dest="passes", choices=("linux", "ios", "all"), default="all")
    parser.add_argument("--target", dest="targets", action="append", choices=list(TARGETS) + ["engine"])
    parser.add_argument("--engine", choices=("graphics", "all"), default="graphics",
                        help="engine units: the ones that name the graphics API or the profile edits (default), "
                             "or every unit of the target")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "clang++"))
    parser.add_argument("--baseline", action="store_true", help="also compile the ToGL build of the unpatched tree")
    parser.add_argument("--symbols", action="store_true", help="list the undefined symbols of the shaderapidx9 objects")
    parser.add_argument("--verbose", action="store_true")
    options = parser.parse_args(argv)

    passes = ["linux", "ios"] if options.passes == "all" else [options.passes]
    if options.baseline:
        passes = [name for pass_name in passes for name in (pass_name, pass_name + "-baseline")]
    wanted = options.targets or list(TARGETS) + ["engine"]
    directory = options.work or Path(tempfile.mkdtemp(prefix="d3d9metal-profile-"))
    report = {"compiler": options.compiler, "work": str(directory), "passes": {}}
    failed, not_run = False, False
    try:
        run(options.compiler, "--version")
        for pass_name in passes:
            tree = directory / pass_name
            try:
                if not (tree / "wscript").is_file():
                    if options.source_tree:
                        # As git holds the tree: its symbolic links stay links.
                        copy_tree(options.source_tree, tree)
                    else:
                        require_upstream(options.upstream.resolve())
                        export_tree(options.upstream.resolve(), tree)
                if not pass_name.endswith("-baseline"):
                    # Also on a kept tree (--work): the transformation is idempotent, and this applies
                    # the current revision of it to a tree an earlier run left behind.
                    applied = subprocess.run([sys.executable, str(HERE / "patch_d3d9metal_profile.py"), str(tree)],
                                             capture_output=True, text=True)
                    if applied.returncode != 0:
                        raise RuntimeError(f"patch_d3d9metal_profile.py failed on {tree}:\n{applied.stderr.strip()}")
                    # The report on stdout is the only thing on stdout; the patch prints on request.
                    if options.verbose:
                        print(applied.stdout.strip(), flush=True)
                if pass_name.endswith("-baseline"):
                    # The unpatched tree has no module: its ABI checks are not among its units.
                    values, with_module = baseline_values(tree), False
                else:
                    values, with_module = profile_values(tree), True
                targets = [target for target in profile_units(tree, values, with_module, options.engine)
                           if target["name"] in wanted]
                summary = compile_pass(options.compiler, tree, directory / (pass_name + ".obj"), targets, pass_name,
                                       options.jobs, options.symbols, options.verbose, host_standins(directory, pass_name))
            except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
                # The pass was not compiled: its tree, its patch or its build files did not answer.
                # It is recorded as such, and what the other passes did is kept.
                report["passes"][pass_name] = {"error": str(error)}
                not_run = True
                continue
            report["passes"][pass_name] = summary
            failed |= summary["failed"] > 0
    except Exception as error:  # the report is printed with whatever the passes did until here
        traceback.print_exc()
        report["fatal"] = f"{type(error).__name__}: {error}"
        not_run = True
    finally:
        attribute_failures(report)
        if options.work is None:
            shutil.rmtree(directory, ignore_errors=True)
    print(json.dumps(report, indent=1))
    return 2 if not_run else (1 if failed else 0)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
