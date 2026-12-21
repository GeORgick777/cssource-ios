# ADR 0008: D3D9Metal on physical iPhone ARM64

Snapshot: 2026-12-19, local HEAD `ee1bca5cdbdb`, upstream pin `efda7d36c572`.
Status: **VERIFIED** — сборка, интерактивный GameUI и локальная игра на физическом iPhone; [результаты 2.59.1](../MILESTONE_3_RESULTS.md).
Role: renderer and platform decision for M2.1 through M3.

## Decision

- The acceptance target is iPhoneOS ARM64 on a physical iPhone. Historical Simulator evidence remains in the repository; the D3D9Metal profile rejects `--simulator`.
- Selectable device renderer: Source `shaderapidx9` -> `libd3d9metal.a` from `kanapitsas/mtld3d` at `101f37d3d45c760e95e20176f758b9d309c23885` -> Metal. SDL2 supplies the Metal layer; the host table is registered before `Direct3DCreate9`.
- `RENDERER=d3d9metal` enables the profile. ToGL+ANGLE remains the packaging default and comparison path, as documented in [ADR 0006](./0006-ios-renderer-backend.md). The D3D9Metal compiler and bundle deployment minimum is iOS 16.0. The framework list retains MetalFX and requires a real iPhoneOS link check.
- First build on GitHub Actions using the existing macos-15 runner. The owner has no Mac. Repository visibility and IPA redistribution are separate decisions. Keep user-provided content in the application container separately from the IPA. See the [license registry](../LEGAL_AND_LICENSES.md) and [M2.1 research](../research/m2_1/README.md).

## Acceptance

**VERIFIED** on Windows/WSL: 47 profile tests passed, 24 mutations detected, and both composition orders yielded identical trees. See the [handoff](../M2_1_HANDOFF.md).

**VERIFIED:** IPA 2.49.1 собран на `macos-15`, установлен после переподписи, создал устройство D3D9/Metal и загрузил фабрику клиента на физическом iPhone. Сборки 2.58.1 и 2.59.1 подтвердили игровой кадр и локальную игру. Синтетическая пара VPK остаётся **NOT TESTED** на устройстве.

## Дополнение по BC-текстурам, 2026-12-20

На физическом iPhone сборка 2.47.1 создала D3D9 device и дошла до первого выделения DXT5 → BC3, где Metal завершил процесс. [Аппаратная трасса](../research/IOS_METAL_TEXTURE_ABORT.md#аппаратная-трасса-2471-и-исправление) обосновывает проверку BC в существующем `GetDeviceInfo` и декодирование в BGRA8 в Source, если GPU не подтвердил поддержку. Решение сохраняет D3D9Metal, существующий ABI хоста, pin, формат VTF на диске и минимум iOS 16.0. Цена fallback — CPU-декодирование и больший объём памяти для распакованных текстур. [Сборка 2.49.1 прошла место аварии](../research/IOS_METAL_TEXTURE_ABORT.md#приёмка-2491-на-iphone-2026-12-21); первый кадр проверяется отдельно.

## Первый вызов нового pipeline

При запуске `2.51.1` (`PID 7604`) mtld3d пропустил draw при первой компиляции; Source рисует заставку всего два раза. В профиле iOS/D3D9Metal штатный режим `shader.asyncCompile=false` сохраняет draw в текущем кадре, дожидаясь нужного pipeline. Явный override `MTLD3D_CONFIG` доступен. Цена — возможная задержка первого кадра с новым шейдером. [В 2.52.1](../research/IOS_METAL_BLACK_SCREEN.md#аппаратный-запуск-2521-gameui-передаёт-draw-в-backbuffer) оба стартовых пакета содержат команды заставки, но кадры GameUI остаются чёрными. Ожидание компиляции сохраняет стартовые команды; постоянную черноту оно не устранило.
