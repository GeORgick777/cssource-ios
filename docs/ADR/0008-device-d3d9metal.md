# ADR 0008: D3D9Metal on physical iPhone ARM64

Snapshot: 2026-12-19, upstream pin `efda7d36c572`.
Status: **VERIFIED** — сборка, интерактивный GameUI и локальная игра на физическом iPhone; [результаты 2.59.1](../MILESTONE_3_RESULTS.md).
Role: renderer and platform decision for M2.1 through M3.

## Decision

- The acceptance target is iPhoneOS ARM64 on a physical iPhone. Historical Simulator evidence remains in the repository; the D3D9Metal profile rejects `--simulator`.
- Selectable device renderer: Source `shaderapidx9` -> `libd3d9metal.a` from `kanapitsas/mtld3d` at `101f37d3d45c760e95e20176f758b9d309c23885` -> Metal. SDL2 supplies the Metal layer; the host table is registered before `Direct3DCreate9`.
- `RENDERER=d3d9metal` enables the profile. ToGL+ANGLE remains the packaging default and comparison path, as documented in [ADR 0006](./0006-ios-renderer-backend.md). The D3D9Metal compiler and bundle deployment minimum is iOS 16.0. The framework list retains MetalFX and requires a real iPhoneOS link check.
- First build on GitHub Actions using the existing macos-15 runner. The owner has no Mac. Repository visibility and IPA redistribution are separate decisions. Keep user-provided content in the application container separately from the IPA. See the [license registry](../LEGAL_AND_LICENSES.md) and [M2.1 research](../research/m2_1/README.md).

## Acceptance

**VERIFIED** on Windows/WSL: 47 profile tests passed, 24 mutations detected, and both composition orders yielded identical trees. See the [build and test instructions](../IOS_BUILD.md).

**VERIFIED:** IPA 2.49.1 собран на `macos-15`, установлен после переподписи, создал устройство D3D9/Metal и загрузил фабрику клиента на физическом iPhone. Сборки 2.58.1 и 2.59.1 подтвердили игровой кадр и локальную игру. Синтетическая пара VPK остаётся **NOT TESTED** на устройстве.

## Дополнение по BC-текстурам, 2026-12-20

На физическом iPhone сборка 2.47.1 завершалась при первом выделении DXT5 → BC3. Поэтому `GetDeviceInfo` проверяет поддержку BC, а Source декодирует текстуры в BGRA8, если GPU её не подтвердил. Решение сохраняет D3D9Metal, ABI хоста, pin, формат VTF на диске и минимум iOS 16.0. Цена fallback — CPU-декодирование и больший объём памяти для распакованных текстур. Сборка 2.49.1 прошла место аварии; результат отдельной проверки первого кадра приведён в [Milestone 3](../MILESTONE_3_RESULTS.md).

## Первый вызов нового pipeline

Асинхронная компиляция pipeline пропускала первые команды draw; Source рисует заставку всего два раза. В профиле iOS/D3D9Metal штатный режим `shader.asyncCompile=false` дожидается нужного pipeline и сохраняет draw в текущем кадре. Явный override `MTLD3D_CONFIG` доступен. Цена — возможная задержка первого кадра с новым шейдером. Ожидание компиляции сохраняет команды заставки; для GameUI отдельно понадобилось исправление декодирования вариантов VCS.
