# Phase 3: Engine Core bootstrap boundary

Дата начала: **2026-12-12**

Текущий статус: **VERIFIED (selected bootstrap boundary and Simulator smoke test)** —
доказательства: run `48989373764` (source SHA `e7588ba3…`), повторён в run
`50407562004` (push на `b502f752…`).
Роль: отчёт о прогоне — фиксирует run `48989373764`; текущие статусы проекта — в
`docs/MILESTONE_2_ENGINE_LIFECYCLE.md` и `docs/MILESTONE_1B_FINAL_RESULTS.md`.

## Цель

Phase 3 расширяет подтверждённую Phase 2 ARM64 compile/archive/link boundary до
реальных upstream-компонентов Source Engine, которые формируют первый runtime
bootstrap:

```text
UIKit host -> Objective-C++ EngineHost -> CAppSystemGroup::Startup()
  -> Create -> ConnectSystems -> PreInit -> InitSystems
  -> controlled Shutdown()
```

Используется pinned upstream:
`efda7d36c57215bcb0f1e676341e77c448b91a90`.

## Реализованный source boundary

`ci/phase3-ios/build_engine_core.sh` компилирует реальные translation units,
выбранные по upstream `wscript` и исходным dependency edges:

| Component | Реальные units | Статус до remote build |
|---|---:|---|
| `appframework` | 3 | **VERIFIED** — run `48989373764` |
| `filesystem_stdio` | 10 | **VERIFIED** — run `48989373764` |
| `vpklib` | 2 | **VERIFIED** — run `48989373764` |
| `tier2` | 2 | **VERIFIED** — run `48989373764` |
| Phase 2 `tier1` | 48 | **VERIFIED** по Phase 2 evidence |
| Phase 2 `tier0` | 14 | **VERIFIED** по Phase 2 evidence |
| Phase 2 `vstdlib` | 3 | **VERIFIED** по Phase 2 evidence |

Список не заменяет отсутствующие units заглушками. На дату отчёта renderer,
audio, input, полный `engine/`, client/server и game modules оставались
следующими gates. К 2026-12-19 полный `engine/`, `materialsystem`,
`shaderapidx9`, ToGLES (`togl`), `inputsystem`, `studiorender`, `vphysics`,
`soundemittersystem`, `datacache`, client и server (`hl2`, `cstrike`) собраны и
слинкованы — VERIFIED (runs `50276074837`, `50280717009`), граф AppSystem движка
загружен в реальном процессе Simulator (run `50378640944`); в статическую границу
Phase 3 они по-прежнему не входят, их runtime-статусы — в
`docs/MILESTONE_1B_FINAL_RESULTS.md`.

## Реальный lifecycle boundary

`ci/phase3-ios/engine_core_bootstrap_probe.cpp` и `EngineHost.cpp` используют
штатные upstream interfaces:

- `CAppSystemGroup::Startup()` и `CAppSystemGroup::Shutdown()`;
- `VStdLib_GetICVarFactory()` и `CVAR_INTERFACE_VERSION`;
- `IFileSystem` и `FILESYSTEM_INTERFACE_VERSION`;
- `FileSystem_SetBasePaths()`;
- `IFileSystem::AddSearchPath()` и `PrintSearchPaths()`.

Статическая интеграция не загружает DLL из GameData. Путь GameData передаётся
через sandbox host и используется как Source search path. `EngineHost` не
пропускает C++ exceptions через Objective-C++/C ABI boundary и возвращает
ошибку через `CSSEngineHostLastError()`.

`ci/phase3-ios/apply_phase3_patches.py` добавляет только диагностические
`Msg()`/`os_log` calls в штатные `CAppSystemGroup` stage transitions. Поэтому remote log
может отдельно подтвердить `CREATION`, `CONNECTION`,
`PREINITIALIZATION`, `INITIALIZATION` и `SHUTDOWN`; source behavior и порядок
вызовов остаются upstream.

## Host application

Добавлен минимальный UIKit target:

- `ios/CSSourceIOS.xcodeproj`;
- `ios/CSSourceIOS/AppDelegate.mm`;
- `ios/CSSourceIOS/main.mm`;
- `ios/CSSourceIOS/Info.plist`.

Lifecycle host создаёт `Application Support/GameData/CounterStrikeSource`,
запускает bootstrap при `applicationDidBecomeActive:` и выполняет controlled
shutdown при `applicationWillResignActive:`. Для повторяемого CI smoke test
аргумент `--cssource-bootstrap-smoke-test` вызывает тот же `CSSEngineHostStop()`
после успешного bootstrap; Simulator gate устанавливает, запускает, штатно
останавливает и повторно запускает приложение.

С commit `0f2b9a9c…` обе сессии судит `ci/phase3-ios/check_phase3_sessions.py`:
две сессии, в каждой 11 маркеров цепочки по порядку за одним процессом. В GitHub
Actions — VERIFIED: run `50431097660` (push на `b10aa71e…`, job `155609630460`,
шаг `Run UIKit and Source bootstrap in iOS Simulator`, success, 2026-12-19
02:36:37–02:44:02 UTC); вызов gate безусловен и идёт под `set -euxo pipefail`,
отчёт `session-gate.json` из этой сети не читался.

## CI evidence gates

`.github/workflows/ios-phase3-bootstrap.yml` разделяет следующие проверки:

1. `COMPILE VERIFIED` — каждый Phase 3 unit имеет отдельный log и запись в
   `compile-summary.tsv`;
2. `ARCHIVE VERIFIED` — создаются четыре реальные static archives;
3. `LINK VERIFIED` — `engine-core-bootstrap-probe` линкуется с Phase 2 и Phase 3
   archives и проверяется через `file`, `otool`, `nm -u`, SHA-256;
4. `APP BUILD VERIFIED` — `xcodebuild` создаёт unsigned arm64 iOS `.app`;
5. `SIMULATOR RUNTIME VERIFIED` — **VERIFIED**, run `48989373764`;
6. `PHYSICAL DEVICE VERIFIED` — **BLOCKED**, поскольку signing/provisioning и
   подключённый iPhone не доступны в текущей среде.
7. `UNIT TESTS VERIFIED` — unit-тесты `ci/phase3-ios` выполняются отдельным
   Linux-job `.github/workflows/ios-phase3-unit-tests.yml` (`run_unit_tests.py`,
   без concurrency-группы): 282 теста, 0 skipped; в GitHub Actions run
   `50431097690` (job `155604503207`) — success.

### Зафиксированное remote evidence

- Workflow run: [48989373764](https://github.com/GeORgick777/cssource-ios/actions/runs/48989373764),
  conclusion **success**, source SHA `e7588ba371f3c5e6ead893d5927c0b710179774438effb3ce3bc20e000492f9c`.
- Artifact ID `16622554600`, имя
  `ios-phase3-bootstrap-e7588ba371f3c5e6ead893d5927c0b710179774438effb3ce3bc20e000492f9c`.
- macOS ARM64 runner: macOS 15.8.3, Xcode 16.4, iPhoneOS SDK 18.5.
- Compile summary: 17/17 Phase 3 translation units VERIFIED; реальные Phase 2/3
  archives созданы и прошли object architecture verification.
- Static bootstrap probe SHA-256:
  `6d2b9c68a75f5ee45e8ef44ee8d954a2a4e920c85acc7d864f84c5262021ec5d`.
- Unsigned iPhoneOS app executable SHA-256:
  `17de8df0b464fc105ad8708ac4327d7fc8d3a8fe46b0628c8b9c12d76e89dd25`.
- Unsigned Simulator app executable SHA-256:
  `44a987942bd7be66f2fa69fb72e9cd7d86da3008b1037e5f50d669fc9c3bffb9`.
- Simulator: iPhone 16e, iOS 26.2 (`com.apple.CoreSimulator.SimRuntime.iOS-26-2`).
  Install/launch/two smoke-test sessions/clean Source shutdown succeeded.
- Unified logs contain all required markers in lifecycle order on each session:
  `IOS_HOST_STARTED`, `ENGINE_HOST_CREATED`, `SOURCE_BOOTSTRAP_BEGIN`,
  `SOURCE_APPSYSTEM_CREATE_OK`, `SOURCE_SYSTEMS_CONNECTED`, `SOURCE_PREINIT_OK`,
  `SOURCE_INITSYSTEMS_OK`, `SOURCE_BOOTSTRAP_COMPLETE`,
  `SOURCE_SHUTDOWN_COMPLETE`.
- Это девять маркеров прежнего gate (наличие, без порядка). Нынешний gate
  требует 11 маркеров в каждой из двух сессий по порядку — добавлены
  `SOURCE_BOOTSTRAP_HOST_RETURNED_OK` и `SOURCE_SHUTDOWN_HOST_RETURNED`
  (`ci/phase3-ios/check_phase3_sessions.py`).
- Это подтверждает только выбранную статически связанную AppSystem/filesystem
  boundary и UIKit Simulator lifecycle; полный `engine/`, renderer, game modules,
  карта и gameplay остаются вне результата.

## Известные ограничения

- `tier2/tier2.cpp` архивируется как реальный upstream unit, но не force-load’ится
  в bootstrap probe: это агрегатор material/input/network interfaces.
- На дату отчёта `engine/` не компилировался целиком: upstream manifest требует
  materialsystem, inputsystem, studiorender, vphysics, sound и другие компоненты.
  К 2026-12-19 `engine/` целиком компилируется и слинкован в `libengine.dylib`
  вместе с ними — VERIFIED (runs `50276074837`, `50280717009`;
  `docs/MILESTONE_1B_FINAL_RESULTS.md`); в bootstrap probe Phase 3 эти units
  по-прежнему не входят.
- GameData не включается в Git, IPA или CI artifact как игровой контент.
- UIKit app target пока unsigned. Simulator runtime проверен; запуск на
  физическом iPhone не заявляется.
- Граница Phase 3 — не lifecycle движка: `Main()` у `EngineHost` пустой,
  `eng->Frame()` не вызывается; модель `applicationWillResignActive:` →
  `CSSEngineHostStop()` для приложения движка непригодна, его lifecycle идёт через
  SDL; освобождение после `Main()` и pause/resume движка — NOT TESTED
  (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, разделы 3 и 6).
- Хост Phase 3 оставляет процесс живым по замыслу; приложение движка устроено
  иначе — процесс завершается вместе с launcher'ом
  (`docs/ADR/0007-ios-process-ends-with-the-launcher.md`, VERIFIED в Simulator
  run `50409997806`).
