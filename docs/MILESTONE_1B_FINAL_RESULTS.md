# Milestone 1B — итоговое состояние выполнения

Дата среза: 2026-12-18. Итоговый статус: **MILESTONE_1B_COMPLETE не достигнут**;
**FIRST_SOURCE_RENDER_VERIFIED не присваивается**. SDL device+Simulator matrix
подтверждена; Renderer Link Gate (M1B-B) пройден для обоих target'ов: run
`50276074837` (`hl2`) скомпилировал 2160 translation units, run `50280717009`
(`cstrike`) — 2228; каждый слинковал 47 целей (2207/2207 и 2275/2275 задач waf,
0 ошибок), установил 26 файлов в bundle и упаковал ad-hoc подписанный IPA.
Собранный движок не запускался, runtime gates M1B-C/D/E не начаты.

## A. Статусы gates

| Gate | Статус | Доказательство |
|---|---|---|
| M1B-A Backend audit | **VERIFIED (source audit)** | точные upstream и thirdparty SHAs, call graph, manifests и SDL inputs локально проверены; повторён в runs `49007239589`, `50276074837` |
| M1B-B ARM64 dependency build и linking | **VERIFIED для `hl2` и `cstrike`** | run `50276074837` (push, `hl2`, `c6da05a3…`): 2207/2207 задач, 47 целей слинкованы с `-Wl,-undefined,error`, включая `libserver.dylib`, `libmaterialsystem.dylib`, `libshaderapidx9.dylib`, `libstdshader_dx9.dylib`, `hl2_launcher`; 26 файлов установлены, `codesign --verify --deep --strict`, `game-SourceEngine-hl2.ipa`. Run `50280717009` (`workflow_dispatch`, `cstrike`, тот же commit, job 10:56:27–11:14:39 UTC): 2275/2275 задач, 2228 compile, те же 47 целей, 0 compile/link errors, 26 файлов, `game-SourceEngine-cstrike.ipa`. Прежний run `49007239589` останавливался на `libserver.dylib` (2 VScript symbols). По ADR 0004 gate пройден: линкуются оба target'а |
| M1B-C context/device/surface/present | **NOT RUN** | bundle не запускался ни в Simulator, ни на устройстве |
| M1B-D Material System integration | **NOT RUN** | `materialsystem`, `shaderapidx9`, `stdshaders` слинкованы, но runtime AppSystem graph не создавался |
| M1B-E First Source Renderer Frame | **NOT VERIFIED** | Source render operations/present/screenshot отсутствуют |
| Phase 0–3 regression | **PHASE 3 VERIFIED** | run `50276074792` (push, SHA `c6da05a3…`, 2026-12-18, 10:27:24–10:35:23 UTC) прошёл все 16 шагов, включая UIKit и Source bootstrap в iOS Simulator; это не renderer proof |
| Git UTF-8 validation | **VERIFIED** | Audit validation runs `50276074795` (push, `c6da05a3…`) и `50259487002` (`workflow_dispatch`, `f5a68b89…`) success 2026-12-18 |
| Remote macOS workflow | **RUNNING** | billing-блокировка снята: Phase 3 `50276074792` и renderer `50276074837` выполнены последовательно в группе `ios-macos-build`; dispatch `50280717009` (`cstrike`) success 10:56:20–11:14:40 UTC |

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
  sources проходят локально; в run `50276074837` `libserver.dylib` слинкован,
  undefined VScript symbols отсутствуют. Опубликованная ранее версия патча в
  commit `3ede954c…` устарела и в CI не собиралась.
- `ci/phase3-ios/patch_waf_continue_on_error.py` добавляет `--keep` в
  `./waf build` upstream `scripts/ios/package-ipa.sh`: waf 2.0.26 выполняет все
  задачи, не зависящие от упавших, печатает все ошибки и остаётся с non-zero
  exit (`Build.py:358` → `Errors.BuildError`). 4 regression tests
  (`test_waf_continue_on_error.py`) проверяют трансформацию и наличие опции в
  waflib, встроенном в pinned `waf`; патч применён в run `50276074837` (вывод
  скрипта в логе), сценарий с ошибкой в CI пока не возникал.
- `.github/workflows/ios-milestone1b-renderer.yml`: добавлен `workflow_dispatch`
  input `game` (`hl2`/`cstrike`, передаётся в `package-ipa.sh` как `GAME`; push
  всегда собирает `hl2`), `concurrency` без отмены выполняемого run, docs
   убраны из push-триггеров (они не влияют на сборку), добавлен шаг
   `patch_waf_continue_on_error.py`. Runners и `timeout-minutes` не менялись.
- `.github/workflows/ios-milestone1b-renderer.yml`, шаг `Inspect`: для
   `Payload/SourceEngine.app` снимаются `lipo -archs`, `vtool -show-build`,
   `otool -L`, `otool -l`, `nm -u` каждой dylib, `hl2_launcher` и framework
   binary (`reports/engine-mach-o.txt`), состав и `codesign`
   (`reports/engine-bundle.txt`), SHA-256 (`reports/engine-SHA256SUMS.txt`);
   engine-only IPA без игрового контента копируется в `build/phase3/ipa/`.
   Шаг `Upload` не менялся. Свидетельства появятся в первом успешном run'е после
   этого изменения; runs `50276074837`/`50280717009` его не содержат.
- `.github/workflows/ios-phase3-bootstrap.yml`: добавлена та же concurrency group
  `ios-macos-build`, потому что один push триггерит оба macOS workflow; триггеры,
  steps, runners и таймауты без изменений. Сериализация подтверждена: на push
  `c6da05a3…` Phase 3 `50276074792` шёл 10:27–10:35 UTC, renderer `50276074837`
  стартовал в 10:35:27 UTC после его завершения. Push-пути Phase 3 по-прежнему
  включают `docs/PHASE_3_RESULTS.md`, `docs/DEPENDENCY_STATUS.md`,
  `docs/MILESTONE_1_RESULTS.md`, `docs/MILESTONE_1B_RENDERER_BRINGUP.md` и
  `docs/ADR/0006-ios-renderer-backend.md`, поэтому их изменение запускает
  Phase 3 job.
- Справка по upstream (метаданные, не оценка дистрибуции): run `46980152001` на
  pin `efda7d36…` (02.12.2026) завершился failure на задаче 853/2370 — compile
  `game/shared/portal2/weapon_portalgun_shared.cpp` (19 ошибок Portal 2 client),
  29 целей слинковано. Последний успешный полный iOS IPA run upstream —
  `34456750902` на commit `4100cce8b699` (10.09.2026); его лог GitHub уже удалил
  (HTTP 410), факт успеха подтверждён API. Между `4100cce8b699` и pin'ом
  411 commits; в не-игровых целях изменились только `.github/workflows/ios-build.yml`,
  `launcher/launcher.cpp` (guard `VSCRIPT_SUPPORT`), `launcher/wscript`,
  `scripts/ios/package-ipa.sh`, logging units `tier0`/`tier1` и root `wscript`
  (условное добавление `vscript`).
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

Удалённый macOS runner (macOS 15.8.3, Xcode 16.4, iOS SDK 18.5, Apple clang
17.0.0) выполнил Xcode 16.4 builds для SDL iPhoneOS и Simulator ARM64, проверил
architectures через `lipo` и собрал SDL2 XCFramework (run `49001400422`; шаг
повторён в run `50276074837`). Run `49007239589` дошёл до 1865 из 2207 задач и
остановился на линковке `libserver.dylib` (`CBaseEntity::GetScriptDesc()`,
`_g_pScriptVM` из `baseentity.cpp.10.o`). Run `50276074837` (push, `hl2`,
`c6da05a3…`) прошёл путь полностью: ANGLE verification, SDL matrix,
`build-deps.sh` (zlib, libpng, libjpeg, freetype, curl, `SDL2.framework`),
`package-ipa.sh` с `waf configure --ios --togles --angle --build-games=hl2`,
`'build' finished successfully (12m49.802s)` — 2160 translation units и 47
целей: 21 static archive (tier1–tier3, mathlib, bitmap, vtf, vgui_controls,
dmxloader, matsys_controls, appframework, choreoobjects, shaderlib, particles,
datamodel, IVP/Havok, vgui_surfacelib, vpklib), 25 dylib (tier0, vstdlib,
steam_api, togl, datacache, engine, vaudio_minimp3, filesystem_stdio, client,
server, GameUI, inputsystem, launcher, materialsystem, shaderapidx9,
stdshader_dx9, scenefilecache, serverbrowser, soundemittersystem, studiorender,
vgui2, vguimatsurface, video_services, vphysics, vtex_dll) и executable
`hl2_launcher`. `'install' finished successfully (6.416s)` — 26 файлов в
`Payload/SourceEngine.app`; далее fixup install names/rpath, встраивание
`SDL2.framework`, `libEGL.framework`, `libGLESv2.framework`, ad-hoc codesign,
`codesign --verify --deep --strict`, `game-SourceEngine-hl2.ipa`. App runtime
gate не пройден: bundle не запускался.

CI artifact `ios-milestone1b-renderer-c6da05a3…` (29 163 263 байта, 2664
файла, ID 17219492051) содержит только `build/phase3` — логи, SDL/ANGLE
бинарники, отчёты; собранные engine-dylib и IPA в него не входят, их Mach-O
metadata не сняты. Шаг `Inspect` renderer workflow расширен: начиная с первого
успешного run'а после расширения artifact включает
`reports/engine-mach-o.txt` (`lipo`, `vtool`, `otool -L/-l`, `nm -u`),
`reports/engine-bundle.txt`, `reports/engine-SHA256SUMS.txt` и engine-only IPA
в `ipa/game-SourceEngine-<game>.ipa`.

| Компонент | Pin/version | Источник/license | Build result |
|---|---|---|---|
| SDL2 | 2.0.17, thirdparty SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb` | `nillerusr/source-thirdparty`, `SDL-src/LICENSE.txt` zlib-style license | iPhoneOS and Simulator ARM64 static archives compiled; `lipo` verification and XCFramework creation passed in run `49001400422`; engine `SDL2.framework` built by upstream `build-deps.sh` and embedded into the bundle in run `50276074837` |
| ToGLes | pinned Source SHA `efda7d36c57215bcb0f1e676341e77c448b91a90` | `togles/linuxwin`, `TOGL CODE LICENSE` MIT terms, Valve 2011–2014 notice | 11 units compiled, `build/togles/libtogl.dylib` linked in runs `49007239589`, `50276074837`; runtime not verified |
| ANGLE device | `chromium-7151_rev1` | `kivy/angle-builder`, archive LICENSE | asset SHA `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564` совпал; framework metadata и Mach-O load commands проверены на macOS в runs `49007239589`, `50276074837`; frameworks встроены в bundle |
| ANGLE Simulator | тот же tag | тот же upstream release/license | asset SHA `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b` совпал; Simulator-сборка движка не выполнялась |
| game `hl2` server | pinned Source revision | `server_base.vpc` + `server_hl2.vpc`, 553 units | все units скомпилированы; `libserver.dylib` linked в run `50276074837` |
| game `hl2` client | pinned Source revision | `client_base.vpc` + `client_hl2.vpc`, 513 units + `in_touch.cpp` | `libclient.dylib` linked в runs `49007239589`, `50276074837` |
| Material System | pinned Source revision | Source headers/source tree | `libmaterialsystem.dylib` (22 units) linked в run `50276074837`; runtime not verified |
| `shaderapidx9` | pinned Source revision | Source tree, `DX_TO_GL_ABSTRACTION` route | `libshaderapidx9.dylib` (15 units) и `libstdshader_dx9.dylib` (104 units) linked в run `50276074837`; runtime not verified |
| game `cstrike` | pinned Source revision | `server_base.vpc` + `server_cstrike.vpc` + `nav_mesh.vpc` (561 units), `client_base.vpc` + `client_cstrike.vpc` (573 units) | списки воспроизведены реальным `vpc_parser.py` (нет пропущенных и дублей); run `50280717009`: 2228 units скомпилированы, `libclient.dylib` и `libserver.dylib` слинкованы с `-Wl,-undefined,error`, 0 ошибок; runtime not verified |

ANGLE framework Info.plist указывает minimum iOS 16.0 и SDK iOS 17.5; upstream
engine compiler flags и SDL framework объявляют iOS 12.0. Движок грузит ANGLE
через `dlopen` (`appframework/sdlmgr.cpp`), поэтому несовпадение deployment
target не проверяется линковкой и проявится только в runtime. ANGLE пока не
принят как deployable backend.

Upstream SDL script собирает `libSDL2.a`, затем использует `clang -dynamiclib`
для создания `SDL2.framework/SDL2` и объявляет его iOS dynamic framework; именно
с ним слинкован движок в run `50276074837` (link proof, не runtime). Матрица
проекта (`build_sdl_matrix.sh`) собирает отдельные static archives/XCFramework
для Phase 3 boundary; эта схема с waf/launcher linker graph не проверена и не
выдаётся за upstream-совместимый итог.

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
Порядок ранней инициализации upstream (`launcher/launcher.cpp`):
`CSourceAppSystemGroup::Create()` загружает AppSystem-dylib и вызывает
`SetShaderAPI` до необходимости game-контента, `PreInit()` первым требует
`gameinfo.txt`; в `launcher_main/ios/Launchdiag.m` `IOS_LaunchDialog()` ждёт
нажатия «Start», что нужно обойти для автоматического запуска в Simulator.

## E. First Source Render

**Кадр не получен.** Нет Simulator screenshot/runtime logs/graphics API strings/
Source render-operation markers. Последний успешный Phase 3 Simulator lifecycle
не является renderer proof и не засчитывается как M1B-C/D/E.

## F–H. Git, CI и ограничения

- Remote tip `main` — `c6da05a31025cb2080c7206df29c8dc932c930c4beec38f702fc104d3a1d1ea5`
  (2026-12-18, fast-forward overlay поверх
  `f5a68b89fd160b242a09b9b210da25a1e1ceae95c21b643711cb92bfebc61165`, 13
  файлов: renderer и Phase 3 workflows, новые патчи и тесты
  `ci/phase3-ios`, документы). Его parent `f5a68b89…` — «Update
  audit-validation.yml»; ранее шёл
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
- Runs для SHA `c6da05a3…` (все success): Audit validation `50276074795` (push),
  Phase 3 `50276074792` (push, 10:27:20–10:35:24 UTC), renderer `50276074837`
  (push, `hl2`, 10:27:20–10:54:19 UTC), renderer `50280717009`
  (`workflow_dispatch`, `cstrike`, 10:56:20–11:14:40 UTC; job `renderer-build`
  10:56:27–11:14:39). Ручной dispatch выполнялся только когда в группе
  `ios-macos-build` не было выполняемых и ожидающих runs.
- Push триггерит и Phase 3, и renderer workflows (`ci/phase3-ios/**` входит в
  push-пути обоих; docs остаются только в push-путях Phase 3). При `697028a5` три
  тяжёлых macOS jobs выполнялись одновременно; теперь общая concurrency group
  `ios-macos-build` (`cancel-in-progress: false`) подтверждена в CI: на push
  `c6da05a3…` Phase 3 job шёл 10:27:24–10:35:23 UTC, renderer- run ждал и
  стартовал в 10:35:27 UTC.
- Предыдущие успешные workflow: `48993091136` — Phase 3 push на старом tree;
  `48989373764` — ранее подтверждённый Phase 3 Simulator lifecycle. Ни один не
  является renderer runtime run.
- Xcode/clang logs и build artifacts для SDL device+Simulator builds сохранены в
  run `49001400422`; SDL XCFramework прошёл architecture checks. Полный лог
  run `49007239589` (105 MB) разобран: порядок целей, 1834 compile и 31 link
  actions подтверждены по сырому логу. Полный лог run `50276074837` (132 MB)
  разобран: `[2207/2207]`, 2160 compile, 47 link, install/fixup/codesign/IPA.
  Полный лог run `50280717009` (156 MB) разобран: `[2275/2275]`, 2228 compile,
  47 link (тот же набор целей), install 26 файлов, `game-SourceEngine-cstrike.ipa`.
- Renderer retry runs `49010561780`/`49010562107` имели failure annotations: job
  не стартовал из-за проблем account payments/spending limit. Это не
  compile/link результат; блокировка снята macOS runs `50276074792`/`50276074837`.
- Annotations macOS jobs: warning о Node.js 20 для pinned
  `actions/upload-artifact@ea165f8d…` (v4.6.2) и notice о долгой очереди macOS
  arm64 runners; на результат не влияют.
- Существенный внешний execution boundary: эта сессия Windows не имеет Xcode,
  Apple SDK или Simulator. Для дальнейшей сборки и обязательного runtime нужны
  macOS GitHub runner. Tarball transport устранил SHA-1/SHA-256 checkout failure.

## I. Следующий этап

1. Разобрать первый успешный run с расширенным `Inspect`: Mach-O metadata
   собранного движка (`reports/engine-mach-o.txt`: `otool -l`, `otool -L`,
   `nm -u`, `vtool -show-build`), `codesign` bundle и скачанный engine-only IPA.
2. Simulator runtime gate (M1B-C): Simulator-сборки зависимостей, SDL2
   framework и движка (`--ios --simulator --togles --angle`), unattended-запуск
   без `IOS_LaunchDialog()`, сбор `boot_diag.log`, `engine.log`, unified logs и
   screenshot через `simctl`. Первые проверяемые маркеры — загрузка AppSystem
   graph и `SetShaderAPI` до требования `gameinfo.txt`.
3. Проверить ANGLE Mach-O/platform/deployment compatibility по macOS logs
   реального запуска.
4. Интегрировать Source graphics AppSystems и Material System по upstream
   order; только после реальных Source draw/present operations проверять
   E1–E3.

VPK/BSP/game-data integration не начиналась.
