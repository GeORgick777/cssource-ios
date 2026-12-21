# Phase 0 — Source 1 / CS:S iOS technical research

Audit date: **2026-12-12**
Host: Windows 11 x64
Research checkouts: `research/upstream/` (ignored; not product dependencies)
Role: audit record of **2026-12-12**; it is not rewritten under later results. The current
state of the project is in `README.md`, `docs/MILESTONE_2_ENGINE_LIFECYCLE.md` and
`docs/MILESTONE_1B_FINAL_RESULTS.md`; the format of the reports is
`docs/REPORT_FORMAT.md`.

## Executive result

**VERIFIED:** the official Source SDK 2013 is a usable technical reference and
the only engine source in this audit with an official Valve provenance record.
It contains Source 1 engine, tier, filesystem, VGUI, physics and renderer
infrastructure, but it does not contain Counter-Strike: Source client, server
or shared game code and it has no iOS/Apple ARM64 target.

**VERIFIED:** the three named `cstrike_sdk2013` repositories are aliases of one
revision, not three independent implementations. Their checked tree contains
CS:S-oriented client/server/shared code and `game/mod_cstrike`, but the history
records an import from `Lambdagon/TFCS_SRC` and the checked repository does not
establish redistribution rights for those additions.

**VERIFIED:** the two Source iOS repositories provide concrete historical
platform evidence. The legacy fork targets `armv7-apple-ios6.0` with OpenGL ES
2. The render fork has an `aarch64-apple-ios`, arm64, iOS 12 toolchain and an
SDL2 + ANGLE/EGL/GLES path, but its latest audited iOS workflow failed and it
targets Portal/Portal 2 rather than CS:S. Both disclose TF2 2018 leak origin and
are study-only references.

**VERIFIED:** TF2Classic contributes useful Android ARM64, CMake, SDL, launcher,
filesystem and dependency-layout patterns, but no iOS target. Its engine also
discloses TF2 2018 leak origin.

**VERIFIED:** Xash3D FWGS has the strongest audited mobile build integration,
including an iOS arm64 Xcode/SDL3 workflow, but it is a GoldSrc engine and
cannot load Source 1 CS:S game code.

**BLOCKED:** no audited repository combines complete CS:S game code, a clean
modern iOS ARM64 platform implementation and a successful real CS:S map/bot
launch. No iOS or device build was run in this Windows session.

## ОБНОВЛЁННЫЙ ТЕХНИЧЕСКИЙ МАРШРУТ К iOS ARM64

После сравнения трёх Source-кандидатов основной технический маршрут Phase 1 —
`source-engine-ios-render-build`, а не прежняя абстрактная схема
«official SDK + новый iOS port». Product route всё ещё условный, потому что
разрешённый CS:S game-code component не выбран.

1. Взять `source-engine-ios-render-build` как primary baseline для Apple
   lifecycle, drawable size, SDL2, `aarch64-apple-ios` и ANGLE/EGL/GLES-over-
   Metal. Его iOS workflow был failure, поэтому сначала нужен независимый
   compile/link/runtime proof.
2. Использовать `nillerusr/source-engine` как engine fallback: это наиболее
   свежая общая Source 1 база в сравнении, с CStrike tree и OpenGL/materialsystem
   work, но без найденного Apple target.
3. Использовать `tf2classic-source-engine` только как ARM64/CMake reference:
   Android `arm64-v8a`, Linux AArch64, ToGLES, touch/audio/filesystem patterns.
   Android backend не переносится на iOS без отдельного Apple adapter.
4. Получить отдельно документированный rights-cleared CS:S client/server/shared
   component либо подготовить независимо проверенную clean-room реализацию.
   Наличие CStrike directories в трёх research trees не является разрешением на
   включение этого кода в продукт.
5. Сначала доказать generic `arm64-apple-ios` static proof на macOS CI, затем
   собирать выбранный engine target и только после этого проверять map load.
6. Для renderer первым проверять ANGLE/EGL/GLES-over-Metal; native Metal —
   следующий вариант при доказанной несовместимости или неприемлемых ограничениях.
7. Хранить CS:S content, VPK, maps, models и sounds вне Git и IPA; импортировать
   в sandbox только пользовательские законно полученные GameData.

Этот маршрут **LIKELY** является кратчайшим техническим путём к реальной CS:S
карте после прохождения game-code gate. Это не заявление о реализации. Runtime
остаётся **BLOCKED** до macOS build proof, проверки выбранного engine и разрешённого
game code.

## Strategy comparison

Scores are engineering estimates based on the audited trees. They describe
work and risk, not completed support.

| Strategy | Work volume | Main blockers | Renderer route | CS:S game logic | ARM64 complexity | First real-map prospect | Verdict |
|---|---|---|---|---|---|---|---|
| **A. Official SDK + clean/right-cleared CS:S component + new iOS port** | Very high; engine platform, renderer integration, Apple packaging, game DLL integration and ABI cleanup | CS:S code rights or clean-room implementation; no existing iOS target; Steam/Windows assumptions | Start with compatibility GLES/EGL path if audited; later native Metal | Complete only if separately supplied; official SDK alone has none | High, but source and build provenance are controllable | **Best conditional prospect** | **Recommended product route** |
| **P. iOS render baseline + permitted game component** | Medium-to-high; Apple integration already described, then ABI/runtime cleanup | No successful iOS run; game-code gate; ANGLE supply chain | ANGLE/EGL/GLES over Metal | CStrike tree shape present in research tree; product component unresolved | Apple ARM64 target text exists; device/runtime proof absent | **Shortest technical prospect** | **Phase 1 primary; study baseline only** |
| **F. nillerusr engine + Apple port** | High; current common Source base plus new Apple layer | No Apple target; game-code gate; materialsystem/runtime proof | OpenGL rewrite; renderer still needs Apple proof | CStrike tree present; product component unresolved | Android/ARM support, no Apple target | Strong fallback prospect | **Engine fallback** |
| **R. TF2Classic CMake/ARM patterns** | High; Android layer must be replaced for Apple | No iOS target; game-code and renderer mismatch | ToGLES/GLES patterns | CStrike tree present, runtime target is TF2C-oriented | Android arm64/Linux AArch64, no Apple target | Longer than P/F | **Portability reference** |
| **B. `cstrike_sdk2013` + modern iOS platform port** | High; less game-code reconstruction, still nearly the same engine/platform work | Added CS:S provenance and rights are UNKNOWN; no iOS target; fork is not compileable evidence | Same compatibility/native choices as A | CS:S client/server/shared tree appears present; no successful build or match evidence | High; inherited desktop assumptions remain | Technically strong if rights and build gaps resolve | **Study only until provenance resolves** |
| **C. Leak-derived iOS Source fork adapted to CS:S** | Medium-to-high source delta; existing iOS renderer reduces platform investigation | Disclosed TF2 2018 leak origin; wrong game target; no accepted product provenance | Legacy GLES2 or modern fork's ANGLE/EGL/GLES over Metal | Portal/TF2-oriented code, not a verified CS:S implementation | Medium-to-high | Potentially fast in an unrestricted experiment, unusable for this product | **Reject for product** |
| **D. TF2Classic mobile engine + CS:S integration** | High; Android assumptions must be replaced and game interfaces reconciled | Disclosed leak origin; no iOS target; TF2C game/runtime differences | Existing GLES/toggles and SDL patterns, no iOS Metal packaging | TF2C logic, not CS:S; still needs full CS:S component | High; Android ARM64 is not Apple ARM64 | Poorer than A/B despite mobile patterns | **Reject for product; study patterns only** |
| **E. Xash3D/HLSDK adaptation** | Extreme; engine file formats, renderer, networking, physics and game ABI differ | GoldSrc is not Source 1; CS:S assets/code are incompatible; GPL/component audit | Existing mobile GLES/SDL3; does not provide Source renderer | HLSDK/GoldSrc game code, not CS:S | iOS ARM64 is proven for Xash, irrelevant to Source compatibility | No credible direct CS:S prospect | **Wrong engine** |

### Почему primary/fallback — наиболее близкие Source 1 варианты

Official SDK supplies engine-side contracts and implementation families:
tier libraries, `IFileSystem`, VGUI, material/shader interfaces, client/server
frameworks, physics integration and VPC project descriptions. Аудит показал,
что missing game layer — не проблема launcher configuration. `cstrike_sdk2013`
содержит 87 client, 90 server и 81 shared-файл плюс 1,237 файлов
`game/mod_cstrike`. Одновременно `source-engine-ios-render-build`,
`tf2classic-source-engine` и `nillerusr/source-engine` содержат полный набор
`game/client/cstrike`, `game/server/cstrike`, `game/shared/cstrike` из 116, 96 и
86 файлов соответственно. Это VERIFIED inventory, но не evidence сборки.

The game layer includes CS-specific player/rules, weapons, buy menus and HUD,
hostage and bomb entities, navigation/NextBot integration, resources and mod
metadata. A real local bot match therefore requires all of the following to
agree at runtime: client DLL, server DLL, shared definitions, entity/network
tables, physics, map entities, navigation data, weapon scripts, localization,
materials/models/sounds and the engine's filesystem search paths. A blank iOS
window or a Source test scene does not satisfy that requirement.

## Repository matrix

The status terms are used deliberately: `VERIFIED` means observed in the
checked source/history or a recorded CI result; `LIKELY` is an engineering
inference; `UNKNOWN` is not established; `BLOCKED` requires an external
condition.

| Repository / URL | Checked SHA and date | License / provenance | Engine and game code | Build systems / targets / ARM64 | Graphics | Touch / audio / filesystem | CI evidence | Reusable components | Difficulty / verdict |
|---|---|---|---|---|---|---|---|---|---|
| [Valve Source SDK 2013](https://github.com/ValveSoftware/source-sdk-2013) | `80092f45d567dd680e798f1f9245e719f5fe2155`; 2026-12-10 | Valve `SOURCE 1 SDK LICENSE`; official Valve SDK, `VERIFIED` | Source 1 engine/tier plus HL2, HL2DM and TF2; `src/game/*/cstrike` absent, `VERIFIED` | VPC/Visual Studio 2022 and Linux Steam Runtime; no iOS target or Apple ARM64 link path, `VERIFIED` | Desktop D3D/OpenGL-era Source material/shader stack; no iOS backend | Desktop input/audio/platform code; Source filesystem/VPK/search paths; no iOS adapters | No top-level engine workflow or verified iOS run | Engine interfaces, tier libraries and permitted SDK code after notice audit | Very high; **use within Valve terms** |
| [`vrad258/cstrike_sdk2013`](https://github.com/vrad258/cstrike_sdk2013) | `f6f960fcd913c040d11df8168c6a54b2edd1fb29`; 2025-05-08 | Valve text copied; added-code rights UNKNOWN; history includes `Lambdagon/TFCS_SRC` import | Official SDK plus 87 client, 90 server, 81 shared CS:S files and `game/mod_cstrike`, `VERIFIED` tree presence | Inherited VPC/Linux; no iOS/Apple ARM64 target or successful build | Inherited Source desktop renderer; no mobile backend | Inherited Source systems; CS:S data paths refer to external game content | No workflow/run proving compile or gameplay | Module inventory and delta analysis only until rights are documented | High; **study only / legal review** |
| [`ConnorBP/cstrike_sdk2013`](https://github.com/ConnorBP/cstrike_sdk2013) | Same `f6f960f...`; 2025-05-08 | Same tree and provenance; alias, not independent evidence | Same CS:S additions as `vrad258`, `VERIFIED` identical revision | Same inherited build and platform limitations | Same | Same | No independent evidence | Same audit reference | High; **alias / study only** |
| [`blackletum/cstrike_sdk2013`](https://github.com/blackletum/cstrike_sdk2013) | Same `f6f960f...`; 2025-05-08 | Same tree and provenance; alias, not independent evidence | Same CS:S additions as `vrad258`, `VERIFIED` identical revision | Same inherited build and platform limitations | Same | Same | No independent evidence | Same audit reference | High; **alias / study only** |
| [Legacy Source iOS](https://github.com/TimofeyLednev/source-engine-legacy-ios) | `80ebe804296352230bb57560138ab9a6c5bca1d5`; 2026-07-12 | Valve text plus explicit TF2 2018 leak disclosure; rejected | Source/TF2-oriented engine; not verified CS:S | Waf and custom cctools; `armv7-apple-ios6.0`, `VERIFIED`; no arm64 | `togles` + OpenGL ES 2, UIKit/EAGL | SDL2 touch/input and SDL audio branches; Source filesystem | No iOS workflow; docs say launchable IPA work ongoing | Platform design ideas only; no code import | High/obsolete; **reject** |
| [Source iOS render build](https://github.com/IHateNumber3/source-engine-ios-render-build) | `efda7d36c57215bcb0f1e676341e77c448b91a90`; 2026-12-02 | Explicit TF2 2018 leak; Portal source injection; rejected | Portal/Portal 2-oriented Source fork, not CS:S | Waf + CMake; `aarch64-apple-ios`, arm64, iOS 12 toolchain, `VERIFIED` target description | ANGLE/EGL/GLES over Metal, SDL drawable handling | SDL touch/input/audio; Source search paths; bundled frameworks/rpath scripts | Latest audited iOS run `46980152001` failed; no successful IPA established | Architecture observations only; ANGLE supply chain requires new audit | High; **reject** |
| [`nillerusr/source-engine`](https://github.com/nillerusr/source-engine) | `9f9a2053b7a449ec8389c3eeaad693aa113396ec`; 2026-11-21 | README explicitly discloses TF2 2018 leak origin; technical study reference | 116 client, 96 server and 86 shared CStrike files; common Source tree | Waf; Android/ARM support and workflows; no Apple/iOS target found | OpenGL/materialsystem rewrite task, SDL/ToGLES paths; Source filesystem | GitHub build/test workflows exist; no audited successful iOS or CS:S run | Current common Source base and CStrike module shape; Apple adapter still required | High; **engine fallback / study only** |
| [TF2Classic Source Engine](https://github.com/tf2classic-android/tf2classic-source-engine) | `607da603949476b3070041994b12fc58f131672c`; 2025-01-29 | Explicit TF2 2018 leak disclosure; rejected | Source/TF2Classic engine and TF2C game code, not CS:S | CMake; Android `armeabi-v7a`/`arm64-v8a`, Linux AArch64; no iOS target | SDL2 and GLES/toggles; no iOS packaging | SDL2 input/audio, Source filesystem and VPK patterns | GitLab CI definitions for Android/Linux; no independently verified current result in this audit | Build/data organization observations only | High; **reject** |
| [TF2Classic Android launcher](https://github.com/tf2classic-android/tf2classic-android-launcher) | `9578088bbcfa50f6307c098403485b1e73ca195d`; 2025-01-28 | No complete product provenance record established in checked tree; `UNKNOWN` | Java/SDL launcher around TF2Classic native runtime; not CS:S | Gradle Android app, SDL activity, native library loading; Android only | SDL surface supplied by Android integration | Finds `gameinfo.txt`, configures VPK paths, imports/extracts launcher data; Android storage APIs | No iOS evidence | Data discovery, launcher/native lifecycle patterns as design references | Medium as launcher reference; **study only** |
| [TF2Classic engine libs](https://github.com/tf2classic-android/source-engine-libs) | `4689a41299e5008e04b57d54a48f8fcc680a6e5f`; 2024-04-23 | Prebuilt dependency bundle; per-component provenance/license audit required | SDL2, zlib, curl, crypto, image/audio libraries; no game code | Android AArch64 and ARM plus Linux/Windows prebuilt artifacts | No renderer implementation | Dependency support only | No product build evidence | Layout pattern only; do not copy opaque binaries | Medium; **study only / audit each dependency** |
| [TF2Classic thirdparty](https://github.com/tf2classic-android/source-thirdparty) | `1ebfbd6e15b894d00ea1bd6ef518a406dd4851ae`; 2024-04-23 | Vendored component licenses must be inventoried individually | SDL2, OpenAL/codecs and build sources; no CS:S game code | Shell/autotools-oriented dependency builds; primarily desktop in checked script | SDL/OpenGL-related support | SDL/OpenAL/audio and codec dependencies | No iOS build evidence | Dependency build ideas, not product inputs | Medium; **study only** |
| [Xash3D FWGS](https://github.com/FWGS/xash3d-fwgs) | `f31b8c3b0cb6290c666222348d8ff2b1ba2f6e26`; 2026-12-10 | GPL/per-component notices; no single root SPDX claim; original Xash3D-derived code | GoldSrc engine and dynamic HLSDK game libraries, not Source 1/CS:S | Waf/Xcode/Gradle; iOS arm64 Xcode path, `VERIFIED`; workflow `48388298363` succeeded at workflow level | Native GLES/software/mobile renderers; SDL3 | SDL3 UIKit, touch/gamepad/audio, explicit filesystem and dynamic libraries | iOS arm64 workflow success; no Source/CS:S evidence | Lifecycle, CI, data import and platform boundary patterns after GPL audit | Wrong engine; **study only** |
| [FWGS portable HLSDK](https://github.com/FWGS/hlsdk-portable) | `b562490665c48d273f352d62228577cd003c4d92`; 2026-11-22 | Half-Life 1 SDK license; GoldSrc scope, `VERIFIED` | GoldSrc/HLSDK game code and CMake/Android packaging, not Source 1 | CMake/Waf/Gradle; Android/mobile patterns; no CS:S/iOS Source target | GoldSrc render interfaces | SDL2 controller integration and GoldSrc filesystem | Repository workflows are not CS:S/iOS evidence | GoldSrc mobile patterns only | Wrong engine; **study only** |
| [SDL](https://github.com/libsdl-org/SDL) | `b08d543fe2fc7995e51dceb481cbc71fc7ad609c`; 2026-12-11 | zlib-style SDL license in `LICENSE.txt`; `VERIFIED` | Platform library, no Source/game code | CMake/Xcode; iOS UIKit, Metal and OpenGL ES source backends, `VERIFIED` | Provides Metal/OpenGL ES window/render support, not Source material rendering | UIKit touch, GameController/HID and CoreAudio source paths; filesystem helpers | SDL project CI is not evidence of Source integration | Candidate platform layer after pin/license audit | Low for adapter, high integration impact; **candidate dependency** |

## CS:S game-code delta

The three CS:S URLs resolve to the same commit and therefore must be counted
once. At that commit the following file-level facts are **VERIFIED**:

| Required runtime area | Evidence in checked tree | What it means for iOS |
|---|---|---|
| Client DLL | `src/game/client/cstrike/` — 87 files; client VPC lists CS-specific HUD, VGUI, player, weapons, buy and entity sources | Must compile against the selected client interfaces and replace desktop/UI assumptions |
| Server DLL | `src/game/server/cstrike/` — 90 files; server VPC lists rules, player, entities, weapons, hostage/bomb and bot-related sources | Must compile, link and run a local server in-process or through an iOS-compatible runtime boundary |
| Shared DLL | `src/game/shared/cstrike/` — 81 files | Client/server datatables, prediction, weapon and rules ABI must match exactly |
| Mod content/configuration | `game/mod_cstrike/` — 1,237 files; `gameinfo.txt`, scripts, resources and metadata | Requires external user data and a safe Source filesystem/VPK search path |
| Bots/navigation | CS:S tree contains NextBot-related interfaces/implementations and navigation references | A map-only boot is insufficient for the first-match goal; nav data and bot logic need validation |
| Physics/engine contracts | Inherited SDK engine, VPhysics, filesystem, material system, networking and tier libraries | Platform work must preserve ABI, alignment, threading and 64-bit assumptions |

This is a source-tree inventory, not a claim that the fork compiles. Its own
history includes `Cstrike port start (not compileable yet)` and later fixes, but
the audit found no successful CS:S build or gameplay run. The exact missing
provenance is also why this delta cannot be copied into the product at Phase 0.

## Source renderer and platform analysis

### Existing desktop dependency shape

The official SDK is organized around Source's material system, shader APIs,
`togles`/OpenGL compatibility code and desktop platform implementations. Its
documented build systems are VPC/Visual Studio and Linux Steam Runtime. The
engine expects desktop window creation, filesystem/search-path conventions,
audio devices, input devices, Steam interfaces and platform-specific dynamic
loading. The official tree contains no verified iOS renderer or Apple ARM64
link workflow.

### Candidate renderer routes

| Route | Source delta | Technical value | Risk / status |
|---|---|---|---|
| Native desktop D3D | None for Windows; unusable on iOS | Reference behavior only | **BLOCKED** on iOS |
| Historical native GLES/togles | Lower than a new renderer; legacy fork demonstrates SDL/EAGL/GLES2 wiring | Useful for understanding Source's GLES abstraction | `armv7`/iOS 6 evidence only; obsolete and leak-derived reference |
| ANGLE + EGL/GLES over Metal | Lowest likely delta for a GLES-capable Source path; render fork shows `EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE`, arm64 toolchain and drawable-size handling | Preserves GLES-facing shader/material interfaces while using Metal underneath | **LIKELY** best first compatibility path, but ANGLE binaries/source, framework packaging and shader behavior require a fresh audit and build proof |
| Native Metal material/shader backend | Best long-term Apple direction and avoids OpenGL ES dependency | Could improve control and longevity | Highest work: shader compilation, state mapping, formats, render targets, depth/stencil, readback and every material path must be validated; **LIKELY** later phase |
| SDL renderer | Good window/input/audio adapter; SDL has UIKit/Metal/GLES code | Reduces platform lifecycle code | Does not render Source materials or replace engine renderer; **VERIFIED limitation** |

The render fork's source gives useful observations without being a product base:
SDL creates the iOS view, ANGLE creates an EGL context/surface over a Metal
layer, and the code queries the EGL surface for the authoritative drawable size.
Its packaging script embeds SDL2 and ANGLE frameworks, repairs install names and
rpaths, and ad-hoc signs the bundle. It also installs ANGLE into the SDK and
fetches a prebuilt archive, so neither that supply chain nor its failed workflow
can be adopted as evidence of a clean product build.

### Audio, input and filesystem

SDL's checked tree includes UIKit touch/view code, GameController/HID paths and
CoreAudio/AudioQueue-related platform support. These are appropriate candidates
for a narrow iOS adapter after license/version pinning. The Source audio mixer,
voice paths and sound cache still need integration and memory/thread testing.

The Source filesystem must expose a read-only imported game-data root, preserve
the required search-path and VPK semantics, and avoid loading executable code
from that root. TF2Classic's launcher demonstrates discovering `gameinfo.txt`,
assembling VPK paths and passing a game path to native code; its Android storage
implementation is a reference for data flow, not an iOS implementation.

## Build and CI evidence

- Windows host: Git `2.56.1.windows.1`, Python `3.13.15`; CMake, Ninja and
  Clang are absent from PATH, **VERIFIED**.
- Xcode, iPhoneOS SDK, macOS and a physical iPhone were unavailable,
  **VERIFIED**.
- Legacy iOS fork: actual target text is `armv7-apple-ios6.0`, **VERIFIED**;
  no iOS workflow was found.
- Render fork: actual CMake target text is `aarch64-apple-ios`, arm64 and iOS
  12.0, **VERIFIED**; latest audited iOS run `46980152001` concluded failure.
- Xash3D: `ios/Launcher.xcodeproj`, arm64 workflow matrix and `xcodebuild`
  packaging are present; workflow `48388298363` concluded success at workflow
  level, **VERIFIED** for Xash only.
- No result above proves a Source 1 CS:S build, map load, bot match or device
  launch. No iOS or engine build was therefore claimed.

## Phase 0 conclusion

**VERIFIED:** a real Source 1 iOS ARM64 port is technically a substantial
platform and renderer project, but it is not ruled out by the audited source.

**LIKELY:** the best engineering sequence is a clean official-SDK-derived
platform proof, followed by game-code integration once a rights-cleared CS:S
component exists. ANGLE/EGL/GLES over Metal is the first renderer candidate;
native Metal should remain a later replacement decision.

**UNKNOWN:** whether any particular CS:S source recovery or clean-room effort
will produce compatible, complete client/server/shared behavior, and how many
engine ABI/compiler issues will remain after 64-bit/Clang conversion.

**BLOCKED:** product integration of the audited CS:S fork, a real CS:S runtime,
and the requested local bot match until game-code provenance/permission and a
macOS ARM64 build proof are available.

The immediate Phase 1 deliverable is therefore a macOS GitHub Actions proof of
a minimal permitted iOS ARM64 shell and static Source-derived library, with
toolchain versions, compiler/linker logs and checksums. It must contain no
leak-derived code and no CS:S assets.
