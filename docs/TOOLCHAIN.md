# Аудит toolchain и подготовка Phase 1

Audit date: **2026-12-12**

## Host evidence

The audit ran on Windows 11 x64 with an Intel 12th Gen i3-12100F:

| Tool | Result |
|---|---|
| Git | `2.56.1.windows.1` — VERIFIED |
| Python | `3.13.15` — VERIFIED |
| CMake | not on PATH — BLOCKED |
| Ninja | not on PATH — BLOCKED |
| Clang | not on PATH — BLOCKED |
| Xcode / iPhoneOS SDK | unavailable on Windows — BLOCKED |
| Physical iPhone / signing identity | not available in this session — UNKNOWN |

Локальная iOS/ARM64/IPA/device/gameplay build не запускалась. Поддержка не
выводится из имени repository, README badge или наличия script.

## Audited toolchains

### Official Valve SDK

The reproducible documented paths are Visual Studio 2022 x86/x64 and a Linux
Steam Runtime/Podman build. Its VPC scripts generate projects; the SDK does not
provide an iOS Xcode target or Apple ARM64 build command.

### Legacy iOS fork (study only)

The fork builds a Linux-to-iOS toolchain around an unpacked iOS 9.3 SDK,
cctools-port/ld64, ldid and SDL 2.0.7. The actual target is
`armv7-apple-ios6.0`, with OpenGL ES 2. This is obsolete 32-bit support and is
excluded because the source is disclosed as leak-derived.

### iOS render fork — Phase 1 primary (study baseline)

The source contains a CMake iOS toolchain with:

```text
CMAKE_SYSTEM_NAME=iOS
CMAKE_OSX_ARCHITECTURES=arm64
--target=aarch64-apple-ios
mios-version-min=12.0
```

The Waf packaging path builds third-party static libraries, SDL2, ANGLE
`libEGL.framework`/`libGLESv2.framework`, Source libraries and an IPA bundle.
The manual GitHub workflow at the audited SHA failed (`46980152001`), so this
is a verified target description but not a successful build result.

### nillerusr/source-engine (fallback)

Проверенный SHA — `9f9a2053b7a449ec8389c3eeaad693aa113396ec`. Дерево содержит
CStrike client/server/shared code, Waf, Android/ARM условия и OpenGL-oriented
materialsystem work. В проверенном дереве нет Apple/iOS target, поэтому это не
замена primary для первого iOS proof.

### TF2Classic Source Engine (portability reference)

Проверенный SHA — `607da603949476b3070041994b12fc58f131672c`. CMake описывает
`IS_ARM64`, Android `arm64-v8a`, Linux AArch64 и `ENABLE_TOGLES`; GitLab CI
содержит Android ARM64/Linux AArch64 jobs. Android ABI нельзя считать iOS ABI,
а Apple target в проверенной revision отсутствует.

### Xash3D FWGS (study only)

The repository has a real Xcode project and a GitHub matrix row for iOS arm64.
The iOS dependency script builds an SDL3 XCFramework and the iOS build script
invokes `xcodebuild`; workflow `48388298363` concluded success at workflow
level. This proves a useful Apple CI pattern for a GoldSrc engine, not a Source
or CS:S build.

## Выбранный Phase 1 toolchain

Первый product-side proof — чистый минимальный C/C++ static library target,
собираемый GitHub Actions на macOS для generic `arm64-apple-ios`. Workflow
`.github/workflows/ios-arm64-build.yml` фиксирует runner/toolchain, выполняет
`clang++`, `libtool`, `xcodebuild -create-xcframework`, `lipo`, `nm` и SHA-256.
Он не содержит CS:S source/assets и не утверждает, что Source engine уже
собирается на iOS.

Required macOS evidence:

```bash
git --version
python3 --version
cmake --version
ninja --version
clang --version
xcodebuild -version
xcodebuild -showsdks
xcrun --sdk iphoneos --show-sdk-version
xcrun --sdk iphoneos --show-sdk-path
```

The build must record the runner image, Xcode version, SDK path/version, commit
SHA, compiler command lines, linker output and artifact checksum. The intended
device architecture is `arm64`, but it may only be marked supported after an
actual `xcodebuild` device build and, separately, device installation/launch
evidence.

## Dependencies to audit before adding

Every new dependency needs a pinned commit/version, license, iOS support and
reason for inclusion. SDL can provide window/input/audio plumbing but does not
port Source rendering, filesystem semantics or game code. ANGLE is a renderer
translation dependency and requires its own binary/source license and supply
chain record. Apple frameworks are platform SDK dependencies and should be
linked through the Xcode target rather than loaded from user data.

## Phase 1 command sequence

The future macOS job should capture the environment before configuration:

```bash
set -euxo pipefail
git --version
python3 --version
cmake --version
ninja --version
clang --version
xcodebuild -version
xcodebuild -showsdks
xcrun --sdk iphoneos --show-sdk-version
xcrun --sdk iphoneos --show-sdk-path
```

It should then configure the permitted static proof, build a generic iOS device target and archive logs/artifacts. The exact `xcodebuild` project and scheme must be added before using a final command; this repository currently has no iOS project. A successful generic build is evidence of a build artifact, not evidence of device installation or CS:S gameplay.

## Current gate

**BLOCKED locally** by the absence of macOS/Xcode and missing Windows build
tools. **Ready for safe preparation** of a macOS CI proof. The Phase 1 workflow
must not include any leak-derived source, unresolved CS:S source or CS:S assets.
