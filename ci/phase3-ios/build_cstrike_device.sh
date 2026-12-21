#!/usr/bin/env bash
# Private iPhoneOS build of the engine only. See --help for the local inputs.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: bash ci/phase3-ios/build_cstrike_device.sh <engine-clone> <mtld3d-clone> <new-run-dir>

Builds GAME=cstrike RENDERER=d3d9metal for iPhoneOS arm64 (iOS 16.0).
Supply local clones at the exact pins, including the engine's initialized
thirdparty, ivp and lib submodules. Only committed content is used.
The run directory must not exist; its parent must exist. Use a path without
whitespace for the run directory (the upstream packaging script requires it).
Requires macOS with Xcode/iphoneos, CMake, Python 3 and Rust stable via rustup
with aarch64-apple-ios. Cargo may download crates from the pinned lockfile.

The run directory contains private build trees, logs and pin/toolchain records.
On success it contains CSSource-iOS-cstrike-1.1-build-<version>.ipa and SHA256SUMS.txt.
GitHub Actions supplies the build number. For local builds, set
CSSOURCE_BUILD_VERSION explicitly to a newer numeric major.minor.patch.
The upstream packager uses ad-hoc signing. No account, signing credentials,
provisioning profile or game data is used by this wrapper.
EOF
}

fail() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

if [[ $# -eq 1 && ( $1 == --help || $1 == -h ) ]]; then
  usage
  exit 0
fi
if [[ $# -ne 3 || -z $1 || -z $2 || -z $3 || $1 == -* || $2 == -* || $3 == -* ]]; then
  usage >&2
  exit 2
fi

[[ "$(uname -s)" == Darwin ]] || fail 'requires macOS with the Xcode iPhoneOS SDK'
# xcrun and the upstream scripts select their SDK explicitly. An exported
# iPhoneOS sysroot would also reach host tools (e.g. Rust proc-macro builds).
unset SDKROOT
command -v xcrun >/dev/null || fail 'xcrun was not found; install and select Xcode'
sdkroot="$(xcrun --sdk iphoneos --show-sdk-path)" || fail 'iPhoneOS SDK unavailable; select an Xcode installation'
[[ "$sdkroot" == /* && -d "$sdkroot" ]] || fail "iPhoneOS SDK is not a directory: $sdkroot"
sdkversion="$(xcrun --sdk iphoneos --show-sdk-version)" || fail 'cannot read iPhoneOS SDK version'
[[ "$sdkversion" =~ ^([0-9]+)(\.[0-9]+)*$ ]] || fail "unexpected iPhoneOS SDK version: $sdkversion"
(( 10#${BASH_REMATCH[1]} >= 16 )) || fail "iPhoneOS SDK $sdkversion is older than 16.0"
xcrun --sdk iphoneos --find clang >/dev/null || fail 'no compiler for iPhoneOS'
for tool in git python3 cmake make cargo rustc rustup xcodebuild codesign ditto shasum; do
  command -v "$tool" >/dev/null || fail "required tool not found: $tool"
done
# Bundle versions must be numeric and increase on reruns. Split the Actions
# run number so each component stays within Apple's documented bounds.
export CSSOURCE_RELEASE_VERSION=1.1
if [[ -n "${GITHUB_RUN_NUMBER:-}" ]]; then
  [[ "$GITHUB_RUN_NUMBER" =~ ^[1-9][0-9]{0,5}$ && "${GITHUB_RUN_ATTEMPT:-}" =~ ^[1-9][0-9]?$ ]] \
    || fail 'invalid GitHub run number or attempt'
  run_number=$((10#$GITHUB_RUN_NUMBER))
  export CSSOURCE_BUILD_VERSION="$((2 + run_number / 100)).$((run_number % 100)).$GITHUB_RUN_ATTEMPT"
fi
[[ "${CSSOURCE_BUILD_VERSION:-}" =~ ^[1-9][0-9]{0,3}\.(0|[1-9][0-9]?)\.(0|[1-9][0-9]?)$ && \
   "${CSSOURCE_BUILD_VERSION%%.*}" != 1 ]] || fail 'set CSSOURCE_BUILD_VERSION to a numeric major.minor.patch newer than 1.0'
export CSSOURCE_BUILD_VERSION
ipa="CSSource-iOS-cstrike-$CSSOURCE_RELEASE_VERSION-build-$CSSOURCE_BUILD_VERSION.ipa"

rust_version="$(rustc +stable --version)" || fail 'Rust stable is not installed through rustup'
rust_targets="$(rustup target list --installed --toolchain stable)" || fail 'cannot check Rust targets'
grep -qx aarch64-apple-ios <<< "$rust_targets" || fail 'install the stable aarch64-apple-ios Rust target'

# Keep repository selection, checkout filters and hooks independent of the
# invoking shell and machine's Git configuration. Forbid lazy network fetches.
git_local_vars="$(git rev-parse --local-env-vars)"
while IFS= read -r variable; do
  unset "$variable"
done <<< "$git_local_vars"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_COUNT=0
export GIT_NO_REPLACE_OBJECTS=1 GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL=file GIT_OPTIONAL_LOCKS=0
unset CDPATH

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
engine_input="$(cd -- "$1" && pwd -P)" || fail "not a directory: $1"
mtld3d_input="$(cd -- "$2" && pwd -P)" || fail "not a directory: $2"

# Match the device job's pins and the archive helper's mtld3d pin.
engine_sha=efda7d36c57215bcb0f1e676341e77c448b91a90
thirdparty_sha=c5b901ecef515ea068fa8b8a19ca5cd5353905cb
ivp_sha=47533475e01cbff05fbc3bbe8b4edc485f292cea
lib_sha=86a66ee92d9fda0a09f54a435e850faa7ab5d0fa
mtld3d_sha=101f37d3d45c760e95e20176f758b9d309c23885

require_pin() {
  local source="$1" pin="$2" top actual
  top="$(git -C "$source" rev-parse --show-toplevel)" || fail "not a Git checkout: $source"
  [[ "$top" -ef "$source" ]] || fail "not a checkout root (initialize missing submodules): $source"
  actual="$(git -C "$source" rev-parse --verify HEAD)" || fail "cannot read HEAD: $source"
  [[ "$actual" == "$pin" ]] || fail "$source is at $actual; expected $pin"
}

require_pin "$engine_input" "$engine_sha"
for submodule in thirdparty ivp lib; do
  case "$submodule" in
    thirdparty) pin="$thirdparty_sha" ;;
    ivp) pin="$ivp_sha" ;;
    lib) pin="$lib_sha" ;;
  esac
  # Do not let a substituted directory symlink masquerade as an initialized submodule.
  [[ ! -L "$engine_input/$submodule" ]] || fail "symlink in place of submodule: $submodule"
  require_pin "$engine_input/$submodule" "$pin"
done
require_pin "$mtld3d_input" "$mtld3d_sha"

out_parent="$(cd -- "$(dirname -- "$3")" && pwd -P)" || fail "run directory parent must exist: $3"
out="$out_parent/$(basename -- "$3")"
[[ "$out" != *[[:space:]]* ]] || fail "run directory must not contain whitespace: $out"
[[ ! -e "$out" && ! -L "$out" ]] || fail "run directory already exists: $out"
ancestor="$out_parent"
while :; do
  [[ ! "$ancestor" -ef "$engine_input" && ! "$ancestor" -ef "$mtld3d_input" ]] \
    || fail 'run directory must be outside the input clones'
  [[ "$ancestor" == / ]] && break
  ancestor="$(dirname -- "$ancestor")"
done

# Make the run private and claim its directory with one mkdir (never reuse it).
umask 077
mkdir -- "$out" || fail "cannot create a fresh run directory: $out"
mkdir -- "$out/logs"
trap 'rc=$?; if ((rc != 0)); then printf "Build failed (exit %s); run directory: %s\n" "$rc" "$out" >&2; fi' EXIT

export IPHONEOS_DEPLOYMENT_TARGET=16.0
export GAME=cstrike RENDERER=d3d9metal BUILD_VARIANT=release PROD=0
export BUNDLE_NAME=SourceEngine BUNDLE_ID=com.v0idx9.sourceengine.cstrike
unset MAKEFLAGS MFLAGS MAKEFILES CARGO_TARGET_DIR CARGO_BUILD_TARGET_DIR RUST_STABLE

{
  printf 'engine=%s\nthirdparty=%s\nivp=%s\nlib=%s\nmtld3d=%s\n' \
    "$engine_sha" "$thirdparty_sha" "$ivp_sha" "$lib_sha" "$mtld3d_sha"
  printf 'game=%s\nrenderer=%s\nsdk=iphoneos\nsdk_path=%s\nsdk_version=%s\ntarget=arm64\ndeployment_target=%s\n' \
    "$GAME" "$RENDERER" "$sdkroot" "$sdkversion" "$IPHONEOS_DEPLOYMENT_TARGET"
  printf 'release_version=%s\nbuild_version=%s\nartifact=%s\n' \
    "$CSSOURCE_RELEASE_VERSION" "$CSSOURCE_BUILD_VERSION" "$ipa"
} > "$out/manifest.txt"
{
  sw_vers
  xcodebuild -version
  xcrun --sdk iphoneos clang --version
  cmake --version
  python3 --version
  printf '%s\n' "$rust_version"
  cargo +stable --version
} 2>&1 | tee "$out/logs/toolchain.txt"

snapshot() {
  local source="$1" dest="$2" pin="$3"
  # Fetch into a new object store from a local path only; no original worktree,
  # refs, hooks, hardlinks or alternates are carried into the build.
  git init -q --template= "$dest"
  git -C "$dest" -c gc.auto=0 fetch --no-tags --no-recurse-submodules --depth=1 "$source" "$pin"
  git -C "$dest" -c core.autocrlf=false -c core.symlinks=true checkout -q --detach "$pin"
  require_pin "$dest" "$pin"
}

upstream="$out/source"
mtld3d="$out/mtld3d"
snapshot "$engine_input" "$upstream" "$engine_sha"
snapshot "$engine_input/thirdparty" "$upstream/thirdparty" "$thirdparty_sha"
snapshot "$engine_input/ivp" "$upstream/ivp" "$ivp_sha"
snapshot "$engine_input/lib" "$upstream/lib" "$lib_sha"
snapshot "$mtld3d_input" "$mtld3d" "$mtld3d_sha"

# Keep the device job's patch/audit order; the audits inspect pre-profile files.
# Do not fetch ANGLE assets or run either Simulator helper.
{
  python3 "$here/../tier1-ios/apply_ios_patches.py" "$upstream"
  python3 "$here/apply_phase3_patches.py" "$upstream"
  python3 "$here/patch_waf_missing_vscript.py" "$upstream"
  python3 "$here/patch_vscript_guard.py" "$upstream"
  python3 "$here/generate_spawn_helper_header.py" "$upstream"
  python3 "$here/patch_devshot_local_player.py" "$upstream"
  python3 "$here/patch_point_template_portal_apis.py" "$upstream"
  python3 "$here/patch_non_portal_vscript.py" "$upstream"
  python3 "$here/patch_waf_continue_on_error.py" "$upstream"
  python3 "$here/audit_renderer_backend.py" "$upstream" --output "$out/renderer-backend-audit.json"
  python3 "$here/audit_togles_surface.py" "$upstream" --output "$out/togles-call-surface.json"
  python3 "$here/patch_ios_angle_bundle_load.py" "$upstream"
  python3 "$here/patch_ios_skip_reexec.py" "$upstream"
  python3 "$here/patch_ios_exit_after_launcher.py" "$upstream"
  python3 "$here/patch_ios_fatal_error_markers.py" "$upstream"
  python3 "$here/patch_d3d9metal_profile.py" "$upstream"
  python3 "$here/patch_ios_default_game.py" "$upstream"
  python3 "$here/patch_ios_mobile_input.py" "$upstream"
  python3 "$here/patch_ios_performance.py" "$upstream"
} 2>&1 | tee "$out/logs/patches.txt"

bash "$upstream/scripts/ios/build-deps.sh" 2>&1 | tee "$out/logs/dependencies.txt"
CSSOURCE_MTLD3D_PRIVATE_TEXTURE_PATCH=1 bash "$here/build_d3d9metal.sh" "$upstream" "$mtld3d" 2>&1 | tee "$out/logs/d3d9metal.txt"
git -C "$mtld3d" diff --exit-code HEAD -- native/Cargo.lock || fail 'Cargo changed the pinned lockfile'

require_arm64() {
  local binary="$1" archs
  [[ -s "$binary" ]] || fail "missing or empty binary: $binary"
  archs="$(xcrun lipo -archs "$binary")" || fail "cannot inspect architecture: $binary"
  [[ "$archs" == arm64 ]] || fail "expected arm64, got $archs: $binary"
}

require_arm64 "$upstream/lib/darwin/aarch64/libd3d9metal.a"
bash "$upstream/scripts/ios/package-ipa.sh" 2>&1 | tee "$out/logs/engine.txt"

app="$upstream/Payload/SourceEngine.app"
upstream_ipa=game-SourceEngine-cstrike.ipa
[[ -s "$upstream/$upstream_ipa" ]] || fail "packager did not produce $upstream_ipa"
{
  python3 - "$app/Info.plist" "$BUNDLE_ID" "$CSSOURCE_RELEASE_VERSION" "$CSSOURCE_BUILD_VERSION" <<'PY'
import plistlib
import sys

with open(sys.argv[1], "rb") as stream:
    info = plistlib.load(stream)
for key, expected in {
    "CFBundleIdentifier": sys.argv[2],
    "CFBundleShortVersionString": sys.argv[3],
    "CFBundleVersion": sys.argv[4],
    "CFBundleExecutable": "hl2_launcher",
    "CFBundleSupportedPlatforms": ["iPhoneOS"],
    "MinimumOSVersion": "16.0",
    "CSSourceDefaultGame": "cstrike",
}.items():
    if info.get(key) != expected:
        sys.exit(f"unexpected {key}: expected {expected!r}, got {info.get(key)!r}")
    print(f"{key}={expected}")
PY
  for binary in hl2_launcher libshaderapidx9.dylib libclient.dylib libserver.dylib Frameworks/SDL2.framework/SDL2; do
    require_arm64 "$app/$binary"
  done
  xcrun nm -gU "$app/Frameworks/SDL2.framework/SDL2" > "$out/sdl-exports.txt"
  for symbol in CSSourceReadSafeArea CSSourceSetTouchResetEvent CSSourcePerformanceThermalState CSSourcePerformanceBundleVersion CSSourcePerformanceDocuments; do
    grep -Eq "[[:space:]]_${symbol}$" "$out/sdl-exports.txt" || fail "missing SDL UIKit bridge export: $symbol"
    printf 'SDL UIKit export: %s\n' "$symbol"
  done
  xcrun nm -gU "$app/libshaderapidx9.dylib" > "$out/shader-exports.txt"
  grep -Eq '[[:space:]]_CSSourceMetalPerf$' "$out/shader-exports.txt" || fail 'missing Metal telemetry export'
  printf 'Metal telemetry export: CSSourceMetalPerf\n'
  for binary in hl2_launcher libshaderapidx9.dylib; do
    build_version="$(xcrun vtool -show-build "$app/$binary")"
    printf '%s\n' "$build_version"
    grep -Eq '^[[:space:]]*platform IOS[[:space:]]*$' <<< "$build_version" || fail "not iPhoneOS: $binary"
    grep -Eq '^[[:space:]]*minos 16\.0(\.0)?[[:space:]]*$' <<< "$build_version" || fail "not iOS 16.0: $binary"
  done
  for framework in "$app/Frameworks/"*; do
    [[ "$framework" == "$app/Frameworks/SDL2.framework" ]] || fail "unexpected framework: $framework"
  done
  codesign --verify --deep --strict "$app"
} 2>&1 | tee "$out/logs/bundle-verification.txt"

mv -- "$upstream/$upstream_ipa" "$out/$ipa"
(cd "$out" && shasum -a 256 "$ipa") > "$out/SHA256SUMS.txt"
printf 'Local IPA: %s\n' "$out/$ipa"
