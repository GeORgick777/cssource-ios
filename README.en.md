# CS:S iOS — Counter-Strike: Source on ARM64 iPhone

[Русская версия](README.md) · [Player guide in Russian](docs/PLAYER_GUIDE.md)

An experimental native port of Counter-Strike: Source for iPhone. A local match with bots has run on a physical iPhone. The port has configurable touch controls, three display modes, and performance monitoring.

## Install and play your first match

1. **Requirements:** an ARM64 iPhone, iOS 16.0 or later, and the files from your own Counter-Strike: Source installation. Candidate 3.0.5 ran on `iPhone15,2` with iOS 27.2.1; iOS 16.0 is the package minimum.
2. **Download and install:** there is no public IPA yet. If distribution rights are confirmed, the ready-made `.ipa` and installation notes will be on [GitHub Releases](https://github.com/GeORgick777/cssource-ios/releases). For private testing, use the link provided by the project. Candidate 3.0.5 requires standard re-signing and provisioning; the signed package can be installed through [Xcode Device Hub](https://developer.apple.com/documentation/xcode/managing-apps-on-devices#Install-apps-on-devices).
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
| `ci/phase3-ios/` | 404 regression tests; patches, build scripts and checks |
| `.github/workflows/` | Device CI, earlier Simulator build gates and tests |
| `ios/CSSourceIOS/` | Research UIKit host from earlier stages |
| `docs/` | Player guide, architecture and licenses |

## Documentation

- [`docs/PLAYER_GUIDE.md`](docs/PLAYER_GUIDE.md) — installation, display, touch controls and PERF (Russian).
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — how the port works (Russian).
- [`docs/README.md`](docs/README.md) — documentation index (Russian).
- [`docs/LEGAL_AND_LICENSES.md`](docs/LEGAL_AND_LICENSES.md) — licenses and provenance.

## License and acknowledgements

The project's original code and documentation are licensed under Apache License 2.0 ([`LICENSE`](LICENSE)). Third-party authorship and terms are recorded in [`docs/LEGAL_AND_LICENSES.md`](docs/LEGAL_AND_LICENSES.md) and `NOTICE`.

Acknowledgements: Valve for Counter-Strike: Source and Source technology; [SDL](https://github.com/libsdl-org/SDL) for the platform layer; [mtld3d](https://github.com/athei/mtld3d) and [its native-host fork](https://github.com/kanapitsas/mtld3d) for D3D9 on Metal. The project's Apache license does not cover Valve's engine code. A basis for public distribution of the current IPA has not been established.

## Road map

The beta stages are complete. A Source 1 launcher is the next development stage. A public pre-release depends on the distribution rights for its components. The current candidate opens a launch dialog before starting the game.
