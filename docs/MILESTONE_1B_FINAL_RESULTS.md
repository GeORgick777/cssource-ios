# Milestone 1B — итоговое состояние выполнения

Дата среза: 2026-12-19 (remote commit `7afeab08…`; исправление re-exec и этот
документ публикуются следующими за ним commit'ами).
Итоговый статус: **MILESTONE_1B_COMPLETE не достигнут**;
**FIRST_SOURCE_RENDER_VERIFIED не присваивается**. SDL device+Simulator matrix
подтверждена; Renderer Link Gate (M1B-B) пройден для обоих target'ов: run
`50276074837` (`hl2`) скомпилировал 2160 translation units, run `50280717009`
(`cstrike`) — 2228; каждый слинковал 47 целей (2207/2207 и 2275/2275 задач waf,
0 ошибок), установил 26 файлов в bundle и упаковал ad-hoc подписанный IPA.
Simulator-сборка движка дважды запускалась в iOS Simulator (runs `50319061312`,
`50354278638`) и оба раза остановилась в `launcher_main/main.cpp` — до загрузки
`liblauncher.dylib`; runtime gate M1B-C не пройден, M1B-D/E не начаты.

## A. Статусы gates

| Gate | Статус | Доказательство |
|---|---|---|
| M1B-A Backend audit | **VERIFIED (source audit)** | точные upstream и thirdparty SHAs, call graph, manifests и SDL inputs локально проверены; повторён в runs `49007239589`, `50276074837` |
| M1B-B ARM64 dependency build и linking | **VERIFIED для `hl2` и `cstrike`** | run `50276074837` (push, `hl2`, `c6da05a3…`): 2207/2207 задач, 47 целей слинкованы с `-Wl,-undefined,error`, включая `libserver.dylib`, `libmaterialsystem.dylib`, `libshaderapidx9.dylib`, `libstdshader_dx9.dylib`, `hl2_launcher`; 26 файлов установлены, `codesign --verify --deep --strict`, `game-SourceEngine-hl2.ipa`. Run `50280717009` (`workflow_dispatch`, `cstrike`, тот же commit, job 10:56:27–11:14:39 UTC): 2275/2275 задач, 2228 compile, те же 47 целей, 0 compile/link errors, 26 файлов, `game-SourceEngine-cstrike.ipa`. Прежний run `49007239589` останавливался на `libserver.dylib` (2 VScript symbols). По ADR 0004 gate пройден: линкуются оба target'а. Повторён в run `50286426404` (push, `hl2`, `bad256048c…`, 11:32:01–11:59:22 UTC): 2207/2207 задач, Mach-O metadata bundle и engine-only IPA зафиксированы в artifact (см. раздел C) |
| M1B-C context/device/surface/present | **FAILED — запускался, не пройден** | iOS Simulator: run `50319061312` (`64bd169d…`) — kill при exec, подпись с entitlement `get-task-allow`; run `50354278638` (`7afeab08…`) — процесс дошёл до `main()`, остановлен re-exec `main()`, `boot 1/19`, `angle 0/34`, `terminal FAIL`, `stability PASS`. Исправление re-exec реализовано и протестировано локально, в Simulator NOT TESTED; на устройстве — BLOCKED (signing/provisioning) |
| M1B-D Material System integration | **NOT RUN** | `materialsystem`, `shaderapidx9`, `stdshaders` слинкованы, но runtime AppSystem graph не создавался |
| M1B-E First Source Renderer Frame | **NOT VERIFIED** | Source render operations/present/screenshot отсутствуют |
| Phase 0–3 regression | **PHASE 3 VERIFIED** | run `50276074792` (push, SHA `c6da05a3…`, 2026-12-18, 10:27:24–10:35:23 UTC) прошёл все 16 шагов, включая UIKit и Source bootstrap в iOS Simulator; это не renderer proof. Повторён для `64bd169d…` в run `50315232897` (push, 14:26:20–14:34:16 UTC, success); на runner'е `macos-15` выбраны Simulator runtime `iOS-26-2` и `iPhone 17`. Для `7afeab08…` — **NOT TESTED**: push-run `50354182839` отменён в очереди, повтор `50365538059` не получил runner (см. раздел F–H) |
| Git UTF-8 validation | **VERIFIED** | Audit validation runs `50276074795` (push, `c6da05a3…`), `50259487002` (`workflow_dispatch`, `f5a68b89…`), `50315232998` (push, `64bd169d…`) и `50354182703` (push, `7afeab08…`) success 2026-12-18 |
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
   Шаг `Upload` не менялся. Свидетельства получены в run `50286426404`
   (commit `bad256048c…`; runs `50276074837`/`50280717009` его не содержат);
   найденный в нём дефект `game=unknown` (у шага не было env `GAME`) исправлен в
   commit `64bd169d…`.
- `ci/phase3-ios/patch_ios_angle_bundle_load.py` (commit `64bd169d…`; общий для
   device и Simulator, применяется после audits): `CSDLMgr::Init()` вызывала
   `dlopen("libEGL.framework/libEGL")` и `dlopen("libGLESv2.framework/libGLESv2")`
   с bare names — dyld ищет такой путь относительно рабочего каталога процесса
   (на iOS это `Documents` после `IOS_LaunchDialog()`, затем каталог исполняемого
   файла после `LauncherMain()`), а не в `<bundle>/Frameworks`, куда
   `package-ipa.sh` встраивает frameworks. `l_egl == NULL` оставлял
   `_glGetProcAddress` равным NULL, и GL entry points не разрешались в
   `CreateHiddenGameWindow()` (required entry point → `Error("Could not find
   required OpenGL entry point …")`) до какой-либо потребности в game-каталоге.
   Helper `IOS_OpenFrameworkLibrary()` сначала открывает
   `<APP_LIB_PATH>/Frameworks/<name>`, затем прежний bare name, и печатает оба
   результата через `Msg("DIAG: IOS: dlopen(\"%s\") = %p bundle: %s")`.
   19 regression tests (`test_ios_angle_bundle_load.py`) на pinned `sdlmgr.cpp`:
   13 о трансформации, 6 о фактах корневой причины (включая оба рабочих каталога
   движка и NULL-handle в `dlsym(l_egl, …)`); применён в device-сборке run
   `50315233019` (`sdlmgr.cpp` перекомпилирован, `[ 257/2207]`).
- `ci/phase3-ios/patch_ios_unattended.py` (только job `simulator-runtime`): при
   заданном `IOS_AUTOSTART_ARGS` ветка в `IOS_LaunchDialog()` пропускает
   `UIAlertView`, `settings.bin` и ожидание run loop, командная строка берётся из
   переменной; `stdout` становится небуферизованным. Без переменной файл ведёт
   себя как раньше. 23 теста (`test_ios_unattended.py`): 13 о трансформации,
   6 о том, что каждый маркер gate печатается pin'ом или патчами (включая путь
   `Error()` → stderr/`engine.log` → message box), 4 о жизненном цикле запуска
   по pin'у и vendored SDL 2.0.17 (`thirdparty` `c5b901ef…`).
- `ci/phase3-ios/patch_ios_simulator.py` (только job `simulator-runtime`):
   `scripts/ios/ios.toolchain.cmake`, `build-deps.sh`, `package-ipa.sh` и
   `launcher_main/ios/Info.plist` переводятся на SDK `iphonesimulator`, target
   `aarch64-apple-ios-simulator` и `./waf configure --ios --simulator --togles
   --angle`. С commit `7afeab08…` Simulator bundle подписывается двумя
   проходами `package-ipa.sh` без `--entitlements` (dylib и frameworks
   подписываются как раньше, `codesign --verify` сохранён, device-сборка не
   меняется). 18 regression tests (`test_ios_simulator.py`).
- `ci/phase3-ios/simulator_runtime.sh` (bash 3.2) и
   `ci/phase3-ios/check_simulator_runtime.py`: lifecycle (boot → install →
   `simctl launch --console` с `SIMCTL_CHILD_IOS_AUTOSTART_ARGS=-gl_dump_strings`
   → screenshot → terminate → unified log → `boot_diag.log`/`engine.log` → crash
   reports → shutdown) только собирает свидетельства; вердикт выносят этапы
   `bundle`, `boot`, `angle`, `terminal`, `stability` по stderr-маркерам pin'а и
   патчей (exit 0 — все этапы пройдены, 1 — этап не пройден, 2 — не собраны
   обязательные свидетельства). С commit `7afeab08…` lifecycle дополнительно
   собирает то, что остаётся после kill при exec: подпись установленного
   `hl2_launcher` (`codesign -d`), probe трёх ad-hoc форм подписи (linker-signed,
   `codesign` без entitlements, `codesign` с `get-task-allow`; каждая как своё
   приложение) и unified log host kernel/amfid; probe не влияет на вердикт.
   `boot_diag.log` перестал быть обязательным входом — его отсутствие заваливает
   этап `boot` вместе с crash report; crash reports читаются из скопированных
   блоков `.ips`; входы `--host-system-log` и `--signature-probe` повторяют в
   отчёте причину от kernel и результаты probe. 33 теста
   (`test_check_simulator_runtime.py`) на синтетических логах, включая лог run'а
   `50354278638`.
- `.github/workflows/ios-milestone1b-renderer.yml`: boolean input `simulator`
   (default false) добавляет job `simulator-runtime` (`needs: renderer-build`,
   `macos-15`, `timeout-minutes: 150`, та же группа `ios-macos-build`): тот же
   pin и последовательность патчей, audits, затем три трансформации, Simulator
   ANGLE asset, `build-deps.sh`/`package-ipa.sh`, lifecycle и gate; artifact
   `ios-milestone1b-simulator-<sha>`. Push-runs job не запускают.
   `test_simulator_runtime_workflow.py` (12 тестов, включая YAML-валидацию)
   проверяет wiring, в том числе вызов `patch_ios_skip_reexec.py` в обоих jobs.
- `ci/phase3-ios/patch_ios_skip_reexec.py` (общий для device и Simulator,
   применяется сразу после `patch_ios_angle_bundle_load.py`): блок re-exec в
   `launcher_main/main.cpp` (`execve(argv[0], argv, environ)` ради
   `LD_LIBRARY_PATH` desktop-линковщика) заключается в `#ifndef IOS` — операторы
   desktop-сборки сохранены дословно, — ветка `#else` пишет
   `BootDiag( "re-exec skipped on iOS" )`. Причина — run `50354278638`: второй
   образ процесса после exec не известен FrontBoard, `SDL_main` повторно не
   вызывается (раздел D). 15 regression tests (`test_ios_skip_reexec.py`) на
   файле из pinned commit: трансформация, идемпотентность, отказ при изменённом
   блоке, факты о `SDL_main`/UIKit. Gate: маркер `re-exec skipped on iOS` стоит
   вторым после `--- main() entered` (всего 20 boot-маркеров), строка `About to
   call execve() to re-exec` — первая в `BOOT_FAILURES`. Локально 133 теста
   `ci/phase3-ios` — OK (skipped=1); в Simulator — NOT TESTED.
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
`codesign --verify --deep --strict`, `game-SourceEngine-hl2.ipa`. На момент
этого run'а app runtime gate не был начат: bundle не запускался (запуски в
Simulator — раздел D).

CI artifact `ios-milestone1b-renderer-c6da05a3…` (29 163 263 байта, 2664
файла, ID 17219492051) содержит только `build/phase3` — логи, SDL/ANGLE
бинарники, отчёты; собранные engine-dylib и IPA в него не входят, их Mach-O
metadata не сняты. Шаг `Inspect` renderer workflow расширен (commit
`bad256048c…`): artifact run `50286426404` включает
`reports/engine-mach-o.txt` (`lipo`, `vtool`, `otool -L/-l`, `nm -u`),
`reports/engine-bundle.txt`, `reports/engine-SHA256SUMS.txt` и engine-only IPA
в `ipa/game-SourceEngine-<game>.ipa`. Разобран (VERIFIED): `'install' finished
successfully (3.818s)`, bundle 213 файлов (65 036 458 байт), 29 бинарников —
все `arm64`, platform `IOS`; `hl2_launcher`, `SDL2` и 25 dylib построены с
`minos 12.0 sdk 18.5`, `libEGL`/`libGLESv2` — `minos 16.0 sdk 17.5`; install
names dylib `@rpath/<name>.dylib`, rpath `@loader_path` (у `libengine`,
`liblauncher`, `libGameUI`, `libinputsystem`, `libvgui2`,
`libvguimatsurface` дополнительно `@executable_path/Frameworks`);
`hl2_launcher` — единственная зависимость `@rpath/SDL2.framework/SDL2`, rpath
`@executable_path/Frameworks`; ad-hoc подпись
`Identifier=com.v0idx9.sourceengine.hl2`, `TeamIdentifier=not set`. IPA
SHA-256 `9310a2da9c5af3db4fbd7464fce80bb1eedb6a4fe53403f5b7803544bf6c9419`
(движок без игрового контента). В `engine-bundle.txt` этого run'а
`game=unknown` — у шага не было env `GAME`; исправлено в `64bd169d…`.
Схема `@rpath`/install names согласована в статике; разрешение в реальном
процессе — вопрос runtime gate.

Повторён в run `50315233019` (push, `hl2`, `64bd169d…`, job `renderer-build`
14:34:21–14:50:31 UTC; VERIFIED по полному логу и artifact): патч
`patch_ios_angle_bundle_load.py` применён, `appframework/sdlmgr.cpp`
перекомпилирован (`[ 257/2207]`), `[2207/2207]`, `'build' finished successfully
(11m46.716s)`, `'install' finished successfully (4.286s)`, `=== Done:
…/game-SourceEngine-hl2.ipa`; в `reports/engine-bundle.txt` —
`commit=64bd169d…`, `game=hl2` (дефект `game=unknown` устранён), ad-hoc подпись
валидна (`Signature=adhoc`, `TeamIdentifier=not set`, `valid on disk`); IPA
SHA-256
`57fe98d73b9a983e9d41a95f22d9e162b4b7e9af076a93339b7cce3ffd942198`.
`reports/engine-mach-o.txt` (29 бинарников): `liblauncher.dylib` — platform
`IOS`, `minos 12.0 sdk 18.5`, импортирует `_SDL_ShowSimpleMessageBox`, жёстко
зависит от `IOKit.framework`, `UIKit.framework`, `Foundation.framework`,
`@rpath/SDL2.framework/SDL2`, `@rpath/libEGL.framework/libEGL`.

Повторён в run `50354182790` (push, `hl2`, `7afeab08…`, 17:52:35–18:08:43 UTC,
success): IPA SHA-256
`7787c650cb1e5988f8663077b7f0477f3087345a4240b6b07e1d5f804a2b481b`.
Пофайловое сравнение с IPA run `50315233019` (VERIFIED): состав и порядок 225
записей совпадают, 27 из 29 Mach-O байт-в-байт равны; `libengine.dylib` отличается
только UUID, строками `__DATE__`/`__TIME__` и code directory, `hl2_launcher` —
32 байтами подписи в `__LINKEDIT`. Commit `7afeab08…` device-сборку не изменил.

Simulator-IPA dispatch'а `50354278638` (`--ios --simulator --togles --angle`;
VERIFIED по load-командам из IPA): SHA-256
`070911e6d5c48e324a1bcda8f63d2d97ce40f51f40694ba6b3b05df67dbe8b33`, все 29
Mach-O — `arm64`, platform `IOSSIMULATOR` (ANGLE frameworks `minos 16.0 sdk
17.5`, остальные `minos 14.0 sdk 18.5`); зависимостей `@rpath` — 10 (`hl2_launcher`
→ `SDL2.framework`; `liblauncher.dylib` → 6, `libtogl.dylib` → 2,
`libvstdlib.dylib` → 1), каждая разрешается внутри bundle через
`@executable_path/Frameworks` или `@loader_path`, неразрешённых нет;
device-бинарников в bundle нет. Подпись установленного `hl2_launcher` —
`flags=0x2(adhoc)`, `TeamIdentifier=not set`. Статическая замкнутость графа не
является runtime-доказательством загрузки dylib.

| Компонент | Pin/version | Источник/license | Build result |
|---|---|---|---|
| SDL2 | 2.0.17, thirdparty SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb` | `nillerusr/source-thirdparty`, `SDL-src/LICENSE.txt` zlib-style license | iPhoneOS and Simulator ARM64 static archives compiled; `lipo` verification and XCFramework creation passed in run `49001400422`; engine `SDL2.framework` built by upstream `build-deps.sh` and embedded into the bundle in run `50276074837` |
| ToGLes | pinned Source SHA `efda7d36c57215bcb0f1e676341e77c448b91a90` | `togles/linuxwin`, `TOGL CODE LICENSE` MIT terms, Valve 2011–2014 notice | 11 units compiled, `build/togles/libtogl.dylib` linked in runs `49007239589`, `50276074837`; runtime not verified |
| ANGLE device | `chromium-7151_rev1` | `kivy/angle-builder`, archive LICENSE | asset SHA `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564` совпал; framework metadata и Mach-O load commands проверены на macOS в runs `49007239589`, `50276074837`; frameworks встроены в bundle |
| ANGLE Simulator | тот же tag | тот же upstream release/license | asset SHA `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b` совпал; Simulator-сборка движка с этими frameworks выполнена в runs `50319061312`, `50354278638`; в runtime они ещё не загружались |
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

Жизненный цикл запуска (VERIFIED по исходникам pin'а и vendored SDL 2.0.17,
thirdparty `c5b901ef…`): для iOS `launcher_main/wscript:31–33` компилирует
`main.cpp`, `SDL_uikit_main.c` и `ios/Launchdiag.m`. `main.cpp:31` включает
`SDL2/SDL.h` → `SDL_main.h`, который на `__IPHONEOS__` переименовывает `main`
в `SDL_main` (`SDL_main.h:54–64,108–110`); точкой входа служит `main()` из
`launcher_main/SDL_uikit_main.c:15–18` → `SDL_UIKitRunApp(argc, argv,
SDL_main)` → `UIApplicationMain` с делегатом `SDLUIKitDelegate`
(`SDL_uikitappdelegate.m:45–61`). Делегат вызывает `SDL_SetMainReady()`
(`:421`, поэтому `SDL_Init` не завершается ошибкой «Application didn't
initialize properly», `SDL.c:153–154`), переводит рабочий каталог в resourcePath bundle
(`:415`) и выполняет `SDL_main` на main thread внутри `postFinishLaunch`
(`:341–361`); после его возврата `exit()` не вызывается — процесс остаётся в
run loop. `SDLUIKitDelegate sharedAppDelegate` — это
`[UIApplication sharedApplication].delegate` (`:307–312`), т. е. UIKit video
driver SDL рассчитан именно на путь через `UIApplicationMain`, а не на
отдельный `main()`. `IOS_AUTOSTART_ARGS` переживает re-exec `main()` пинового
stub'а (`execve(argv[0], argv, environ)`, `launcher_main/main.cpp:281`); на iOS
этот вызов исключён патчем `patch_ios_skip_reexec.py` (см. ниже). `BootDiag()`
(`launcher_main/main.cpp:233`) и `BootDiag2()` (`launcher/launcher.cpp:75`,
активен под `#if IOS`) пишут в `Documents/boot_diag.log` (`$HOME/Documents`);
`LauncherMain()` делает рабочим каталогом каталог базы (`launcher.cpp:1539`),
где `PreInit()` открывает `engine.log`.

Судьба процесса после `Error()` (VERIFIED по исходникам pin'а и vendored SDL):
режим ошибок filesystem по умолчанию — `FS_ERRORMODE_VCONFIG`
(`public/filesystem_init.cpp:53`), launcher его не меняет, поэтому
`SetupFileSystemError()` пишет текст через `Warning()` и затем вызывает `Error()`.
`Error()` (`tier0/dbg.cpp:657–663`) передаёт текст debug logger'у (`engine.log`,
`:453`) и spew-функции launcher'а: `LauncherDefaultSpewFunc` пишет его в stderr
(`launcher/launcher.cpp:197`), затем вызывает `::MessageBox(NULL, pMsg, "Error!",
…)` (`:227`) и только после него — `_exit(1)` (`:229`). `MessageBox()` — это
`SDL_ShowSimpleMessageBox(…, GetAssertDialogParent())` (`:959–965`; `USE_SDL`
включён: `--use-sdl` по умолчанию равен 1 на не-Windows, root `wscript:319`,
сбрасывается только `--dedicated`; в `liblauncher.dylib` есть импорт
`_SDL_ShowSimpleMessageBox`). SDL UIKit показывает `UIAlertController` и держит
главный поток во вложенном run loop до нажатия кнопки
(`SDL_uikitmessagebox.m:39–53, 114–115`), которого в unattended Simulator нет.
Поэтому lifecycle ждёт terminal-сообщение, делает screenshot (ожидается alert
«Error!»), затем завершает процесс сам (`simctl terminate`), а вердикт строится
по маркерам, а не по exit code.

Simulator runtime gate (M1B-C) — два прогона, оба **FAILED**; полный разбор — в
`docs/MILESTONE_1B_RENDERER_BRINGUP.md` (разделы о run'ах `50319061312` и
`50354278638`):

- Dispatch `50319061312` (`game=hl2`, `simulator=true`, `64bd169d…`): процесс
  убит при exec — `SIGKILL (Code Signature Invalid)`, `CODESIGNING` /
  `Taskgated Invalid Signature`, `codeSigningFlags 0x1000000`; `boot_diag.log` и
  `engine.log` не написаны, шаг gate — exit 2. Причина подтверждена probe в
  следующем прогоне (VERIFIED): ad-hoc подпись с entitlement `get-task-allow`
  убивается при exec, та же подпись без entitlements и `linker-signed`
  стартуют. Исправлено в `7afeab08…`.
- Dispatch `50354278638` (`game=hl2`, `simulator=true`, `7afeab08…`,
  autostart `-gl_dump_strings`): процесс дошёл до `main()` и остановлен
  re-exec `main()` — второй образ процесса не известен FrontBoard/RunningBoard
  (`RBSAssertionErrorDomain Code=2 "Specified target process 47148 does not
  exist"`, 548 прерванных handshake за 57 секунд), `SDL_main` повторно не
  вызван. Вердикт: `boot FAIL 1/19`, `angle FAIL 0/34`, `terminal FAIL
  gameinfo.txt requirement NOT reached`, `stability PASS`; `boot_diag.log` —
  две строки, `engine.log` не написан, screenshot чёрный. Исправление
  (`ci/phase3-ios/patch_ios_skip_reexec.py`) реализовано и протестировано
  локально; в Simulator — **NOT TESTED**.

Оба прогона не дошли до `LauncherMain()`: SDL window, UIKit drawable, EGL
context, graphics device и AppSystem graph движка в runtime не создавались.
Проверка на физическом устройстве — BLOCKED (signing/provisioning недоступны).

## E. First Source Render

**Кадр не получен.** Simulator screenshot и runtime logs gate M1B-C собраны
(runs `50319061312`, `50354278638`), но в них нет graphics API strings и Source
render-operation markers: процесс не дошёл до загрузки `liblauncher.dylib`.
Последний успешный Phase 3 Simulator lifecycle не является renderer proof и не
засчитывается как M1B-C/D/E.

## F–H. Git, CI и ограничения

- Remote tip `main` — `7afeab0807ce3818331a73a9230ed35f659af174b0a0c4455e0439b4db0aaad7`
  (2026-12-18 17:52:31 UTC, «Sign the Simulator bundle without entitlements and
  judge a kill at exec»). Его parent
  `64bd169da32f266d13daad7269a5e78a65ed158d21444689b890059c63deaddf`
  (2026-12-18 14:26:16 UTC, «Load ANGLE from the app bundle and add the opt-in
  Simulator runtime gate», 11 файлов: renderer workflow, три новых патча с
  тестами, `check_simulator_runtime.py`, `simulator_runtime.sh`). Его parent
  `bad256048cac530d93212b80ad33bf90d9233f43e2d38c59f96afa86a004a934`
  (11:31:57 UTC, «Publish engine Mach-O inspection and engine-only IPA from
  renderer CI»); ранее —
  `c6da05a31025cb2080c7206df29c8dc932c930c4beec38f702fc104d3a1d1ea5`
  (fast-forward overlay поверх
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
- Runs для SHA `bad256048c…` (все success, push, 11:32:01 UTC): Audit validation
  `50286426396`, Phase 3 `50286426317`, renderer `50286426404` (`hl2`).
  Runs для SHA `64bd169d…` (все success): Audit validation `50315232998` (push),
  Phase 3 `50315232897` (push, 14:26:20–14:34:16 UTC), renderer `50315233019`
  (push, `hl2`; job `renderer-build` 14:34:21–14:50:31 UTC, job
  `simulator-runtime` skipped — input `simulator` в push-run'ах не задан).
  Dispatch `50319061312` (`workflow_dispatch`, `game=hl2`, `simulator=true`,
  создан 14:47:11 UTC, стартовал после завершения push-run'а: в группе был
  свободен pending-слот, ни один run не отменялся) — первый запуск job
  `simulator-runtime`; завершился failure (kill при exec, раздел D).
- Runs для SHA `7afeab08…`: Audit validation `50354182703` (push, success),
  renderer `50354182790` (push, `hl2`, 17:52:35–18:08:43 UTC, success, job
  `simulator-runtime` skipped), Phase 3 `50354182839` (push, создан 17:52:35
  UTC) — отменён в 17:53:09 UTC, не выполнив ни одного шага: пока renderer
  занимал группу `ios-macos-build`, он был единственным ожидающим run'ом группы,
  и через две секунды после создания dispatch'а `50354278638` (17:53:07 UTC)
  был вытеснен из очереди. Это не результат сборки. Dispatch `50354278638`
  (`game=hl2`, `simulator=true`) — failure по вердикту gate (раздел D).
  Повтор Phase 3 dispatch'ом `50365538059` (создан 18:54:31 UTC, завершён
  19:09:34 UTC) — failure по инфраструктурной причине: job `ios-phase3` 15 минут
  не получил hosted runner («The job was not acquired by Runner of type hosted
  even after multiple attempts»; notice о нехватке мощности macOS arm64
  runners), ни один шаг не выполнен. Итог: Phase 3 на `7afeab08…` — NOT TESTED.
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

1. Выполнено: Mach-O metadata device- и Simulator-бандла, `codesign` bundle и
   engine-only IPA разобраны (раздел C).
2. Simulator runtime gate (M1B-C): Simulator-сборка зависимостей, SDL2
   framework и движка (`--ios --simulator --togles --angle`), unattended-запуск
   без `IOS_LaunchDialog()` и сбор `boot_diag.log`, `engine.log`, unified logs и
   screenshot через `simctl` реализованы и выполнены (раздел D). Закрыты kill
   при exec (`7afeab08…`) и, исправлением, проверенным пока только тестами, —
   re-exec `main()`. Далее: dispatch-прогон на commit'е с исправлением re-exec;
   первые проверяемые маркеры — `LauncherMain() entered (liblauncher.dylib)`,
   загрузка AppSystem graph и `SetShaderAPI` до требования `gameinfo.txt`; при
   новом дефекте — цикл «первопричина → фикс → тест». Dispatch отправлять,
   только когда в группе `ios-macos-build` нет ожидающих Phase 3/device-прогонов.
3. Повторить Phase 3 regression на актуальном commit'е (`50365538059` не получил
   runner).
4. Проверить ANGLE Mach-O/platform/deployment compatibility по macOS logs
   реального запуска.
5. Интегрировать Source graphics AppSystems и Material System по upstream
   order; только после реальных Source draw/present operations проверять
   E1–E3.

VPK/BSP/game-data integration не начиналась.
