# Phase 3: Engine Core bootstrap boundary

Дата начала: **2026-12-12**  
Текущий статус: **IMPLEMENTED / REMOTE CI REQUIRED**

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
| `appframework` | 3 | **BUILDABLE / REMOTE CI REQUIRED** |
| `filesystem_stdio` | 10 | **BUILDABLE / REMOTE CI REQUIRED** |
| `vpklib` | 2 | **BUILDABLE / REMOTE CI REQUIRED** |
| `tier2` | 2 | **BUILDABLE / REMOTE CI REQUIRED** |
| Phase 2 `tier1` | 48 | **VERIFIED** по Phase 2 evidence |
| Phase 2 `tier0` | 14 | **VERIFIED** по Phase 2 evidence |
| Phase 2 `vstdlib` | 3 | **VERIFIED** по Phase 2 evidence |

Список не заменяет отсутствующие units заглушками. Renderer, audio, input,
полный `engine/`, client/server и game modules остаются следующими gates.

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
`Msg()` calls в штатные `CAppSystemGroup` stage transitions. Поэтому remote log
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
shutdown при `applicationWillResignActive:`. Это host lifecycle implementation,
а не доказательство simulator/device execution.

## CI evidence gates

`.github/workflows/ios-phase3-bootstrap.yml` разделяет следующие проверки:

1. `COMPILE VERIFIED` — каждый Phase 3 unit имеет отдельный log и запись в
   `compile-summary.tsv`;
2. `ARCHIVE VERIFIED` — создаются четыре реальные static archives;
3. `LINK VERIFIED` — `engine-core-bootstrap-probe` линкуется с Phase 2 и Phase 3
   archives и проверяется через `file`, `otool`, `nm -u`, SHA-256;
4. `APP BUILD VERIFIED` — `xcodebuild` создаёт unsigned arm64 iOS `.app`;
5. `SIMULATOR RUNTIME VERIFIED` — **NOT STARTED**;
6. `PHYSICAL DEVICE VERIFIED` — **BLOCKED**, поскольку signing/provisioning и
   подключённый iPhone не доступны в текущей среде.

Remote run ID, artifact ID, archive hashes и bootstrap link hashes будут
добавлены после первого завершившегося workflow. До этого документ не
объявляет Phase 3 build или runtime успешными.

## Известные ограничения

- `tier2/tier2.cpp` архивируется как реальный upstream unit, но не force-load’ится
  в bootstrap probe: это агрегатор material/input/network interfaces.
- `engine/` пока не компилируется целиком: upstream manifest требует
  materialsystem, inputsystem, studiorender, vphysics, sound и другие компоненты.
- GameData не включается в Git, IPA или CI artifact как игровой контент.
- UIKit app target пока unsigned; simulator launch и physical-device launch не
  заявляются.
