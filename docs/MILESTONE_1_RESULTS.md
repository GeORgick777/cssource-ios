# Milestone 1: первый Source Renderer frame

Дата аудита: **2026-12-12**
Дата обновления статуса: **2026-12-19** (remote `main` — `b10aa71e…`)
Статус: **PARTIAL** — сборка графа движка VERIFIED (runs `50276074837`,
`50280717009`); контекст launcher-этапа и устройство ToGLES VERIFIED в Simulator
(runs `50378640944`, `50409997806`); Source Renderer First Frame — кадр не
получен

## Подтверждённая граница

Phase 3 собрал статический Source `CAppSystemGroup` bootstrap и запустил его в
iOS Simulator (run `48989373764`). Это подтверждает UIKit host и выбранные
filesystem/AppSystem units. Этот host ещё не подключает полный `engine/`,
Material System, `shaderapidx9`, ToGLES, SDL manager или ANGLE surface; результат
не является Source renderer frame.

Граница с тех пор сдвинута. Полный граф движка слинкован (runs `50276074837`,
`50280717009`), а Simulator-сборка движка в run `50409997806` прошла
`LauncherMain()`, `InitSystems()` и `ModInit()`: созданы игровое окно и устройство
ToGLES за `materials->SetMode()`, вернувшим `true`; старт остановлен `Error()` на
отсутствии Valve-контента, процесс завершился сам — VERIFIED в Simulator
(`docs/ADR/0007-ios-process-ends-with-the-launcher.md`). Это по-прежнему не Source
renderer frame. Жизненный цикл после `LauncherMain()` —
`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, статусы gates —
`docs/MILESTONE_1B_FINAL_RESULTS.md`.

Исследованный upstream checkout точно соответствует commit
`efda7d36c57215bcb0f1e676341e77c448b91a90`.

## Renderer dependency/lifecycle map из pinned source

```text
launcher::CSourceAppSystemGroup::Create
  -> FindSystem(MATERIAL_SYSTEM_INTERFACE_VERSION)
  -> IMaterialSystem::SetShaderAPI("shaderapidx9")
  -> CMaterialSystem::CreateShaderAPI / Sys_LoadModule
  -> shaderapidx9 + DX_TO_GL_ABSTRACTION
  -> ToGLES D3D9-shaped device/resource translation
  -> GL entrypoints + DX9 assembly-to-GLSL translation
  -> CSDLMgr iOS window/drawable
  -> optional EGL/ANGLE Metal surface -> GL draw -> present
```

Основания: `launcher/launcher.cpp`, `materialsystem/cmaterialsystem.cpp`,
`materialsystem/shaderapidx9/wscript`, `togles/wscript`,
`appframework/sdlmgr.cpp`, `scripts/ios/package-ipa.sh` и
`scripts/ios/fetch-angle.sh` pinned upstream. `materialsystem/wscript` раскрывает
дополнительные обязательные shaderlib/VTF/bitmap зависимости.

Уточнённый call path показывает, что `shaderapidx9` вызывает
`Direct3DCreate9()` и D3D9-shaped adapter/device methods даже в GL abstraction
build; ToGLES реализует их перевод в GL. Это не native D3D9, но точная сборка и
проверка iOS API ещё обязательны. На дату аудита ANGLE являлся optional build
branch, а не подтверждённым звеном; к 2026-12-19 он VERIFIED в Simulator до
уровня устройства: оба framework загружены из bundle (run `50378640944`), устройство
ToGLES создано за `materials->SetMode()` (run `50409997806`); кадр Source не
получен, на физическом устройстве — BLOCKED (signing/provisioning). SDL2 не
загружается в EngineHost. Подробности, pinned submodule/license/build inputs и
audit evidence находятся в `docs/MILESTONE_1B_RENDERER_BRINGUP.md`.

M1B не завершён (`MILESTONE_1B_COMPLETE` не достигнут): M1B-B VERIFIED для `hl2` и
`cstrike` (runs `50276074837`, `50280717009`), M1B-C и M1B-D — PARTIAL, M1B-E не
начат; статусы gates, проверенные asset hashes и deployment-target issue
приведены в `docs/MILESTONE_1B_FINAL_RESULTS.md`.

Этот source map — VERIFIED как статический анализ исходников. Успешная сборка
всего графа — **VERIFIED** (runs `50276074837`, `50280717009`); игровое окно и
устройство ToGLES созданы в Simulator — **VERIFIED** (run `50409997806`); Source
draw и present в приложении не выполнялись — кадр Source не получен. Выбор
backend и доказательства ограничений зафиксированы в
`docs/ADR/0006-ios-renderer-backend.md`.

Цепочка `SetMode()` → `SetupStartupGraphic()` закреплена тестом
`ci/phase3-ios/test_ios_unattended.py` (`GateMarkerSourceTest`); unit-тесты
`ci/phase3-ios` выполняются в `.github/workflows/ios-phase3-unit-tests.yml` —
VERIFIED в run `50431097690`.

## Различаемые результаты

| Gate | Статус | Что именно доказывает |
|---|---|---|
| UIKit/Phase 3 Simulator lifecycle | **VERIFIED** | Bootstrap и controlled shutdown из run `48989373764`; повторено в run `50407562004` |
| Native backend smoke test | **PARTIAL — VERIFIED в Simulator** | Скрытое SDL-окно, EGL context и три `SDL_GL_SwapWindow` в `CSDLMgr::CreateHiddenGameWindow()` (run `50378640944`); игровое окно и устройство ToGLES (run `50409997806`); поверхность и present кадра Source не подтверждены; на физическом устройстве — BLOCKED (signing/provisioning) |
| Source Renderer First Frame | **BLOCKED** | Source Material System-owned draw и present не выполнялись; кадр Source не получен; первый кадр зависит от M2-G3 — игровых данных пользователя (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`) |

GameData, карта, client/gameplay modules, audio, input, сеть и bots не входят в
этот milestone.

## Следующие измеримые gates (статус на 2026-12-19)

1. Восстановить exact pinned `thirdparty` submodule и закрепить dependency inputs;
   получить macOS CI для SDL2/ANGLE arm64 builds. — Выполнено, VERIFIED:
   `thirdparty` `c5b901ef…` (SDL 2.0.17); SDL device+Simulator matrix — run
   `49001400422`; ANGLE assets — runs `49007239589`, `50276074837`.
2. Добавить source manifest для upstream material/shader/ToGLES graph и пройти
   compile/archive/link gates с полными логами и SHA-256 outputs. — Выполнено,
   VERIFIED: M1B-A и M1B-B, 47 целей слинкованы (runs `50276074837`,
   `50280717009`).
3. Пройти отдельный SDL drawable/device/present smoke test и согласовать UIKit
   event lifecycle с существующим host. — PARTIAL: SDL-окно, EGL context и
   `SDL_GL_SwapWindow` — run `50378640944`, игровое окно и устройство ToGLES —
   run `50409997806` (VERIFIED в Simulator); present кадра Source не подтверждён.
   UIKit lifecycle движка идёт через SDL, а не через `EngineHost`; pause/resume —
   NOT TESTED (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 6).
4. Подключить upstream graphics AppSystems к существующему host lifecycle и
   получить диагностику создания SDL iOS drawable и EGL context. — Выполнено
   другим путём, VERIFIED в Simulator: граф грузит собственный `launcher` движка,
   а не `EngineHost`; `angle 34/34`, `DIAG: CSDLMgr::CreateGameWindow(0x0)
   entered` в run `50409997806`.
5. Подтвердить Source-owned draw, present и видимый кадр в Simulator. — BLOCKED
   без игровых данных пользователя: старт остановлен в `SetupStartupGraphic()` на
   `materials/console/background01_widescreen.vtf`; предмет Milestone 3.

До подтверждения Source-owned draw и present (gate 5) никакой compile, app launch,
EGL context, создание устройства ToGLES или backend clear не обозначается как
Source renderer milestone.
