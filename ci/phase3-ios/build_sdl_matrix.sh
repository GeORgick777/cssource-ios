#!/usr/bin/env bash
set -euo pipefail

UPSTREAM_DIR="${1:?usage: build_sdl_matrix.sh UPSTREAM_DIR OUTPUT_DIR}"
OUTPUT_DIR="${2:?usage: build_sdl_matrix.sh UPSTREAM_DIR OUTPUT_DIR}"
SDL_SOURCE="$UPSTREAM_DIR/thirdparty/SDL-src"
BUILD_ROOT="$OUTPUT_DIR/sdl-build"
DEPLOYMENT_TARGET="${IPHONEOS_DEPLOYMENT_TARGET:-12.0}"
JOBS="$(sysctl -n hw.ncpu)"

test "$(git -C "$UPSTREAM_DIR" rev-parse HEAD)" = \
  "efda7d36c57215bcb0f1e676341e77c448b91a90"
test "$(git -C "$UPSTREAM_DIR/thirdparty" rev-parse HEAD)" = \
  "c5b901ecef515ea068fa8b8a19ca5cd5353905cb"
grep -Eq '^#define SDL_MAJOR_VERSION[[:space:]]+2$' "$SDL_SOURCE/include/SDL_version.h"
grep -Eq '^#define SDL_MINOR_VERSION[[:space:]]+0$' "$SDL_SOURCE/include/SDL_version.h"
grep -Eq '^#define SDL_PATCHLEVEL[[:space:]]+17$' "$SDL_SOURCE/include/SDL_version.h"

mkdir -p "$BUILD_ROOT" "$OUTPUT_DIR/logs" "$OUTPUT_DIR/archives"

# Upstream's iOS script removes this warning promotion because a pinned SDL .m
# file violates it. Apply the same narrow, documented source adjustment to a
# temporary copy so both target builds use an identical source snapshot.
PATCHED_SOURCE="$BUILD_ROOT/SDL-src"
rm -rf "$PATCHED_SOURCE"
ditto "$SDL_SOURCE" "$PATCHED_SOURCE"
sed -i '' '/declaration-after-statement/d' "$PATCHED_SOURCE/CMakeLists.txt"

build_target() {
  local sdk="$1"
  local build_dir="$BUILD_ROOT/$sdk"
  local sdk_path
  sdk_path="$(xcrun --sdk "$sdk" --show-sdk-path)"

  {
    echo "sdk=$sdk"
    echo "sdk_path=$sdk_path"
    echo "sdk_version=$(xcrun --sdk "$sdk" --show-sdk-version)"
    echo "deployment_target=$DEPLOYMENT_TARGET"
    echo "architecture=arm64"
    echo "compiler=$(xcrun --sdk "$sdk" --find clang)"
    xcrun --sdk "$sdk" clang --version
  } | tee "$OUTPUT_DIR/logs/sdl-$sdk-toolchain.txt"

  cmake -S "$PATCHED_SOURCE" -B "$build_dir" -G "Unix Makefiles" \
    -DCMAKE_SYSTEM_NAME=iOS \
    -DCMAKE_OSX_SYSROOT="$sdk_path" \
    -DCMAKE_OSX_ARCHITECTURES=arm64 \
    -DCMAKE_OSX_DEPLOYMENT_TARGET="$DEPLOYMENT_TARGET" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
    -DSDL_STATIC=ON -DSDL_SHARED=OFF -DSDL_STATIC_PIC=ON \
    -DSDL_TEST=OFF -DSDL_TESTS=OFF -DSDL_INSTALL_TESTS=OFF \
    -DSDL_AUDIO=ON -DSDL_VIDEO=ON -DSDL_RENDER=ON -DSDL_JOYSTICK=ON \
    -DSDL_HAPTIC=ON -DSDL_ATOMIC=ON -DSDL_THREADS=ON -DSDL_FILE=ON \
    -DSDL_LOADSO=ON -DSDL_CPUINFO=ON -DSDL_FILESYSTEM=ON -DSDL_SENSOR=ON \
    -DSDL_LIBSAMPLERATE=OFF \
    2>&1 | tee "$OUTPUT_DIR/logs/sdl-$sdk-configure-build.txt"
  cmake --build "$build_dir" --parallel "$JOBS" \
    2>&1 | tee -a "$OUTPUT_DIR/logs/sdl-$sdk-configure-build.txt"

  local archive
  archive="$(find "$build_dir" -name libSDL2.a -type f -print -quit)"
  test -n "$archive"
  cp "$archive" "$OUTPUT_DIR/archives/libSDL2-$sdk-arm64.a"
  xcrun lipo -verify_arch arm64 "$OUTPUT_DIR/archives/libSDL2-$sdk-arm64.a"
  xcrun nm -gU "$OUTPUT_DIR/archives/libSDL2-$sdk-arm64.a" \
    > "$OUTPUT_DIR/logs/sdl-$sdk-exported-symbols.txt"
  shasum -a 256 "$OUTPUT_DIR/archives/libSDL2-$sdk-arm64.a" \
    | tee "$OUTPUT_DIR/archives/libSDL2-$sdk-arm64.sha256"
}

build_target iphoneos
build_target iphonesimulator

xcodebuild -create-xcframework \
  -library "$OUTPUT_DIR/archives/libSDL2-iphoneos-arm64.a" \
  -headers "$SDL_SOURCE/include" \
  -library "$OUTPUT_DIR/archives/libSDL2-iphonesimulator-arm64.a" \
  -headers "$SDL_SOURCE/include" \
  -output "$OUTPUT_DIR/archives/SDL2.xcframework" \
  2>&1 | tee "$OUTPUT_DIR/logs/sdl-xcframework.txt"

cat > "$OUTPUT_DIR/archives/manifest.txt" <<EOF
source=SDL 2.0.17
source_repository=https://github.com/nillerusr/source-thirdparty
source_commit=c5b901ecef515ea068fa8b8a19ca5cd5353905cb
upstream_commit=efda7d36c57215bcb0f1e676341e77c448b91a90
license=thirdparty/SDL-src/LICENSE.txt (zlib-style SDL license)
build_type=static archives packaged into an XCFramework; no dynamic framework claim
device_archive=libSDL2-iphoneos-arm64.a
simulator_archive=libSDL2-iphonesimulator-arm64.a
deployment_target=$DEPLOYMENT_TARGET
EOF

find "$OUTPUT_DIR/archives/SDL2.xcframework" -type f -maxdepth 5 -print \
  | sort > "$OUTPUT_DIR/archives/xcframework-files.txt"
shasum -a 256 "$OUTPUT_DIR/archives/SDL2.xcframework/Info.plist" \
  >> "$OUTPUT_DIR/archives/manifest.txt"
