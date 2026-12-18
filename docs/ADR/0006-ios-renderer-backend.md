# ADR 0006: upstream ToGLES через SDL2 и ANGLE для iOS

## Статус

Принято для следующего renderer integration gate; фактическая интеграция и
Source-rendered frame пока **NOT VERIFIED**. Полный upstream graphics graph для
iPhoneOS слинкован: `libmaterialsystem.dylib`, `libshaderapidx9.dylib`,
`libstdshader_dx9.dylib`, `libtogl.dylib` — все 47 целей в runs `50276074837`
(`hl2`, 2207/2207 задач waf) и `50280717009` (`cstrike`, 2275/2275).

## Контекст и доказательства

Исследуемый checkout `research/upstream/source-engine-ios-render-build` находится
на pinned upstream commit
`efda7d36c57215bcb0f1e676341e77c448b91a90`.

- `launcher/launcher.cpp` запрашивает `IMaterialSystem`, затем выбирает
  `shaderapidx9` (`shaderapiempty` только при `-noshaderapi`) и передаёт его в
  `IMaterialSystem::SetShaderAPI()`.
- `materialsystem/cmaterialsystem.cpp` загружает выбранный API через
  `Sys_LoadModule()`. Публичные контракты находятся в
  `public/materialsystem/imaterialsystem.h` и `public/shaderapi/`.
- `materialsystem/shaderapidx9/wscript` собирает `shaderapidx9` с `togl` и
  включает `D3D9`/`D3DX9` link libraries только для Windows без GL. Это само по
  себе не доказывает, что runtime path свободен от Direct3D abstractions.
- `shaderapidx9/shaderdevicedx8.cpp::CShaderDeviceMgrDx8::Connect()` вызывает
  `ToGLConnectLibraries()` при `DX_TO_GL_ABSTRACTION`, но затем безусловная
  ветка `Direct3DCreate9()` сохраняется и вне Win32. Вызовы `IDirect3D9` для
  caps/adapter и `CreateDevice()` идут через upstream abstraction;
  `togles/linuxwin/dxabstract.cpp` определяет эту factory и `CreateDevice()`.
  Поэтому это не native D3D9 runtime, но и не API-free GLES shader device: весь
  путь требует фактического compile/link/runtime доказательства на iOS.
- `togles/wscript` собирает GL translation layer и исключает Cocoa-specific
  source для iOS. `togles/linuxwin/dxabstract.cpp` переводит D3D9-shaped device,
  resource и draw calls в GL entrypoints; `dx9asmtogl2.cpp` преобразует
  DX9 assembly shaders в GLSL. Build scripts называют этот mode ToGLES, но один
  source label не доказывает его полноту или соответствие конкретному GLES
  profile/extension set iOS Simulator.
- `appframework/sdlmgr.cpp` содержит iOS EGL/ANGLE include path и
  `eglSwapBuffers`; SDL управляет окном/context/surface, которые требуются GLM.
- `scripts/ios/package-ipa.sh` конфигурирует upstream с `--ios --togles --angle`
  и SDL2. `fetch-angle.sh` получает `libEGL`/`libGLESv2`; `build-deps.sh`
  собирает SDL2 и остальные native dependencies.
- `materialsystem/wscript` зависит от `shaderlib`, `vtf`, bitmap, tier1/2 и
  vstdlib; одна сборка ToGLES или один EGL clear не являются Material System.

## Решение

Адаптировать существующий upstream graphics path: `engine/` → Material System →
`shaderapidx9` + `DX_TO_GL_ABSTRACTION` → ToGLES D3D9-shaped device/resource
translation → GL entrypoints/GLSL → SDL2 iOS drawable → present. Сборочная
конфигурация upstream дополнительно предлагает `--angle` с EGL/ANGLE Metal
surface; этот вариант остаётся **непроверенным кандидатом**, пока external ANGLE
binary и его API/link/runtime не проверены. После локальной проверки pinned
release archives обнаружено, что framework metadata задаёт minimum iOS 16.0,
при этом upstream compiler flags и SDL packaging задают 12.0; deployment
compatibility требует macOS build. Существующий `CAppSystemGroup`
bootstrap остаётся host boundary; renderer подключается через настоящие Source
AppSystems и их lifecycle, без отдельного demo renderer.

Это решение выбирает путь для проверки, а не утверждает, что текущий Phase 3
host уже регистрирует полный набор engine/material/shader/launcher systems.
Следующий gate — построить upstream modules и их реальную регистрацию,
удовлетворить SDL/ANGLE dependencies и проследить один Source-owned draw/present
до UIKit drawable.

## Рассмотренные альтернативы

- Native Metal backend потребует отдельной реализации `IShaderAPI`/device,
  shaders и state mapping; в pinned tree не найден готовый Source Metal backend.
- DX9 native device непригоден для iOS. Сохраняется только DX9-совместимый
  Source interface, который upstream реализует через GL abstraction.
- Самостоятельный EGL/ANGLE clear/demo не проверяет Source Material System и не
  считается выполнением renderer milestone.

## Последствия и открытые gates

- Pinned `thirdparty` checkout и SDL 2.0.17 source/license проверены. ANGLE
  device и Simulator release archive bytes совпали с опубликованными SHA-256;
  archive content/license inspected. Frameworks заявляют iOS 16.0, upstream
  build target — iOS 12.0. Mach-O load commands проверены на macOS (runs
  `49007239589`, `50276074837`), frameworks слинкованы с движком и встроены в
  bundle (run `50276074837`); runtime/deployment проверки до принятия ANGLE в
  deployable path не выполнены.
- Нужна проверка iOS availability/SDL UIKit lifecycle и поверхности, создаваемой
  штатным `CSDLMgr`; текущая UIKit host сам по себе этого не подтверждает.
- Build/link targets для `materialsystem`, `shaderapidx9`, `shaderlib`,
  `stdshaders`, VTF/bitmap и их transitives получены: в run `50276074837`
  (`hl2`, `c6da05a3…`) слинкованы `libmaterialsystem.dylib` (22 units),
  `libshaderapidx9.dylib` (15 units), `libstdshader_dx9.dylib` (104 units),
  `libstudiorender.dylib`, `libvguimatsurface.dylib`, `libtogl.dylib` (11 units
  `togles/linuxwin`), `libshaderlib.a`, `libmatsys_controls.a` — все 47 целей
  графа с `-Wl,-undefined,error`; bundle подписан и упакован в IPA. Phase 3
  manifest по-прежнему содержит только bootstrap boundary. Runtime (Material
  System `SetMode`, shader device, ToGLES) не проверен; для Simulator нужна
  отдельная сборка (`--ios --simulator`) и unattended-запуск без
  `IOS_LaunchDialog()` из `launcher_main/ios/Launchdiag.m`.
- Renderer success критерием будет кадр, отправленный Source Material System
  через выбранный shader API и представленный в iOS drawable; simulator launch,
  bootstrap и backend smoke tests отдельно маркируются.
