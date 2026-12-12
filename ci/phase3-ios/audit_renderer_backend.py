#!/usr/bin/env python3
"""Audit the pinned Source renderer backend inputs without claiming a build."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
PINNED_THIRDPARTY = "c5b901ecef515ea068fa8b8a19ca5cd5353905cb"
ANGLE_DEVICE_ASSET_SHA256 = "d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564"
ANGLE_SIMULATOR_ASSET_SHA256 = "dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b"
REQUIRED_FILES = (
    "launcher/launcher.cpp",
    "materialsystem/cmaterialsystem.cpp",
    "materialsystem/wscript",
    "materialsystem/shaderapidx9/wscript",
    "materialsystem/shaderapidx9/shaderdevicedx8.cpp",
    "materialsystem/shaderapidx9/shaderapidx8.cpp",
    "togles/wscript",
    "togl/wscript",
    "appframework/sdlmgr.cpp",
    "scripts/ios/fetch-angle.sh",
    "scripts/ios/build-deps.sh",
    ".gitmodules",
    "public/togl/rendermechanism.h",
    "public/togles/rendermechanism.h",
)


def git_output(source: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(source), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path, help="pinned upstream checkout")
    parser.add_argument("--output", type=Path, help="write the JSON report to this path")
    args = parser.parse_args()
    source = args.upstream.resolve()

    try:
        revision = git_output(source, "rev-parse", "HEAD")
        object_format = git_output(source, "rev-parse", "--show-object-format")
        submodules = git_output(source, "submodule", "status")
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: upstream checkout cannot be inspected: {exc}", file=sys.stderr)
        return 2

    missing = [relative for relative in REQUIRED_FILES if not (source / relative).is_file()]
    thirdparty = source / "thirdparty"
    thirdparty_present = thirdparty.is_dir() and any(thirdparty.iterdir())
    thirdparty_revision = None
    if thirdparty_present:
        thirdparty_revision = git_output(thirdparty, "rev-parse", "HEAD")

    sdl_build = (source / "scripts/ios/build-deps.sh").read_text(encoding="utf-8")
    angle_fetch = (source / "scripts/ios/fetch-angle.sh").read_text(encoding="utf-8")
    package_script = (source / "scripts/ios/package-ipa.sh").read_text(encoding="utf-8")
    shader_device = (source / "materialsystem/shaderapidx9/shaderdevicedx8.cpp").read_text(
        encoding="utf-8", errors="replace"
    )
    launcher = (source / "launcher/launcher.cpp").read_text(encoding="utf-8")
    sdl_manager = (source / "appframework/sdlmgr.cpp").read_text(encoding="utf-8")
    togles_license = (source / "togles/linuxwin/dxabstract.cpp").read_text(
        encoding="utf-8", errors="replace"
    )
    sdl_version_header = source / "thirdparty/SDL-src/include/SDL_version.h"
    sdl_version_text = (
        sdl_version_header.read_text(encoding="utf-8") if sdl_version_header.is_file() else ""
    )

    def version_component(macro: str) -> str | None:
        prefix = f"#define {macro}"
        return next(
            (line.split()[-1] for line in sdl_version_text.splitlines() if line.startswith(prefix)),
            None,
        )

    findings = {
        "M1B-A": "VERIFIED_SOURCE_AUDIT",
        "upstream_revision": revision,
        "expected_revision": PINNED_UPSTREAM,
        "git_object_format": object_format,
        "required_files_missing": missing,
        "thirdparty_content_present": thirdparty_present,
        "thirdparty_revision": thirdparty_revision,
        "expected_thirdparty_revision": PINNED_THIRDPARTY,
        "sdl_source_version": ".".join(
            filter(
                None,
                (
                    version_component("SDL_MAJOR_VERSION"),
                    version_component("SDL_MINOR_VERSION"),
                    version_component("SDL_PATCHLEVEL"),
                ),
            )
        ) or None,
        "sdl_license_present": (source / "thirdparty/SDL-src/LICENSE.txt").is_file(),
        "submodule_status": submodules.splitlines(),
        "launcher_selects_shaderapidx9": '"shaderapidx9" DLL_EXT_STRING' in launcher,
        "materialsystem_loads_shader_module": "Sys_LoadModule( pShaderDLL )" in (
            source / "materialsystem/cmaterialsystem.cpp"
        ).read_text(encoding="utf-8"),
        "shader_device_has_gl_abstraction_branches": "DX_TO_GL_ABSTRACTION" in shader_device,
        "shader_device_calls_direct3d_create9": "Direct3DCreate9(" in shader_device,
        "ios_sdl_path_requests_angle_metal": (
            "EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE" in sdl_manager
            and "SDL_Metal_CreateView" in sdl_manager
            and "eglCreateWindowSurface" in sdl_manager
        ),
        "sdl_framework_packaged_as_dynamic_framework": "clang -dynamiclib" in sdl_build,
        "angle_archive_tag": next(
            (
                line.split(":-", 1)[1].split("}", 1)[0].strip('"')
                for line in angle_fetch.splitlines()
                if line.startswith("ANGLE_RELEASE_TAG=") and ":-" in line
            ),
            None,
        ),
        "angle_archive_sha256_pinned": "shasum -a 256" in angle_fetch,
        "angle_device_asset_sha256_from_release_metadata": ANGLE_DEVICE_ASSET_SHA256,
        "angle_simulator_asset_sha256_from_release_metadata": ANGLE_SIMULATOR_ASSET_SHA256,
        "angle_builds_from_source": "cmake --build" in angle_fetch or "ninja" in angle_fetch,
        "togles_license_marker": "TOGL CODE LICENSE" in togles_license,
        "upstream_ios_package_selects_togles_angle": (
            "--ios --togles --angle" in package_script and "--sdl2=" in package_script
        ),
        "runtime_build_verified": False,
        "graphics_device_verified": False,
        "source_first_frame_verified": False,
    }

    errors = []
    if revision != PINNED_UPSTREAM:
        errors.append(f"upstream revision mismatch: expected {PINNED_UPSTREAM}, got {revision}")
    if missing:
        errors.append("required pinned renderer source files are missing")
    if thirdparty_revision is not None and thirdparty_revision != PINNED_THIRDPARTY:
        errors.append(
            f"thirdparty submodule mismatch: expected {PINNED_THIRDPARTY}, got {thirdparty_revision}"
        )

    report = json.dumps(findings, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8", newline="\n")
    print(report, end="")

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
