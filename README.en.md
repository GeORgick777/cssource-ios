# CS:S iOS — Counter-Strike: Source on ARM64 iPhone

[Русская версия](README.md) · [Player guide in Russian](docs/PLAYER_GUIDE.md)

> This branch preserves a historical build. The guide below describes the current player setup; settings in the older build may differ.

An experimental native port of Counter-Strike: Source for iPhone. A local match with bots has run on a physical iPhone. The port has configurable touch controls, three display modes, and performance monitoring.

## Install and play your first match

1. **Requirements:** an ARM64 iPhone, iOS 16.0 or later, and the files from your own Counter-Strike: Source installation. Candidate 3.0.5 ran on `iPhone15,2` with iOS 27.2.1; iOS 16.0 is the package minimum.
2. **Download and install:** there is no public IPA yet. Once published, the ready-made `.ipa` and installation notes will be on [GitHub Releases](https://github.com/GeORgick777/cssource-ios/releases). For private testing, use the link provided by the project. Candidate 3.0.5 requires standard re-signing and provisioning; the signed package can be installed through [Xcode Device Hub](https://developer.apple.com/documentation/xcode/managing-apps-on-devices#Install-apps-on-devices).
3. **Add game data:** after installing, open **SourceEngine** once. In **Files → On My iPhone → SourceEngine**, copy the `cstrike` folder from your game installation. Check that `gameinfo.txt` is directly inside `cstrike` and that all VPK parts remain together. The IPA contains no game assets.
4. **Start a match:** leave **Display Mode → Auto** selected in the launch dialog and tap **Start**. In the main menu, choose **Create Server**, select `cs_office`, and start a local match. The settings button in a match opens the layout, sensitivity and fire mode controls. **PERF** in the main menu controls the overlay.

To update, back up the app’s data, then install over the existing app. Keep the `com.v0idx9.sourceengine.cstrike` bundle ID and the same signing identity. See the [player guide](docs/PLAYER_GUIDE.md) (Russian) for details.

## Status

| Feature | Status | Evidence |
|---|---|---|
| Interactive menu and rendered gameplay | **VERIFIED** | [Device baseline, 2.59.1](docs/ARCHITECTURE.md#проверки-на-устройстве) |
| Local match with bots | **VERIFIED** | `cs_office`, 10 bots, 3.0.3 engine log; [device results](docs/ARCHITECTURE.md#проверки-на-устройстве) |
| Fixed fire button | **VERIFIED** | Accepted on 3.0.2; the same patch is in 3.0.5 |
| Display, audio and lifecycle | **PARTIAL** | D3D9Metal and map reloads are confirmed on one iPhone. Display coverage, Bluetooth and background recovery still need testing |
| Online play and voice chat | **NOT TESTED** | Online play is unverified; the 3.0.5 package lacks `vaudio_opus` |
| Public pre-release | **NOT STARTED** | Only private test packages are available so far |

## Repository and tests

| Path | Purpose |
|---|---|
| `ci/phase3-ios/` | 405 regression tests; patches, build scripts and checks |
| `.github/workflows/` | Device CI, earlier Simulator build gates and tests |
| `ios/CSSourceIOS/` | Research UIKit host from earlier stages |
| `docs/` | Player guide, architecture and licenses |

## Documentation

- [`docs/PLAYER_GUIDE.md`](docs/PLAYER_GUIDE.md) — installation, display, touch controls and PERF (Russian).
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — how the port works (Russian).
- [`docs/README.md`](docs/README.md) — documentation index (Russian).
- [`docs/LEGAL_AND_LICENSES.md`](docs/LEGAL_AND_LICENSES.md) — licenses and provenance.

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

The beta stages are complete. Next come the release contents and license audit, then a Source 1 launcher and preparation for the first public pre-release. The current candidate opens a launch dialog before starting the game.
