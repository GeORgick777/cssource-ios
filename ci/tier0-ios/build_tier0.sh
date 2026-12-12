#!/usr/bin/env bash

set -u

if [[ $# -ne 1 ]]; then
  echo "usage: $0 <upstream-source-directory>" >&2
  exit 2
fi

UPSTREAM_DIR="$1"
IOS_SDK="${IOS_SDK:-iphoneos}"
IOS_TARGET="${IOS_TARGET:-arm64-apple-ios}"
IOS_ARCHIVE_SUFFIX="${IOS_ARCHIVE_SUFFIX:-ios-arm64}"
IOS_BUILD_VARIANT="${IOS_BUILD_VARIANT:-}"
BUILD_DIR="${GITHUB_WORKSPACE}/build/ios-tier0${IOS_BUILD_VARIANT:+-$IOS_BUILD_VARIANT}"
OBJECT_DIR="${BUILD_DIR}/objects"
LOG_DIR="${BUILD_DIR}/logs"
MANIFEST="${BUILD_DIR}/source-manifest.tsv"
SUMMARY="${BUILD_DIR}/compile-summary.tsv"
COMPILE_LOG="${LOG_DIR}/compile-all.txt"

SDKROOT="$(xcrun --sdk "$IOS_SDK" --show-sdk-path)"
mkdir -p "$OBJECT_DIR" "$LOG_DIR"

COMMON_FLAGS=(
  -target "$IOS_TARGET"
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
  -DTIER0_DLL_EXPORT=1
  '-DWAF_CFLAGS="phase2-arm64-apple-ios"'
  '-DWAF_LDFLAGS="-lc++ -lpthread"'
  -DNDEBUG
  -I"$UPSTREAM_DIR/public"
  -I"$UPSTREAM_DIR/public/tier0"
  -I"$UPSTREAM_DIR/public/tier1"
  -I"$UPSTREAM_DIR/common"
  -I"$UPSTREAM_DIR/tier1"
  -I"$UPSTREAM_DIR/tier0"
  -I"$UPSTREAM_DIR/external/vpc/public"
  -I"$UPSTREAM_DIR/utils/lzma/C"
)

CXX_FLAGS=(-std=c++17 "${COMMON_FLAGS[@]}" -include "$UPSTREAM_DIR/tier0/pch_tier0.h")

# Реальный POSIX/iOS dependency layer из tier0/wscript. Desktop diagnostics,
# Windows resources и allocator overrides сознательно не входят в этот gate.
SOURCES=(
  tier0/assert_dialog.cpp
  tier0/commandline.cpp
  tier0/cpu.cpp
  tier0/cpu_posix.cpp
  tier0/dbg.cpp
  tier0/fasttimer.cpp
  tier0/logging.cpp
  tier0/mem.cpp
  tier0/mem_helpers.cpp
  tier0/minidump.cpp
  tier0/pme_posix.cpp
  tier0/platform_posix.cpp
  tier0/threadtools.cpp
  tier0/tier0_strtools.cpp
  tier0/tslist.cpp
  tier0/vprof.cpp
  tier0/vcrmode_posix.cpp
)

: > "$MANIFEST"
: > "$SUMMARY"
: > "$COMPILE_LOG"
printf 'source\tobject\n' >> "$MANIFEST"
for relative_source in "${SOURCES[@]}"; do
  source="$UPSTREAM_DIR/$relative_source"
  printf '%s\t%s/\n' "$source" "$OBJECT_DIR" >> "$MANIFEST"
done

printf 'source\tstatus\tobject\tlog\n' >> "$SUMMARY"
success_count=0
failure_count=0

while IFS=$'\t' read -r source _; do
  [[ "$source" == "source" ]] && continue
  name="$(basename "$source")"
  stem="${name%.cpp}"
  object="$OBJECT_DIR/${stem}.o"
  source_log="$LOG_DIR/${stem}.txt"
  {
    echo "source=$source"
    echo "compiler=clang++"
    echo "object=$object"
    echo "command=xcrun --sdk $IOS_SDK clang++ ${CXX_FLAGS[*]} -c $source -o $object"
    echo
    xcrun --sdk "$IOS_SDK" clang++ "${CXX_FLAGS[@]}" -c "$source" -o "$object"
  } > "$source_log" 2>&1
  status=$?
  cat "$source_log" >> "$COMPILE_LOG"

  if [[ $status -eq 0 ]]; then
    printf '%s\tVERIFIED\t%s\t%s\n' "$source" "$object" "$source_log" >> "$SUMMARY"
    success_count=$((success_count + 1))
  else
    rm -f "$object"
    printf '%s\tBLOCKED\t-\t%s\n' "$source" "$source_log" >> "$SUMMARY"
    failure_count=$((failure_count + 1))
  fi
done < "$MANIFEST"

printf 'source_count=%s\nsuccess_count=%s\nfailure_count=%s\n' \
  "$((success_count + failure_count))" "$success_count" "$failure_count" \
  | tee "$BUILD_DIR/counts.txt"

if [[ $success_count -eq 0 ]]; then
  echo "No Tier0 translation unit compiled successfully" >&2
  exit 1
fi

objects=()
while IFS= read -r object; do
  objects+=("$object")
done < <(find "$OBJECT_DIR" -maxdepth 1 -type f -name '*.o' | sort)

if ! xcrun --sdk "$IOS_SDK" libtool -static "${objects[@]}" \
  -o "$BUILD_DIR/libsource-tier0-${IOS_ARCHIVE_SUFFIX}.a" \
  > "$LOG_DIR/archive.txt" 2>&1; then
  echo "Tier0 archive creation failed" >&2
  exit 1
fi

printf 'archive_objects=%s\n' "${#objects[@]}" >> "$BUILD_DIR/counts.txt"
exit 0
