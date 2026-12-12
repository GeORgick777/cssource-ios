#!/usr/bin/env bash

set -u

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
OBJECT_DIR="${BUILD_DIR}/objects"
ARCHIVE_DIR="${BUILD_DIR}/archives"
LOG_DIR="${BUILD_DIR}/logs"
MANIFEST="${BUILD_DIR}/source-manifest.tsv"
SUMMARY="${BUILD_DIR}/compile-summary.tsv"
COMPILE_LOG="${LOG_DIR}/compile-all.txt"

SDKROOT="$(xcrun --sdk "$IOS_SDK" --show-sdk-path)"
mkdir -p "$OBJECT_DIR" "$ARCHIVE_DIR" "$LOG_DIR"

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
  '-DWAF_CFLAGS="phase3-arm64-apple-ios"'
  '-DWAF_LDFLAGS="-lc++ -lpthread"'
  -DNO_STEAM=1
  -DFILESYSTEM_STDIO_EXPORTS=1
  -DDONT_PROTECT_FILEIO_FUNCTIONS=1
  -DSUPPORT_PACKED_STORE=1
  -DNDEBUG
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

CXX_FLAGS=(-std=c++17 "${COMMON_FLAGS[@]}" -include "$UPSTREAM_DIR/tier0/pch_tier0.h")

# These are the real source units selected from the pinned upstream wscript
# files.  The list deliberately stops at the filesystem/appframework boundary;
# renderer, audio and the full engine/ game modules have separate gates.
SOURCES=(
  "appframework|appframework/AppSystemGroup.cpp"
  "appframework|appframework/posixapp.cpp"
  "appframework|public/filesystem_init.cpp"
  "filesystem|filesystem/basefilesystem.cpp"
  "filesystem|filesystem/packfile.cpp"
  "filesystem|filesystem/filetracker.cpp"
  "filesystem|filesystem/filesystem_async.cpp"
  "filesystem|filesystem/filesystem_stdio.cpp"
  "filesystem|public/kevvaluescompiler.cpp"
  "filesystem|public/zip_utils.cpp"
  "filesystem|filesystem/QueuedLoader.cpp"
  "filesystem|filesystem/linux_support.cpp"
  "filesystem|public/tier0/memoverride.cpp"
  "vpklib|vpklib/packedstore.cpp"
  "vpklib|common/simplebitstring.cpp"
  "tier2|tier2/defaultfilesystem.cpp"
  "tier2|tier2/tier2.cpp"
)

: > "$MANIFEST"
: > "$SUMMARY"
: > "$COMPILE_LOG"
printf 'component\tsource\tobject\n' >> "$MANIFEST"
for entry in "${SOURCES[@]}"; do
  component="${entry%%|*}"
  relative_source="${entry#*|}"
  source="$UPSTREAM_DIR/$relative_source"
  object="$OBJECT_DIR/${component}-$(basename "${relative_source%.*}").o"
  printf '%s\t%s\t%s\n' "$component" "$source" "$object" >> "$MANIFEST"
done

printf 'component\tsource\tstatus\tobject\tlog\n' >> "$SUMMARY"
success_count=0
failure_count=0

while IFS=$'\t' read -r component source object; do
  [[ "$component" == "component" ]] && continue
  source_log="$LOG_DIR/${component}-$(basename "${source%.*}").txt"
  {
    echo "component=$component"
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
    printf '%s\t%s\tVERIFIED\t%s\t%s\n' "$component" "$source" "$object" "$source_log" >> "$SUMMARY"
    success_count=$((success_count + 1))
  else
    rm -f "$object"
    printf '%s\t%s\tBLOCKED\t-\t%s\n' "$component" "$source" "$source_log" >> "$SUMMARY"
    failure_count=$((failure_count + 1))
  fi
done < "$MANIFEST"

printf 'source_count=%s\nsuccess_count=%s\nfailure_count=%s\n' \
  "$((success_count + failure_count))" "$success_count" "$failure_count" \
  | tee "$BUILD_DIR/counts.txt"

if [[ $failure_count -ne 0 ]]; then
  echo "Phase 3 Engine Core source inventory has compile failures" >&2
  exit 1
fi

for component in appframework filesystem vpklib tier2; do
  archive="$ARCHIVE_DIR/libsource-phase3-${component}-${IOS_ARCHIVE_SUFFIX}.a"
  objects=()
  while IFS= read -r object; do
    objects+=("$object")
  done < <(awk -F '\t' -v c="$component" 'NR > 1 && $1 == c { print $3 }' "$MANIFEST")

  if ! xcrun --sdk "$IOS_SDK" libtool -static "${objects[@]}" -o "$archive" \
      > "$LOG_DIR/${component}-archive.txt" 2>&1; then
    echo "Archive creation failed for $component" >&2
    exit 1
  fi
  printf 'archive=%s\narchive_objects=%s\n' "$archive" "${#objects[@]}" \
    | tee "$LOG_DIR/${component}-archive-summary.txt"
done

exit 0
