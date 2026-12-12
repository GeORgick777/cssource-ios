# Milestone 1: первый Source Renderer frame

Дата аудита: **2026-12-12**
Статус: **IN PROGRESS — Source Renderer First Frame NOT VERIFIED**

## Подтверждённая граница

Phase 3 собрал статический Source `CAppSystemGroup` bootstrap и запустил его в
iOS Simulator (run `48989373764`). Это подтверждает UIKit host и выбранные
filesystem/AppSystem units. Этот host ещё не подключает полный `engine/`,
Material System, `shaderapidx9`, ToGLES, SDL manager или ANGLE surface; результат
не является Source renderer frame.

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
проверка iOS API ещё обязательны. ANGLE является optional build branch, а не уже
подтверждённым звеном. SDL2 не загружается в EngineHost. Подробности, pinned
submodule/license/build inputs и audit evidence находятся в
`docs/MILESTONE_1B_RENDERER_BRINGUP.md`.

Текущее завершение M1B не подтверждено: статусы gates, проверенные asset hashes,
подготовленные macOS build gates и deployment-target issue приведены в
`docs/MILESTONE_1B_FINAL_RESULTS.md`.

Этот source map — VERIFIED как статический анализ исходников. Успешная сборка
всего графа, создание drawable, Source draw и present в приложении — **NOT
VERIFIED**. Выбор backend и доказательства ограничений зафиксированы в
`docs/ADR/0006-ios-renderer-backend.md`.

## Различаемые результаты

| Gate | Статус | Что именно доказывает |
|---|---|---|
| UIKit/Phase 3 Simulator lifecycle | **VERIFIED** | Bootstrap и controlled shutdown из run `48989373764` |
| Native backend smoke test | **NOT STARTED** | Только проверка доступности SDL/EGL/GLES поверхности и present |
| Source Renderer First Frame | **NOT VERIFIED** | Требует Source Material System-owned draw и present |

GameData, карта, client/gameplay modules, audio, input, сеть и bots не входят в
этот milestone.

## Следующие измеримые gates

1. Восстановить exact pinned `thirdparty` submodule и закрепить dependency inputs;
   получить macOS CI для SDL2/ANGLE arm64 builds.
2. Добавить source manifest для upstream material/shader/ToGLES graph и пройти
   compile/archive/link gates с полными логами и SHA-256 outputs.
3. Пройти отдельный SDL drawable/device/present smoke test и согласовать UIKit
   event lifecycle с существующим host.
4. Подключить upstream graphics AppSystems к существующему host lifecycle и
   получить диагностику создания SDL iOS drawable и EGL context.
5. Подтвердить Source-owned draw, present и видимый кадр в Simulator.

До прохождения gate 4 никакой compile, app launch или backend clear не будет
обозначен как Source renderer milestone.
