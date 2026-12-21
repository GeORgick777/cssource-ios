#!/usr/bin/env bash
# Builds libd3d9metal.a, the Direct3D 9 library of the D3D9METAL profile, for iOS devices and
# puts it where the profile links it: <engine-source-directory>/lib/darwin/aarch64/libd3d9metal.a.
#
# usage: build_d3d9metal.sh <engine-source-directory> [<mtld3d-checkout>]
#   PROD=1  builds cargo's `production` profile instead of `release`, which `make native-ios`
#           builds by default (release keeps the debug assertions; see the Makefile of mtld3d)
#
#   <engine-source-directory>  the pinned engine tree with ci/phase3-ios/patch_d3d9metal_profile.py
#                              applied; the library goes into its lib/darwin/aarch64/
#   <mtld3d-checkout>          kanapitsas/mtld3d at MTLD3D_COMMIT; the default is MTLD3D_DIR, or
#                              research/upstream/kanapitsas-mtld3d-native of this repository
#
# The library is mtld3d's own `native-ios` target: cargo builds its crate `d3d9metal` for
# aarch64-apple-ios, and the staticlib of that build is the archive. mtld3d pins the deployment
# target to iOS 16.0 (native/.cargo/config.toml), so the profile builds and packages the engine
# for the same version (scripts/waifulib/xcompile.py, scripts/ios/package-ipa.sh).
#
# Needs macOS, Xcode and rustup with the aarch64-apple-ios target of the stable toolchain
# (`rustup target add --toolchain stable aarch64-apple-ios`). The checkout is left as it is:
# the build writes into its native/target/ only, except when the private device wrapper enables
# CSSOURCE_MTLD3D_PRIVATE_TEXTURE_PATCH=1 on its disposable snapshot.

set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "usage: $0 <engine-source-directory> [<mtld3d-checkout>]" >&2
  exit 2
fi

fail() {
  echo "error: $*" >&2
  exit 1
}

ENGINE_DIR="$(cd "$1" 2>/dev/null && pwd)" || fail "$1 is not a directory"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MTLD3D_DIR="${2:-${MTLD3D_DIR:-$(cd "$HERE/../.." && pwd)/research/upstream/kanapitsas-mtld3d-native}}"
# The commit the host contract of the profile is taken from (native/include/d3d9metal.h, kept
# byte-identical in ci/phase3-ios/d3d9metal): the library has to be the build of that commit.
MTLD3D_COMMIT=101f37d3d45c760e95e20176f758b9d309c23885
RUST_TARGET=aarch64-apple-ios
# `make native-ios` builds into native/target/<target>/<profile>/; PROD=1 selects `production`.
PROFILE_DIR="release"
[[ "${PROD:-0}" = 1 ]] && PROFILE_DIR="production"
BUILT="$MTLD3D_DIR/native/target/$RUST_TARGET/$PROFILE_DIR/libd3d9metal.a"
LIBRARY="lib/darwin/aarch64/libd3d9metal.a"

[[ "$(uname -s)" = Darwin ]] || fail "this script builds on macOS: it needs Xcode and the iOS SDK"
[[ -f "$ENGINE_DIR/materialsystem/shaderapidx9/d3d9metal/d3d9metal_d3d9.h" ]] \
  || fail "$ENGINE_DIR is not the D3D9METAL profile: apply ci/phase3-ios/patch_d3d9metal_profile.py first"
[[ -f "$MTLD3D_DIR/Makefile" && -f "$MTLD3D_DIR/native/d3d9metal/Cargo.toml" ]] \
  || fail "$MTLD3D_DIR is not a checkout of kanapitsas/mtld3d"
commit="$(git -C "$MTLD3D_DIR" rev-parse HEAD)" || fail "git found no commit in $MTLD3D_DIR"
[[ "$commit" = "$MTLD3D_COMMIT" ]] \
  || fail "$MTLD3D_DIR is at $commit; the profile is written against $MTLD3D_COMMIT"
[[ -z "$(git -C "$MTLD3D_DIR" status --porcelain --untracked-files=no)" ]] \
  || fail "$MTLD3D_DIR has local changes: the library would not be the build of $MTLD3D_COMMIT"
xcrun --sdk iphoneos --show-sdk-path >/dev/null || fail "no iOS SDK found: install Xcode"
rustc +stable --version >/dev/null 2>&1 || fail "no stable Rust toolchain through rustup"
rustup target list --installed --toolchain stable | grep -qx "$RUST_TARGET" \
  || fail "the Rust target $RUST_TARGET is not installed: rustup target add --toolchain stable $RUST_TARGET"

echo "=== Building libd3d9metal.a ($MTLD3D_COMMIT, $PROFILE_DIR) ==="
if [[ "${CSSOURCE_MTLD3D_PRIVATE_TEXTURE_PATCH:-0}" == 1 ]]; then
  python3 "$HERE/patch_mtld3d_ios_texture_trace.py" "$MTLD3D_DIR"
fi
make -C "$MTLD3D_DIR" native-ios PROD="${PROD:-0}"
[[ -s "$BUILT" ]] || fail "make native-ios produced no $BUILT"

mkdir -p "$ENGINE_DIR/lib/darwin/aarch64"
cp "$BUILT" "$ENGINE_DIR/$LIBRARY"
echo "=== libd3d9metal.a: $ENGINE_DIR/$LIBRARY ==="
shasum -a 256 "$ENGINE_DIR/$LIBRARY"
# What the device will load: the archive is expected to hold arm64 objects only.
xcrun lipo -archs "$ENGINE_DIR/$LIBRARY" || true
