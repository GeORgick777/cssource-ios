#!/usr/bin/env python3
"""Download and inspect the pinned ANGLE iOS device/simulator release assets."""

from __future__ import annotations

import hashlib
import json
import plistlib
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path


RELEASE_TAG = "chromium-7151_rev1"
ASSETS = {
    "iphoneos": (
        "angle-iphoneos-arm64.tar.gz",
        "d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564",
        "iPhoneOS",
    ),
    "iphonesimulator": (
        "angle-iphonesimulator-arm64.tar.gz",
        "dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b",
        "iPhoneSimulator",
    ),
}
FRAMEWORKS = ("libEGL.framework", "libGLESv2.framework")


def command(*args: str) -> str:
    result = subprocess.run(args, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def main() -> int:
    if sys.platform != "darwin":
        print("ANGLE Mach-O platform verification requires macOS and xcrun", file=sys.stderr)
        return 2

    output = Path(sys.argv[1] if len(sys.argv) > 1 else "build/phase3/angle")
    output.mkdir(parents=True, exist_ok=True)
    report: dict[str, object] = {
        "release": f"https://github.com/kivy/angle-builder/releases/tag/{RELEASE_TAG}",
        "license": "ANGLE LICENSE in release archive (BSD-style, verify from extracted file)",
        "targets": {},
    }

    for sdk, (asset, expected_sha, platform) in ASSETS.items():
        archive = output / asset
        url = f"https://github.com/kivy/angle-builder/releases/download/{RELEASE_TAG}/{asset}"
        request = urllib.request.Request(url, headers={"User-Agent": "cssource-ios-ci"})
        with urllib.request.urlopen(request, timeout=120) as response, archive.open("wb") as target:
            target.write(response.read())

        actual_sha = hashlib.sha256(archive.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(f"{asset} SHA-256 mismatch: expected {expected_sha}, got {actual_sha}")

        extracted = output / sdk
        extracted.mkdir(exist_ok=True)
        with tarfile.open(archive, "r:gz") as bundle:
            for member in bundle.getmembers():
                candidate = (extracted / member.name).resolve()
                if extracted.resolve() not in candidate.parents and candidate != extracted.resolve():
                    raise ValueError(f"unsafe path in {asset}: {member.name}")
                if member.issym() or member.islnk() or member.isdev():
                    raise ValueError(f"unexpected non-regular entry in {asset}: {member.name}")
            bundle.extractall(extracted)

        license_path = extracted / "LICENSE"
        if not license_path.is_file():
            raise ValueError(f"{asset} has no top-level LICENSE")
        target_report: dict[str, object] = {
            "asset": asset,
            "sha256": actual_sha,
            "expected_sha256": expected_sha,
            "sdk_platform": platform,
            "license_file": str(license_path),
            "license_sha256": hashlib.sha256(license_path.read_bytes()).hexdigest(),
            "license_excerpt": license_path.read_text(encoding="utf-8", errors="replace")[:1200],
            "frameworks": {},
        }

        for header in ("EGL/egl.h", "EGL/eglext.h", "GLES2/gl2.h", "GLES3/gl3.h", "KHR/khrplatform.h"):
            if not (extracted / "include" / header).is_file():
                raise ValueError(f"{asset} is missing required public header include/{header}")

        for framework in FRAMEWORKS:
            binary_name = framework.removesuffix(".framework")
            framework_dir = extracted / framework
            binary = framework_dir / binary_name
            info_path = framework_dir / "Info.plist"
            if not binary.is_file() or not info_path.is_file():
                raise ValueError(f"{asset} lacks expected {framework} binary/Info.plist")
            info = plistlib.loads(info_path.read_bytes())
            if platform not in info.get("CFBundleSupportedPlatforms", []):
                raise ValueError(f"{framework} does not declare {platform}: {info}")
            architectures = command("xcrun", "lipo", "-archs", str(binary)).split()
            if architectures != ["arm64"]:
                raise ValueError(f"unexpected architectures in {binary}: {architectures}")
            minimum = info.get("MinimumOSVersion")
            if not minimum:
                raise ValueError(f"{framework} has no MinimumOSVersion")
            parsed_minimum = tuple(int(part) for part in minimum.split("."))
            if parsed_minimum > (12, 0):
                target_report.setdefault("deployment_target_warnings", []).append(
                    f"{framework} minimum iOS {minimum} exceeds upstream engine deployment target 12.0"
                )
            load_commands = command("xcrun", "otool", "-l", str(binary))
            metal_framework = "Metal.framework/Metal" in load_commands
            quartzcore_framework = "QuartzCore.framework/QuartzCore" in load_commands
            target_report["frameworks"][framework] = {
                "binary": str(binary),
                "architectures": architectures,
                "platform": info["CFBundleSupportedPlatforms"],
                "minimum_os": minimum,
                "bundle_version": info.get("CFBundleVersion"),
                "mach_o_load_commands": load_commands,
                "links_metal_framework": metal_framework,
                "links_quartzcore_framework": quartzcore_framework,
            }
        report["targets"][sdk] = target_report

    report_path = output / "angle-verification.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report_path.read_text(encoding="utf-8"), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
