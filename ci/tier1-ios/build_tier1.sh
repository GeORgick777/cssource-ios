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
BUILD_DIR="${GITHUB_WORKSPACE}/build/ios-tier1${IOS_BUILD_VARIANT:+-$IOS_BUILD_VARIANT}"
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

CXX_FLAGS=(-std=c++17 "${COMMON_FLAGS[@]}")
C_FLAGS=(-std=c11 "${COMMON_FLAGS[@]}")

: > "$MANIFEST"
: > "$SUMMARY"
: > "$COMPILE_LOG"

printf 'source\tkind\tobject\n' >> "$MANIFEST"
while IFS= read -r source; do
  printf '%s\tcpp\t%s/\n' "$source" "$OBJECT_DIR" >> "$MANIFEST"
done < <(find "$UPSTREAM_DIR/tier1" -maxdepth 1 -type f -name '*.cpp' | sort)
printf '%s\tc\t%s/\n' "$UPSTREAM_DIR/utils/lzma/C/LzmaDec.c" "$OBJECT_DIR" >> "$MANIFEST"

printf 'source\tstatus\tobject\tlog\n' >> "$SUMMARY"
success_count=0
failure_count=0

while IFS=$'\t' read -r source kind _; do
  [[ "$source" == "source" ]] && continue

  name="$(basename "$source")"
  stem="${name%.*}"
  object="$OBJECT_DIR/${stem}.o"
  source_log="$LOG_DIR/${stem}.txt"
  if [[ "$kind" == "c" ]]; then
    compiler=clang
    flags=("${C_FLAGS[@]}")
  else
    compiler=clang++
    flags=("${CXX_FLAGS[@]}")
    if [[ "$stem" == "checksum_md5" ]]; then
      flags+=(-Wno-register)
    fi
  fi

  {
    echo "source=$source"
    echo "compiler=$compiler"
    echo "object=$object"
    echo "command=xcrun --sdk $IOS_SDK $compiler ${flags[*]} -c $source -o $object"
    echo
    xcrun --sdk "$IOS_SDK" "$compiler" "${flags[@]}" -c "$source" -o "$object"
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
  echo "No Tier1 translation unit compiled successfully" >&2
  exit 1
fi

objects=()
while IFS= read -r object; do
  objects+=("$object")
done < <(find "$OBJECT_DIR" -maxdepth 1 -type f -name '*.o' | sort)

  if ! xcrun --sdk "$IOS_SDK" libtool -static "${objects[@]}" \
  -o "$BUILD_DIR/libsource-tier1-${IOS_ARCHIVE_SUFFIX}.a" \
  > "$LOG_DIR/archive.txt" 2>&1; then
  echo "Tier1 archive creation failed" >&2
  exit 1
fi

printf 'archive_objects=%s\n' "${#objects[@]}" >> "$BUILD_DIR/counts.txt"

# The compile result is intentionally reported separately from the archive
# result. The final workflow check decides whether all discovered units passed.
exit 0
