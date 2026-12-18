#!/usr/bin/env python3
"""Retarget the pinned iOS build scripts at the Simulator SDK.

``scripts/ios/build-deps.sh`` and ``scripts/ios/package-ipa.sh`` are written
for a device build only: they ask ``xcrun`` for the ``iphoneos`` SDK, compile
for ``aarch64-apple-ios`` and configure waf without ``--simulator``. The
Simulator runtime gate needs exactly these two scripts to produce an
``arm64-apple-ios-simulator`` build of the same sources with the same
packaging, so instead of copying their ~300 lines into a second script this
transformation swaps the SDK query, the compiler target and the declared
platform in a tree that is built for the Simulator only. ``./waf configure``
then receives ``--ios --simulator --togles --angle``, which makes
``scripts/waifulib/xcompile.py`` select the ``iphonesimulator`` SDK and the
``aarch64-apple-ios-simulator`` target by itself.

Apply it only to a tree dedicated to the Simulator build. The device job keeps
running the unmodified scripts, and ``audit_renderer_backend.py`` reads the
device form of ``package-ipa.sh``, so audits must run before this
transformation. ``ci/phase3-ios/test_ios_simulator.py`` exports the pinned
files and checks every replacement.
"""

from __future__ import annotations

import sys
from pathlib import Path

DEVICE_SDK_QUERY = b"xcrun --sdk iphoneos --show-sdk-path"
SIMULATOR_SDK_QUERY = b"xcrun --sdk iphonesimulator --show-sdk-path"
DEVICE_TARGET = b"--target=aarch64-apple-ios -mios-version-min=12.0"
SIMULATOR_TARGET = b"--target=aarch64-apple-ios-simulator -mios-simulator-version-min=12.0"
DEVICE_PLATFORM = b"<string>iPhoneOS</string>"
SIMULATOR_PLATFORM = b"<string>iPhoneSimulator</string>"
WAF_DEVICE_FLAGS = b"\t--ios --togles --angle \\\n"
WAF_SIMULATOR_FLAGS = b"\t--ios --simulator --togles --angle \\\n"

# Relative path -> (original bytes, replacement bytes, expected occurrences).
RETARGETS: dict[str, tuple[tuple[bytes, bytes, int], ...]] = {
    "scripts/ios/ios.toolchain.cmake": (
        (b"set(CMAKE_OSX_SYSROOT iphoneos)", b"set(CMAKE_OSX_SYSROOT iphonesimulator)", 1),
        (DEVICE_TARGET, SIMULATOR_TARGET, 2),
    ),
    "scripts/ios/build-deps.sh": (
        (DEVICE_SDK_QUERY, SIMULATOR_SDK_QUERY, 1),
        (
            DEVICE_TARGET + b' -isysroot "$SDKROOT"',
            SIMULATOR_TARGET + b' -isysroot "$SDKROOT"',
            1,
        ),
        (DEVICE_PLATFORM, SIMULATOR_PLATFORM, 1),
    ),
    "scripts/ios/package-ipa.sh": (
        (DEVICE_SDK_QUERY, SIMULATOR_SDK_QUERY, 1),
        (WAF_DEVICE_FLAGS, WAF_SIMULATOR_FLAGS, 1),
    ),
    "launcher_main/ios/Info.plist": (
        (b"\t\t" + DEVICE_PLATFORM + b"\n", b"\t\t" + SIMULATOR_PLATFORM + b"\n", 1),
    ),
}


def replace_exact(source: Path, original: bytes, replacement: bytes, count: int) -> bool:
    """Replace ``count`` occurrences of ``original``. True when the file was rewritten."""
    try:
        data = source.read_bytes()
    except OSError as error:
        raise RuntimeError(f"cannot read {source}: {error.strerror or error}") from error
    if original not in data:
        if data.count(replacement) != count:
            raise RuntimeError(f"expected {count} occurrence(s) of {replacement!r} in {source}")
        return False
    if data.count(original) != count or replacement in data:
        raise RuntimeError(f"expected exactly {count} occurrence(s) of {original!r} in {source}")
    source.write_bytes(data.replace(original, replacement))
    return True


def transform(root: Path) -> dict[str, bool]:
    """Retarget every file below ``root``; returns the file -> changed map."""
    changed: dict[str, bool] = {}
    for relative, replacements in RETARGETS.items():
        rewritten = False
        for original, replacement, count in replacements:
            rewritten |= replace_exact(root / relative, original, replacement, count)
        changed[relative] = rewritten
    return changed


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory-built-for-the-simulator>", file=sys.stderr)
        return 2
    try:
        changed = transform(Path(sys.argv[1]))
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    for relative, rewritten in changed.items():
        print(f"{relative}: " + ("retargeted at the Simulator SDK." if rewritten else "already retargeted."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
