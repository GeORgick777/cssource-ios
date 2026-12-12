# Phase 1 dependency status

Status terms: **VERIFIED** means observed in source or a completed build log;
**UNKNOWN** means not yet proven by this Phase 1 run; **BLOCKED** means an
external prerequisite prevents the step.

| Component | Source/configuration | iOS ARM64 status | Current Phase 1 result |
|---|---|---|---|
| Apple Clang/Xcode/iPhoneOS SDK | GitHub `macos-15` runner and `xcrun` | **VERIFIED**: Xcode 16.4, iOS SDK 18.5 | Run `48972268983` succeeded |
| Source `tier1/checksum_crc.cpp` | `tier1/checksum_crc.cpp` in pinned primary SHA | **VERIFIED** `arm64-apple-ios` compile | Run `48972268983` succeeded |
| Source tier1 headers | `public/tier1`, `public/tier0` | **VERIFIED** included by direct compile command | Run `48972268983` succeeded |
| Source tier0 library | Upstream `tier0/wscript` | Not linked in this increment | **NOT STARTED** |
| SDL2 | Upstream iOS dependency scripts/framework path | Requires separate dependency build | **NOT STARTED** |
| ANGLE/EGL/GLES | Upstream `scripts/ios/fetch-angle.sh`, `package-ipa.sh` | Framework supply chain and link require verification | **NOT STARTED** |
| UIKit lifecycle | Upstream SDL/launcher iOS code | No application target in this increment | **NOT STARTED** |
| Touch input | SDL iOS path and Source input integration | No runtime event test | **NOT STARTED** |
| Audio | SDL/CoreAudio plus Source sound system | No linked audio target | **NOT STARTED** |
| Filesystem/GameData | Source filesystem and sandbox boundary design | No runtime filesystem test | **NOT STARTED** |
| CStrike client/server/shared | Upstream tree inventory | Not compiled in this increment | **NOT STARTED** |
| Apple signing/device launch | Apple Developer identity and iPhone 14 Pro | Not available in current session | **BLOCKED** |

## Phase 1.2 Tier1 status before remote build

| Area | Status | Evidence/next check |
|---|---|---|
| Full `tier1` inventory | **VERIFIED** | 47 `.cpp`, 3 local headers, 86 public headers at pinned upstream commit |
| Upstream extra C unit | **VERIFIED** | `utils/lzma/C/LzmaDec.c` listed by `tier1/wscript` |
| Automated unit discovery | **VERIFIED** | Run `48974210162` discovered and processed 48 units from the fetched tree |
| Individual Tier1 compile results | **VERIFIED** | Run `48974210162`: 21 VERIFIED, 27 BLOCKED, per-unit logs preserved |
| Common Tier1 archive | **VERIFIED** | Run `48974210162`: 21 real objects archived; full source set still blocked |
| `pathmatch.cpp` | **UNKNOWN** | Not in upstream non-Windows wscript; explicitly measured by Phase 1.2 inventory |
| Win32-conditional units | **UNKNOWN** | `KeyValues.cpp`, `interface.cpp`, `NetAdr.cpp`, `memstack.cpp`, `uniqueid.cpp`; compiler diagnostics required |
| Engine Core handoff | **LIKELY** | `engine/wscript` identifies tier0/tier1/tier2/tier3/vstdlib/mathlib and external libraries |

### Confirmed first-run blockers

| Blocker | Status | Next action |
|---|---|---|
| `g_pMemAlloc` in `public/tier1/utlmemory.h:337` | **VERIFIED** root cause | Define `REMEMBER_ALLOC_SIZE_FOR_VALGRIND=1` for iOS compile configuration |
| C++17 `register` in `checksum_md5.cpp` | **VERIFIED** root cause | Apply `-Wno-register` only to this legacy unit |
| `fileio.cpp` `CDirWatcher` declaration mismatch | **BLOCKED** | Inspect after common memory error is removed; prepare guarded iOS declaration/implementation adaptation if still present |

GameData remains external user data and is not fetched, bundled or committed.
