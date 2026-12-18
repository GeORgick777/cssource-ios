# Milestone 1B — итоговое состояние выполнения

Дата среза: 2026-12-18. Итоговый статус: **MILESTONE_1B_COMPLETE не достигнут**;
**FIRST_SOURCE_RENDER_VERIFIED не присваивается**. SDL device+Simulator matrix
подтверждена; в run `49007239589` скомпилированы 1834 translation units и
слинкованы 30 целей, но линковка `libserver.dylib` остановилась на двух VScript
symbols. Исправление переписано и покрыто regression tests, в CI ещё не
выполнялось.

## A. Статусы gates

| Gate | Статус | Доказательство |
|---|---|---|
| M1B-A Backend audit | **VERIFIED (source audit)** | точные upstream и thirdparty SHAs, call graph, manifests и SDL inputs локально проверены |
| M1B-B ARM64 dependency build и linking | **BLOCKED AT SERVER LINK — PATCH AWAITING CI** | run `49007239589` (target `hl2`): 30 целей слинкованы, включая `libengine.dylib`, `libtogl.dylib`, `libclient.dylib`; `libserver.dylib` — undefined `CBaseEntity::GetScriptDesc()` и `_g_pScriptVM` из `baseentity.cpp.o`; 342 задачи из 2207 не выполнялись. Новая версия `patch_non_portal_vscript.py` и `patch_waf_continue_on_error.py` не собирались в CI |
| M1B-C context/device/surface/present | **NOT RUN** | нет macOS build artifact/runtime или доступного Simulator в этой среде |
| M1B-D Material System integration | **NOT RUN** | текущий `EngineHost` не содержит upstream graphics AppSystem graph; `materialsystem` core и `shaderapidx9` ещё не компилировались |
| M1B-E First Source Renderer Frame | **NOT VERIFIED** | Source render operations/present/screenshot отсутствуют |
| Phase 0–3 regression | **PHASE 3 VERIFIED** | последний успешный run `49007239795` (push, SHA `697028a5…`, 2026-12-12; ранее `49002327885`) прошёл bootstrap regression gates; сборочные входы Phase 3 с тех пор не менялись, run для `3ede954c…` (`49010561773`) не стартовал из-за billing; это не renderer proof |
| Git UTF-8 validation | **VERIFIED** | Audit validation runs `50259455649` (push) и `50259487002` (`workflow_dispatch`) для SHA `f5a68b89…` success 2026-12-18 |
| Remote macOS workflow | **LATEST RUNS BLOCKED BEFORE START** | runs `49010561780` (push) и `49010562107` (`workflow_dispatch`) для SHA `3ede954c…` не стартовали из-за failed account payments/spending limit; 18.12.2026 Audit validation на `ubuntu-latest` снова выполняется, статус macOS minutes до первого фактического запуска неизвестен |

## B. Реализованные изменения

- `ci/phase3-ios/audit_renderer_backend.py` фиксирует pins, SDL metadata,
  backend branch, ToGL license marker и runtime claims.
- `ci/phase3-ios/audit_togles_surface.py` строит direct-call inventory
  `shaderapidx9` ↔ ToGLES out-of-line and inline declarations; это source inventory,
  не linker verdict.
- `ci/phase3-ios/patch_vscript_guard.py` ограничивает Portal-only VM-вызовы в
  `CBaseEntity::GetScriptInstance()` условием `PORTAL2`; в run `49007239589`
  `baseentity_shared.cpp.o` не входит в список «referenced from» для `_g_pScriptVM`.
- `ci/phase3-ios/generate_spawn_helper_header.py` воспроизводит
  `spawn_helper_nut.h` из pinned `game/server/spawn_helper.nut`, требуемый
  существующим `point_template.cpp` и обычно создаваемый Valve VPC build.
- `ci/phase3-ios/patch_devshot_local_player.py` убирает локальный duplicate
  `UTIL_GetLocalPlayerOrListenServerHost`; `point_devshot_camera.cpp` использует
  уже объявленную inline реализацию из `game/server/util.h`.
- `ci/phase3-ios/patch_point_template_portal_apis.py` ограничивает Portal-only
  script hooks/name-purge API макросом `PORTAL2` и заменяет устаревший
  `GetEntityNameAsCStr()` на имеющийся `GetEntityName().ToCStr()`.
- `ci/phase3-ios/patch_non_portal_vscript.py` (переписан 2026-12-18) под
  `PORTAL2` оставляет член `CBaseEntity::m_ScriptScope`, accessor и хвост
  `baseentity.cpp`; для target без `PORTAL2` даёт VM-free
  `ValidateScriptScope()`/`RunPrecacheScripts()` и guards с fallback в
  `point_template.*`/`sceneentity.*`. Объявления, vtable и Portal 2 view не
  меняются. 9 regression tests (`test_non_portal_vscript.py`) на копиях pinned
  sources проходят локально; CI-проверка не выполнялась. Опубликованная ранее
  версия патча в commit `3ede954c…` устарела.
- `ci/phase3-ios/patch_waf_continue_on_error.py` добавляет `--keep` в
  `./waf build` upstream `scripts/ios/package-ipa.sh`: waf 2.0.26 выполняет все
  задачи, не зависящие от упавших, печатает все ошибки и остаётся с non-zero
  exit (`Build.py:358` → `Errors.BuildError`). 4 regression tests
  (`test_waf_continue_on_error.py`) проверяют трансформацию и наличие опции в
  waflib, встроенном в pinned `waf`; в CI не выполнялся.
- `.github/workflows/ios-milestone1b-renderer.yml`: добавлен `workflow_dispatch`
  input `game` (`hl2`/`cstrike`, передаётся в `package-ipa.sh` как `GAME`; push
  всегда собирает `hl2`), `concurrency` без отмены выполняемого run, docs
  убраны из push-триггеров (они не влияют на сборку), добавлен шаг
  `patch_waf_continue_on_error.py`. Runners и `timeout-minutes` не менялись.
- `.github/workflows/ios-phase3-bootstrap.yml`: добавлена та же concurrency group
  `ios-macos-build`, потому что один push триггерит оба macOS workflow; триггеры,
  steps, runners и таймауты без изменений.
- VScript linker blocker не исправлялся фиктивными `g_pScriptVM`/script descriptor
  definitions. Upstream iOS workflow восстанавливает VScript runtime только для
  Portal/Portal 2; `hl2` и `cstrike` upstream для iOS не собирает.
- `ci/phase3-ios/verify_angle_assets.py` загружает exact
  release archives, сверяет pinned SHA-256, безопасно извлекает framework, проверяет
  license, SDK platform, architecture, minimum OS и linker load commands.
- `ci/phase3-ios/build_sdl_matrix.sh` строит SDL 2.0.17 static archives отдельно
  для iPhoneOS ARM64 и iOS Simulator ARM64 и собирает XCFramework с раздельными
  slices; все эти gates прошли на Xcode 16.4 в run `49001400422`.
- В существующий Phase 3 workflow добавлен Gate A, он не заменяет прежние фазы.
- Обновлены архитектурная документация, ADR 0004 (дополнение о game target и
  `--keep`), ADR 0006, dependency status, build guide, renderer bring-up report.

## C. Сборки и зависимости

Удалённый macOS runner (macOS 15.8.3, Xcode 16.4, Apple clang 17.0.0) выполнил
Xcode 16.4 builds для SDL iPhoneOS и Simulator ARM64, проверил architectures
через `lipo` и собрал SDL2 XCFramework (run `49001400422`). Run `49007239589`
прошёл ANGLE verification, `waf configure` (`game=hl2`), скомпилировал 1834
translation units и слинковал 30 целей: tier0–tier3, `libvstdlib.dylib`,
`libengine.dylib`, `libtogl.dylib`, `libdatacache.dylib`,
`libfilesystem_stdio.dylib`, `libvaudio_minimp3.dylib`, `libclient.dylib`,
`libappframework.a`, `libshaderlib.a`, `libmatsys_controls.a`, `libvgui_controls.a`,
`libvtf.a`, `libbitmap.a`, `libdatamodel.a`, `libdmxloader.a`, `libvpklib.a`,
`libparticles.a`, `libchoreoobjects.a`, `libvgui_surfacelib.a`,
`libsteam_api.dylib`, IVP/Havok archives. Линковка `libserver.dylib` окончилась
`Undefined symbols for architecture arm64` (`CBaseEntity::GetScriptDesc()`,
`_g_pScriptVM`), все четыре ссылки — из `baseentity.cpp.10.o`. Из 2207 задач waf
выполнено 1865; `materialsystem` core, `shaderapidx9`, `stdshaders`, launcher и
ряд других целей не компилировались. App/archive/runtime gate не пройден.

| Компонент | Pin/version | Источник/license | Build result |
|---|---|---|---|
| SDL2 | 2.0.17, thirdparty SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb` | `nillerusr/source-thirdparty`, `SDL-src/LICENSE.txt` zlib-style license | iPhoneOS and Simulator ARM64 static archives compiled; `lipo` verification and XCFramework creation passed in run `49001400422` |
| ToGLes | pinned Source SHA `efda7d36c57215bcb0f1e676341e77c448b91a90` | `togles/linuxwin`, `TOGL CODE LICENSE` MIT terms, Valve 2011–2014 notice | 11 units compiled, `build/togles/libtogl.dylib` linked in run `49007239589`; runtime not verified |
| ANGLE device | `chromium-7151_rev1` | `kivy/angle-builder`, archive LICENSE | asset SHA `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564` совпал; framework metadata и Mach-O load commands проверены на macOS в run `49007239589` |
| ANGLE Simulator | тот же tag | тот же upstream release/license | asset SHA `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b` совпал |
| game `hl2` server | pinned Source revision | `server_base.vpc` + `server_hl2.vpc`, 553 units | все units скомпилированы; link failed на VScript symbols в run `49007239589` |
| game `hl2` client | pinned Source revision | `client_base.vpc` + `client_hl2.vpc`, 513 units + `in_touch.cpp` | `libclient.dylib` linked в run `49007239589` |
| Material System | pinned Source revision | Source headers/source tree | `libshaderlib.a`, `libmatsys_controls.a` linked; core units `materialsystem/` не компилировались |
| `shaderapidx9` | pinned Source revision | Source tree, `DX_TO_GL_ABSTRACTION` route | не компилировался |
| game `cstrike` | pinned Source revision | `server_base.vpc` + `server_cstrike.vpc` + `nav_mesh.vpc` (561 units), `client_base.vpc` + `client_cstrike.vpc` (573 units) | списки воспроизведены реальным `vpc_parser.py` (нет пропущенных и дублей); компиляция не выполнялась |

ANGLE framework Info.plist указывает minimum iOS 16.0 и SDK iOS 17.5; upstream
engine compiler flags и SDL framework объявляют iOS 12.0. Движок грузит ANGLE
через `dlopen` (`appframework/sdlmgr.cpp`), поэтому несовпадение deployment
target не проверяется линковкой и проявится только в runtime. ANGLE пока не
принят как deployable backend.

Upstream SDL script собирает `libSDL2.a`, затем использует `clang -dynamiclib`
для создания `SDL2.framework/SDL2` и объявляет его iOS dynamic framework.
Новая matrix script намерена собирать отдельные static archives/XCFramework;
совместимость этой схемы с waf/launcher linker graph не проверена и не выдается
за upstream-совместимый итог.

ToGLes API inventory нашёл реализации D3D9 factory/device, textures, buffers,
states, shaders, draw и present в реализации/inline headers. Несколько прямых
имен вызываемых методов не найдены как одноимённые out-of-line definitions в
`dxabstract.cpp`; среди них wrapper aliases, inline/async методы и методы других
слоёв. Это не доказывает отсутствие symbols: `libtogl.dylib` слинкован, но
нужен runtime; JSON специально не маркирует их как unresolved.

## D. Runtime и интеграции

В этом запуске не создавались SDL window, UIKit drawable, EGL context, graphics
device, framebuffer или surface. Не выполнялись clear/swap/reinitialize. Не
интегрированы SDL manager/InputSystem/MaterialSystem в существующий `EngineHost`.
Не выполнены MaterialSystem initialization, hardware config, `SetMode`, shader
device init, render context, frame lifecycle или shutdown markers.

Pinned upstream launcher source изучен: SDL manager registration precedes
`AddSystems` для engine/inputsystem/materialsystem; launcher получает Material
System и выбирает `shaderapidx9` до его Connect/Init. `SetMode` приводит к shader
device initialization. Реального исполненного подтверждения для текущего app нет.

## E. First Source Render

**Кадр не получен.** Нет Simulator screenshot/runtime logs/graphics API strings/
Source render-operation markers. Последний успешный Phase 3 Simulator lifecycle
не является renderer proof и не засчитывается как M1B-C/D/E.

## F–H. Git, CI и ограничения

- Remote tip `main` — `f5a68b89fd160b242a09b9b210da25a1e1ceae95c21b643711cb92bfebc61165`
  («Update audit-validation.yml», 2026-12-18, добавляет `workflow_dispatch:` в
  `audit-validation.yml`); его parent —
  `3ede954c0fc759b005509b239715807e0c596052e79727f50211f190e950cbf7`
  («Exclude Portal VScript from CS:S server target», устаревшая версия патча).
  Локальная repo SHA-1 `main` остаётся
  `19efe1d2c0efc651427e229acd2df0f65dd8bdaa`; публикация идёт fast-forward
  overlay через GitHub API (blob → tree с `base_tree` → commit →
  `PATCH refs/heads/main` с `force:false`), локальное старое дерево не
  публикуется. Remote history включает commits
  `cf91c928f5a948bb4d882f7b647aa7ca404713b151b989b232c2aab6b871a2d3` и
  `b5ff668abe191f73d5cc6cf5d901309143e28d91289b613e76c05a82d0f6e2c5`,
  `2d331e49696761a1807d1386902f8c1be1bc52017437e222e71a2509965cdc59` и
  `e67fdb01365dbd3c35ea3de2763e4022c84526f433ae9ded64edd610c8d324e4`.
- Backup ref `refs/heads/archive/pre-utf8-commit-message-recovery-20261212T154019Z`
  сохранён. Remote tree не был force-pushed или переписан.
- Два runs одного SHA `3ede954c…` — это `push` (автоматический) и
  `workflow_dispatch` (ручной) события, а не двойной push; все три workflow
  этого SHA, включая Audit validation на `ubuntu-latest`, не стартовали.
- Push триггерит и Phase 3, и renderer workflows (`ci/phase3-ios/**` и docs
  входят в push-пути обоих). При `697028a5` три тяжёлых macOS jobs выполнялись
  одновременно: Phase 3 `49007239795` — 18:00:39–18:03:38, renderer push
  `49007239748` — 18:00:39–18:06:22, renderer dispatch `49007239589` —
  18:00:41–18:05:49 (разобранный run; событие `workflow_dispatch`). Теперь оба
  workflow используют общую concurrency group `ios-macos-build`
  (`cancel-in-progress: false`): jobs идут последовательно, выполняемый run не
  отменяется. В CI это ещё не выполнялось.
- Предыдущие успешные workflow: `48993091136` — Phase 3 push на старом tree;
  `48989373764` — ранее подтверждённый Phase 3 Simulator lifecycle. Ни один не
  является текущим renderer build/runtime run.
- Xcode/clang logs и build artifacts для SDL device+Simulator builds сохранены в
  run `49001400422`; SDL XCFramework прошёл architecture checks. Полный лог
  run `49007239589` (105 MB) разобран: порядок целей, 1834 compile и 31 link
  actions подтверждены по сырому логу.
- Renderer retry runs `49010561780`/`49010562107` имеют failure annotations: job
  не стартовал из-за проблем account payments/spending limit. Это не
  compile/link результат.
- Audit validation для `f5a68b89…` 18.12.2026 выполняется успешно, то есть
  Actions снова доступен по крайней мере для `ubuntu-latest`.
- Существенный внешний execution boundary: эта сессия Windows не имеет Xcode,
  Apple SDK или Simulator. Для дальнейшей сборки и обязательного runtime нужны
  macOS GitHub runner. Tarball transport устранил SHA-1/SHA-256 checkout failure.

## I. Следующий этап

1. Опубликовать переписанный VScript patch, `patch_waf_continue_on_error.py` и
   workflow (`game`, общая `concurrency` group) поверх `f5a68b89…`; push-run
   соберёт `hl2`. Тот же push триггерит Phase 3 и Audit validation; macOS jobs
   выполняются последовательно, поэтому ручной dispatch — только когда в группе
   нет ни выполняемого, ни ожидающего runs. Не добавлять linker-only null/fake
   definitions.
2. Разобрать полный лог: линковка `libserver.dylib`, оставшиеся 342 задачи
   (`gameui`, `materialsystem`, `shaderapidx9`, `stdshaders`, launcher) и все
   независимые ошибки за один run благодаря `--keep`.
3. Ручной `workflow_dispatch` с `game: cstrike` на том же commit после
   завершения push-run; оформить linker failures по фактическим undefined
   symbols.
4. Проверить Source target artifacts и ANGLE Mach-O/platform/deployment
   compatibility по macOS logs.
5. После сборки добавить runtime invocation в существующий UIKit host/Phase 3
   app lifecycle и запускать Simulator с `simctl ... -j`, сохранять unified logs и
   screenshot; интегрировать Source graphics AppSystems и Material System по
   upstream order; только после реальных Source draw/present operations
   проверять E1–E3.

VPK/BSP/game-data integration не начиналась.
