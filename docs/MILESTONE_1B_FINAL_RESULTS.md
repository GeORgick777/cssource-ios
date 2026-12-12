# Milestone 1B — итоговое состояние выполнения

Дата среза: 2026-12-13. Итоговый статус: **MILESTONE_1B_COMPLETE не достигнут**;
**FIRST_SOURCE_RENDER_VERIFIED не присваивается**. SDL device+Simulator matrix
подтверждена; pinned Source device build выполняется на macOS runner.

## A. Статусы gates

| Gate | Статус | Доказательство |
|---|---|---|
| M1B-A Backend audit | **VERIFIED (source audit)** | точные upstream и thirdparty SHAs, call graph, manifests и SDL inputs локально проверены |
| M1B-B ARM64 dependency build и linking | **BLOCKED AT SOURCE LINK** | run `49007239589` прошёл compilation после `point_template.cpp` guards; linker сообщает `CBaseEntity::GetScriptDesc()` и `_g_pScriptVM` из `baseentity.cpp`. Текущий `hl2` target исключает Portal VScript manager/module |
| M1B-C context/device/surface/present | **NOT RUN** | нет macOS build artifact/runtime или доступного Simulator в этой среде |
| M1B-D Material System integration | **NOT RUN** | текущий `EngineHost` не содержит upstream graphics AppSystem graph; полный engine build/runtime gate ещё не запущен |
| M1B-E First Source Renderer Frame | **NOT VERIFIED** | Source render operations/present/screenshot отсутствуют |
| Phase 0–3 regression | **PHASE 3 VERIFIED** | run `49002327885` на текущем опубликованном SHA успешно прошёл прежние bootstrap regression gates; это не renderer proof |
| Git UTF-8 validation | **VERIFIED** | Phase 0 run `49002299103` прошёл metadata audit и commit message validation на текущем SHA |
| Remote macOS workflow | **DEPENDENCY GATES VERIFIED; SOURCE LINK BLOCKED** | run `49007239589`: exact sources, ANGLE assets, SDL device+Simulator gates and Source compile passed; final app link fails on VScript symbols from `baseentity.cpp` |

## B. Реализованные изменения

- `ci/phase3-ios/audit_renderer_backend.py` фиксирует pins, SDL metadata,
  backend branch, ToGL license marker и runtime claims.
- `ci/phase3-ios/audit_togles_surface.py` строит direct-call inventory
  `shaderapidx9` ↔ ToGLES out-of-line and inline declarations; это source inventory,
  не linker verdict.
- `ci/phase3-ios/patch_vscript_guard.py` ограничивает Portal-only
  `CBaseEntity::GetScriptInstance()` вызовы `g_pScriptVM` условием `PORTAL2`,
  устраняя подтверждённый compile failure в non-Portal CS:S target.
- `ci/phase3-ios/generate_spawn_helper_header.py` воспроизводит
  `spawn_helper_nut.h` из pinned `game/server/spawn_helper.nut`, требуемый
  существующим `point_template.cpp` и обычно создаваемый Valve VPC build.
- `ci/phase3-ios/patch_devshot_local_player.py` убирает локальный duplicate
  `UTIL_GetLocalPlayerOrListenServerHost`; `point_devshot_camera.cpp` использует
  уже объявленную inline реализацию из `game/server/util.h`.
- `ci/phase3-ios/patch_point_template_portal_apis.py` ограничивает Portal-only
  script hooks/name-purge API макросом `PORTAL2` и заменяет устаревший
  `GetEntityNameAsCStr()` на имеющийся `GetEntityName().ToCStr()`.
- `ci/phase3-ios/patch_non_portal_vscript.py` условно исключает VScript-only entity
  members/methods и связанные `point_template`/`sceneentity` call sites для
  non-Portal target; Portal implementation остаётся под `PORTAL2`. Проверка
  трансформации на копии pinned sources проходит; удалённый linker run ещё не
  выполнен.
- VScript linker blocker не исправлялся фиктивными `g_pScriptVM`/script descriptor
  definitions. Upstream iOS workflow восстанавливает VScript runtime вместе с
  Portal/Portal 2 game-specific manager; текущий `hl2` target удаляет недостающую
  waf project entry и не включает такой manager.
- `ci/phase3-ios/patch_devshot_local_player.py` убирает локальный duplicate
  `UTIL_GetLocalPlayerOrListenServerHost`; `point_devshot_camera.cpp` использует
  уже объявленную inline реализацию из `game/server/util.h`.
- `ci/phase3-ios/verify_angle_assets.py` загружает exact
  release archives, сверяет pinned SHA-256, безопасно извлекает framework, проверяет
  license, SDK platform, architecture, minimum OS и linker load commands.
- `ci/phase3-ios/build_sdl_matrix.sh` строит SDL 2.0.17 static archives отдельно
  для iPhoneOS ARM64 и iOS Simulator ARM64 и собирает XCFramework с раздельными
  slices; все эти gates прошли на Xcode 16.4 в run `49001400422`.
- `.github/workflows/ios-milestone1b-renderer.yml` выполняет macOS source audit,
  ANGLE verification, SDL matrix build и попытку pinned upstream device build;
  run `49006014146` прошёл duplicate-helper correction и дошёл до
  `point_template.cpp`; compilation остановилась на Portal-only API несовпадениях.
  Новый guard/API compatibility patch добавлен для следующего запуска.
- В существующий Phase 3 workflow добавлен Gate A, он не заменяет прежние фазы.
- Обновлены архитектурная документация, ADR 0006, dependency status, build guide,
  renderer bring-up report.

## C. Сборки и зависимости

Удалённый macOS runner выполнил Xcode 16.4 builds для SDL iPhoneOS и Simulator
ARM64, проверил architectures через `lipo` и собрал SDL2 XCFramework. Pinned
Source configure и compilation прошли; run `49007239589` остановился на final
link: `CBaseEntity::GetScriptDesc()` и `_g_pScriptVM`, referenced from
`baseentity.cpp`. ANGLE/SDL gates succeeded, app/archive/link gate не прошёл.

| Компонент | Pin/version | Источник/license | Build result |
|---|---|---|---|
| SDL2 | 2.0.17, thirdparty SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb` | `nillerusr/source-thirdparty`, `SDL-src/LICENSE.txt` zlib-style license | iPhoneOS and Simulator ARM64 static archives compiled; `lipo` verification and XCFramework creation passed in run `49001400422` |
| ToGLes | pinned Source SHA `efda7d36c57215bcb0f1e676341e77c448b91a90` | `togles/linuxwin`, `TOGL CODE LICENSE` MIT terms, Valve 2011–2014 notice | compile/archive/link не выполнялись |
| ANGLE device | `chromium-7151_rev1` | `kivy/angle-builder`, archive LICENSE | asset SHA `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564` совпал; archive framework metadata inspected |
| ANGLE Simulator | тот же tag | тот же upstream release/license | asset SHA `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b` совпал |
| Material System | pinned Source revision | Source headers/source tree | engine compile/link дошёл до финального приложения, но run `49007239589` остановлен на VScript symbols в game/server |
| `shaderapidx9` | pinned Source revision | Source tree, `DX_TO_GL_ABSTRACTION` route | compile units дошли до финального приложения; link gate не прошёл на VScript symbols из `baseentity.cpp` в run `49007239589` |

ANGLE framework Info.plist указывает minimum iOS 16.0 и SDK iOS 17.5; upstream
engine compiler flags и SDL framework объявляют iOS 12.0. Apple `lipo`/`otool`,
deployment-target link compatibility и Metal load commands ещё не проверены на
macOS. Следовательно, ANGLE пока не принят как deployable backend.

Upstream SDL script собирает `libSDL2.a`, затем использует `clang -dynamiclib`
для создания `SDL2.framework/SDL2` и объявляет его iOS dynamic framework.
Новая matrix script намерена собирать отдельные static archives/XCFramework;
совместимость этой схемы с waf/launcher linker graph не проверена и не выдается
за upstream-совместимый итог.

ToGLes API inventory нашёл реализации D3D9 factory/device, textures, buffers,
states, shaders, draw и present в реализации/inline headers. Несколько прямых
имен вызываемых методов не найдены как одноимённые out-of-line definitions в
`dxabstract.cpp`; среди них wrapper aliases, inline/async методы и методы других
слоёв. Это не доказывает отсутствие symbols: нужен macOS full target compile/link
и runtime; JSON специально не маркирует их как unresolved.

## D. Runtime и integrations

В этом запуске не создавались SDL window, UIKit drawable, EGL context, graphics
device, framebuffer или surface. Не выполнялись clear/swap/reinitialize. Не
интегрированы SDL manager/InputSystem/MaterialSystem в существующий `EngineHost`.
Не выполнены MaterialSystem initialization, hardware config, `SetMode`, shader
device init, render context, frame lifecycle или shutdown markers.

Pinned upstream launcher source изучен: SDL manager registration precedes
`AddSystems` для engine/inputsystem/materialsystem; launcher получает Material
System и выбирает `shaderapidx9` до его Connect/Init. `SetMode` приводит к shader
device initialization. Реального исполняемого подтверждения для текущего app нет.

## E. First Source Render

**Кадр не получен.** Нет Simulator screenshot/runtime logs/graphics API strings/
Source render-operation markers. Последний успешный Phase 3 Simulator lifecycle
не является renderer proof и не засчитывается как M1B-C/D/E.

## F–H. Git, CI и ограничения

- Опубликованный remote SHA-256 tip — `bce55de550e7005a994608bcf8489c934c9d0c189df5328c7dbd1c9c99040c36`;
  локальная repo SHA-1 `main` остаётся `19efe1d2c0efc651427e229acd2df0f65dd8bdaa`.
  Remote history включает commits
  `cf91c928f5a948bb4d882f7b647aa7ca404713b151b989b232c2aab6b871a2d3` и
  `b5ff668abe191f73d5cc6cf5d901309143e28d91289b613e76c05a82d0f6e2c5`,
  `2d331e49696761a1807d1386902f8c1be1bc52017437e222e71a2509965cdc59` и
  `e67fdb01365dbd3c35ea3de2763e4022c84526f433ae9ded64edd610c8d324e4`.
  Последующие fast-forward commits добавили renderer workflow и исправления build tree;
  текущий tip содержит все исходные директории и новый generated-header gate.
- Backup ref `refs/heads/archive/pre-utf8-commit-message-recovery-20261212T154019Z`
  сохранён. Remote tree не был force-pushed или переписан.
- Предыдущие успешные workflow: `48993091136` — Phase 3 push на старом tree;
  `48989373764` — ранее подтверждённый Phase 3 Simulator lifecycle. Ни один не
  является текущим renderer build/runtime run.
- Xcode/clang logs и build artifacts для SDL device+Simulator builds сохранены в
  run `49001400422`; SDL XCFramework прошёл architecture checks.
- Phase 0 audit/UTF-8 workflow `49002299103` прошёл полностью. Phase 3 run
  `49002327885` прошёл все прежние gates до UIKit/Source bootstrap в Simulator;
  это не graphics runtime verification.
- Существенный внешний execution boundary: эта сессия Windows не имеет Xcode,
  Apple SDK или Simulator. Для дальнейшей сборки и обязательного runtime нужны
  macOS GitHub runner. Tarball transport устранил SHA-1/SHA-256 checkout failure.

## I. Следующий этап

1. Compile-time exclusion patch добавлен и покрыт regression tests; подтвердить
   его на macOS link. Не добавлять linker-only null/fake definitions.
2. Проверить Source target artifacts и ANGLE Mach-O/platform/deployment
   compatibility по macOS logs.
3. На macOS собрать отдельный SDL/ANGLE Simulator linker
   probe. Полный engine linker failures оформлять по фактическим undefined symbols.
4. После сборки добавить runtime invocation в существующий UIKit host/Phase 3
   app lifecycle и запускать Simulator с `simctl ... -j`, сохранять unified logs и
   screenshot.
5. Интегрировать Source graphics AppSystems и Material System по upstream order;
   только после реальных Source draw/present operations проверять E1–E3.

VPK/BSP/game-data integration не начиналась.
