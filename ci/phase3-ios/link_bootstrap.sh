#!/usr/bin/env bash

set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 <upstream-source-directory> <build-root>" >&2
  exit 2
fi

UPSTREAM_DIR="$1"
BUILD_ROOT="$2"
IOS_SDK="${IOS_SDK:-iphoneos}"
IOS_TARGET="${IOS_TARGET:-arm64-apple-ios}"
IOS_ARCHIVE_SUFFIX="${IOS_ARCHIVE_SUFFIX:-ios-arm64}"
IOS_BUILD_VARIANT="${IOS_BUILD_VARIANT:-}"
BUILD_DIR="${BUILD_ROOT}/ios-phase3${IOS_BUILD_VARIANT:+-$IOS_BUILD_VARIANT}"
LOG_DIR="$BUILD_DIR/logs"
mkdir -p "$BUILD_DIR" "$LOG_DIR"

SDKROOT="$(xcrun --sdk "$IOS_SDK" --show-sdk-path)"
COMMON_FLAGS=(
  -target "$IOS_TARGET"
  -isysroot "$SDKROOT"
  -miphoneos-version-min=15.0
  -Wall
  -Wextra
  -DAPPLE=1 -D_APPLE=1 -DIOS=1 -D_IOS=1
  -DPOSIX=1 -D_POSIX=1 -DPLATFORM_POSIX=1 -DGNUC
  -DNO_HOOK_MALLOC -DNO_MEMOVERRIDE_NEW_DELETE -DNO_MALLOC_OVERRIDE
  -DREMEMBER_ALLOC_SIZE_FOR_VALGRIND=1
  -DTIER1_STATIC_LIB=1 -DSTATIC_TIER0=1 -DTIER0_DLL_EXPORT=1
  -DNO_STEAM=1 -DFILESYSTEM_STDIO_EXPORTS=1
  -DDONT_PROTECT_FILEIO_FUNCTIONS=1 -DSUPPORT_PACKED_STORE=1 -DNDEBUG
  -I"$UPSTREAM_DIR/public"
  -I"$UPSTREAM_DIR/public/tier0"
  -I"$UPSTREAM_DIR/public/tier1"
  -I"$UPSTREAM_DIR/public/tier2"
  -I"$UPSTREAM_DIR/public/tier3"
  -I"$UPSTREAM_DIR/common"
  -I"$UPSTREAM_DIR/tier0"
  -I"$UPSTREAM_DIR/tier1"
  -I"$UPSTREAM_DIR/vstdlib"
  -I"$UPSTREAM_DIR/vpklib"
  -I"$UPSTREAM_DIR/tier2"
  -I"$UPSTREAM_DIR/appframework"
  -I"$UPSTREAM_DIR/filesystem"
  -I"$UPSTREAM_DIR/public/togl"
  -I"$UPSTREAM_DIR/external/vpc/public"
  -I"$UPSTREAM_DIR/utils/lzma/C"
)

probe_source="$BUILD_DIR/engine_core_bootstrap_probe.cpp"
probe_object="$BUILD_DIR/engine_core_bootstrap_probe.o"
probe_binary="$BUILD_DIR/engine-core-bootstrap-probe"
cp "$GITHUB_WORKSPACE/ci/phase3-ios/engine_core_bootstrap_probe.cpp" "$probe_source"

{
  echo "compile command: xcrun --sdk $IOS_SDK clang++ ${COMMON_FLAGS[*]} -std=c++17 -include $UPSTREAM_DIR/tier0/pch_tier0.h -c $probe_source -o $probe_object"
  xcrun --sdk "$IOS_SDK" clang++ "${COMMON_FLAGS[@]}" -std=c++17 \
    -include "$UPSTREAM_DIR/tier0/pch_tier0.h" -c "$probe_source" -o "$probe_object"
} 2>&1 | tee "$LOG_DIR/bootstrap-compile.txt"

ARCHIVES="$BUILD_DIR/archives"
{
  echo "link command: static AppSystem bootstrap probe"
  xcrun --sdk "$IOS_SDK" clang++ "${COMMON_FLAGS[@]}" "$probe_object" \
    "$BUILD_ROOT/ios-tier1${IOS_BUILD_VARIANT:+-$IOS_BUILD_VARIANT}/libsource-tier1-${IOS_ARCHIVE_SUFFIX}.a" \
    -Wl,-force_load,"$BUILD_ROOT/ios-tier0${IOS_BUILD_VARIANT:+-$IOS_BUILD_VARIANT}/libsource-tier0-${IOS_ARCHIVE_SUFFIX}.a" \
    -Wl,-force_load,"$BUILD_ROOT/ios-vstdlib${IOS_BUILD_VARIANT:+-$IOS_BUILD_VARIANT}/libsource-vstdlib-${IOS_ARCHIVE_SUFFIX}.a" \
    -Wl,-force_load,"$ARCHIVES/libsource-phase3-appframework-${IOS_ARCHIVE_SUFFIX}.a" \
    -Wl,-force_load,"$ARCHIVES/libsource-phase3-filesystem-${IOS_ARCHIVE_SUFFIX}.a" \
    -Wl,-force_load,"$ARCHIVES/libsource-phase3-vpklib-${IOS_ARCHIVE_SUFFIX}.a" \
    "$ARCHIVES/libsource-phase3-tier2-${IOS_ARCHIVE_SUFFIX}.a" \
    -framework Foundation -framework UIKit \
    -lc++ -lpthread -liconv -o "$probe_binary"
} 2>&1 | tee "$LOG_DIR/bootstrap-link.txt"

file "$probe_binary" | tee "$LOG_DIR/bootstrap-file.txt"
xcrun otool -arch arm64 -hv "$probe_binary" | tee "$LOG_DIR/bootstrap-otool-header.txt"
xcrun otool -arch arm64 -l "$probe_binary" | tee "$LOG_DIR/bootstrap-otool-load-commands.txt"
xcrun nm -arch arm64 -u "$probe_binary" | tee "$LOG_DIR/bootstrap-nm-undefined.txt"
shasum -a 256 "$probe_binary" | tee "$LOG_DIR/bootstrap-sha256.txt"

echo "bootstrap runtime invocation requires an externally supplied GameData root" \
  | tee "$LOG_DIR/bootstrap-runtime-note.txt"

if xcrun otool -arch arm64 -l "$probe_binary" | grep -q 'LC_BUILD_VERSION'; then
  grep -q 'NOUNDEFS' <(xcrun otool -arch arm64 -hv "$probe_binary")
fi
