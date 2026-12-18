# Milestone 1B — Source Renderer backend bring-up

Дата проверки checkout/upstream: **2026-12-18**
Общий статус: **IN PROGRESS**. Gate A статического аудита исходников пройден;
ANGLE assets прошли проверку на macOS; SDL iPhoneOS+Simulator ARM64 static
archives и XCFramework собраны. Run `49007239589` (target `hl2`, macOS 15.8.3,
Xcode 16.4, Apple clang 17.0.0) скомпилировал 1834 translation units и слинковал
30 целей, включая `libengine.dylib`, `libtogl.dylib` и `libclient.dylib`, но
остановился на линковке `libserver.dylib`: undefined `CBaseEntity::GetScriptDesc()`
и `_g_pScriptVM` из `baseentity.cpp`. Это VScript architecture blocker для
non-Portal target. Исправление (`ci/phase3-ios/patch_non_portal_vscript.py`)
переписано и покрыто 9 regression tests, но ещё ни разу не собиралось в CI: runs
для предыдущей версии патча не стартовали из-за billing GitHub Actions. Material
System core, `shaderapidx9`, launcher, renderer runtime, Source integration в app
и First Source Render не собирались и не запускались.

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
| Material System | upstream `efda7d36…`; `materialsystem/wscript` | Source interfaces включают `IMaterialSystem`, `IMaterial`, render context; build зависит от `shaderlib`, `vtf`, `bitmap`, tiers и `vstdlib` | `libshaderlib.a` и `libmatsys_controls.a` слинкованы в run `49007239589`; core units `materialsystem/` не компилировались |
| `shaderapidx9` | тот же upstream commit | GL abstraction ветка исключает Windows-only D3D9 link libraries в manifest; runtime factory/device calls остаются D3D9-shaped | не компилировался в этом проекте |
| ToGLES/ToGL | те же upstream sources; `togles/wscript` собирает `dxabstract.cpp`, `dx9asmtogl2.cpp`, GLM resources | файлы содержат `TOGL CODE LICENSE`, Copyright Valve 2011–2014, MIT grant; POSIX/Apple GL source path есть, iOS runtime отдельно не доказан | **VERIFIED**: 11 units `togles/linuxwin` скомпилированы, `build/togles/libtogl.dylib` слинкован в run `49007239589`; runtime не проверен |
| SDL2 | upstream thirdparty submodule SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb`; `SDL_version.h` определяет 2.0.17 | `LICENSE.txt` — zlib-style SDL license; upstream iOS `build-deps.sh` CMake-builds vendored SDL, затем заворачивает static archive в dynamic framework | run `49001400422` собрал iPhoneOS+Simulator ARM64 static archives, прошёл `lipo` verification и создал XCFramework |
| EGL/ANGLE | upstream `fetch-angle.sh`, tag `chromium-7151_rev1`, kivy `angle-builder` release asset | device SHA-256 `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564`; Simulator SHA-256 `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b`; archive LICENSE inspected | **VERIFIED** на macOS (`verify_angle_assets.py`, run `49007239589`): хеши, license, platform, arm64, Mach-O load commands (Metal); frameworks требуют iOS 16.0 при upstream target 12.0; движок грузит их через `dlopen` в `appframework/sdlmgr.cpp`, runtime не проверен |
| UIKit/OpenGLES | Apple SDK framework, текущий app target | текущий Xcode project линкует `OpenGLES.framework` и содержит существующий UIKit app | host build ранее подтверждался только в Phase 3, этот сеанс на Windows его не повторяет |

Device и Simulator assets скачаны во временный каталог; SHA-256 совпали с release
metadata, архивы содержат EGL/GLES headers, frameworks и top-level ANGLE LICENSE.
Info.plist указывает `iPhoneOS`/`iPhoneSimulator`, minimum OS обоих frameworks —
16.0. Binaries не включались в app.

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

Существующий Phase 3 workflow сохранён. Workflow
`.github/workflows/ios-milestone1b-renderer.yml` применяет к временному pinned
checkout воспроизводимые трансформации (порядок выполнения в CI):

| Скрипт | Назначение | Доказательство |
|---|---|---|
| `ci/tier1-ios/apply_ios_patches.py`, `ci/phase3-ios/apply_phase3_patches.py` | прежние tier/engine patches | runs Phase 2/3, `49007239589` |
| `ci/phase3-ios/patch_waf_missing_vscript.py` | удаляет безусловную `vscript` project entry; conditional Portal/Portal 2 entries остаются | run `49007239589`: configure прошёл |
| `ci/phase3-ios/patch_vscript_guard.py` | `#if !defined(CLIENT_DLL) && defined(PORTAL2)` в теле `CBaseEntity::GetScriptInstance()` (`game/shared/baseentity_shared.cpp`) | run `49007239589`: `baseentity_shared.cpp.o` отсутствует в списке «referenced from» для `_g_pScriptVM`; `libclient.dylib` слинкован |
| `ci/phase3-ios/generate_spawn_helper_header.py` | воспроизводит `spawn_helper_nut.h` из pinned `spawn_helper.nut` | run `49007239589` |
| `ci/phase3-ios/patch_devshot_local_player.py` | убирает локальный duplicate `UTIL_GetLocalPlayerOrListenServerHost` | run `49007239589` |
| `ci/phase3-ios/patch_point_template_portal_apis.py` | Portal-only script hooks и `GetEntityNameAsCStr()` под `PORTAL2` | run `49007239589` |
| `ci/phase3-ios/patch_non_portal_vscript.py` | исключает Portal VScript runtime из target без `PORTAL2` | 9 regression tests локально (`test_non_portal_vscript.py`); в CI не выполнялся |
| `ci/phase3-ios/patch_waf_continue_on_error.py` | `./waf build --keep`: собрать все независимые ошибки за один run | 4 regression tests локально (`test_waf_continue_on_error.py`); в CI не выполнялся |

### Run `49007239589` — разбор полного лога (VERIFIED)

- Job `renderer-build` на `macos-15`: 18:00:41–18:05:48 UTC (≈5 минут), macOS
  15.8.3, Xcode 16.4, Apple clang 17.0.0 (clang-1700.0.13.5), CMake 4.5.1,
  Python 3.15.2. Событие run — `workflow_dispatch`; push-run того же SHA
  `49007239748` шёл 18:00:39–18:06:22 и тоже завершился failure на шаге сборки
  (exit code 1), его лог отдельно не разбирался. Шаги до сборки движка:
  clone/patches — 18:00:46–18:01:00,
  ANGLE verification — 18:01:00–18:01:02, SDL matrix — 18:01:02–18:01:50,
  `build-deps.sh` + `package-ipa.sh` — 18:01:50–18:05:43.
- `waf configure` (`game=hl2`) прошёл за 1.45 s. waf планировал 2207 задач;
  выполнено `[1865/2207]`: 1834 `Compiling` и 31 `Linking`. Без `--keep` первая
  ошибка останавливает сборку, поэтому 342 задачи не выполнялись.
- Linker flags содержат `-Wl,-undefined,error` (root `wscript:645/652`), то есть
  успешная линковка цели означает отсутствие unresolved symbols в ней.
- **30 целей слинкованы** (порядок waf): `libtier0.dylib` [40], `libtier1.a` [83],
  `libvstdlib.dylib` [92], `libtier2.a` [112], `libmathlib.a` [132],
  `libtier3.a` [137], `libsteam_api.dylib` [150], `libbitmap.a` [153],
  `libvgui_controls.a` [232], `libvtf.a` [236], `libdmxloader.a` [241],
  `libmatsys_controls.a` [263], `libappframework.a` [270], `libchoreoobjects.a`
  [276], `libshaderlib.a` [278], `libparticles.a` [292], `libtogl.dylib` [303],
  `libhavana_constraints.a` [331], `libhk_base.a` [338], `libhk_math.a` [357],
  `libdatamodel.a` [401], `libivp_compactbuilder.a` [422], `libivp_physics.a`
  [493], `libvgui_surfacelib.a` [500], `libvpklib.a` [502], `libdatacache.dylib`
  [509], `libengine.dylib` [781], `libvaudio_minimp3.dylib` [782],
  `libfilesystem_stdio.dylib` [797], `libclient.dylib` [1310].
- Скомпилированные единицы по каталогам: `engine` 208 + `engine/audio` 27,
  `game/client` 297 + подкаталоги, `game/server` 317 + `game/server/hl2` 124,
  `game/shared` 170 + `game/shared/hl2` 13, `gameui` 7, `togles/linuxwin` 11,
  `materialsystem/shaderlib` 3, IVP/Havok, tier0–tier3, vgui2, `public` и
  вспомогательные библиотеки.
- **Не компилировались**: `game/server` link (ошибка), остальная часть `gameui`,
  `inputsystem`, `materialsystem` core, `materialsystem/shaderapidx9`,
  `materialsystem/stdshaders`, `studiorender`, `vguimatsurface`,
  `soundemittersystem`, `scenefilecache`, `serverbrowser`, `vphysics`, `video`,
  `unicode`, `utils/vtex`, `launcher`, `launcher_main`. Прежняя формулировка
  «compile units дошли до финального приложения» для Material System и
  `shaderapidx9` была неверной и удалена.
- Единственная ошибка: `Undefined symbols for architecture arm64` при линковке
  `build/game/server/libserver.dylib`. `"CBaseEntity::GetScriptDesc()"`
  referenced from `CBaseEntity::ValidateScriptScope()`; `"_g_pScriptVM"`
  referenced from `CBaseEntity::ValidateScriptScope()`,
  `CBaseEntity::GetScriptInstance()`, `CBaseEntity::RunPrecacheScripts()` и
  `CScriptScopeT<CDefScriptScopeBase>::~CScriptScopeT()` — все четыре сайта в
  `baseentity.cpp.10.o`; затем `ld: symbol(s) not found for architecture arm64`,
  `Build failed`.

### Первопричина (VERIFIED по исходникам pinned tree)

- `GetScriptDesc()` — static member `CBaseEntity`, объявлен в
  `game/server/baseentity.h` и нигде не определён. `BEGIN_SCRIPTDESC_ROOT` в
  хвосте `baseentity.cpp` порождает free-function `GetScriptDesc(CBaseEntity*)`,
  а unqualified вызов внутри member-function резолвится в undefined static member.
- `g_pScriptVM` определён только в Portal 2 unit
  `game/shared/portal2/vscript_shared.cpp`. Каталога `vscript/` в дереве нет:
  upstream `.github/workflows/ios-build.yml` предлагает только `portal` и
  `portal2` и инжектит исходники VScript только для них.
- `CScriptScopeT` в `public/vscript/ivscript.h` полностью inline, его деструктор
  тянет `_g_pScriptVM` через `CDefScriptScopeBase::GetVM()`; член
  `CBaseEntity::m_ScriptScope` поэтому привязывает VM к каждому server target.

### Решение: compile-time exclusия под `PORTAL2`

`patch_non_portal_vscript.py` применяется последним и:

- в `baseentity.h` убирает только `m_ScriptScope` и accessor `GetScriptScope()`;
  объявления `GetScriptInstance()`, `ValidateScriptScope()`, virtual
  `RunPrecacheScripts()` и static `GetScriptDesc()` сохраняются (vtable и
  `baseentity_shared.cpp` не меняются);
- хвост `baseentity.cpp` компилирует под `PORTAL2`, для остальных target даёт
  VM-free `ValidateScriptScope() { return false; }` (upstream уже трактует NULL
  VM как «no scope») и пустой virtual `RunPrecacheScripts()`;
- `point_template.*` и `sceneentity.*` — guards с fallback по upstream HL2 path;
  текст после препроцессирования с `PORTAL2` байт-в-байт совпадает с upstream.

Ничего не фабрикуется: нет значения `g_pScriptVM`, нет определения
`GetScriptDesc`, нет NULL-подмены VM-компонентов. 9 regression tests
(`ci/phase3-ios/test_non_portal_vscript.py`) применяют цепочку патчей к копиям
pinned sources, интерпретируют условные директивы и проверяют: отсутствие
VM runtime имён без `PORTAL2`, ровно одно определение каждого метода,
сохранность vtable, обычный entity spawn path и идентичность Portal 2 view.
Все 9 проходят локально (`py -3 ci/phase3-ios/test_non_portal_vscript.py -v`).

### Выбор game target

Upstream iOS CI собирает только `portal`/`portal2`; `hl2` и `cstrike` в iOS
конфигурации upstream никогда не собирались, поэтому оставшиеся 342 задачи и
весь `cstrike` — непроверенная территория. Решение:

- `push` всегда собирает `hl2` — upstream default и baseline для прямого
  сравнения с run `49007239589`;
- `workflow_dispatch` с input `game: cstrike` собирает target проекта на том же
  commit; ручной запуск выполняется только когда в группе нет ни выполняемого, ни
  ожидающего run (новый run заменяет ожидающий);
- `concurrency` group `ios-macos-build` (`cancel-in-progress: false`) общая для
  renderer и Phase 3 workflows. Один и тот же push триггерит оба (`ci/phase3-ios/**`
  и docs входят в push-пути Phase 3), и при `697028a5` три тяжёлых macOS jobs
  выполнялись одновременно: Phase 3 `49007239795` — 18:00:39–18:03:38, renderer
  push `49007239748` — 18:00:39–18:06:22, renderer dispatch `49007239589` —
  18:00:41–18:05:49. Теперь jobs идут последовательно: один выполняется, не более
  одного нового ждёт, устаревшие waiting runs отбрасываются, выполняемый run не
  отменяется. Триггеры, steps, runners и таймауты Phase 3 не менялись;
- изменения docs больше не триггерят macOS job (они не влияют на сборку);
- `./waf build --keep`: waf 2.0.26 из pinned tree выполняет все задачи, не
  зависящие от упавших, печатает все ошибки и возвращает non-zero
  (`Build.py:358` → `Errors.BuildError`), `package-ipa.sh` по-прежнему
  останавливается на `set -euo pipefail`.

Статическая проверка `cstrike` реальным `scripts/waifulib/vpc_parser.py` на
pinned tree (VERIFIED локально):

| Target | VPC | Translation units | Defines | Пропущенные / дубли |
|---|---|---|---|---|
| server `hl2` | `server_base.vpc`, `server_hl2.vpc` | 553 | `GAME_DLL;SWDS;HL2_DLL;USES_SAVERESTORE` | 0 / 0 |
| server `cstrike` | `server_base.vpc`, `server_cstrike.vpc`, `nav_mesh.vpc` | 561 | `GAME_DLL;SWDS;BOTS;CSTRIKE_DLL;NEXT_BOT;USE_NAV_MESH` | 0 / 0 |
| client `hl2` | `client_base.vpc`, `client_hl2.vpc` | 513 (+`in_touch.cpp`) | `CLIENT_DLL;HL2_CLIENT_DLL` | 0 / 0 |
| client `cstrike` | `client_base.vpc`, `client_cstrike.vpc` | 573 (+`in_touch.cpp`) | `CLIENT_DLL;CSTRIKE_DLL;NEXT_BOT` | 0 / 0 |

`-$File` записи `vpc_parser` корректно удаляет из списка (case-insensitive
`fix_dos_path`), `PROTECTED_THINGS_ENABLE` присутствует во всех наборах
(`defines.remove` в `game/*/wscript` не упадёт). Компиляция `cstrike` на iOS
пока не выполнялась.

## Статусы gates

| Gate | Статус | Фактическое свидетельство |
|---|---|---|
| M1B-A Dependency/source audit | **VERIFIED** | audit tool подтвердил exact upstream и thirdparty SHA, manifests; runtime claims остаются false |
| M1B-B0 ANGLE asset integrity | **VERIFIED** | device+Simulator SHA, license, platform, arm64 и Mach-O load commands проверены на macOS в run `49007239589` |
| M1B-B dependency build/link | **BLOCKED AT SERVER LINK — PATCH AWAITING CI** | run `49007239589`: 30 целей слинкованы, `libserver.dylib` — 2 VScript symbols; новая версия патча и `--keep` в CI не выполнялись |
| M1B-C context/device/surface/present | **NOT STARTED** | app runtime graphics context/device/surface/present ещё не создавались |
| M1B-D Material System Source integration | **NOT STARTED** | `EngineHost` регистрирует только CVar/filesystem, engine/material systems отсутствуют |
| M1B-E First Source Render | **NOT VERIFIED** | нет Source render operations/present evidence |

## Матрица используемых Source interfaces

| Интерфейс/слой | Состояние в upstream | Следующий доказательный gate |
|---|---|---|
| `IMaterialSystem`, `IMaterial`, `IMatRenderContext` | реальные интерфейсы и implementation есть | build/link реальных Material System units и инициализация через AppSystem order |
| `IShaderAPI`, `IShaderDevice`, `IShaderDeviceMgr` | public contracts и `shaderapidx9` implementation есть | compile exact `DX_TO_GL_ABSTRACTION` path, prove no unsupported platform calls/unresolved symbols |
| ToGLES `IDirect3D9`/device/resources | implementation в `dxabstract.cpp`, GLM buffer/texture/FBO/program/query units | `libtogl.dylib` слинкован; далее isolated runtime + simulator context, validate required GLES capabilities |
| `SDL_Window`/UIKit drawable | upstream `sdlmgr.cpp` содержит iOS path | собрать pinned SDL, integrate без второго event loop, runtime lifecycle |
| EGL/ANGLE | upstream `fetch-angle.sh`, tag `chromium-7151_rev1`, kivy `angle-builder` release asset | device SHA-256 `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564`; Simulator SHA-256 `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b`; archive LICENSE inspected | both downloaded archive hashes match release digests; frameworks require iOS 16.0 while upstream target is 12.0; Mach-O inspected on macOS; runtime await |
| Source draw/frame/present | есть render context и `ShowPixels`/swap path в upstream | зарегистрировать полный Source graphics AppSystem graph и доказать Source-owned draw/present |

Временные заглушки renderer API не создавались и не допускаются в Source First
Render gate.

## Ограничения и blockers

1. Renderer Link Gate не пройден: runs `49010561780` (push) и `49010562107`
   (`workflow_dispatch`) для SHA `3ede954c…` не запустили runner — annotation
   «The job was not started because recent account payments have failed or your
   spending limit needs to be increased». Это не compile/link результат; статус
   macOS minutes до первого фактического запуска неизвестен.
2. Новая версия `patch_non_portal_vscript.py`, `patch_waf_continue_on_error.py`,
   input `game` и `concurrency` ещё не выполнялись в CI; все свидетельства по
   ним — локальные статические проверки и unit tests.
3. Upstream ANGLE fetch script tag не закрепляет checksum. Project verifier
   закрепляет оба release digest. Frameworks требуют iOS 16.0, upstream compile
   flags/SDL target равны 12.0; движок грузит их через `dlopen`, поэтому
   несовпадение deployment target проявится в runtime на устройствах с iOS < 16.
4. Локальный Windows checkout не содержит Xcode/SDK/Simulator. Remote macOS runs
   используют SHA-256-safe GitHub tarball transport; renderer gates выполняются
   в GitHub Actions.
5. Source graph глубже одной Material System archive: launcher/engine AppSystems,
   filesystem, cvar, SDL platform lifecycle, `shaderlib`/`stdshaders`, VTF,
   bitmap и transitive tier libraries должны быть собраны без фиктивных symbols.
6. Не установлено, согласуется ли в данном pinned SDL fork UIKit-owned event
   loop с выбранным SDL iOS video path; это runtime integration gate.

## Следующий технический этап

1. Опубликовать fast-forward commit поверх `f5a68b89…` (новая версия
   `patch_non_portal_vscript.py`, `patch_waf_continue_on_error.py`, workflow с
   `game` input и общей `concurrency` group) и дождаться push-run для `hl2`.
   Тот же push запускает Phase 3 и Audit validation; macOS jobs идут
   последовательно, поэтому ручной dispatch допустим только когда в группе нет
   ни выполняемого, ни ожидающего run.
2. Разобрать полный лог: ожидается линковка `libserver.dylib` и выполнение
   оставшихся 342 задач; все независимые ошибки `gameui`, `materialsystem`,
   `shaderapidx9`, `stdshaders`, launcher — исправлять по фактическим
   undefined symbols, без фиктивных definitions.
3. После `hl2` — ручной `workflow_dispatch` с `game: cstrike` на том же commit;
   target проекта должен пройти тот же link gate.
4. Собрать `shaderapidx9`, shaderlib/stdshaders/materialsystem и реальные
   transitive archives, сохраняя per-unit compile/link logs. Первой
   обязательной runtime проверкой станет настоящая SDL iOS drawable + graphics
   context/device/present с backend/API/renderer/size logs. Только после этого
   подключать Source AppSystems и `IMaterialSystem` к существующему EngineHost.
   Source first frame остаётся отдельным gate и потребует Source-owned render
   operations, present, unified logs, screenshot/runtime artifact и clean relaunch.
