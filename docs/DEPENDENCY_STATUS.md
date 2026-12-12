# Phase 1 dependency status

Status terms: **VERIFIED** means observed in source or a completed build log;
**UNKNOWN** means not yet proven by this Phase 1 run; **BLOCKED** means an
external prerequisite prevents the step.

| Component | Source/configuration | iOS ARM64 status | Current Phase 1 result |
|---|---|---|---|
| Apple Clang/Xcode/iPhoneOS SDK | GitHub `macos-15` runner and `xcrun` | **VERIFIED**: Xcode 16.4, iOS SDK 18.5 | Run `48971872975` succeeded |
| Source `tier1/checksum_crc.cpp` | `tier1/checksum_crc.cpp` in pinned primary SHA | **VERIFIED** `arm64-apple-ios` compile | Run `48971872975` succeeded |
| Source tier1 headers | `public/tier1`, `public/tier0` | **VERIFIED** included by direct compile command | Run `48971872975` succeeded |
| Source tier0 library | Upstream `tier0/wscript` | Not linked in this increment | **NOT STARTED** |
| SDL2 | Upstream iOS dependency scripts/framework path | Requires separate dependency build | **NOT STARTED** |
| ANGLE/EGL/GLES | Upstream `scripts/ios/fetch-angle.sh`, `package-ipa.sh` | Framework supply chain and link require verification | **NOT STARTED** |
| UIKit lifecycle | Upstream SDL/launcher iOS code | No application target in this increment | **NOT STARTED** |
| Touch input | SDL iOS path and Source input integration | No runtime event test | **NOT STARTED** |
| Audio | SDL/CoreAudio plus Source sound system | No linked audio target | **NOT STARTED** |
| Filesystem/GameData | Source filesystem and sandbox boundary design | No runtime filesystem test | **NOT STARTED** |
| CStrike client/server/shared | Upstream tree inventory | Not compiled in this increment | **NOT STARTED** |
| Apple signing/device launch | Apple Developer identity and iPhone 14 Pro | Not available in current session | **BLOCKED** |

GameData remains external user data and is not fetched, bundled or committed.
