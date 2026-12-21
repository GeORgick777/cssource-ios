# Dependency status across verified Phase 1–3 boundaries

Snapshot: **2026-12-19** (remote commit `b10aa71e…`; upstream pin
`efda7d36c57215bcb0f1e676341e77c448b91a90`). Dispatch `50433050222` on it
(`simulator=true`, success) repeated both Simulator starts; the `order` stage of the
gate passed in both profiles (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`).
Status: **PARTIAL** — every component of the pinned engine graph is compiled and
linked for iOS ARM64 and the engine has been started in the Simulator up to the
ToGLES device; touch input and the audio runtime are NOT TESTED; no Source frame
has been rendered; the physical device is BLOCKED (signing/provisioning).
Role: living report; the vocabulary of statuses is `docs/REPORT_FORMAT.md`.

Status terms: **VERIFIED** means observed in source or a completed build log;
**UNKNOWN** means not yet proven; **BLOCKED** means an
external prerequisite prevents the step.

| Component | Source/configuration | iOS ARM64 status | Evidence |
|---|---|---|---|
| Apple Clang/Xcode/iPhoneOS SDK | GitHub `macos-15` runner and `xcrun` | **VERIFIED**: Xcode 16.4, iOS SDK 18.5 | Run `48975389712` succeeded |
| Source `tier1/checksum_crc.cpp` | `tier1/checksum_crc.cpp` in pinned primary SHA | **VERIFIED** `arm64-apple-ios` compile | Run `48975389712` succeeded |
| Source tier1 headers | `public/tier1`, `public/tier0` | **VERIFIED** included by direct compile command | Run `48975389712` succeeded |
| Source tier0 library | `ci/tier0-ios/build_tier0.sh`, POSIX/iOS upstream units | **VERIFIED** compile/archive/link | Phase 2 run `48978700981` |
| Source vstdlib boundary | `cvar.cpp`, `KeyValuesSystem.cpp`, `random.cpp` | **VERIFIED** compile/archive/link | Phase 2 run `48978700981` |
| Engine Core link probe | Real Tier1 + Tier0 + vstdlib archives | **VERIFIED** arm64 executable link | Phase 2 run `48978700981` |
| SDL2 | Upstream iOS dependency scripts/framework path | **VERIFIED**: iPhoneOS+Simulator ARM64 static archives and XCFramework (run `49001400422`); `SDL2.framework` for the engine built by upstream `build-deps.sh` (runs `49007239589`, `50276074837`) | Full `hl2` engine build, install and IPA packaging passed in run `50276074837`; in run `50378640944` the Simulator build created its hidden SDL window through this framework; in run `50409997806` the game window (`CSDLMgr::CreateGameWindow`) was created in the lifecycle start, and both starts ended the process by themselves (exit patch) |
| ANGLE/EGL/GLES | Upstream `scripts/ios/fetch-angle.sh`, `package-ipa.sh` | **VERIFIED (asset + Mach-O on macOS, runs `49007239589`, `50276074837`)**: hashes, license, platform, arm64, load commands; frameworks embedded into the engine bundle; loaded from the bundle by the engine process in run `50378640944` (iOS Simulator 26.2, ANGLE Metal Renderer); deployment-target (16.0 vs 12.0) behaviour on physical devices --- BLOCKED (signing/provisioning) | Loaded from the bundle in the Simulator runs `50378640944` and `50409997806` (`angle 34/34` in both starts of the latter); in run `50409997806` the ToGLES device (`IDirect3DDevice9`, `GLMContext`) was created behind `materials->SetMode()`; no Source frame rendered yet |
| UIKit lifecycle | `ios/CSSourceIOS` UIKit host | Bootstrap lifecycle launched twice in iOS Simulator | **VERIFIED** runs `48989373764`, `50276074792`, `50407562004`; since commit `0f2b9a9c…` the two sessions are judged by `ci/phase3-ios/check_phase3_sessions.py` (eleven ordered markers in each) — run `50431097660`, job `155609630460` |
| Touch input | SDL iOS path and Source input integration | No runtime event test | **NOT STARTED** |
| Audio | SDL/CoreAudio plus Source sound system | `libvaudio_minimp3.dylib` and `libsoundemittersystem.dylib` linked in runs `50276074837`, `50280717009`; the sound system was not observed running in any collected start | **NOT TESTED** (runtime) |
| Filesystem/GameData | Source `IFileSystem` bootstrap and sandbox host path | AppSystem setup/search path lifecycle ran in Simulator; no actual CS:S content loaded | **VERIFIED boundary** runs `48989373764`, `50276074792`; in run `50409997806` the engine itself read the project fixture `hl2/gameinfo.txt` from `Documents` (`filesystem BaseDir: …/Documents`) |
| CStrike client/server/shared | Upstream tree inventory | Translation unit lists reproduced with the pinned `vpc_parser.py` (server 561, client 573 + `in_touch.cpp`, no missing or duplicate files); run `50280717009` (`workflow_dispatch`, `cstrike`) compiled all 2228 translation units of the `cstrike` configuration (0 compile errors) and linked `libclient.dylib` and `libserver.dylib` with `-Wl,-undefined,error` | **VERIFIED** (compile + link); runtime NOT TESTED — every Simulator start so far was built with `game=hl2` |
| Apple signing/device launch | Apple Developer identity and iPhone 14 Pro | Not available in current session | **BLOCKED** |

## Phase 1.2 Tier1 status after final remote build

| Area | Status | Evidence/next check |
|---|---|---|
| Full `tier1` inventory | **VERIFIED** | 47 `.cpp`, 3 local headers, 86 public headers at pinned upstream commit |
| Upstream extra C unit | **VERIFIED** | `utils/lzma/C/LzmaDec.c` listed by `tier1/wscript` |
| Automated unit discovery | **VERIFIED** | Run `48975389712` discovered and processed 48 units from the fetched tree |
| Individual Tier1 compile results | **VERIFIED** | Run `48975389712`: 48 VERIFIED, 0 BLOCKED, per-unit logs preserved |
| Common Tier1 archive | **VERIFIED** | Run `48975389712`: 48 real objects archived |
| `pathmatch.cpp` | **VERIFIED** | Explicitly measured and compiled for iOS ARM64 |
| Win32-conditional units | **VERIFIED** | `KeyValues.cpp`, `interface.cpp`, `NetAdr.cpp`, `memstack.cpp`, `uniqueid.cpp` compiled under iOS defines |
| Engine Core handoff | **VERIFIED** boundary | Phase 2 resolves the selected Tier1/Tier0/vstdlib boundary; `engine/`, tier2 and tier3 are linked into the full graph in runs `50276074837`, `50280717009`; the frame loop remains NOT TESTED (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`) |

### Confirmed first-run blockers

| Blocker | Status | Next action |
|---|---|---|
| `g_pMemAlloc` in `public/tier1/utlmemory.h:337` | **VERIFIED** root cause; fixed | `REMEMBER_ALLOC_SIZE_FOR_VALGRIND=1` is part of the iOS compile configuration; final run passed |
| C++17 `register` in `checksum_md5.cpp` | **VERIFIED** root cause; fixed | `-Wno-register` is applied only to this legacy unit; final run passed |
| `fileio.cpp` `CDirWatcher` declaration mismatch | **VERIFIED** root cause; fixed | Run `48975389712` compiled `fileio.cpp` successfully with deterministic iOS patcher |

## Финальный Tier1 result

Run `48975389712` подтвердил 48/48 translation units и archive
`libsource-tier1-ios-arm64.a`. `nm -u` показывает внешние symbols, включая
Tier0 functions, C/C++ runtime, POSIX, pthread и system APIs. Они документируют
границу следующего Engine Core/tier0 link; static archive creation и iOS ARM64
object verification при этом прошли успешно.

GameData remains external user data and is not fetched, bundled or committed.

## Phase 2 result

Run `48978700981` подтвердил 48/48 Tier1, 14/14 Tier0, 3/3 vstdlib
translation units, три ARM64 archives и `Mach-O arm64` Engine Core link probe
с iOS minimum OS 15.0 / SDK 18.5. Executable имеет `NOUNDEFS`; его `nm -u`
содержит только Apple runtime, POSIX, pthread и libc++ symbols. Это подтверждает
выбранную compile/archive/link boundary, но не runtime, signing, device launch
или gameplay.

## Phase 3 Engine Core bootstrap status

| Component | Status | Evidence / next gate |
|---|---|---|
| `appframework/AppSystemGroup.cpp` | **VERIFIED** | Compile/archive/link and real lifecycle: run `48989373764` |
| `appframework/posixapp.cpp` | **VERIFIED** | Compile/archive/link: run `48989373764` |
| `public/filesystem_init.cpp` | **VERIFIED** | Compile/archive/link and bootstrap path: run `48989373764` |
| `filesystem_stdio` selected units | **VERIFIED** | upstream selected subset compiled/archived/linked: run `48989373764` |
| `vpklib` selected units | **VERIFIED** | packed-store subset compiled/archived/linked: run `48989373764` |
| `tier2/defaultfilesystem.cpp` | **VERIFIED** | archived and validated: run `48989373764` |
| `tier2/tier2.cpp` | **VERIFIED** | archived and validated; not force-loaded in probe: run `48989373764` |
| Static AppSystem bootstrap probe | **VERIFIED** | ARM64 Mach-O link and runtime lifecycle: run `48989373764` |
| UIKit host application | **VERIFIED** | unsigned iPhoneOS and Simulator app builds: run `48989373764` |
| Simulator runtime | **VERIFIED** | install, launch, clean shutdown and relaunch: run `48989373764` |
| Physical device runtime | **BLOCKED** | signing, provisioning and device unavailable |
| renderer / audio / input | **PARTIAL** — compile + link VERIFIED (runs `50276074837`, `50280717009`); Simulator VERIFIED for the launcher stage and for the start up to the shader device; no frame | `libmaterialsystem`, `libshaderapidx9`, `libstdshader_dx9`, `libstudiorender`, `libvguimatsurface`, `libinputsystem`, `libvaudio_minimp3` linked in run `50276074837`; the engine bundle was started four times in the iOS Simulator (runs `50319061312`, `50354278638`, `50378640944`, `50409997806`): the first two stopped in `launcher_main/main.cpp`, before `liblauncher.dylib` was loaded; in run `50378640944` `liblauncher.dylib` and every AppSystem library of the graph loaded and the hidden SDL window with its EGL context was created (the context of the launcher stage), the start stopped at the missing `gameinfo.txt` before any `Init()`, and the process stayed alive after `LauncherMain()`; in run `50409997806` both starts ended the process by themselves, and the lifecycle start ran `Init()` of every system and `ModInit()` up to the game window and the ToGLES device behind `materials->SetMode()`, where the start was stopped by the `Error()` on the missing background image; no frame, audio or input integration started |
| full `engine/` | **VERIFIED (compile + link, library load, start up to the shader device)** | `libengine.dylib` linked in runs `49007239589`, `50276074837`; loaded by the engine process in run `50378640944`; in run `50409997806` the lifecycle start reached `CEngineAPI::Run()` → `ModInit()`, the game window and the shader device, then stopped at the `Error()` on the missing background image (`SetupStartupGraphic()`); `CEngineAPI::MainLoop()` was not reached |

## Milestone 1B renderer bring-up audit

| Area | Status | Evidence / next gate |
|---|---|---|
| Pinned upstream source audit | **VERIFIED** | `ci/phase3-ios/audit_renderer_backend.py`, pinned SHA checked exactly |
| Backend decision | **VERIFIED (recorded)** | `shaderapidx9` + DX abstraction → ToGLES; SDL2 drawable; ANGLE/EGL Metal candidate has verified release bytes and Mach-O metadata and was loaded by the engine process in run `50378640944`; on physical devices BLOCKED (signing/provisioning) |
| `shaderapidx9` GL-abstraction device path | **VERIFIED (source inspection)** | `Connect()` calls `ToGLConnectLibraries()` and still calls `Direct3DCreate9()`; ToGLES implements D3D-shaped methods |
| ToGLES API translation | **VERIFIED (source inventory)** | `dxabstract.cpp` implementations and `public/togles` inline surface inspected; the call inventory is `ci/phase3-ios/audit_togles_surface.py`, compile and link see below |
| ToGL license header | **VERIFIED (source inspection)** | `TOGL CODE LICENSE`, MIT terms in public and implementation files |
| SDL2 pinned source | **VERIFIED (source + build)** | submodule SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb`, SDL 2.0.17 and `LICENSE.txt` inspected; static archives/XCFramework built in run `49001400422`; engine `SDL2.framework` built by upstream `build-deps.sh` in runs `49007239589`, `50276074837` |
| ANGLE release assets | **VERIFIED (hash + archive metadata + Mach-O)** | device and Simulator ARM64 archives downloaded; SHA-256 matches GitHub release digests; frameworks declare iOS 16.0 (upstream toolchain targets 12.0); load commands inspected on macOS in runs `49007239589`, `50276074837`; embedded into the engine bundle; loaded from the bundle by the running engine in run `50378640944` (Simulator iOS 26.2); devices below iOS 16.0 and the physical device not tested |
| ToGLES translation layer | **VERIFIED** (compile + link; device creation in the Simulator) | 11 units `togles/linuxwin` compiled and `build/togles/libtogl.dylib` linked in runs `49007239589`, `50276074837`; in run `50409997806` the `IDirect3DDevice9` and its `GLMContext` were created behind `materials->SetMode()`; no frame has been rendered through it |
| Material System + shader graph iOS build | **VERIFIED (compile + link)** | 22 units `materialsystem/`, 15 `shaderapidx9`, 3 `shaderlib` and 104 `stdshaders` compiled; `libmaterialsystem.dylib`, `libshaderapidx9.dylib` and `libstdshader_dx9.dylib` linked in run `50276074837`; in run `50378640944` `libmaterialsystem.dylib` and `libshaderapidx9.dylib` were loaded by the engine process and `SetShaderAPI()` returned; `Init()` and `SetMode` ran in run `50409997806`: every `Init()` of the internal AppSystem group returned `INIT_OK`, `ModInit()` reached the game window, and `materials->SetMode()` returned `true` behind the created ToGLES device; the start was stopped by the `Error()` of the missing startup background image before any material of the game data or a frame |
| Backend ARM64 build/static link | **VERIFIED for `hl2` and `cstrike`** | 47 targets (21 static archives, 25 dylibs, `hl2_launcher`) linked with `-Wl,-undefined,error` in runs `50276074837` (`hl2`, 2207/2207 waf tasks) and `50280717009` (`cstrike`, 2275/2275 waf tasks), 0 errors each; 26 files installed, ad-hoc signed bundle and `game-SourceEngine-<game>.ipa` packaged; this is not a runtime result |
| Graphics context/device/surface/present | **PARTIAL — launcher stage and shader device creation VERIFIED in the Simulator, no Source frame** | Engine bundle started four times in the iOS Simulator (runs `50319061312`, `50354278638`, `50378640944`, `50409997806`): kill at exec for a `get-task-allow` ad-hoc signature, then a stop caused by the re-exec of `main()`; in run `50378640944` the re-exec fix is verified and `CSDLMgr::CreateHiddenGameWindow()` created the hidden SDL window, the EGL context and three swaps on the ANGLE frameworks loaded from the bundle (the context of the launcher stage). In the lifecycle start of run `50409997806` the game window was created and `materials->SetMode()` returned `true` behind the created ToGLES device (`IDirect3DDevice9`, `GLMContext`); the start stopped at the `Error()` on the missing background image before the first frame, so the surface and the present of a Source frame are not confirmed. Physical device BLOCKED (signing/provisioning) |
| Material System runtime/Source integration | **PARTIAL — VERIFIED in the Simulator up to the startup graphic** | `EngineHost` registers CVar + filesystem only; in run `50378640944` `libmaterialsystem.dylib` and `libshaderapidx9.dylib` were loaded and connected by the engine process; in run `50409997806` (lifecycle start) `Init()` of every system returned `INIT_OK`, `ModInit()` reached the game window and `materials->SetMode()` returned `true`; materials of the game data, a frame and the shutdown after `Main()` were not reached |
| Source Renderer First Frame | **BLOCKED** | Source-owned render operations and present required; the start stops in `SetupStartupGraphic()` on missing Valve content, so the user's game data are needed (M2-G3, `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`) |

Implementation is recorded in `docs/PHASE_3_RESULTS.md`,
`docs/MILESTONE_1_RESULTS.md` and `docs/MILESTONE_1B_RENDERER_BRINGUP.md`;
current gate statuses — in `docs/MILESTONE_1B_FINAL_RESULTS.md` (M1B) and
`docs/MILESTONE_2_ENGINE_LIFECYCLE.md` (engine lifecycle); decisions — in
`docs/ADR/0006-ios-renderer-backend.md` and
`docs/ADR/0007-ios-process-ends-with-the-launcher.md`.
