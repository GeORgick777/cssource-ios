# Phase 1 results: real Source Engine iOS ARM64 compilation

Date: **2026-12-12**
Status: **VERIFIED — real Source tier component compiled for iOS ARM64**

## Scope

Phase 1 uses the previously selected primary repository. The workflow fetches a
pinned upstream revision at build time and compiles a real Source Engine
translation unit for the generic iOS device target `arm64-apple-ios`.

This phase does not claim a complete engine, IPA, device installation, map load,
or CS:S gameplay.

## Build input

| Field | Value |
|---|---|
| Upstream URL | `https://github.com/IHateNumber3/source-engine-ios-render-build.git` |
| Upstream SHA | `efda7d36c57215bcb0f1e676341e77c448b91a90` |
| Build system in upstream | Waf (`wscript`) with iOS scripts; this proof uses direct Apple Clang invocation for one existing Source translation unit |
| Real Source file | `tier1/checksum_crc.cpp` |
| Public header | `public/tier1/checksum_crc.h` |
| Required Source headers | `public/tier0/basetypes.h`, `public/tier0/commonmacros.h`, `public/tier0/memdbgon.h`, `public/tier0/memalloc.h` |
| Target | `arm64-apple-ios`, generic iOS device, minimum iOS 15.0 |
| Runner | `macos-15` |
| Workflow | `.github/workflows/ios-arm64-build.yml` |

## Executed commands

The workflow records the complete output in the uploaded artifact. The central
compile command is equivalent to:

```bash
xcrun --sdk iphoneos clang++ \
  -target arm64-apple-ios \
  -isysroot "$(xcrun --sdk iphoneos --show-sdk-path)" \
  -miphoneos-version-min=15.0 \
  -std=c++17 -Wall -Wextra \
  -DAPPLE=1 -DIOS=1 -D_IOS=1 \
  -DPOSIX=1 -D_POSIX=1 -DPLATFORM_POSIX=1 -DGNUC \
  -DNO_MALLOC_OVERRIDE -DNDEBUG \
  -Ibuild/source-engine-ios-render-build/public \
  -Ibuild/source-engine-ios-render-build/public/tier0 \
  -Ibuild/source-engine-ios-render-build/public/tier1 \
  -Ibuild/source-engine-ios-render-build/common \
  -Ibuild/source-engine-ios-render-build/tier1 \
  -Ibuild/source-engine-ios-render-build/tier0 \
  -Ibuild/source-engine-ios-render-build/external/vpc/public \
  -c build/source-engine-ios-render-build/tier1/checksum_crc.cpp \
  -o build/ios-arm64-proof/objects/checksum_crc.o
```

The object is archived as `libsource-tier1-checksum.a` and wrapped into
`SourceTier1Checksum.xcframework`. The artifact is a Source Engine tier-library
component, not a complete engine binary or an iOS application.

## First GitHub Actions attempt

Run: [48971430583](https://github.com/GeORgick777/cssource-ios/actions/runs/48971430583)

Result: **BLOCKED before runner allocation**. GitHub annotation reported:
`The configuration 'macos-14-arm64-us-xl' is not supported`.
The job had zero executed steps and zero billable milliseconds, so no compiler,
SDK or Source translation-unit result can be claimed from that run. The workflow
was changed from `macos-14` to `macos-15`; the next run allocated a runner but
its Git checkout failed because GitHub's hosted checkout could not fetch the
SHA-256 object-format commit. The workflow now downloads the authenticated
GitHub source archive instead of negotiating a Git fetch. No compiler result can
be claimed from run `48971655467`.

## Successful GitHub Actions run

Run: [48972268983](https://github.com/GeORgick777/cssource-ios/actions/runs/48972268983)

| Check | VERIFIED result |
|---|---|
| Runner | macOS ARM64 hosted runner, `macos-15` |
| macOS | 15.8.3, build `24H241` |
| Xcode | 16.4, build `16F6` |
| iPhoneOS SDK | iOS 18.5, path `/Applications/Xcode_16.4.app/Contents/Developer/Platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS18.5.sdk` |
| Target | `arm64-apple-ios`, minimum iOS 15.0 |
| Source input | `tier1/checksum_crc.cpp` at `efda7d36c57215bcb0f1e676341e77c448b91a90` |
| Object | Mach-O 64-bit object, `ARM64`, `OBJECT`, iOS platform, minimum OS 15.0, SDK 18.5 |
| Static archive | `libsource-tier1-checksum.a`, non-fat `arm64` |
| XCFramework | `SourceTier1Checksum.xcframework`, platform `ios`, architecture `arm64` |
| Undefined symbols | `nundefsym 0`; `nm -u` produced no symbols |
| Exported symbols | Four external text symbols corresponding to `CRC32_Init`, `CRC32_Final`, `CRC32_GetTableEntry`, and `CRC32_ProcessBuffer` |
| Workflow commit | `48d7735c3f5df30bce02d1993a4724ccec0a1b8545d2e943bb670e7174f0b738` |
| SHA-256 | `81f669e9d58c0c9d3c58c16bca6b87ad4706c69604c65ed050f975b539d0a452` |
| Artifact | `ios-arm64-proof-48d7735c3f5df30bce02d1993a4724ccec0a1b8545d2e943bb670e7174f0b738` |

The successful run emitted 12 existing-header `-Wunused-parameter` warnings
from `public/tier0/memalloc.h`. They did not prevent the build because this
diagnostic increment uses `-Wall -Wextra` without `-Werror`; no Source-file patch
was needed.

## Current limitations

- Only `tier1/checksum_crc.cpp` is compiled in this increment.
- No `tier0` library is linked yet; this increment is an object/static-archive
  compilation boundary.
- SDL, UIKit, ANGLE/EGL/GLES and external image/audio dependencies are not yet
  linked into the engine proof.
- The upstream iOS packaging workflow still needs an independent run after this
  source-level baseline is proven.
- No signing, IPA installation, or iPhone 14 Pro execution is performed here.
