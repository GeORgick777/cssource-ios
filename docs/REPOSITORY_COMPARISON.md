# Сравнение репозиториев — Phase 0 и обновлённый Phase 1 route

Audit date: **2026-12-12**. The detailed source evidence is in
[`ENGINE_RESEARCH.md`](../ENGINE_RESEARCH.md). The three `cstrike_sdk2013`
URLs point to the same checked commit and are shown separately only to record
the requested repositories.

Примечание 2026-12-19: вердикты этой таблицы — вердикты аудита Phase 0. С 19 декабря
2026 г. действует политика использования open-source источников владельца проекта
(`docs/LEGAL_AND_LICENSES.md`): «reject» здесь означает «не переносится в распространяемую
часть без подтверждённого правового основания» (раздел 6 политики); исследование и
техническое сравнение источников не ограничиваются. Реестр внешних компонентов — разделы 4–6
того же документа.

| Repository / SHA | License and provenance | Engine / game code | Build and platform evidence | Renderer / input / audio / filesystem | CI evidence | Work and verdict |
|---|---|---|---|---|---|---|
| Valve Source SDK 2013 `80092f45d567dd680e798f1f9245e719f5fe2155` | Valve `SOURCE 1 SDK LICENSE`; official Valve SDK, **VERIFIED** | Source 1 engine/tier, HL2, HL2DM and TF2; no CS:S client/server/shared tree | VPC/Visual Studio 2022 and Linux Steam Runtime; no iOS or Apple ARM64 target | Desktop D3D/OpenGL-era renderer, Source filesystem/VGUI/Steam assumptions; no iOS adapter | No top-level engine workflow or iOS run | Very high porting effort; **use within license** |
| `vrad258/cstrike_sdk2013` `f6f960fcd913c040d11df8168c6a54b2edd1fb29` | Valve text copied; CS:S addition rights **UNKNOWN**; history includes `Lambdagon/TFCS_SRC` | 87 client, 90 server, 81 shared CS:S files plus 1,237 `game/mod_cstrike` files, tree presence **VERIFIED** | Inherited VPC/Linux; no iOS/Apple ARM64 target or successful build | Inherited Source desktop stack; CS:S scripts/VPK paths require external data | No workflow/run proving compile or gameplay | High; **study only / legal review** |
| `ConnorBP/cstrike_sdk2013` same SHA | Same tree and provenance as `vrad258`; alias, not independent evidence | Same CS:S additions | Same inherited limitations | Same | No independent evidence | High; **alias / study only** |
| `blackletum/cstrike_sdk2013` same SHA | Same tree and provenance as `vrad258`; alias, not independent evidence | Same CS:S additions | Same inherited limitations | Same | No independent evidence | High; **alias / study only** |
| Legacy Source iOS `80ebe804296352230bb57560138ab9a6c5bca1d5` | Explicit TF2 2018 leak disclosure; rejected | Source/TF2-oriented, not verified CS:S | Waf/custom cctools; `armv7-apple-ios6.0`, **VERIFIED**; no arm64 | SDL2/UIKit/EAGL, GLES2, touch and SDL audio; Source filesystem | No iOS workflow | Obsolete and leak-derived; **reject** |
| Source iOS render build `efda7d36c57215bcb0f1e676341e77c448b91a90` | Explicit TF2 2018 leak; Portal source injection; rejected | Portal/Portal 2-oriented, not CS:S | Waf + CMake; `aarch64-apple-ios`, arm64, iOS 12 target description **VERIFIED** | SDL2/UIKit, ANGLE/EGL/GLES over Metal, touch, audio, search paths and framework/rpath packaging | Latest audited iOS run `46980152001` failed; no successful IPA established | High; **reject, renderer study only** |
| TF2Classic engine `607da603949476b3070041994b12fc58f131672c` | Explicit TF2 2018 leak disclosure; rejected | TF2Classic engine/game code, not CS:S | CMake; Android armv7/arm64-v8a and Linux AArch64; no iOS target | SDL2, GLES/toggles, Source filesystem/audio patterns | GitLab definitions; no verified current result in this audit | High; **reject, Android pattern study only** |
| TF2Classic launcher `9578088bbcfa50f6307c098403485b1e73ca195d` | Product/component provenance not complete in checked tree; **UNKNOWN** | Java/SDL launcher around TF2Classic native runtime | Gradle Android app; native library loading and SDL activity | Finds `gameinfo.txt`, assembles VPK paths, extracts/imports data; Android storage | No iOS evidence | Medium as launcher reference; **study only** |
| TF2Classic libs `4689a41299e5008e04b57d54a48f8fcc680a6e5f` | Prebuilt third-party bundle; component audit required | SDL2, zlib, curl, crypto, image/audio libraries | Android AArch64/ARM and desktop artifacts | Dependency support only | No product build evidence | Do not copy opaque binaries; **study only** |
| TF2Classic thirdparty `1ebfbd6e15b894d00ea1bd6ef518a406dd4851ae` | Vendored component licenses require inventory | SDL2, OpenAL/codecs and build sources | Shell/autotools-oriented dependency build | SDL/OpenAL/audio and codec support | No iOS evidence | **Study only** |
| Xash3D FWGS `f31b8c3b0cb6290c666222348d8ff2b1ba2f6e26` | GPL/per-component notices; no single root SPDX claim | GoldSrc engine/HLSDK, not Source 1/CS:S | Waf/Xcode/Gradle; iOS arm64 project and workflow **VERIFIED** | SDL3/UIKit, GLES/software, touch/gamepad, audio, explicit filesystem | Workflow `48388298363` succeeded at workflow level for Xash only | Wrong engine; **study mobile architecture only** |
| FWGS portable HLSDK `b562490665c48d273f352d62228577cd003c4d92` | Half-Life 1 SDK license; GoldSrc scope | HLSDK/GoldSrc game code, not CS:S | CMake/Waf/Gradle and Android patterns; no Source iOS target | GoldSrc interfaces, SDL2 controller/filesystem patterns | Not CS:S/iOS evidence | Wrong engine; **study only** |
| SDL `b08d543fe2fc7995e51dceb481cbc71fc7ad609c` | zlib-style SDL license, **VERIFIED** | Platform library, no Source/game code | CMake/Xcode; UIKit, Metal and OpenGL ES iOS sources | UIKit touch, GameController/HID, CoreAudio; platform helpers | SDL CI does not prove Source integration | Candidate adapter after pin/license audit |

## A/B/C technical decision

| Кандидат | Что подтверждено | Что требует замены/проверки | Роль |
|---|---|---|---|
| `source-engine-ios-render-build` | Apple ARM64 target text, SDL, ANGLE/EGL/GLES-over-Metal, packaging; CStrike tree | Failed audited iOS workflow, ANGLE supply chain, actual CS:S map launch | **Primary Phase 1** |
| `nillerusr/source-engine` | Current Source tree, CStrike tree, Android/ARM, OpenGL/materialsystem work | Apple platform layer, iOS renderer/package, actual CS:S run | **Engine fallback** |
| `tf2classic-source-engine` | CMake, `arm64-v8a`, Linux AArch64, ToGLES and CI definitions | Apple ABI/lifecycle/packaging and CS:S-specific runtime validation | **ARM64/CMake reference** |

All three contain 116 client, 96 server and 86 shared CStrike files at the
audited revisions. This is source-tree evidence only; no candidate has yet
proved a real CS:S map or bot match on iOS.

## Required field summary

`nillerusr/source-engine` (`9f9a2053b7a449ec8389c3eeaad693aa113396ec`) —
technical fallback: 116/96/86 CStrike client/server/shared files, Waf,
Android/ARM support and OpenGL/materialsystem work; Apple/iOS target and CS:S
map/bot run are **UNKNOWN/BLOCKED**.

| Field | Phase 0 result |
|---|---|
| CS:S game logic | Absent from official SDK; present in one unresolved community tree; absent from mobile references |
| iOS deployment target | Absent in official SDK; legacy fork iOS 6/armv7; render fork iOS 12/arm64 target description; Xash iOS arm64 but GoldSrc |
| ARM64 | No official Source Apple ARM64 proof; render-fork target description and Xash CI are repository-specific evidence only |
| Renderer | Desktop Source paths; historical GLES2; ANGLE/EGL/GLES-over-Metal candidate; native Metal is future work |
| Touch | SDL/UIKit paths are reusable as an audited platform-layer design |
| Audio | SDL/CoreAudio candidates; Source mixer and interruption behavior still require integration |
| Filesystem | Source search paths/VPK semantics must be retained over an imported read-only GameData root |
| CI | No CS:S/iOS proof; Phase 1 must add a clean macOS ARM64 build job |
| Product boundary | No upstream research checkout, CS:S source of unresolved provenance, executable game data or Valve assets enters the product |
