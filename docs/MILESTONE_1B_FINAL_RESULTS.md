# Milestone 1B — итоговое состояние выполнения

Дата среза: 2026-12-19 (remote commit `b502f7522c7a…`; run `50409997806` на нём и
этот документ публикуются следующим overlay-коммитом).
Роль: живой отчёт; словарь статусов — `docs/REPORT_FORMAT.md`. Позднейший срез — remote
commit `b10aa71e0b0d…`: dispatch `50433050222` (`simulator=true`, 2026-12-19, success).
Итоговый статус: **PARTIAL** --- MILESTONE_1B_COMPLETE не достигнут;
**FIRST_SOURCE_RENDER_VERIFIED не присваивается**. SDL device+Simulator matrix
подтверждена; Renderer Link Gate (M1B-B) пройден для обоих target'ов: run
`50276074837` (`hl2`) скомпилировал 2160 translation units, run `50280717009`
(`cstrike`) — 2228; каждый слинковал 47 целей (2207/2207 и 2275/2275 задач waf,
0 ошибок), установил 26 файлов в bundle и упаковал ad-hoc подписанный IPA.
Simulator-сборка движка запускалась в iOS Simulator четыре раза (runs
`50319061312`, `50354278638`, `50378640944`, `50409997806`): первые два
остановились в `launcher_main/main.cpp` — до загрузки `liblauncher.dylib`; в
третьем процесс дошёл до `LauncherMain()`, загрузил AppSystem graph и создал
EGL-контекст launcher-этапа, остановившись на отсутствии `gameinfo.txt`; в
четвёртом (dispatch на `b502f752…`) job `simulator-runtime` сделал два старта:
content-free — как третий, но с завершением процесса сам, и lifecycle — с
собственным `gameinfo.txt` через `InitSystems()` и `ModInit()` до игрового окна
и устройства ToGLES (`IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight:
603`), где движение остановил `Error()` на отсутствии Valve-контента
(`Can't find background image …`). Runtime gate M1B-C — PARTIAL: контекст
launcher-этапа и создание устройства VERIFIED в Simulator, поверхность и present
кадра Source не подтверждены; M1B-D — PARTIAL; M1B-E не начат. Жизненный цикл
движка после `LauncherMain()` — `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`. Пятый прогон — dispatch `50433050222` (`b10aa71e…`, job `simulator-runtime` `155616772934`, 13 шагов success): те же два старта, оба gate PASSED уже со стадией `order` — последовательность стадий и событий консоли VERIFIED в обоих профилях (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 7.3).

## A. Статусы gates

| Gate | Статус | Доказательство |
|---|---|---|
| M1B-A Backend audit | **VERIFIED (source audit)** | точные upstream и thirdparty SHAs, call graph, manifests и SDL inputs локально проверены; повторён в runs `49007239589`, `50276074837` |
| M1B-B ARM64 dependency build и linking | **VERIFIED для `hl2` и `cstrike`** | run `50276074837` (push, `hl2`, `c6da05a3…`): 2207/2207 задач, 47 целей слинкованы с `-Wl,-undefined,error`, включая `libserver.dylib`, `libmaterialsystem.dylib`, `libshaderapidx9.dylib`, `libstdshader_dx9.dylib`, `hl2_launcher`; 26 файлов установлены, `codesign --verify --deep --strict`, `game-SourceEngine-hl2.ipa`. Run `50280717009` (`workflow_dispatch`, `cstrike`, тот же commit, job 10:56:27–11:14:39 UTC): 2275/2275 задач, 2228 compile, те же 47 целей, 0 compile/link errors, 26 файлов, `game-SourceEngine-cstrike.ipa`. Прежний run `49007239589` останавливался на `libserver.dylib` (2 VScript symbols). По ADR 0004 gate пройден: линкуются оба target'а. Повторён в run `50286426404` (push, `hl2`, `bad256048c…`, 11:32:01–11:59:22 UTC): 2207/2207 задач, Mach-O metadata bundle и engine-only IPA зафиксированы в artifact (см. раздел C) |
| M1B-C context/device/surface/present | **PARTIAL — launcher-этап и создание устройства VERIFIED в Simulator, кадр Source не получен** | iOS Simulator: run `50319061312` (`64bd169d…`) — kill при exec, подпись с entitlement `get-task-allow`; run `50354278638` (`7afeab08…`) — процесс дошёл до `main()`, остановлен re-exec `main()`, `boot 1/19`, `angle 0/34`, `terminal FAIL`, `stability PASS`; run `50378640944` (`93891c6b…`, dispatch) — gate PASSED: `boot 20/20`, `angle 34/34`, скрытое SDL-окно, EGL context и три `SDL_GL_SwapWindow` в `CSDLMgr::CreateHiddenGameWindow()`, оба ANGLE framework загружены из bundle, `GL_RENDERER="ANGLE (Apple, ANGLE Metal Renderer: Apple iOS simulator GPU, Version 26.2 (Build 23C54))"` — это контекст launcher-этапа, старт остановлен на отсутствии `gameinfo.txt`. Run `50409997806` (`b502f752…`, dispatch): в lifecycle-старте созданы игровое окно и устройство ToGLES — `DIAG: CSDLMgr::CreateGameWindow(0x0) entered`, затем `IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603, D3DFMT: 3, BackBufCount: 1` и `GL sampler object usage: DISABLED` (вход в `IDirect3DDevice9::Create()` и конструктор `GLMContext`); создание устройства доказано текстом `Error()` заставки, который по коду pin'а печатается только после `materials->SetMode()`, вернувшего `true` (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 7.2); старт остановлен этим `Error()` на отсутствии Valve-контента (`Can't find background image 'materials/console/background01_widescreen.vtf'`). Surface и present кадра Source не подтверждены. На устройстве — BLOCKED (signing/provisioning) |
| M1B-D Material System integration | **PARTIAL — VERIFIED в Simulator до заставки стартового экрана** | `materialsystem`, `shaderapidx9`, `stdshaders` слинкованы; в run `50378640944` `libmaterialsystem.dylib` и `libshaderapidx9.dylib` загружены в реальном процессе, `SetShaderAPI()` вернул, `Connect()` систем выполнен (`AppSystem stage=CONNECTION complete`). В run `50409997806` (dispatch на `b502f752…`, lifecycle-старт с собственным `gameinfo.txt`): `Init()` всех систем внутренней группы выполнен (`[cssource] AppSystem stage=INITIALIZATION complete`; `Run()` входит в `Main()` только при стадии ошибки `NONE`), `ModInit()` дошёл до игрового окна, `materials->SetMode()` вернул `true` — по коду pin'а за ним выполнены `g_pHardwareConfig->SetupHardwareCaps()`, `OnDeviceInit()`, стандартные render targets и `RestoreNonRenderTargetTextures()` (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 7.2); старт остановлен `Error()` в `SetupStartupGraphic()` на отсутствии Valve-контента. Три строки `CTexture::LoadTextureBitsFromFile couldn't find` — отсутствующие VTF, созданные `CTextureManager::Init()` и прочитанные уже после создания устройства; старт они не остановили. Не выполнялись: загрузка материалов из игровых данных, кадр, frame lifecycle, освобождение после `Main()` |
| M1B-E First Source Renderer Frame | **BLOCKED** | Source render operations/present/screenshot отсутствуют; нужно: игровые данные пользователя (M2-G3, `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`) |
| Phase 0–3 regression | **PHASE 3 VERIFIED** | run `50276074792` (push, SHA `c6da05a3…`, 2026-12-18, 10:27:24–10:35:23 UTC) прошёл все 16 шагов, включая UIKit и Source bootstrap в iOS Simulator; это не renderer proof. Повторён для `64bd169d…` в run `50315232897` (push, 14:26:20–14:34:16 UTC, success); на runner'е `macos-15` выбраны Simulator runtime `iOS-26-2` и `iPhone 17`. Для `7afeab08…` — **NOT TESTED**: push-run `50354182839` отменён в очереди, повтор `50365538059` не получил runner (см. раздел F–H). Для `93891c6b…` (включая фикс re-exec `7a7a48ee…`) — **VERIFIED**: push-run `50374214362` success (19:42:39–20:08:37 UTC). Для `b502f752…` — **VERIFIED**: push-run `50407562004` success (2026-12-18 23:07:28–23:12:30 UTC; строки двух сессий --- fixture `ci/phase3-ios/fixtures/phase3-simulator/session-1.txt`, `session-2.txt`) |
| Git UTF-8 validation | **VERIFIED** | Audit validation runs `50276074795` (push, `c6da05a3…`), `50259487002` (`workflow_dispatch`, `f5a68b89…`), `50315232998` (push, `64bd169d…`), `50354182703` (push, `7afeab08…`), `50374214195` (push, `93891c6b…`) и `50407561861` (push, `b502f752…`) success |
| Remote macOS workflow | **VERIFIED (выполняется)** | billing-блокировка снята; на push `93891c6b…` renderer `50374213333` завершился в 20:02:05 UTC, Phase 3 `50374214362` — в 20:08:37 UTC, dispatch `50378640944` (создан 20:08:56 UTC) — success в 20:48:40 UTC; на push `b502f752…` (2026-12-18 23:07 UTC) — Audit validation `50407561861` (23:07:43 UTC), Phase 3 `50407562004` (23:12:30 UTC), renderer `50407561899` (23:23:47 UTC), все success; dispatch `50409997806` (создан 23:24:39 UTC) — success в 2026-12-19 00:03:38 UTC |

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
   (на iOS это `Documents` после `IOS_LaunchDialog()`, а `_chdir( GetBaseDirectory() )` в
   `LauncherMain()` ничего не меняет — `GetBaseDirectory()` на iOS пуст), а не в `<bundle>/Frameworks`, куда
   `package-ipa.sh` встраивает frameworks. `l_egl == NULL` оставлял
   `_glGetProcAddress` равным NULL, и GL entry points не разрешались в
   `CreateHiddenGameWindow()` (required entry point → `Error("Could not find
   required OpenGL entry point …")`) до какой-либо потребности в game-каталоге.
   Helper `IOS_OpenFrameworkLibrary()` сначала открывает
   `<APP_LIB_PATH>/Frameworks/<name>`, затем прежний bare name, и печатает оба
   результата через `Msg("DIAG: IOS: dlopen(\"%s\") = %p bundle: %s")`.
   19 regression tests (`test_ios_angle_bundle_load.py`) на pinned `sdlmgr.cpp`:
   13 о трансформации, 6 о фактах корневой причины (рабочий каталог `Documents`,
   пустой `GetBaseDirectory()` и NULL-handle в `dlsym(l_egl, …)`); применён в
   device-сборке run `50315233019` (`sdlmgr.cpp` перекомпилирован,
   `[ 257/2207]`). В Simulator VERIFIED run `50378640944`: оба framework
   загружены `(loaded from the bundle)`.
- `ci/phase3-ios/patch_ios_unattended.py` (только job `simulator-runtime`): при
   заданном `IOS_AUTOSTART_ARGS` ветка в `IOS_LaunchDialog()` пропускает
   `UIAlertView`, `settings.bin` и ожидание run loop, командная строка берётся из
   переменной; `stdout` становится небуферизованным. Без переменной файл ведёт
   себя как раньше. Unattended-старт VERIFIED в Simulator run `50378640944`
   (`IOS_LaunchDialog: unattended start, args="-gl_dump_strings"`). 38 тестов
   (`test_ios_unattended.py`): трансформация, жизненный цикл запуска по pin'у и
   vendored SDL 2.0.17 (`thirdparty` `c5b901ef…`), путь `Error()` →
   stderr/`engine.log` → message box, нефатальный путь без `gameinfo.txt`
   (`FS_ERRORMODE_NONE`) и возврат через `LauncherMain()`, привязка маркеров
   gate к pinned-исходникам. Пропуск message box в `UIKit_ShowMessageBox()`
   vendored SDL при заданном `IOS_AUTOSTART_ARGS` добавлен после commit
   `7afeab08…` — VERIFIED в Simulator run `50409997806`: lifecycle-старт с
   `Error()` на пути launcher'а не остановлен на message box, процесс завершился
   сам.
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
   отчёте причину от kernel и результаты probe. После run `50378640944` gate
   получил два профиля (`--profile content-free|lifecycle`) и этап `exit`:
   обязательные входы — `build_version`, консоль, системный лог, crash reports и
   запись прогона (`run.txt`); lifecycle-скрипт принимает `GAMEINFO_FILE` (fixture
   кладётся в `Documents/hl2/gameinfo.txt`, в `run.txt` пишется `gameinfo_fixture
   installed hl2/gameinfo.txt sha256=… bytes=…`), удаляет `boot_diag.log`,
   `engine.log` и `timestamped.log` перед стартом и копирует `timestamped.log`
   после него. Двухпрогонная схема VERIFIED в CI run `50409997806` (два старта,
   каждый gate PASSED). После run `50409997806` gate получил стадию `order`:
   строгий список имён стадий и событий консоли по профилю (content-free — 13,
   lifecycle — 17, без дедупликации, поиск внутри строки), отчёт хранит
   `expected`, `events` и `first_difference`. 56 тестов
   (`test_check_simulator_runtime.py`) на синтетических логах, включая лог run'а
   `50354278638` и fixture по консолям run'а `50409997806`; 13 поведенческих
   тестов (`test_simulator_runtime_script.py`) прогоняют `simulator_runtime.sh`
   целиком с подменой `xcrun`/`sudo`. Стадия `order` в CI — NOT TESTED до push
   overlay.
- `.github/workflows/ios-milestone1b-renderer.yml`: boolean input `simulator`
   (default false) добавляет job `simulator-runtime` (`needs: renderer-build`,
   `macos-15`, `timeout-minutes: 150`, та же группа `ios-macos-build`): тот же
   pin и последовательность патчей, audits, затем три трансформации, Simulator
   ANGLE asset, `build-deps.sh`/`package-ipa.sh`, lifecycle и gate; artifact
   `ios-milestone1b-simulator-<sha>`. Push-runs job не запускают. После run
   `50378640944` job делает два старта и для каждого вызывает свой gate:
   content-free (как run `50378640944`) и lifecycle (`GAMEINFO_FILE:
   ci/phase3-ios/fixtures/hl2/gameinfo.txt`, `AUTOSTART_ARGS: -gl_dump_strings
   -nomessagebox -nominidumps -profile`, `WAIT_SECONDS: "360"`, evidence
   `build/phase3/sim/runtime-lifecycle`). `test_simulator_runtime_workflow.py`
   (17 тестов, включая YAML-валидацию PyYAML и `bash -n` скрипта) проверяет
   wiring: порядок патчей в обеих job, последовательности шагов обоих стартов,
   их переменные окружения и условие `if: ${{ !cancelled() }}` lifecycle-старта,
   fixture. Два старта в CI — VERIFIED run `50409997806`. Overlay этого
   документа добавляет в workflow стадию `order` (консоль `console.txt` → этапы
   `angle, order, terminal`) — в CI NOT TESTED до push.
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
   call execve() to re-exec` — первая в `BOOT_FAILURES`. На момент commit `7a7a48ee…` локально 133 теста
   `ci/phase3-ios` — OK (skipped=1). В Simulator — **VERIFIED** run `50378640944`
   (dispatch на `93891c6b…`): маркер `re-exec skipped on iOS` напечатан, `boot
   20/20`, процесс дошёл до `LauncherMain()`.
- `ci/phase3-ios/patch_ios_exit_after_launcher.py` (общий для device и Simulator,
   применяется сразу после `patch_ios_skip_reexec.py`): на iOS stub после возврата
   `launchermain()` пишет в `boot_diag.log` строку `launchermain() returned <код>
   -- ending the process` и вызывает `exit( <код> )`; оператор desktop-сборки
   сохранён под `#ifndef IOS`. Причина — run `50378640944`: после `AppSystem
   stage=SHUTDOWN` процесс остался живым, потому что `SDLUIKitDelegate` после
   `SDL_main` не вызывает `exit`. 19 regression tests
   (`test_ios_exit_after_launcher.py`); в Simulator — **VERIFIED** run
   `50409997806` (dispatch на `b502f752…`, content-free-старт): `the process had
   ended before simctl terminate`, gate — `exit PASS the process ended by
   itself: LauncherMain() returned 0 after steamApplication.Run() returned -1`.
   Решение и альтернативы — ADR 0007
   (`docs/ADR/0007-ios-process-ends-with-the-launcher.md`).
- `ci/phase3-ios/patch_ios_fatal_error_markers.py` (общий для device и Simulator,
   сразу после exit-патча): `Sys_Error_Internal()` в `engine/sys_dll.cpp` под
   `#if defined( IOS )` пишет `Sys_Error: <текст>` или `Sys_Exit: <текст>` в
   `boot_diag.log` сразу после reentry-защиты; ветка `SPEW_ERROR` функции
   `LauncherDefaultSpewFunc()` пишет `Error() ends the process: <текст>` перед
   message box. Message box, minidump и `_exit()` не меняются. 20 regression
   tests (`test_ios_fatal_error_markers.py`); в Simulator маркер `Error() ends
   the process: ` — **VERIFIED** run `50409997806` (lifecycle-старт: `Error()
   ends the process: Can't find background image
   'materials/console/background01_widescreen.vtf'`), маркеры `Sys_Error: ` и
   `Sys_Exit: ` — NOT TESTED (обработчик движка в этих стартах не достигнут).
- `ci/phase3-ios/fixtures/hl2/gameinfo.txt` — авторский минимальный файл проекта
   (816 байт, LF, ASCII; SHA-256
   `2b426195bee3dba8e07b41b76c9226850439dc770c8b1a6a4343d5b71f0dd632`):
   `"GameInfo"` → `game`, `FileSystem` → `SearchPaths` → `Game |gameinfo_path|.`;
   без AppID и игровых данных. Движок читает его как `Documents/hl2/gameinfo.txt`
   во втором старте job'а `simulator-runtime`.
- Набор `ci/phase3-ios` на дату среза (`b502f752…`): 207 тестов, 0 failures,
  0 errors, 0 skipped — локально; в CI unit-тесты не запускались. Публикуемый
  поверх среза overlay добавляет Linux-job
  `.github/workflows/ios-phase3-unit-tests.yml` (`run_unit_tests.py`; skip,
  ошибка или пустой discovery — провал); в его итоговом дереве 282 теста
  проходят на Windows и на Linux (WSL), в GitHub Actions — NOT TESTED до push.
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
этого run'а app runtime gate не был начат; device-бандл в реальном процессе
не запускался (запуски Simulator-сборки — раздел D).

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
Схема `@rpath`/install names согласована в статике; в реальном процессе
запускался только Simulator-бандл с той же схемой (run `50378640944`: процесс
загрузил `liblauncher.dylib` и граф AppSystem), device-бандл — нет.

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
является runtime-доказательством загрузки dylib; такое доказательство дал run
`50378640944` (dispatch на `93891c6b…`, через два commit'а после `7afeab08…` без
изменений линковки): процесс дошёл до `LauncherMain()`, `liblauncher.dylib` и
AppSystem-dylib графа загружены, `boot 20/20`.

| Компонент | Pin/version | Источник/license | Build result |
|---|---|---|---|
| SDL2 | 2.0.17, thirdparty SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb` | `nillerusr/source-thirdparty`, `SDL-src/LICENSE.txt` zlib-style license | iPhoneOS and Simulator ARM64 static archives compiled; `lipo` verification and XCFramework creation passed in run `49001400422`; engine `SDL2.framework` built by upstream `build-deps.sh` and embedded into the bundle in run `50276074837` |
| ToGLes | pinned Source SHA `efda7d36c57215bcb0f1e676341e77c448b91a90` | `togles/linuxwin`, `TOGL CODE LICENSE` MIT terms, Valve 2011–2014 notice | 11 units compiled, `build/togles/libtogl.dylib` linked in runs `49007239589`, `50276074837`; runtime VERIFIED в Simulator run `50409997806`: устройство `IDirect3DDevice9` и `GLMContext` созданы за `materials->SetMode()`, вернувшим `true`; кадр не получен, на устройстве — NOT TESTED |
| ANGLE device | `chromium-7151_rev1` | `kivy/angle-builder`, archive LICENSE | asset SHA `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564` совпал; framework metadata и Mach-O load commands проверены на macOS в runs `49007239589`, `50276074837`; frameworks встроены в bundle |
| ANGLE Simulator | тот же tag | тот же upstream release/license | asset SHA `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b` совпал; Simulator-сборка движка с этими frameworks выполнена в runs `50319061312`, `50354278638`, `50378640944`, `50409997806`; в run `50378640944` оба framework загружены из bundle в реальном процессе (`dlopen` — `loaded from the bundle`, `GL_VERSION="OpenGL ES 3.0.0 (ANGLE 2.1.25345 git hash: df9c59dcacff)"`, renderer — ANGLE Metal Renderer на Simulator iOS 26.2); в run `50409997806` — `angle 34/34` в обоих стартах; на физическом устройстве — NOT TESTED |
| game `hl2` server | pinned Source revision | `server_base.vpc` + `server_hl2.vpc`, 553 units | все units скомпилированы; `libserver.dylib` linked в run `50276074837` |
| game `hl2` client | pinned Source revision | `client_base.vpc` + `client_hl2.vpc`, 513 units + `in_touch.cpp` | `libclient.dylib` linked в runs `49007239589`, `50276074837` |
| Material System | pinned Source revision | Source headers/source tree | `libmaterialsystem.dylib` (22 units) linked в run `50276074837`; в run `50378640944` dylib загружена в реальном процессе и `SetShaderAPI()` вернул; в run `50409997806` `Init()` выполнен (`INITIALIZATION complete`) и `SetMode()` вернул `true` — VERIFIED в Simulator, кадр не получен |
| `shaderapidx9` | pinned Source revision | Source tree, `DX_TO_GL_ABSTRACTION` route | `libshaderapidx9.dylib` (15 units) и `libstdshader_dx9.dylib` (104 units) linked в run `50276074837`; в run `50378640944` `libshaderapidx9.dylib` загружена; в run `50409997806` `Init()` shader device manager выполнен (`CMaterialSystem::Init()`), `SetMode()` shader API создал устройство ToGLES и вернул `true` — VERIFIED в Simulator; шейдеры кадров не выполнялись |
| game `cstrike` | pinned Source revision | `server_base.vpc` + `server_cstrike.vpc` + `nav_mesh.vpc` (561 units), `client_base.vpc` + `client_cstrike.vpc` (573 units) | списки воспроизведены реальным `vpc_parser.py` (нет пропущенных и дублей); run `50280717009`: 2228 units скомпилированы, `libclient.dylib` и `libserver.dylib` слинкованы с `-Wl,-undefined,error`, 0 ошибок; runtime not verified |

ANGLE framework Info.plist указывает minimum iOS 16.0 и SDK iOS 17.5; upstream
engine compiler flags и SDL framework объявляют iOS 12.0. Движок грузит ANGLE
через `dlopen` (`appframework/sdlmgr.cpp`), поэтому несовпадение deployment
target не проверяется линковкой и проявится только в runtime. В Simulator
(iOS 26.2) frameworks загружены из bundle в run `50378640944`; на устройствах с
iOS ниже 16 загрузка не проверялась. ANGLE пока не принят как deployable backend:
в Simulator созданы контекст launcher-этапа (run `50378640944`) и устройство
ToGLES за `materials->SetMode()`, вернувшим `true` (run `50409997806`), но кадр
Source не получен, на устройствах не проверялось.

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

В runs `50319061312` и `50354278638` не создавались SDL window, UIKit drawable,
EGL context, graphics device, framebuffer или surface. В run `50378640944`
launcher-этап создал скрытое SDL-окно 1280×720, EGL display, context и window
surface, FBO чтения (`m_readFBO=1`) в `CSDLMgr::CreateHiddenGameWindow()`, три
`SDL_GL_SwapWindow` вернулись. Это не Source Renderer: graphics device (shader
device Material System), Source framebuffer и clear/swap/reinitialize в Material
System не выполнялись — так было до run `50409997806`. В нём (dispatch на
`b502f752…`, lifecycle-старт с собственным `gameinfo.txt`) `Init()` всех систем
внутренней группы выполнен (`AppSystem stage=INITIALIZATION complete`),
`ModInit()` создал игровое окно (`DIAG: CSDLMgr::CreateGameWindow(0x0) entered`),
`materials->SetMode()` вернул `true` — устройство ToGLES создано
(`IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603`;
доказательство по коду pin'а — `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел
7.2); старт остановлен `Error()` в `SetupStartupGraphic()` (`Can't find
background image 'materials/console/background01_widescreen.vtf'`) — первом
требовании Valve-контента. Это по-прежнему не кадр Source Renderer: startup
graphic не нарисован, clear/swap кадра, frame lifecycle и освобождение после
`Main()` не выполнялись. Не интегрированы SDL manager/InputSystem/MaterialSystem в
существующий `EngineHost`.

Pinned upstream launcher source изучен: SDL manager registration precedes
`AddSystems` для engine/inputsystem/materialsystem; launcher получает Material
System и выбирает `shaderapidx9` до его Connect/Init. `SetMode` приводит к shader
device initialization. Порядок ранней инициализации upstream
(`launcher/launcher.cpp`) VERIFIED в Simulator до `PreInit()` (run
`50378640944`): `CSourceAppSystemGroup::Create()` загружает AppSystem-dylib и
вызывает `SetShaderAPI` до необходимости game-контента, `PreInit()` первым
требует `gameinfo.txt`. `Init()` систем — **VERIFIED** run `50409997806`
(`INITIALIZATION complete`); `SetMode` выполнен — `materials->SetMode()` вернул
`true`, устройство ToGLES создано (`IDirect3DDevice9::Create: BackBufWidth: 1311,
BackBufHeight: 603`); старт остановлен `Error()` в `SetupStartupGraphic()` за
созданием устройства.
В `launcher_main/ios/Launchdiag.m` `IOS_LaunchDialog()` ждёт нажатия «Start»; для
автоматического запуска в Simulator это обходится `patch_ios_unattended.py`
(VERIFIED run `50378640944`).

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
run loop (наблюдено в run `50378640944`: после `AppSystem stage=SHUTDOWN`
процесс жил, пока его не завершил `simctl terminate`; с exit-патчем
`patch_ios_exit_after_launcher.py` `launchermain()` сам вызывает `exit()` —
VERIFIED run `50409997806`, ADR 0007). `SDLUIKitDelegate sharedAppDelegate` — это
`[UIApplication sharedApplication].delegate` (`:307–312`), т. е. UIKit video
driver SDL рассчитан именно на путь через `UIApplicationMain`, а не на
отдельный `main()`. `IOS_AUTOSTART_ARGS` переживает re-exec `main()` пинового
stub'а (`execve(argv[0], argv, environ)`, `launcher_main/main.cpp:281`); на iOS
этот вызов исключён патчем `patch_ios_skip_reexec.py` (VERIFIED run
`50378640944`). `BootDiag()` (`launcher_main/main.cpp:233`) и `BootDiag2()`
(`launcher/launcher.cpp:75`, активен под `#if IOS`) пишут в
`Documents/boot_diag.log` (`$HOME/Documents`). `LauncherMain()` вызывает
`_chdir( GetBaseDirectory() )` (`launcher.cpp:1539`), но на iOS `GetBaseDirectory()`
пуст (`GetExecutableName()` вне `WIN32` возвращает `false`, `:277–288`), поэтому
рабочим каталогом остаётся `Documents`, где `PreInit()` открывает `engine.log`
(`launcher.cpp:824`; в run `50378640944` оттуда скопирован `engine.log`,
10915 байт).

Судьба процесса после `Error()` (VERIFIED по исходникам pin'а и vendored SDL):
режим ошибок filesystem по умолчанию — `FS_ERRORMODE_VCONFIG`
(`public/filesystem_init.cpp:53`), но `CSteamApplication::Create()`
(`appframework/posixapp.cpp:107`) ставит `FS_ERRORMODE_NONE` до `PreInit()`,
поэтому при отсутствии `gameinfo.txt` `SetupFileSystemError()` ограничивается
`Warning()` и кодом возврата — `Error()` не вызывается (наблюдено в run
`50378640944`: `Warning`, затем `AppSystem stage=SHUTDOWN`). В ранее
опубликованной версии этого абзаца утверждалось, что launcher режим не меняет:
это верно для `appframework/WinApp.cpp`, но не для POSIX-пути. Пути, которые
действительно вызывают `Error()` launcher'а (например, `Error("Could not find
required OpenGL entry point …")` в `CreateHiddenGameWindow()`), идут так:
`Error()` (`tier0/dbg.cpp:657–663`) передаёт текст debug logger'у (`engine.log`,
`:453`) и spew-функции launcher'а: `LauncherDefaultSpewFunc` пишет его в stderr
(`launcher/launcher.cpp:197`), затем вызывает `::MessageBox(NULL, pMsg, "Error!",
…)` (`:227`) и только после него — `_exit(1)` (`:229`); `Sys_Error()` и
`Sys_Exit()` движка заканчиваются `_exit(100)`. `MessageBox()` — это
`SDL_ShowSimpleMessageBox(…, GetAssertDialogParent())` (`:959–965`; `USE_SDL`
включён: `--use-sdl` по умолчанию равен 1 на не-Windows, root `wscript:319`,
сбрасывается только `--dedicated`; в `liblauncher.dylib` есть импорт
`_SDL_ShowSimpleMessageBox`). SDL UIKit показывает `UIAlertController` и держит
главный поток во вложенном run loop до нажатия кнопки
(`SDL_uikitmessagebox.m:39–53, 114–115`), которого в unattended Simulator нет.
Поэтому вердикт строится по маркерам, а не по exit code, а lifecycle-скрипт
завершает процесс сам (`simctl terminate`) только если тот не завершился сам.
Чтобы unattended-старт доходил до `_exit()` на этих путях, после run
`50378640944` добавлены пропуск message box в `UIKit_ShowMessageBox()`
(`patch_ios_unattended.py`), `-nomessagebox` lifecycle-старта и маркеры
fatal-путей в `boot_diag.log` (`patch_ios_fatal_error_markers.py`); в Simulator
все три — **VERIFIED** run `50409997806` (lifecycle-старт: `wait ended after
15s: the process ended`, маркер `Error() ends the process: Can't find
background image …` в `boot_diag.log`, crash report'ов нет; unattended-старт с
аргументами `-gl_dump_strings -nomessagebox -nominidumps -profile`).

Simulator runtime gate (M1B-C) — четыре прогона; полный разбор — в
`docs/MILESTONE_1B_RENDERER_BRINGUP.md` (разделы о run'ах `50319061312`,
`50354278638`, `50378640944` и `50409997806`):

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
   (`ci/phase3-ios/patch_ios_skip_reexec.py`, commit `7a7a48ee…`) — **VERIFIED**
   следующим прогоном.
- Dispatch `50378640944` (`game=hl2`, `simulator=true`, `93891c6b…`, autostart
   `-gl_dump_strings`, создан 20:08:56 UTC, завершён 20:48:40 UTC, success):
   `bundle PASS platform IOSSIMULATOR minos 14.0 sdk 18.5`, `boot PASS 20/20`,
   `angle PASS 34/34`, `stability PASS crash reports: 0`; `terminal PASS` по
   наблюдённому случаю «Setup file 'gameinfo.txt' doesn't exist in subdirectory
   'hl2'.» → «Check your -game parameter or VCONFIG setting.». Процесс дошёл до
   `LauncherMain()`: `liblauncher.dylib` и граф AppSystem (`engine`,
   `inputsystem`, `materialsystem`, `datacache`, `studiorender`, `vphysics`,
   `video_services`, `vguimatsurface`, `vgui2`, `filesystem_stdio`,
   `shaderapidx9`) загружены, `SetShaderAPI` вернул, оба ANGLE framework —
   `(loaded from the bundle)`, скрытое SDL-окно 1280×720, EGL display/context/
   window surface, `GL_RENDERER="ANGLE (Apple, ANGLE Metal Renderer: Apple iOS
   simulator GPU, Version 26.2 (Build 23C54))"`, `GL_VERSION="OpenGL ES 3.0.0
   (ANGLE 2.1.25345 git hash: df9c59dcacff)"`, три `SDL_GL_SwapWindow` вернулись.
   Далее `AppSystem stage=CONNECTION complete` → `PREINITIALIZATION` →
   `Warning` о `gameinfo.txt` → `stage=SHUTDOWN`. Это SDL/EGL/ANGLE
   launcher-этапа (`CSDLMgr`), не Source Renderer. Процесс после возврата
   `LauncherMain()` остался живым: `wait ended after 160s`, `the process was
   still running: terminating it`; скопированы `boot_diag.log` (1320 байт) и
   `engine.log` (10915 байт), crash reports — 0.

Первые два прогона не дошли до `LauncherMain()`: SDL window, UIKit drawable, EGL
context, graphics device и AppSystem graph движка в runtime не создавались.
Dispatch `50409997806` (`game=hl2`, `simulator=true`, `b502f752…`, создан
2026-12-18 23:24:39 UTC, завершён 2026-12-19 00:03:38 UTC, success; job
`simulator-runtime` `155540578217`, 13 шагов из 13): два старта, каждый gate —
PASSED. Content-free (autostart `-gl_dump_strings`): `boot 20/20`,
`angle 34/34`, `terminal PASS`, `exit PASS the process ended by itself:
LauncherMain() returned 0 after steamApplication.Run() returned -1`,
`stability PASS` — процесс больше не остаётся живым после отказа `PreInit()`.
Lifecycle (fixture `hl2/gameinfo.txt`, autostart `-gl_dump_strings -nomessagebox
-nominidumps -profile`): `boot 20/20`, `angle 34/34`, `gameinfo PASS filesystem
BaseDir: …/Documents`, `exit PASS … Error() ends the process: Can't find
background image 'materials/console/background01_widescreen.vtf'`,
`stability PASS`. В консоли lifecycle-старта за `AppSystem
stage=INITIALIZATION complete` идут `DIAG: CSDLMgr::CreateGameWindow(0x0)
entered`, `IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603,
D3DFMT: 3, BackBufCount: 1`, `GL sampler object usage: DISABLED`, три строки
`CTexture::LoadTextureBitsFromFile couldn't find …` и текст `Error()`. Строка
устройства печатается на входе `IDirect3DDevice9::Create()`; результат доказывает
текст `Error()`: его печатает только `SetupStartupGraphic()`, куда приходят лишь
после `materials->SetMode()`, вернувшего `true` (доказательство по коду pin'а —
`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 7.2). Это первый факт создания
графического устройства за D3D-абстракцией ToGLES, но не кадр Source Renderer:
startup graphic не нарисован, clear/swap и frame lifecycle не выполнялись ни в
одном прогоне. Проверка на физическом устройстве — BLOCKED (signing/provisioning
недоступны).

## E. First Source Render

**Кадр не получен.** Simulator screenshot и runtime logs gate M1B-C собраны в
четырёх прогох (`50319061312`, `50354278638`, `50378640944`, `50409997806`). В
run `50378640944` есть graphics API strings и EGL-маркеры launcher-этапа
(`CSDLMgr`), но нет Source render-operation markers: старт остановлен на
отсутствии `gameinfo.txt` — Material System `Init()`/`SetMode`, shader device и
первый кадр Source Renderer не выполнялись. В run `50409997806` (lifecycle-старт)
Material System `Init()` и `SetMode` выполнены и устройство ToGLES создано, но
первый кадр Source Renderer не получен: старт остановлен `Error()` в
`SetupStartupGraphic()` на отсутствии Valve-контента, draw/present-операции кадра
не выполнялись. Последний успешный Phase 3 Simulator lifecycle не является
renderer proof и не засчитывается как M1B-C/D/E.

## F–H. Git, CI и ограничения

- Remote tip `main` — `b502f7522c7a05735cba4ad46aafabc42d372fe38c78907a18490b5b962cfb58`
  (2026-12-18 23:07:24 UTC, «Record Simulator run 50378640944 and the Milestone 2
  audit», 6 файлов: только документы). Его parent
  `300dbd068ef9fea215574aa7fbb88636051a4953dc92bec78344a92d24cd2605`
  (23:07:15 UTC, «Start the Simulator build twice and keep the reason of a fatal
  start», 13 файлов: второй старт с fixture `gameinfo.txt` и профиль `lifecycle`
  в workflow и `simulator_runtime.sh`, пропуск message box, маркеры fatal-путей
  и их тесты), его parent
  `e6e360596b6b770eb399c5405e151edb6da135f98bff8695497d28a3c31c6e68`
  (23:06:59 UTC, «End the iOS process with the return value of LauncherMain()»,
  2 файла: exit-патч и его тесты), его parent
  `93891c6b0dc56307363a6d1955e9db711402cab94ed082467ad86ce48a5d7ab7`
  (2026-12-18 19:42:34 UTC, «Record the Simulator runs 50319061312 and 50354278638
  in the milestone documents»). Его parent
  `7a7a48ee8c2bd2c6aaa94ba3eaf70338dacef6a6377d2a61b606a7c29337b5af`
  («Keep the iOS launcher stub in its own process: no re-exec on iOS»), его parent
  `b2b29a3dd4e66984d25583855440ec8153261d04f5b70182d1aa5db664747639`
  («Correct the working directory facts of the ANGLE bundle load and pin them by
  tests»), его parent
  `7afeab0807ce3818331a73a9230ed35f659af174b0a0c4455e0439b4db0aaad7`
  (17:52:31 UTC, «Sign the Simulator bundle without entitlements and judge a kill
  at exec»). Его parent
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
- Runs для SHA `93891c6b…` (push, созданы 19:42:39 UTC, все success): Audit
  validation `50374214195` (завершён 19:42:51 UTC), renderer `50374213333`
  (`hl2`, 19:42:39–20:02:05 UTC, job `simulator-runtime` skipped), Phase 3
  `50374214362` (19:42:39–20:08:37 UTC). Dispatch `50378640944` (`game=hl2`,
  `simulator=true`, создан 20:08:56 UTC, завершён 20:48:40 UTC) — success по
  вердикту gate (раздел D).
- Runs для SHA `b502f752…` (push, созданы 23:07 UTC, все success): Audit validation
  `50407561861` (завершён 23:07:43 UTC), Phase 3 `50407562004` (23:07:28–23:12:30
  UTC), renderer `50407561899` (`hl2`, завершён 23:23:47 UTC, job
  `simulator-runtime` skipped). Dispatch `50409997806` (`game=hl2`,
  `simulator=true`, создан 23:24:39 UTC, завершён 2026-12-19 00:03:38 UTC; job
  `renderer-build` `155533738130`, job `simulator-runtime` `155540578217`, 13
  шагов из 13) — success по вердикту gate в обоих стартах (раздел D). Артефакт
  job'а `simulator-runtime` (≈30 МБ) скачать не удалось (`gh run download` —
  сетевой таймаут): консоль известна последними 60 строками каждого старта,
  стадии — по `engine.log` и `timestamped.log`.
- Этот документ публикуется следующим overlay поверх `b502f752…` вместе с тремя
  изменениями CI: Linux-job unit-тестов `.github/workflows/ios-phase3-unit-tests.yml`
  (без concurrency-группы, `run_unit_tests.py`), session gate
  `ci/phase3-ios/check_phase3_sessions.py` в Phase 3 workflow и стадия `order`
  gate `check_simulator_runtime.py` (строгий порядок стадий и событий консоли).
  Их выполнение в CI — NOT TESTED до push этого overlay: run'ы будут на SHA
  overlay.
- Push триггерит и Phase 3, и renderer workflows (`ci/phase3-ios/**` входит в
  push-пути обоих; docs остаются только в push-путях Phase 3); overlay этого
  документа добавляет третий, Linux-job unit-тестов. При `697028a5` три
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
   при exec (`7afeab08…`) и re-exec `main()` (`7a7a48ee…`; VERIFIED run
   `50378640944`): загрузка `liblauncher.dylib`, AppSystem graph и
   `SetShaderAPI` до требования `gameinfo.txt` подтверждены (`boot 20/20`).
   Жизненный цикл после `LauncherMain()` — завершение процесса (exit-патч),
   маркеры fatal-путей и второй старт с fixture `gameinfo.txt` и gate `--profile
   lifecycle` — реализованы и проверены в Simulator run `50409997806` (раздел
   D): оба старта доходят до своего конца и завершают процесс сами. Осталось:
   стадия `order` gate (строгий порядок стадий и событий консоли) — в CI NOT
   TESTED до push overlay; `MainLoop()`, освобождение после `Main()`,
   pause/resume и запуск на устройстве — M2-G3/G4/G5, BLOCKED без игровых
   данных пользователя и signing. План, gates M2-G0…G5 и
   статусы — в `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`. Dispatch отправлять,
   только когда в группе `ios-macos-build` нет ожидающих Phase 3/device-прогонов.
3. Выполнено: Phase 3 regression повторён на `93891c6b…` (push-run
   `50374214362`, success) — включая фикс re-exec; на самом `7afeab08…` — NOT
   TESTED (`50365538059` не получил runner).
4. ANGLE Mach-O/platform/deployment compatibility: в Simulator iOS 26.2 оба
   framework загружены из bundle, EGL context и GL strings получены (run
   `50378640944`). Minimum OS framework — 16.0, bundle движка — 14.0, compiler
   flags движка и SDL framework — 12.0: устройства с iOS ниже 16.0 не
   проверялись.
5. Интегрировать Source graphics AppSystems и Material System по upstream
   order: первый шаг — lifecycle-старт с `gameinfo.txt` — выполнен (run
   `50409997806`: `Init()` систем, игровое окно, устройство ToGLES за
   `materials->SetMode()`). Следующее требование upstream — материалы заставки
   (`materials/console/background01_widescreen.vtf`), то есть игровые данные
   пользователя; только после реальных Source draw/present operations проверять
   E1–E3.

VPK/BSP/game-data integration не начиналась.
