# Milestone 1B — итоговое состояние выполнения

Дата среза: 2026-12-13. Итоговый статус: **MILESTONE_1B_COMPLETE не достигнут**;
**FIRST_SOURCE_RENDER_VERIFIED не присваивается**. Работа доведена до проверенного
backend/dependency audit и воспроизводимой подготовки macOS build gates.

## A. Статусы gates

| Gate | Статус | Доказательство |
|---|---|---|
| M1B-A Backend audit | **VERIFIED (source audit)** | точные upstream и thirdparty SHAs, call graph, manifests и SDL inputs локально проверены |
| M1B-B ARM64 dependency build и linking | **IN PROGRESS** | macOS run `49001400422`: ANGLE verification and SDL iPhoneOS+Simulator ARM64 static archives passed; XCFramework creation passed; pinned Source waf configure then failed on absent `vscript` directory; targeted manifest patch is ready for retry |
| M1B-C context/device/surface/present | **NOT RUN** | нет macOS build artifact/runtime или доступного Simulator в этой среде |
| M1B-D Material System integration | **NOT RUN** | текущий `EngineHost` не содержит upstream graphics AppSystem graph; полный engine build/runtime gate ещё не запущен |
| M1B-E First Source Renderer Frame | **NOT VERIFIED** | Source render operations/present/screenshot отсутствуют |
| Phase 0–3 regression | **PHASE 3 VERIFIED** | run `49001413275` на `e67fdb01…` успешно прошёл build/archive/link, device и Simulator app build и UIKit/Source bootstrap lifecycle; это не renderer proof |
| Git UTF-8 validation | **REMOTE OBJECT VERIFIED; CI RETRY PENDING** | GitHub API подтверждает UTF-8 commit messages; Phase 0 run `49000590757` дошёл до validator, но tarball-совместимый fallback не попал в тот commit; локальная правка fallback готова |
| Remote macOS workflow | **DEPENDENCY GATES VERIFIED; SOURCE CONFIGURE BLOCKED** | run `49001400422`: tarball checkout, pinned source fetch, ANGLE verification, SDL device+Simulator archives, ARM64 checks and XCFramework passed; configure stopped on stale unconditional `vscript` manifest entry; patch prepared |

## B. Реализованные изменения

- `ci/phase3-ios/audit_renderer_backend.py` фиксирует pins, SDL metadata,
  backend branch, ToGL license marker и runtime claims.
- `ci/phase3-ios/audit_togles_surface.py` строит direct-call inventory
  `shaderapidx9` ↔ ToGLES out-of-line and inline declarations; это source inventory,
  не linker verdict.
- `ci/phase3-ios/verify_angle_assets.py` загружает exact
  release archives, сверяет pinned SHA-256, безопасно извлекает framework, проверяет
  license, SDK platform, architecture, minimum OS и linker load commands.
- `ci/phase3-ios/build_sdl_matrix.sh` строит SDL 2.0.17 static archives отдельно
  для iPhoneOS ARM64 и iOS Simulator ARM64 и собирает XCFramework с раздельными
  slices; все эти gates прошли на Xcode 16.4 в run `49001400422`.
- `.github/workflows/ios-milestone1b-renderer.yml` выполняет macOS source audit,
  ANGLE verification, SDL matrix build и попытку pinned upstream device build;
  run `49001400422` прошёл source audit и dependency builds, затем остановился на
  waf configure до Source engine compilation.
- В существующий Phase 3 workflow добавлен Gate A, он не заменяет прежние фазы.
- Обновлены архитектурная документация, ADR 0006, dependency status, build guide,
  renderer bring-up report.

## C. Сборки и зависимости

Удалённый macOS runner выполнил Xcode 16.4 builds для SDL iPhoneOS и Simulator
ARM64, проверил architectures через `lipo` и собрал SDL2 XCFramework. Pinned
Source dependency configure остановился на waf manifest error до engine compile.

| Компонент | Pin/version | Источник/license | Build result |
|---|---|---|---|
| SDL2 | 2.0.17, thirdparty SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb` | `nillerusr/source-thirdparty`, `SDL-src/LICENSE.txt` zlib-style license | iPhoneOS and Simulator ARM64 static archives compiled; `lipo` verification and XCFramework creation passed in run `49001400422` |
| ToGLes | pinned Source SHA `efda7d36c57215bcb0f1e676341e77c448b91a90` | `togles/linuxwin`, `TOGL CODE LICENSE` MIT terms, Valve 2011–2014 notice | compile/archive/link не выполнялись |
| ANGLE device | `chromium-7151_rev1` | `kivy/angle-builder`, archive LICENSE | asset SHA `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564` совпал; archive framework metadata inspected |
| ANGLE Simulator | тот же tag | тот же upstream release/license | asset SHA `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b` совпал |
| Material System | pinned Source revision | Source headers/source tree | upstream source inspected; iOS archive не собирался |
| `shaderapidx9` | pinned Source revision | Source tree, `DX_TO_GL_ABSTRACTION` route | upstream source inspected; iOS archive не собирался |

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

- Локальная repo SHA-1 `main` остаётся `19efe1d2c0efc651427e229acd2df0f65dd8bdaa`;
  remote SHA-256 `main` включает опубликованные commits
  `cf91c928f5a948bb4d882f7b647aa7ca404713b151b989b232c2aab6b871a2d3` и
  `b5ff668abe191f73d5cc6cf5d901309143e28d91289b613e76c05a82d0f6e2c5`,
  `2d331e49696761a1807d1386902f8c1be1bc52017437e222e71a2509965cdc59` и
  `e67fdb01365dbd3c35ea3de2763e4022c84526f433ae9ded64edd610c8d324e4`.
- Backup ref `refs/heads/archive/pre-utf8-commit-message-recovery-20261212T154019Z`
  сохранён. Remote tree не был force-pushed или переписан.
- Предыдущие успешные workflow: `48993091136` — Phase 3 push на старом tree;
  `48989373764` — ранее подтверждённый Phase 3 Simulator lifecycle. Ни один не
  является текущим renderer build/runtime run.
- Xcode/clang logs и build artifacts для SDL device+Simulator builds сохранены в
  run `49001400422`; SDL XCFramework прошёл architecture checks.
- Phase 0 audit/UTF-8 workflow `49001380005` прошёл полностью. Phase 3 run
  `49001413275` прошёл все прежние gates до UIKit/Source bootstrap в Simulator;
  это не graphics runtime verification.
- Существенный внешний execution boundary: эта сессия Windows не имеет Xcode,
  Apple SDK или Simulator. Для дальнейшей сборки и обязательного runtime нужны
  macOS GitHub runner. Tarball transport устранил SHA-1/SHA-256 checkout failure.

## I. Следующий этап

1. Повторить renderer workflow с targeted missing-vscript manifest fix; пройти
   waf configure/build и исправлять фактические compile/link errors.
2. Проверить Source target artifacts и ANGLE Mach-O/platform/deployment
   compatibility по macOS logs.
3. На macOS собрать upstream device target и отдельный SDL/ANGLE Simulator linker
   probe. Полный engine linker failures оформлять по фактическим undefined symbols.
4. После сборки добавить runtime invocation в существующий UIKit host/Phase 3
   app lifecycle и запускать Simulator с `simctl ... -j`, сохранять unified logs и
   screenshot.
5. Интегрировать Source graphics AppSystems и Material System по upstream order;
   только после реальных Source draw/present operations проверять E1–E3.

VPK/BSP/game-data integration не начиналась.
