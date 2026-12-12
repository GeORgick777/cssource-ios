#!/usr/bin/env bash

set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 <upstream-source-directory> <build-root>" >&2
  exit 2
fi

UPSTREAM_DIR="$1"
BUILD_ROOT="$2"
BUILD_DIR="${BUILD_ROOT}/ios-link-probe"
LOG_DIR="$BUILD_DIR/logs"
mkdir -p "$BUILD_DIR" "$LOG_DIR"

SDKROOT="$(xcrun --sdk iphoneos --show-sdk-path)"
COMMON_FLAGS=(
  -target arm64-apple-ios
  -isysroot "$SDKROOT"
  -miphoneos-version-min=15.0
  -Wall
  -Wextra
  -DAPPLE=1
  -D_APPLE=1
  -DIOS=1
  -D_IOS=1
  -DPOSIX=1
  -D_POSIX=1
  -DPLATFORM_POSIX=1
  -DGNUC
  -DNO_HOOK_MALLOC
  -DNO_MEMOVERRIDE_NEW_DELETE
  -DNO_MALLOC_OVERRIDE
  -DREMEMBER_ALLOC_SIZE_FOR_VALGRIND=1
  -DTIER1_STATIC_LIB=1
  -DSTATIC_TIER0=1
  -DNDEBUG
  -I"$UPSTREAM_DIR/public"
  -I"$UPSTREAM_DIR/public/tier0"
  -I"$UPSTREAM_DIR/public/tier1"
  -I"$UPSTREAM_DIR/common"
  -I"$UPSTREAM_DIR/tier1"
  -I"$UPSTREAM_DIR/tier0"
  -I"$UPSTREAM_DIR/vstdlib"
  -I"$UPSTREAM_DIR/external/vpc/public"
  -I"$UPSTREAM_DIR/utils/lzma/C"
)

probe_source="$BUILD_DIR/engine_core_link_probe.cpp"
probe_object="$BUILD_DIR/engine_core_link_probe.o"
probe_binary="$BUILD_DIR/engine-core-link-probe"
cp "$GITHUB_WORKSPACE/ci/phase2-ios/engine_core_link_probe.cpp" "$probe_source"

{
  echo "compile command: xcrun --sdk iphoneos clang++ ${COMMON_FLAGS[*]} -std=c++17 -c $probe_source -o $probe_object"
  xcrun --sdk iphoneos clang++ "${COMMON_FLAGS[@]}" -std=c++17 -c "$probe_source" -o "$probe_object"
} 2>&1 | tee "$LOG_DIR/compile.txt"

{
  echo "link command: xcrun --sdk iphoneos clang++ ${COMMON_FLAGS[*]} $probe_object -force_load $BUILD_ROOT/ios-tier1/libsource-tier1-ios-arm64.a -force_load $BUILD_ROOT/ios-tier0/libsource-tier0-ios-arm64.a -force_load $BUILD_ROOT/ios-vstdlib/libsource-vstdlib-ios-arm64.a -lc++ -lpthread -liconv -o $probe_binary"
  xcrun --sdk iphoneos clang++ "${COMMON_FLAGS[@]}" "$probe_object" \
    -Wl,-force_load,"$BUILD_ROOT/ios-tier1/libsource-tier1-ios-arm64.a" \
    -Wl,-force_load,"$BUILD_ROOT/ios-tier0/libsource-tier0-ios-arm64.a" \
    -Wl,-force_load,"$BUILD_ROOT/ios-vstdlib/libsource-vstdlib-ios-arm64.a" \
    -lc++ -lpthread -liconv -o "$probe_binary"
} 2>&1 | tee "$LOG_DIR/link.txt"

file "$probe_binary" 2>&1 | tee "$LOG_DIR/file.txt"
xcrun otool -arch arm64 -hv "$probe_binary" 2>&1 | tee "$LOG_DIR/otool-header.txt"
xcrun otool -arch arm64 -l "$probe_binary" 2>&1 | tee "$LOG_DIR/otool-load-commands.txt"
xcrun nm -arch arm64 -u "$probe_binary" 2>&1 | tee "$LOG_DIR/nm-undefined.txt"
shasum -a 256 "$probe_binary" | tee "$LOG_DIR/sha256.txt"
