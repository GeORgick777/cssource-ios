# Milestone 1B — Source Renderer backend bring-up

Дата проверки checkout/upstream: **2026-12-13**
Общий статус: **IN PROGRESS**. Gate A статического аудита исходников пройден;
ANGLE assets прошли macOS verification; SDL iPhoneOS+Simulator ARM64 static
archives и XCFramework собраны. После удаления duplicate devshot helper и генерации
заголовка compile прошёл дальше, затем выявил Portal-only методы и `g_pScriptVM`
в `point_template.cpp`, отсутствующие в CS:S target, а также несовпадающий
`GetEntityNameAsCStr()` API. Добавлен точечный guard и совместимый вызов
`GetEntityName().ToCStr()`; требуется новый compile run. Graphics runtime,
Source integration в app и First Source Render не запускались.

## Фактическая графическая архитектура

```text
UIKit AppDelegate / существующий UIApplication
  -> EngineHost / CAppSystemGroup (сейчас только CVar + filesystem)
  -> [не подключено] CSourceAppSystemGroup::Create()
       -> CreateSDLMgr() + AddSystem(SDL manager) при USE_SDL
       -> AddSystems(engine, inputsystem, materialsystem, ...)
       -> FindSystem(IMATERIAL_SYSTEM_INTERFACE_VERSION)
       -> IMaterialSystem::SetShaderAPI("shaderapidx9") до Connect
  -> Material System Init / InitSystems / PreInit
       -> MaterialSystem SetMode
       -> CShaderAPIDx8::SetMode -> InitDevice -> ToGLES device
       -> GL entrypoints + DX9 assembly -> GLSL translator
       -> SDL iOS drawable; optional ANGLE EGL Metal surface
  -> IMaterialSystem::BeginFrame / render-context operations / EndFrame
  -> upstream ShowPixels -> SDL_GL_SwapWindow -> eglSwapBuffers (ANGLE path)
```

Pinned source: `efda7d36c57215bcb0f1e676341e77c448b91a90`. Источники цепочки:
`launcher/launcher.cpp`, `materialsystem/cmaterialsystem.cpp`,
`materialsystem/shaderapidx9/shaderdevicedx8.cpp`,
`togles/linuxwin/dxabstract.cpp`, `togles/linuxwin/dx9asmtogl2.cpp`,
`togles/linuxwin/glentrypoints.cpp`, `appframework/sdlmgr.cpp` и upstream
`wscript` manifests. Повторяемый source audit: `ci/phase3-ios/audit_renderer_backend.py`.

ToGLES здесь не native D3D9: его `IDirect3D9`/`IDirect3DDevice9`-shaped layer
переводит device, resource, state и draw calls в GL; shader translator
преобразует DX9 assembly в GLSL. Однако `shaderapidx9` продолжает вызывать
`Direct3DCreate9`, adapter/capability methods и `CreateDevice` через эту
абстракцию. iOS-совместимость и GLES profile/extension coverage требуют
компиляции всего кода и runtime доказательства. Фраза `--togles` не является
таким доказательством.

## Совместимость и происхождение зависимостей

| Компонент | Источник/версия | Платформа и license evidence | Статус этого checkout |
|---|---|---|---|
| Material System | upstream `efda7d36…`; `materialsystem/wscript` | Source interfaces включают `IMaterialSystem`, `IMaterial`, render context; build зависит от `shaderlib`, `vtf`, `bitmap`, tiers и `vstdlib` | исходники есть, iOS build/runtime не выполнялись |
| `shaderapidx9` | тот же upstream commit | GL abstraction ветка исключает Windows-only D3D9 link libraries в manifest; runtime factory/device calls остаются D3D9-shaped | compile/link/runtime не проверены |
| ToGLES/ToGL | те же upstream sources; `togles/wscript` собирает `dxabstract.cpp`, `dx9asmtogl2.cpp`, GLM resources | файлы содержат `TOGL CODE LICENSE`, Copyright Valve 2011–2014, MIT grant; POSIX/Apple GL source path есть, iOS runtime отдельно не доказан | API translation подтверждена чтением исходников, build отсутствует |
| SDL2 | upstream thirdparty submodule SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb`; `SDL_version.h` определяет 2.0.17 | `LICENSE.txt` — zlib-style SDL license; upstream iOS `build-deps.sh` CMake-builds vendored SDL, затем заворачивает static archive в dynamic framework | run `49001400422` собрал iPhoneOS+Simulator ARM64 static archives, прошёл `lipo` verification и создал XCFramework |
| EGL/ANGLE | upstream `fetch-angle.sh`, tag `chromium-7151_rev1`, kivy `angle-builder` release asset | device SHA-256 `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564`; Simulator SHA-256 `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b`; archive LICENSE inspected | both downloaded archive hashes match release digests; frameworks require iOS 16.0 while upstream target is 12.0; Mach-O/link/runtime await macOS CI |
| UIKit/OpenGLES | Apple SDK framework, текущий app target | текущий Xcode project линкует `OpenGLES.framework` и содержит существующий UIKit app | host build ранее подтверждался только в Phase 3, этот сеанс на Windows его не повторяет |

Device и Simulator assets скачаны во временный каталог; SHA-256 совпали с release
metadata, архивы содержат EGL/GLES headers, frameworks и top-level ANGLE LICENSE.
Info.plist указывает `iPhoneOS`/`iPhoneSimulator`, minimum OS обоих frameworks —
16.0. Mach-O и runtime backend требуют macOS. Binaries не включались в app.

## Host/lifecycle ownership

Текущий host владеет `UIApplication` и вызывается UIKit `AppDelegate`; он
запускает/останавливает `EngineHost`. SDL должен быть платформенной подсистемой
в том же процессе и использовать уже существующий UIApplication, окно/view и
event dispatch. Upstream SDL implementation создаёт `SDL_WINDOW_METAL`, берёт
`SDL_MetalView`/`CAMetalLayer`, создаёт EGL context/surface (в ANGLE branch) и
делает `eglSwapBuffers`; ownership и pumping должны быть согласованы с UIKit
main loop до включения этого manager. В текущем `EngineHost` нет SDL init,
SDL window, EGL objects или Material System registration. Не запускались второй
UIApplication/event loop и не добавлялся конкурирующий host.

## Build targets, patches и результаты

Существующий Phase 3 workflow сохранён. Добавлен отдельный Gate A step, который
запускает pinned source audit и пишет JSON + log artifact в `build/phase3/`.
Его наблюдения ограничены source metadata; поля runtime/build/device/frame
явно `false`. Phase 1–3 source lists/targets не менялись.

| Gate | Статус | Фактическое свидетельство |
|---|---|---|
| M1B-A Dependency/source audit | **VERIFIED** | audit tool подтвердил exact upstream и thirdparty SHA, manifests; runtime claims остаются false |
| M1B-B0 ANGLE asset integrity | **VERIFIED (local)** | device+Simulator SHA совпали с GitHub release metadata; archive contents inspected; Mach-O ждёт macOS |
| M1B-B dependency build/link | **SDL VERIFIED; SOURCE COMPILE BLOCKED** | run `49006014146` прошёл duplicate-helper исправление, но обнаружил Portal-only API references в `point_template.cpp`; новые targeted guards добавлены к следующему run |
| M1B-C context/device/surface/present | **NOT STARTED** | app runtime graphics context/device/surface/present ещё не создавались |
| M1B-D Material System Source integration | **NOT STARTED** | `EngineHost` регистрирует только CVar/filesystem, engine/material systems отсутствуют |
| M1B-E First Source Render | **NOT VERIFIED** | нет Source render operations/present evidence |

Новых upstream source patches нет. В CI применяется только узкая, воспроизводимая
waf manifest adaptation к временному pinned checkout: удаляется отсутствующая
безусловная `vscript` project entry для текущего `hl2` target, при этом две
conditional Portal/Portal 2 entries остаются. Static patch logic проверен на
копии pinned `wscript`. Run `49004973012` прошёл `point_template.cpp` с generated
`game/server/spawn_helper_nut.h`, затем остановился на duplicate helper в
`point_devshot_camera.cpp`. `ci/phase3-ios/patch_devshot_local_player.py` удаляет
только локальное повторное определение. Run `49006014146` прошёл этот patch и
выявил Portal-only `point_template.cpp` methods и устаревший entity-name accessor;
`ci/phase3-ios/patch_point_template_portal_apis.py` условно компилирует Portal
script hooks и использует существующий `CGlobalSymbol::ToCStr()` для нового
target. Archive/link gates ещё не подтверждены. Graphics runtime и screenshots
не подтверждены.

## Матрица используемых Source interfaces

| Интерфейс/слой | Состояние в upstream | Следующий доказательный gate |
|---|---|---|
| `IMaterialSystem`, `IMaterial`, `IMatRenderContext` | реальные интерфейсы и implementation есть | build/link реальных Material System units и инициализация через AppSystem order |
| `IShaderAPI`, `IShaderDevice`, `IShaderDeviceMgr` | public contracts и `shaderapidx9` implementation есть | compile exact `DX_TO_GL_ABSTRACTION` path, prove no unsupported platform calls/unresolved symbols |
| ToGLES `IDirect3D9`/device/resources | implementation в `dxabstract.cpp`, GLM buffer/texture/FBO/program/query units | isolated archive/link + simulator context, validate required GLES capabilities |
| `SDL_Window`/UIKit drawable | upstream `sdlmgr.cpp` содержит iOS path | собрать pinned SDL, integrate без второго event loop, runtime lifecycle |
| EGL/ANGLE | upstream `fetch-angle.sh`, tag `chromium-7151_rev1`, kivy `angle-builder` release asset | device SHA-256 `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564`; Simulator SHA-256 `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b`; archive LICENSE inspected | both downloaded archive hashes match release digests; frameworks require iOS 16.0 while upstream target is 12.0; Mach-O/link/runtime await macOS CI |
| Source draw/frame/present | есть render context и `ShowPixels`/swap path в upstream | зарегистрировать полный Source graphics AppSystem graph и доказать Source-owned draw/present |

Временные заглушки renderer API не создавались и не допускаются в Source First
Render gate.

## Ограничения и blockers

1. `.gitmodules` ссылается на `nillerusr/source-thirdparty`; submodule
   инициализирован на exact pinned commit. SDL compilation и ARM64 archive
   architecture checks подтверждены run `49001400422`; Source dependent link ещё
   выполняется.
2. Upstream ANGLE fetch script tag не закрепляет checksum. Project verifier
   закрепляет оба release digest. Frameworks требуют iOS 16.0, upstream compile
   flags/SDL target равны 12.0; macOS build должен проверить возможность поднять
   deployment target или необходимость native OpenGL ES path без ANGLE.
3. Локальный Windows checkout не содержит Xcode/SDK/Simulator. Remote macOS runs
   используют SHA-256-safe GitHub tarball transport; renderer gates выполняются
   в GitHub Actions.
4. Source graph глубже одной Material System archive: launcher/engine AppSystems,
   filesystem, cvar, SDL platform lifecycle, `shaderlib`/`stdshaders`, VTF,
   bitmap и transitive tier libraries должны быть собраны без фиктивных symbols.
5. Не установлено, согласуется ли в данном pinned SDL fork UIKit-owned event
   loop с выбранным SDL iOS video path; это runtime integration gate.

## Следующий технический этап

На macOS CI использовать exact pinned thirdparty tree и вывести submodule commit,
SDL2 license/version и hashes всех outputs; после этого пройти waf configure,
собрать `shaderapidx9`, shaderlib/stdshaders/materialsystem и реальные transitive
archives, сохраняя per-unit compile/link logs. Первой
обязательной runtime проверкой станет настоящая SDL iOS drawable + graphics
context/device/present с backend/API/renderer/size logs. Только после этого
подключать Source AppSystems и `IMaterialSystem` к существующему EngineHost.
Source first frame остаётся отдельным gate и потребует Source-owned render
operations, present, unified logs, screenshot/runtime artifact и clean relaunch.
