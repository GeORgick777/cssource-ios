# CS:S iOS — Counter-Strike: Source on ARM64 iPhone

[Русская версия](README.md)

An experimental native port of Counter-Strike: Source (Source Engine 1). The tested configuration is a physical ARM64 iPhone, an iOS 16.0 deployment minimum, and `GAME=cstrike RENDERER=d3d9metal`. The results below apply to the tested device, not to every iPhone model or iOS version.

## Status

| Stage | Status | Evidence |
|---|---|---|
| Milestone 1 | **VERIFIED** | Native host build, link and launch; [report](docs/MILESTONE_1_RESULTS.md) |
| Milestone 2 | **VERIFIED** | Game module loading, Source initialization and interactive menu on iPhone; [project state](docs/PROJECT_STATE.md) |
| Milestone 3 | **VERIFIED** | Visible 3D world, local match and movement, completed built-in benchmark; [report](docs/MILESTONE_3_RESULTS.md) |
| Milestone 4 | **PARTIAL** | Baseline freeze, publication preparation and infrastructure checks; [criteria](docs/MILESTONE_4_RESULTS.md) |
| Beta-1 / Beta-2 / Release Candidate | **NOT STARTED** | Separate development stages that follow |

Build **2.59.1** removed the missing-material checkerboard from touch controls and restored water rendering in the tested scene. The built-in `test_hardware` run reported **59.55 FPS** on that device and its settings. Build: [GitHub Actions #50775182883](https://github.com/GeORgick777/cssource-ios/actions/runs/50775182883).

## Build and install

- Follow the [build instructions](docs/IOS_BUILD.md) for iPhoneOS on `macos-15`: choose `game=cstrike`, `d3d9metal=true`, `simulator=false`. ToGL+ANGLE remains the upstream packaging default; device testing used D3D9Metal.
- Public CI provides build diagnostics. This repository does not distribute ready-to-install IPAs. Installing your own build requires suitable signing and provisioning; preserve `com.v0idx9.sourceengine.cstrike` and the signing identity when updating an existing installation.
- Place your own game data in the app’s `Documents` directory; game libraries belong in the signed `.app`. Game data, secrets and raw device logs are not stored in the repository.

The render path is `shaderapidx9` → `libd3d9metal.a` → Metal, with a `CAMetalLayer` supplied by SDL2. CI fetches pinned sources and applies the project patches. Earlier Simulator checks are preserved in the documentation.

## Limitations

A local match is confirmed. Matches with bots, online play, positive and negative VPK fixture tests, cold restart after orderly shutdown, and background/foreground transitions need separate device tests. Missing touch icons use text fallback controls. A complete game-data importer and touch setup interface are outside the verified baseline. Redistribution rights for the compiled engine are separate from availability of the source patches.

## Repository and tests

| Path | Purpose |
|---|---|
| `ci/phase3-ios/` | 407 regression tests; patches, build scripts and checks |
| `.github/workflows/` | Device CI, earlier Simulator build gates and tests |
| `ios/CSSourceIOS/` | Research UIKit host from earlier stages |
| `docs/` | Device evidence, history and architectural decisions |

Tests: `python ci/phase3-ios/run_unit_tests.py` (Python 3.13, pinned upstream checkout with `thirdparty`, PyYAML). See the build guide for setup.

## Documentation

- `docs/IOS_BUILD.md`, `docs/TOOLCHAIN.md`
- `docs/ARCHITECTURE.md`, `docs/DEPENDENCY_STATUS.md`, `docs/ADR/0008-device-d3d9metal.md`
- `docs/MILESTONE_1_RESULTS.md`, `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, `docs/MILESTONE_3_RESULTS.md`, `docs/MILESTONE_4_RESULTS.md`
- `docs/PROJECT_STATE.md`, `docs/LEGAL_AND_LICENSES.md`, `PROJECT_PLAN.md`

## License and acknowledgements

The original components of the project — `ci/`, `Scripts/`, the GitHub Actions workflows,
`ios/`, the documentation and both README files — are licensed under the Apache License,
Version 2.0 (the file `LICENSE`; its scope is described in `NOTICE`). Third-party components
keep their own licenses. The rules for working with open sources are the policy of the owner
of the project of 19 December 2026: its text word for word, and the registry of the external
components with their origin, versions, licenses and terms of use, are in
`docs/LEGAL_AND_LICENSES.md`.

Acknowledgements to the authors and the source projects this work stands on:

- Valve Software — [Source Engine](https://github.com/ValveSoftware/source-sdk-2013) and
  Counter-Strike: Source;
- [nillerusr/source-engine](https://github.com/nillerusr/source-engine) and
  [IHateNumber3/source-engine-ios-render-build](https://github.com/IHateNumber3/source-engine-ios-render-build) —
  the tree of the engine and the iOS renderer build the application is built from;
- [libsdl-org/SDL](https://github.com/libsdl-org/SDL) — SDL2;
- [google/angle](https://github.com/google/angle) and [kivy/angle-builder](https://github.com/kivy/angle-builder) —
  ANGLE and the frameworks built for iOS;
- [athei/mtld3d](https://github.com/athei/mtld3d), [kanapitsas/mtld3d](https://github.com/kanapitsas/mtld3d) and
  [kanapitsas/source-recomp](https://github.com/kanapitsas/source-recomp) — Direct3D 9 on Metal
  and the Source port for the iPhone;
- [HorrorPills/tf2mt](https://github.com/HorrorPills/tf2mt) and [cmer81/cssilicon](https://github.com/cmer81/cssilicon) —
  running Source games on Apple Silicon;
- [KhronosGroup/MoltenVK](https://github.com/KhronosGroup/MoltenVK) and [doitsujin/dxvk](https://github.com/doitsujin/dxvk) —
  the Vulkan and the Direct3D 9 layers;
- [TimofeyLednev/source-engine-legacy-ios](https://github.com/TimofeyLednev/source-engine-legacy-ios),
  [tf2classic-android/tf2classic-source-engine](https://github.com/tf2classic-android/tf2classic-source-engine),
  [vrad258/cstrike_sdk2013](https://github.com/vrad258/cstrike_sdk2013),
  [FWGS/xash3d-fwgs](https://github.com/FWGS/xash3d-fwgs) — the ports and trees that were researched;
- [Python](https://www.python.org/), [PyYAML](https://github.com/yaml/pyyaml) and [waf](https://waf.io/).

The acknowledgements do not replace the license notices: the required notices are named in the
registry `docs/LEGAL_AND_LICENSES.md`.

## Road map

After Milestone 4: **Beta-1 → Beta-2 → Release Candidate**. Beta-1 and Beta-2 are separate development stages; RC is the final preparation for release.
