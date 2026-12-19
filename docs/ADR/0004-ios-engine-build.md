# ADR 0004: Incremental real Source Engine compilation for iOS ARM64

- **Status:** Accepted and VERIFIED for the first real Source component gate
- **Date:** 2026-12-12
- **Decision owners:** CS:S iOS project

## Context

The previous workflow compiled an artificial `engine_proof.cpp`. That verified
the Apple toolchain shape only and did not satisfy the Phase 1 requirement for a
real Source Engine component. The selected primary repository already contains
Waf/iOS configuration, Source tier libraries, SDL integration and ANGLE
packaging, but the full engine has not yet been proven on the project runner.

## Decision

1. Fetch the exact primary revision
   `efda7d36c57215bcb0f1e676341e77c448b91a90` during GitHub Actions.
2. Start with the independently compilable real translation unit
   `tier1/checksum_crc.cpp` and its existing public Source headers.
3. Compile it with Apple Clang for `arm64-apple-ios`, archive the resulting
   object into `libsource-tier1-checksum.a`, and verify Mach-O metadata.
4. Keep the build incremental: tier0, remaining tier1, filesystem, renderer,
   engine core, client and CStrike are separate subsequent gates.
5. Do not replace the real Source file with a local stub and do not call the
   archive an engine runtime.
6. Keep SDL/ANGLE/framework packaging separate from the first source-level
   compile so the first failure identifies a concrete Source or toolchain issue.

## Consequences

- The first Phase 1 artifact is meaningful Source code, while still being small
  enough to diagnose on a hosted macOS runner.
- Direct compilation bypasses Waf only for this diagnostic translation unit;
  upstream Waf remains the integration path for the complete engine.
- A successful archive proves one real tier component, not the complete engine,
  iOS app, map load or device launch.
- The workflow has no Apple Developer signing requirement at this stage.
- Run `48972268983` verified the first gate: real Source input, Apple Clang,
  iOS SDK 18.5, Mach-O arm64 object, static archive and `ios-arm64`
  `XCFramework`.

## Exit criteria for the next gate

- Completed workflow with compiler logs and artifact;
- `file`, `otool`, `lipo`, `nm` and SHA-256 evidence;
- documented first compiler failure and fix, if applicable;
- then add a real tier0 dependency/build target rather than expanding directly
  to the complete game.

## Дополнение 2026-12-18: game target и диагностика полной линковки

Renderer Link Gate (M1B-B) собирает полный upstream граф через
`scripts/ios/package-ipa.sh` (`./waf configure --ios --togles --angle
--build-games=$GAME`). Факты, установленные по pinned tree и логам:

- Upstream `.github/workflows/ios-build.yml` предлагает только `portal` и
  `portal2`; `hl2` (в run `50276074837` собран полностью) и
  `cstrike` в iOS конфигурации upstream не собираются. VScript (`g_pScriptVM`,
  `CBaseEntity::GetScriptDesc()`) — Portal back-port в shared server-коде, его
  исходники в дереве отсутствуют.
- Run `49007239589`: 1834 translation units, 30 целей слинкованы (включая
  `libengine.dylib`, `libtogl.dylib`, `libclient.dylib`), `libserver.dylib` —
  2 undefined VScript symbols, 342 задачи из 2207 не выполнялись.
- Run `50276074837` (push, `hl2`, commit `c6da05a3…`): 2207/2207 задач, 47 целей
  слинкованы с `-Wl,-undefined,error`, 26 файлов установлены в bundle, ad-hoc
  подпись проверена, упакован `game-SourceEngine-hl2.ipa`.
- Run `50280717009` (`workflow_dispatch`, `cstrike`, тот же commit): 2275/2275
  задач, те же 47 целей, 0 ошибок, 26 файлов, `game-SourceEngine-cstrike.ipa`.
  Gate пройден: линкуются оба target'а (2026-12-18).
- Run `50286426404` (push, `hl2`, commit `bad256048c…`) — первый run с
  расширенным шагом `Inspect`: `[2207/2207]`, 29 бинарников `arm64`/platform
  `IOS` (`hl2_launcher`, `SDL2`, 25 dylib с `minos 12.0 sdk 18.5`; `libEGL`,
  `libGLESv2` с `minos 16.0 sdk 17.5`), install names `@rpath/<name>.dylib`,
  rpath `@loader_path`, ad-hoc подпись валидна. Дефект `game=unknown` в
  `reports/engine-bundle.txt` исправлен в commit `64bd169d…`.
- Run `50315233019` (push, `hl2`, commit `64bd169d…`): патч загрузки ANGLE
  применён, `appframework/sdlmgr.cpp` перекомпилирован (`[ 257/2207]`),
  `[2207/2207]`, `'build' finished successfully (11m46.716s)`, в отчёте
  `game=hl2`. В `liblauncher.dylib` есть импорт `_SDL_ShowSimpleMessageBox`,
  то есть `USE_SDL` в iOS-сборке определён (VERIFIED по artifact).

Решение:

1. Non-Portal target строятся без VScript VM: Portal-специфичный код
   компилируется только под `PORTAL2` (`ci/phase3-ios/patch_non_portal_vscript.py`,
   `patch_vscript_guard.py`, `patch_point_template_portal_apis.py`). Фиктивные
   определения `g_pScriptVM`/`GetScriptDesc` и NULL-подмена VM не допускаются.
2. `push` собирает `hl2` — upstream default и сравнимый baseline;
   `workflow_dispatch` с `game: cstrike` собирает target проекта на том же
   commit. Gate считается пройденным, когда линкуются оба target.
3. `./waf build --keep` (`patch_waf_continue_on_error.py`): waf выполняет все
   задачи, не зависящие от упавших, печатает все ошибки и остаётся с non-zero
   exit, поэтому один macOS run заменяет несколько итераций «по одной ошибке».
4. Общая `concurrency` group `ios-macos-build` в renderer и Phase 3 workflows
   сериализует тяжёлые macOS jobs: один push триггерит оба, при `697028a5` они
   выполнялись одновременно. Docs-изменения не триггерят renderer-сборку.

5. ANGLE frameworks грузятся из bundle. `CSDLMgr::Init()` вызывает
   `dlopen("libEGL.framework/libEGL")` — путь со слэшем, который dyld resolve'ит
   относительно рабочего каталога (при старте он меняется дважды: resource path
   bundle, затем `Documents`; `_chdir( GetBaseDirectory() )` в `LauncherMain()`
   ничего не меняет, потому что `GetBaseDirectory()` на iOS пуст — исправлено
   2026-12-19, ранее здесь назывался третий каталог), а frameworks лежат только в
   `<bundle>/Frameworks/`. `ci/phase3-ios/patch_ios_angle_bundle_load.py` добавляет
   helper `IOS_OpenFrameworkLibrary()`: сначала `<APP_LIB_PATH>/Frameworks/<name>`,
   затем bare name; результат каждого `dlopen` печатается как `DIAG: IOS: dlopen(...)`.
   Диалоговый путь устройства патч не меняет. В Simulator helper проверен прогоном
   `50378640944`: оба framework загружены `(loaded from the bundle)`.
6. Simulator runtime gate (M1B-C) — opt-in job `simulator-runtime` в существующем
   renderer workflow (`workflow_dispatch` с input `simulator`), на свежем дереве
   upstream: та же последовательность патчей и audits, Simulator-сборка ANGLE и
   SDL, retargeted `build-deps.sh` и `package-ipa.sh`. Push-runs job пропускают,
   новый workflow не создаётся, группа `ios-macos-build` остаётся общей.
7. Unattended-запуск: при заданном `IOS_AUTOSTART_ARGS` патч
   `patch_ios_unattended.py` обходит `UIAlertView` в `IOS_LaunchDialog()`; без
   переменной диалоговый путь не меняется. Lifecycle
   (`ci/phase3-ios/simulator_runtime.sh`) только собирает доказательства и всегда
   завершается с кодом 0; вердикт выносит `check_simulator_runtime.py` по
   stderr-маркерам, а не по exit code. Причина: `Error()` в iOS-сборке через
   `LauncherDefaultSpewFunc` пишет текст в stderr и `engine.log`, затем показывает
   `UIAlertController` (`SDL_ShowSimpleMessageBox`) и держит главный поток во
   вложенном run loop до нажатия кнопки, которого в unattended Simulator нет.
8. Simulator bundle подписывается без entitlements (дополнение 2026-12-19). Run
   `50319061312` показал
   kill при exec (`SIGKILL (Code Signature Invalid)`, `CODESIGNING` /
   `Taskgated Invalid Signature`) для Simulator-IPA, подписанного ad-hoc с
   entitlement `get-task-allow`. Probe трёх ad-hoc форм подписи в run
   `50354278638` изолировал причину: `linker` и `codesign` без entitlements
   стартуют, та же подпись с `get-task-allow` убивается при exec. Поэтому
   `patch_ios_simulator.py` убирает `--entitlements` из двух проходов
   `package-ipa.sh` только для Simulator-сборки; `codesign --verify` и подпись
   dylib/frameworks не меняются, device-сборка не меняется.
9. На iOS stub не делает re-exec (дополнение 2026-12-19).
   `launcher_main/main.cpp` завершает обновление
   окружения вызовом `execve(argv[0], argv, environ)` ради `LD_LIBRARY_PATH`
   desktop-динамического линковщика. На iOS вызов не нужен (`liblauncher.dylib`
   грузится по абсолютному пути, зависимости разрешаются через `@loader_path` и
   `@executable_path/Frameworks`) и на Simulator фатален: `main()` stub'а — это
   `SDL_main` UIKit-приложения, FrontBoard не знает второй образ процесса
   (`RBSAssertionErrorDomain Code=2 "Specified target process <pid> does not
   exist"`), handshake сцены обрывается каждые 100 мс, `SDL_main` повторно не
   вызывается (run `50354278638`). `ci/phase3-ios/patch_ios_skip_reexec.py`
   сохраняет операторы desktop-сборки под `#ifndef IOS` и пишет на iOS маркер
   `re-exec skipped on iOS`; применяется в device- и Simulator-цепочках
   renderer workflow. Исправление проверено тестами локально; на дату дополнения
   в Simulator — NOT TESTED. Проверено прогоном 2026-12-18: run `50378640944`
   (commit `93891c6b…`) — маркер `re-exec skipped on iOS` напечатан, `boot 20/20`.

Последствия: успешная линковка отдельных библиотек (включая `libclient.dylib`)
не считается доказательством готовности движка или игры; критерием остаются
полная линковка `hl2` и `cstrike` без unresolved symbols (пройдена), затем —
runtime gates M1B-C/D/E. Link gate и упаковка engine-only IPA — это build
artifact; runtime-доказательством считается только прогон в Simulator с логами,
screenshot и вердиктом `check_simulator_runtime.py`. Game-контент в CI не
используется, поэтому в gate достижимы загрузка dylib/AppSystem graph,
`SetShaderAPI`, SDL window и EGL context, а с fixture `gameinfo.txt` — `Init()`
систем, игровое окно и shader device; `present` в Material System и игра без
контента недостижимы. Runtime gate M1B-C запускался в Simulator четырежды: runs
`50319061312` и `50354278638` — не пройден (kill при exec, re-exec `main()`);
run `50378640944` — пройден для launcher-этапа (загрузка dylib и AppSystem graph,
`SetShaderAPI`, скрытое SDL window, EGL context, ANGLE из bundle); run
`50409997806` — пройден в обоих стартах job'а: в lifecycle-старте созданы игровое
окно и устройство ToGLES за `materials->SetMode()`, вернувшим `true`, старт
остановлен `Error()` на отсутствии материалов заставки. Результаты прогонов и текущий
статус каждого gate — в `docs/MILESTONE_1B_RENDERER_BRINGUP.md` (раздел «Статусы
gates»). Завершение процесса после `LauncherMain()`, маркеры fatal-путей и
unattended message box — ADR 0007 (`docs/ADR/0007-ios-process-ends-with-the-launcher.md`).
