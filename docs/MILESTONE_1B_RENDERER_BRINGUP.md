# Milestone 1B — Source Renderer backend bring-up

Дата проверки checkout/upstream: **2026-12-19** (срез: remote commit
`b502f752…`; жизненный цикл после `LauncherMain()` проверен прогоном в
Simulator --- run `50409997806`, раздел о нём ниже).
Роль: живой отчёт; словарь статусов — `docs/REPORT_FORMAT.md`. Позднейший срез — remote
commit `b10aa71e0b0d…`: dispatch `50433050222` (`simulator=true`, 2026-12-19, success) повторил
оба старта; порядок стадий и событий консоли VERIFIED стадией `order` gate'а
(`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 7.3).
Общий статус: **PARTIAL — Renderer Link Gate (M1B-B) пройден для обоих
target'ов, `hl2` и `cstrike`; Simulator Runtime Gate (M1B-C) --- PARTIAL: gate
`check_simulator_runtime.py` пройден в run `50378640944` для launcher-этапа
(SDL window, EGL context, ANGLE из bundle, present) и в run `50409997806` для
lifecycle-старта: игровое окно и устройство ToGLES за `materials->SetMode()`,
вернувшим `true`, созданы; M1B-D --- PARTIAL (Material System `Init()` и
`SetMode` выполнены, материалы и кадр --- нет); M1B-E не начат**.
Gate A статического аудита исходников пройден; ANGLE assets прошли проверку на
macOS; SDL iPhoneOS+Simulator ARM64 static archives и XCFramework собраны. Run
`50276074837` (push, target `hl2`, commit `c6da05a3…`, macOS 15.8.3, Xcode 16.4,
Apple clang 17.0.0) выполнил все 2207 задач waf (2160 compile, 47 link) с
`'build' finished successfully`, без единой compile/link ошибки, установил 26
файлов в `Payload/SourceEngine.app`, ad-hoc подписал bundle
(`codesign --verify --deep --strict`) и упаковал `game-SourceEngine-hl2.ipa`.
Run `50280717009` (`workflow_dispatch`, target `cstrike`, тот же commit) сделал то
же самое для игрового target'а: 2275 задач (2228 compile, 47 link), 0 ошибок,
26 файлов, `game-SourceEngine-cstrike.ipa`. Прежний blocker — undefined VScript
symbols при линковке `libserver.dylib` (run `49007239589`) — закрыт compile-time
исключениями Portal-кода под `PORTAL2`. Simulator-сборка bundle четыре раза
запускалась в iOS Simulator на macOS runner (runs `50319061312`, `50354278638`,
`50378640944`, `50409997806`): первые два остановились в `launcher_main/main.cpp`
— до загрузки `liblauncher.dylib`; в третьем процесс дошёл до `LauncherMain()`,
`CSourceAppSystemGroup::Create()` и стадии `PREINITIALIZATION`, где остановлен на
отсутствии `gameinfo.txt`, и остался живым (завершён скриптом); в четвёртом job
сделал два старта с завершением процесса сам: content-free — как третий, но с
завершением через exit-патч, lifecycle — с собственным `gameinfo.txt` через
`InitSystems()` и `ModInit()` до игрового окна и устройства ToGLES, где движение
остановил `Error()` на отсутствии Valve-контента. Кадровый цикл, Source
integration в app и First Source Render не подтверждены; успешная линковка,
упаковка IPA, EGL/ANGLE launcher-этапа и создание устройства доказательством
работы движка или игры не считаются.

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

Примечание (2026-12-19): столбец «Статус этого checkout» описывает checkout на дату
составления таблицы. Позднейший прогон `50409997806` добавил для Simulator: `Init()` Material
System, `materials->SetMode()` (`true`) и создание устройства ToGLES (`IDirect3DDevice9`,
`GLMContext`) за ним; кадр Source по-прежнему не получен. Текущие статусы компонентов --- в
`docs/DEPENDENCY_STATUS.md`.

| Компонент | Источник/версия | Платформа и license evidence | Статус этого checkout |
|---|---|---|---|
| Material System | upstream `efda7d36…`; `materialsystem/wscript` | Source interfaces включают `IMaterialSystem`, `IMaterial`, render context; build зависит от `shaderlib`, `vtf`, `bitmap`, tiers и `vstdlib` | **VERIFIED (compile + link)**: 22 units `materialsystem/`, `libmaterialsystem.dylib` слинкован в run `50276074837`; runtime не проверен |
| `shaderapidx9` | тот же upstream commit | GL abstraction ветка исключает Windows-only D3D9 link libraries в manifest; runtime factory/device calls остаются D3D9-shaped | **VERIFIED (compile + link)**: 15 units, `libshaderapidx9.dylib` и `libstdshader_dx9.dylib` (104 units `stdshaders`) слинкованы в run `50276074837`; runtime factory/device path не проверен |
| ToGLES/ToGL | те же upstream sources; `togles/wscript` собирает `dxabstract.cpp`, `dx9asmtogl2.cpp`, GLM resources | файлы содержат `TOGL CODE LICENSE`, Copyright Valve 2011–2014, MIT grant; POSIX/Apple GL source path есть, iOS runtime отдельно не доказан | **VERIFIED (compile + link)**: 11 units `togles/linuxwin`, `build/togles/libtogl.dylib` слинкован в runs `49007239589` и `50276074837`; runtime не проверен |
| SDL2 | upstream thirdparty submodule SHA `c5b901ecef515ea068fa8b8a19ca5cd5353905cb`; `SDL_version.h` определяет 2.0.17 | `LICENSE.txt` — zlib-style SDL license; upstream iOS `build-deps.sh` CMake-builds vendored SDL, затем заворачивает static archive в dynamic framework | run `49001400422` собрал iPhoneOS+Simulator ARM64 static archives, прошёл `lipo` verification и создал XCFramework; в run `50276074837` SDL matrix и `SDL2.framework` (`build-deps.sh`) собраны, framework встроен в bundle |
| EGL/ANGLE | upstream `fetch-angle.sh`, tag `chromium-7151_rev1`, kivy `angle-builder` release asset | device SHA-256 `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564`; Simulator SHA-256 `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b`; archive LICENSE inspected | **VERIFIED (asset + Mach-O)** на macOS (`verify_angle_assets.py`, runs `49007239589`, `50276074837`): хеши, license, platform, arm64, Mach-O load commands (Metal); frameworks требуют iOS 16.0 при upstream target 12.0; в run `50276074837` встраиваются в bundle; движок грузит их через `dlopen` в `appframework/sdlmgr.cpp`, runtime не проверен |
| UIKit/OpenGLES | Apple SDK framework, текущий app target | текущий Xcode project линкует `OpenGLES.framework` и содержит существующий UIKit app | Phase 3 host build и Simulator lifecycle подтверждены run `50276074792`; этот сеанс на Windows его не повторяет |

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
| `ci/tier1-ios/apply_ios_patches.py`, `ci/phase3-ios/apply_phase3_patches.py` | прежние tier/engine patches | runs Phase 2/3, `49007239589`, `50276074837` |
| `ci/phase3-ios/patch_waf_missing_vscript.py` | удаляет безусловную `vscript` project entry; conditional Portal/Portal 2 entries остаются | runs `49007239589`, `50276074837`: configure прошёл |
| `ci/phase3-ios/patch_vscript_guard.py` | `#if !defined(CLIENT_DLL) && defined(PORTAL2)` в теле `CBaseEntity::GetScriptInstance()` (`game/shared/baseentity_shared.cpp`) | run `49007239589`: `baseentity_shared.cpp.o` отсутствует в списке «referenced from» для `_g_pScriptVM`; run `50276074837`: `libclient.dylib` и `libserver.dylib` слинкованы |
| `ci/phase3-ios/generate_spawn_helper_header.py` | воспроизводит `spawn_helper_nut.h` из pinned `spawn_helper.nut` | runs `49007239589`, `50276074837` |
| `ci/phase3-ios/patch_devshot_local_player.py` | убирает локальный duplicate `UTIL_GetLocalPlayerOrListenServerHost` | runs `49007239589`, `50276074837` |
| `ci/phase3-ios/patch_point_template_portal_apis.py` | Portal-only script hooks и `GetEntityNameAsCStr()` под `PORTAL2` | runs `49007239589`, `50276074837` |
| `ci/phase3-ios/patch_non_portal_vscript.py` | исключает Portal VScript runtime из target без `PORTAL2` | 9 regression tests (`test_non_portal_vscript.py`); run `50276074837`: `libserver.dylib` слинкован, undefined VScript symbols отсутствуют |
| `ci/phase3-ios/patch_waf_continue_on_error.py` | `./waf build --keep`: собрать все независимые ошибки за один run | 4 regression tests (`test_waf_continue_on_error.py`); патч применён в run `50276074837` (вывод скрипта в логе); ошибок в этом run не было, поэтому поведение `--keep` на реальной ошибке в CI пока не наблюдалось |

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
Независимая контрольная сверка патч-цепочки (`patch_point_template_portal_apis.py`
→ `patch_non_portal_vscript.py` → `patch_vscript_guard.py`) на копиях 7 pinned
файлов с интерпретацией условных директив: в non-PORTAL2 виде остаются только
объявления `ValidateScriptScope()`/`RunPrecacheScripts()` (их VM-free
определения компилируются) и static-декларация `GetScriptDesc()` без ссылок;
в `baseentity_shared.cpp`, `point_template.*`, `sceneentity.*` остаточных
VScript-идентификаторов нет — совпадает с результатом линковки в CI.

### Run `50276074837` — полная сборка `hl2` (VERIFIED)

- Remote `main` — `c6da05a31025cb2080c7206df29c8dc932c930c4beec38f702fc104d3a1d1ea5`
  (fast-forward поверх `f5a68b89…`, 13 файлов). Push создал три run'а: Audit
  validation `50276074795` (success), Phase 3 `50276074792` (success,
  10:27:24–10:35:23 UTC, все 16 шагов, включая iOS Simulator) и renderer push
  `50276074837` — job `renderer-build` 10:35:27–10:54:18 UTC. Общая concurrency
  group `ios-macos-build` сработала как задумано: renderer- run стартовал только
  после завершения Phase 3. Billing-блокировка macOS runners снята.
- Patch-цепочка выполнена в шаге `Fetch exact upstream and thirdparty sources`,
  вывод каждого скрипта есть в логе («Guarded Portal VScript-only server code for
  targets built without PORTAL2», «waf build keeps going after a failed task and
  reports every independent error»).
- Toolchain: macOS 15.8.3, Xcode 16.4, iOS SDK 18.5, Apple clang 17.0.0
  (clang-1700.0.13.5), CMake 4.5.1, Python 3.15.3. Шаги: ANGLE verification 4 s,
  SDL matrix 116 s, `build-deps.sh` + `package-ipa.sh` 16 минут.
- `waf configure` (`-T release --ios --togles --angle --build-games=hl2`):
  `Target CPU aarch64`, `Checking git hash: efda7d36-dirty` (применённые патчи),
  `'configure' finished successfully (6.532s)`. Linker flags содержат
  `-Wl,-undefined,error`, то есть успешная линковка цели означает отсутствие в
  ней unresolved symbols.
- `'build' finished successfully (12m49.802s)`, `[2207/2207]`: 2160 `Compiling`,
  47 `Linking`, 0 compile errors, 0 linker errors.
- **47 целей**: 21 static archive, 25 dylib, 1 executable. К прежним 30
  добавились `libserver.dylib` [1864], `libGameUI.dylib` [1940],
  `libinputsystem.dylib` [1946], `liblauncher.dylib` [1953], `hl2_launcher` [1955],
  `libmaterialsystem.dylib` [1983], `libshaderapidx9.dylib` [1998],
  `libstdshader_dx9.dylib` [2105], `libscenefilecache.dylib` [2106],
  `libserverbrowser.dylib` [2126], `libsoundemittersystem.dylib` [2130],
  `libstudiorender.dylib` [2144], `libvgui2.dylib` [2167],
  `libvguimatsurface.dylib` [2179], `libvideo_services.dylib` [2183],
  `libvphysics.dylib` [2204], `libvtex_dll.dylib` [2207]. Исполняемый файл
  называется `hl2_launcher` при любом `GAME` (`PROJECT_NAME` в
  `launcher_main/wscript` — константа).
- Скомпилированные единицы по каталогам: `game/client` 394 (297 + подкаталоги),
  `game/server` 441 (317 + 124 `hl2`), `game/shared` 185, `gameui` 69,
  `materialsystem` 22 + `shaderapidx9` 15 + `shaderlib` 3 + `stdshaders` 104,
  `vgui2` 120, `studiorender` 11, `vguimatsurface` 7, `vphysics` 20,
  `serverbrowser` 15, `inputsystem` 5, `launcher` 2 + `launcher_main` 3
  (`main.cpp`, `SDL_uikit_main.c`, `ios/Launchdiag.m`), `togles/linuxwin` 11 и
  вспомогательные библиотеки.
- `'install' finished successfully (6.416s)`: 26 файлов в
  `Payload/SourceEngine.app` (`hl2_launcher` + 25 dylib). Далее upstream
  `package-ipa.sh`: `install_name_tool` (id → `@rpath/<name>`, ссылки на
  соседние dylib → `@rpath`, rpath `@loader_path` и
  `@executable_path/Frameworks`), Info.plist из `launcher_main/ios/Info.plist`,
  встраивание `SDL2.framework`, `libEGL.framework`, `libGLESv2.framework`,
  ad-hoc `codesign`, `codesign --verify --deep --strict`,
  `game-SourceEngine-hl2.ipa` (10:53:57).
- Шаги `Inspect` и `Upload` в этом run охватывали только `build/phase3`: artifact
  `ios-milestone1b-renderer-c6da05a3…` (29 163 263 байта, 2664 файла, artifact ID
  17219492051) содержит логи сборки, SDL/ANGLE бинарники и отчёты, но **не
  содержит** engine-dylib и IPA. Шаг `Inspect` расширен (Mach-O metadata и
  копия engine-only IPA в `build/phase3/ipa/`); свидетельства — в первом
  успешном run'е после расширения (`50286426404`, см. ниже).
- Gate A audit в том же run: `M1B-A: VERIFIED_SOURCE_AUDIT`,
  `angle_archive_sha256_pinned: false`, все runtime claims остались false.

### Выбор game target

Upstream iOS CI собирает только `portal`/`portal2`; `hl2` и `cstrike` в iOS
конфигурации upstream никогда не собирались, поэтому оба target — непроверенная
upstream территория (`hl2` закрыт run `50276074837`). Решение:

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
выполнена run `50280717009` (`workflow_dispatch`, commit `c6da05a3…`) — см. ниже.

### Run `50280717009` — полная сборка `cstrike` (VERIFIED)

- `workflow_dispatch` с `game=cstrike` на том же commit `c6da05a3…`; job
  `renderer-build` 10:56:27–11:14:39 UTC, все 9 шагов success. Выбор target
  подтверждён строками лога: `GAME: cstrike` (env шага), `GAME=cstrike`,
  `=== Configuring waf (game=cstrike) ===`. Ручной dispatch запускался только
  после освобождения concurrency group `ios-macos-build`.
- `waf configure`: `Target CPU aarch64`, `Checking git hash: efda7d36-dirty`,
  `'configure' finished successfully (2.965s)`.
- `'build' finished successfully (13m34.310s)`, `[2275/2275]`: 2228 `Compiling`,
  47 `Linking`, 0 compile diagnostics, 0 linker diagnostics, 0 ld warnings.
- Набор целей идентичен `hl2` (сравнение по именам: 47 совпадений, различий
  нет). Отличается только состав game-единиц: `game/server` 316 + `cstrike` 65
  (32 + `bot` 18 + `bot/states` 14 + `hostage` 1) + `NextBot` 17;
  `game/shared` 173 + `cstrike` 99 (92 + `bot` 7); `game/client` 298 +
  `cstrike` 73 (46 + `VGUI` 23 + `buy_presets` 4) + `game_controls` 16. Из
  `hl2`-каталогов в `cstrike`-сборку входят 8 единиц, перечисленных в общих
  `*_base.vpc`: `hud_hdrdemo.cpp`, `hud_autoaim.cpp`, `c_waterbullet.cpp`,
  `C_Func_Monitor.cpp`, `hud_filmdemo.cpp`, `te_gaussexplosion.cpp`,
  `survival_gamerules.cpp`, `Func_Monitor.cpp`.
- `'install' finished successfully (4.472s)`: те же 26 файлов в
  `Payload/SourceEngine.app` (исполняемый файл по-прежнему `hl2_launcher` —
  `PROJECT_NAME` константа). Fixup install names/rpath, встраивание frameworks,
  ad-hoc codesign + verify, `game-SourceEngine-cstrike.ipa` (11:14:22).
- Artifact `ios-milestone1b-renderer-c6da05a3…` (ID 17218849649, 29 978 549
  байтов) — тот же состав, что у `hl2`-run'а: только `build/phase3`, без
  engine-dylib и IPA (run выполнен до расширения шага `Inspect`).

### Run `50286426404` — Mach-O-свидетельства bundle `hl2` (VERIFIED)

- `push`, commit `bad256048cac530d93212b80ad33bf90d9233f43e2d38c59f96afa86a004a934`,
  11:32:01–11:59:22 UTC, все шаги success: `[2207/2207]`,
  `'install' finished successfully (3.818s)`,
  `=== Done: …/game-SourceEngine-hl2.ipa ===`. Первый run с расширенным шагом
  `Inspect`: artifact `ios-milestone1b-renderer-bad256048…` содержит
  `reports/engine-mach-o.txt` (29 бинарников), `reports/engine-bundle.txt`,
  `reports/engine-SHA256SUMS.txt` и engine-only IPA в
  `ipa/game-SourceEngine-hl2.ipa`.
- Engine-only IPA (без игрового контента) SHA-256:
  `9310a2da9c5af3db4fbd7464fce80bb1eedb6a4fe53403f5b7803544bf6c9419`.
- Toolchain run'а (`renderer-toolchain.txt`): macOS 15.8.3 (24H241), Xcode 16.4
  (16F6), iOS SDK 18.5, Simulator SDK 18.5, Apple clang 17.0.0
  (clang-1700.0.13.5), `Target: arm64-apple-darwin24.6.0`, CMake 4.5.1, Python
  3.15.2.
- `lipo -archs` / `vtool -show-build` всех 29 бинарников: `arm64`, platform
  `IOS`; `hl2_launcher`, `SDL2` и 25 dylib — `minos 12.0`, `sdk 18.5`;
  `libEGL`, `libGLESv2` (ANGLE `chromium-7151_rev1`) — `minos 16.0`, `sdk 17.5`.
- `codesign -dvvv`: `Identifier=com.v0idx9.sourceengine.hl2`, `Format=app bundle
  with Mach-O thin (arm64)`, `CodeDirectory v=20400 … flags=0x2(adhoc)
  hashes=15+7`, `Signature=adhoc`, `TeamIdentifier=not set`. В bundle 213 файлов
  (65 036 458 байт): 29 бинарников, `Info.plist`, подписи и headers frameworks.
- Install names и rpath (`otool -L`, `otool -l`): 25 dylib лежат в корне bundle с
  install name `@rpath/<name>.dylib` и rpath `@loader_path`; `libengine`,
  `liblauncher`, `libGameUI`, `libinputsystem`, `libvgui2`,
  `libvguimatsurface` дополнительно имеют `@executable_path/Frameworks` (зависят
  от `SDL2.framework`/`libEGL.framework`); frameworks —
  `@rpath/<name>.framework/<name>` в `Frameworks/`; у `hl2_launcher`
  единственная `@rpath`-зависимость `@rpath/SDL2.framework/SDL2` (rpath
  `@executable_path/Frameworks`). Остальные dylib `launcher_main` грузит через
  `dlopen("<exec_dir>/liblauncher.dylib")` — при этом `@loader_path` равен корню
  bundle, то есть схема разрешения dyld в статике согласована.
- Системные зависимости (`otool -L`): `libiconv.2`, `CoreFoundation`, `libc++` —
  у всех engine-dylib; `Foundation`, `UIKit`, `IOKit`, `OpenAL`, `CoreAudio`,
  `AudioToolbox`, `SystemConfiguration`, `CFNetwork`, `libbz2.1.0` — у
  `libengine`; `Foundation`, `UIKit`, `IOKit`, `libobjc` — у `liblauncher`;
  `CoreServices` — у `libvstdlib`; `CoreGraphics` — у `libvideo_services`;
  `SDL2` — `UIKit`, `OpenGLES`, `Metal`, `CoreAudio`, `AudioToolbox`,
  `AVFoundation`, `CoreMotion`, `GameController`, `CoreBluetooth`, `CoreHaptics`
  (weak), `QuartzCore`, `CoreGraphics`, `libiconv`, `libobjc`; `libEGL` —
  `Metal`, `Foundation`; `libGLESv2` — `Metal`, `Foundation`, `CoreGraphics`,
  `IOSurface`, `QuartzCore`, `libobjc`.
- Дефект отчёта: строка 2 `engine-bundle.txt` — `game=unknown`: шаг `Inspect` не
  получал `GAME` (env был только у шага сборки). Исправлен в commit
  `64bd169da32f266d13daad7269a5e78a65ed158d21444689b890059c63deaddf` (env `GAME`
  добавлен шагу `Inspect`).

### Первопричина незагрузки ANGLE (VERIFIED по исходникам pin'а)

`CSDLMgr::Init()` в `appframework/sdlmgr.cpp:659–660` вызывает
`dlopen("libEGL.framework/libEGL")` и `dlopen("libGLESv2.framework/libGLESv2")` —
относительный путь со слэшем. dyld разрешает его относительно рабочего каталога
процесса, а не bundle, а рабочий каталог за время старта меняется дважды: resource
path bundle (`didFinishLaunchingWithOptions`, vendored SDL
`SDL_uikitappdelegate.m:415`), затем `Documents` (`IOS_LaunchDialog()`,
`launcher_main/ios/Launchdiag.m:146`). Вызов `_chdir( GetBaseDirectory() )` в
`LauncherMain()` (`launcher/launcher.cpp:1539`), до `steamApplication.Run()`,
ничего не меняет: на iOS `GetBaseDirectory()` пуст — `UTIL_ComputeBaseDir()`
оставляет `g_szBasedir` нулевой длины, потому что `GetExecutableName()` вне
`WIN32` возвращает `false` (`:277–288`), а `-basedir` не передаётся; `chdir()`
получает пустой путь. `CSDLMgr::Init()` выполняется с рабочим каталогом
`Documents`, где frameworks нет — `package-ipa.sh` встраивает их в
`<bundle>/Frameworks/`. (В ранее опубликованной версии этого раздела назывался
третий рабочий каталог — каталог исполняемого файла; исправлено 2026-12-19, те же
факты закреплены в `test_ios_angle_bundle_load.py`.) При `l_egl == NULL`
`_glGetProcAddress` остаётся `NULL` (присваивается только при успешно открытой
библиотеке, `sdlmgr.cpp:663–666`), а следующие `dlsym(l_egl, …)` (`:672–674`)
получают NULL-handle. Функции GL не разрешаются:
`VoidFnPtrLookup_GlMgr()` для required entry point вызывает `Error("Could not
find required OpenGL entry point …")` (`:284–288`) в `CreateHiddenGameWindow()`
— если процесс доходит до этого места (исход `dlsym` с NULL-handle в runtime не
устанавливался) — в любом случае ещё до того, как потребуется game-каталог. То
есть bundle не дошёл бы до graphics init независимо от устройства или Simulator.

Исправление — общий для device и Simulator патч
`ci/phase3-ios/patch_ios_angle_bundle_load.py`: helper
`IOS_OpenFrameworkLibrary()` сначала открывает
`<APP_LIB_PATH>/Frameworks/<name>` (переменную окружения `APP_LIB_PATH`
выставляет `IOS_LaunchDialog()`), затем fallback — прежний bare name; оба
результата печатаются через `Msg("DIAG: IOS: dlopen(\"%s\") = %p bundle: %s")`.
Патч применяется в device job после audits (`audit_renderer_backend.py` читает
device-форму `sdlmgr.cpp`). Device-сборка с патчем выполнена в run
`50315233019` (push, `64bd169d…`, job `renderer-build` 14:34:21–14:50:31 UTC):
`appframework/sdlmgr.cpp` перекомпилирован (`[ 257/2207]`), `[2207/2207]`,
`'build' finished successfully (11m46.716s)`, `'install' finished successfully
(4.286s)`, в `reports/engine-bundle.txt` — `game=hl2` (дефект `game=unknown`
устранён), ad-hoc подпись валидна (`Signature=adhoc`, `valid on disk`), IPA
SHA-256
`57fe98d73b9a983e9d41a95f22d9e162b4b7e9af076a93339b7cce3ffd942198`. Фактический
исход `dlopen` показывает DIAG-строка патча: в Simulator --- VERIFIED по
консоли run `50378640944` (`bundle: (loaded from the bundle)` для обоих
frameworks, раздел о run'е ниже); на устройстве до реального запуска это LIKELY,
а не наблюдение.

### Судьба процесса после `Error()` (VERIFIED по исходникам pin'а и vendored SDL)

Lifecycle не считает код возврата вердиктом: `simulator_runtime.sh` ждёт
terminal-сообщение, делает screenshot и, если процесс не завершился сам, завершает
его (`simctl terminate`), записывая в `run.txt`, как закончился процесс; этап
`exit` gate принимает только завершение сам. Причина — по исходникам:

- Режим ошибок filesystem по умолчанию — `FS_ERRORMODE_VCONFIG`
  (`public/filesystem_init.cpp:53`), но launcher POSIX его меняет: первый
  оператор `CSteamApplication::Create()` (`appframework/posixapp.cpp:107`) —
  `FileSystem_SetErrorMode( FS_ERRORMODE_NONE )`, и он выполняется до `PreInit()`.
  Поэтому при отсутствии `gameinfo.txt` `SetupFileSystemError()` (`:406–428`)
  ограничивается `Warning()` (`:413`) и возвратом кода; до `Error()` (`:422–425`)
  дело не доходит. В ранее опубликованной версии этого раздела утверждалось, что
  launcher режим не меняет и `Error()` вызывается: это верно для
  `appframework/WinApp.cpp` (`FS_ERRORMODE_AUTO`), но не для POSIX-пути;
  исправлено по коду и по консоли run `50378640944` (`Warning` без `Error()`,
  затем `AppSystem stage=SHUTDOWN`).
- Остальные пункты относятся к путям, которые действительно вызывают `Error()`
  (`Error( "Could not find required OpenGL entry point …" )` в
  `CreateHiddenGameWindow()`, `Error( "Unable to load %s" )` в
  `CSteamApplication::Create()`) или `Sys_Error()` движка (нет client DLL):
- `Error()` (`tier0/dbg.cpp:657–663`) → `_SpewMessage(SPEW_ERROR, …)`: сначала
  текст уходит в debug logger (`g_DbgLogger.Write`, `:453`; `engine.log` открыт
  в `PreInit()`, `launcher.cpp:824`), затем в spew-функцию launcher'а
  `LauncherDefaultSpewFunc` (`launcher.cpp:191–230`, установлена в `:1312`).
- Spew-функция пишет текст в stderr (`fprintf( stderr, "%s", pMsg )`, `:197`), а
  для `SPEW_ERROR` вызывает `::MessageBox( NULL, pMsg, "Error!", … )` (`:227`,
  под `WIN32 || USE_SDL`) и только затем `_exit( 1 )` (`:229`).
- `MessageBox()` в launcher'е — это `SDL_ShowSimpleMessageBox( 0, header,
  message, GetAssertDialogParent() )` (`launcher.cpp:959–965`); `USE_SDL`
  определён, так как `--use-sdl` по умолчанию включён на не-Windows
  (`wscript:319`) и сбрасывается только для `--dedicated` (`:195–196`), которого
  `scripts/ios/package-ipa.sh:94–97` не передаёт. В собранном `liblauncher.dylib`
  есть импорт `_SDL_ShowSimpleMessageBox` (`reports/engine-mach-o.txt` run
  `50315233019`, секция `liblauncher.dylib`).
- SDL UIKit (`SDL-src/src/video/uikit/SDL_uikitmessagebox.m:39–53, 114–115`)
  показывает `UIAlertController` и крутит главный поток во вложенном run loop
  (`runMode:… beforeDate:[NSDate distantFuture]`) до нажатия кнопки. В
  unattended Simulator нажатия нет, поэтому до `_exit(1)` процесс не доходит.

Итог для путей с `Error()`: terminal-сообщение появляется в stderr и в
`engine.log` до того, как процесс остановится в диалоге; без обхода message box
на screenshot gate ожидался бы alert «Error!». Поэтому вердикт строится по
маркерам, а не по exit code. Закреплено тестом
`test_error_reaches_stderr_and_the_log_before_a_message_box_holds_the_process`
(`test_ios_unattended.py`). К отсутствующему `gameinfo.txt` это не относится:
там процесс остаётся живым по другой причине --- `LauncherMain()` вернулся, а
`SDLUIKitDelegate` после `SDL_main` не вызывает `exit` (наблюдено в run
`50378640944`). Чтобы message box не держал unattended-старт на путях с
`Error()`/`Sys_Error()`, `patch_ios_unattended.py` теперь при заданном
`IOS_AUTOSTART_ARGS` возвращает управление из `UIKit_ShowMessageBox()`, а
lifecycle-старт передаёт `-nomessagebox` для ветки `Sys_Error_Internal()`; в
Simulator --- VERIFIED run `50409997806` (следующий за `50378640944` раздел):
lifecycle-старт с `Error()` на пути launcher'а message box не держит, процесс
завершился сам.

### Run `50319061312` — kill при exec и подпись Simulator bundle (VERIFIED)

Dispatch (`workflow_dispatch`, `game=hl2`, `simulator=true`, commit
`64bd169d…`, run создан 14:47:11 UTC, завершён 15:27:22 UTC) — первый запуск
job'а `simulator-runtime`. Simulator-сборки ANGLE, SDL и движка, установка и
ad-hoc подпись bundle прошли; процесс был убит при exec до запуска dyld: crash
report `EXC_CRASH` / `SIGKILL (Code Signature Invalid)`, termination
`CODESIGNING` / `Taskgated Invalid Signature`, `codeSigningFlags 0x1000000`
(только `CS_KILLED`). Ни `boot_diag.log`, ни `engine.log` не были написаны,
шаг gate завершился с exit 2 («required input is missing: boot_diag.log») вместо
вердикта.

Подпись Simulator-IPA сама по себе согласована (все хеши CodeDirectory
совпадают), но отличалась от подписи приложения Phase 3, которое на том же
runner'е стартует: entitlement `get-task-allow` у ad-hoc подписи, requirements
blob и флаг `linker-signed`. Какое из отличий отвергает host, по журналу
`50319061312` установлено не было, поэтому commit `7afeab08…` добавил в
lifecycle probe: одна и та же однострочная программа в трёх ad-hoc формах
подписи (`linker` — только подпись линковщика; `adhoc` — `codesign` без
entitlements; `adhoc-entitlements` — тот же `codesign` плюс `get-task-allow`),
каждая как отдельное приложение. Probe не влияет на вердикт gate.

Результат probe (run `50354278638`, Simulator runtime `iOS-26-2`; VERIFIED по
`runtime/signature-probe.txt`, `signature-probe-*.txt` и
`signature-probe-crash-reports.txt`):

| Форма | Флаги подписи | Выход | `main()` | Crash report |
|---|---|---|---|---|
| `linker` | `0x20002(adhoc,linker-signed)` | 0 | выполнен | нет |
| `adhoc` | `0x2(adhoc)` | 0 | выполнен | нет |
| `adhoc-entitlements` | `0x2(adhoc)` + `get-task-allow` | 1 | не выполнен | `EXC_CRASH` `SIGKILL (Code Signature Invalid)`, `CODESIGNING` `Taskgated Invalid Signature`, `codeSigningFlags 16777216` |

Формы `adhoc` и `adhoc-entitlements` отличаются только entitlements-блобом
(`hashes=9+3` против `hashes=9+7`); третья воспроизводит отказ run'а
`50319061312` знак в знак, две другие стартуют. Вывод: в этом Simulator ad-hoc
подпись с entitlement `get-task-allow` убивается при exec. С `7afeab08…`
Simulator bundle подписывается двумя проходами `package-ipa.sh` без
`--entitlements` (`ci/phase3-ios/patch_ios_simulator.py`); подпись
установленного `hl2_launcher` в run `50354278638` — `flags=0x2(adhoc)`,
`TeamIdentifier=not set`, и процесс дошёл до `main()`. Device-сборка не
менялась: в push-run'е `50354182790` 27 из 29 Mach-O байт-в-байт равны run
`50315233019`; `libengine.dylib` отличается только UUID, строками
`__DATE__`/`__TIME__` и code directory, `hl2_launcher` — 32 байтами подписи в
`__LINKEDIT`.

Замечание для будущих разборов (VERIFIED по `host-system-log.txt`): при старте
процесса AMFI печатает для `hl2_launcher` и `SDL2.framework/SDL2` — `is adhoc
signed.` → `No certificate chain found` → `Basic requirement validation failed
… Code=-67050` (`NSLocalizedDescription=The file is adhoc signed or signed by
an unknown certificate chain`) → `code signature validation failed.` В том же
прогоне процесс стартовал и дошёл до `main()`, то есть сами по себе эти строки
не являются причиной остановки и не эквивалентны kill при exec.

### Run `50354278638` — re-exec `main()` в Simulator (VERIFIED) и его фикс

Dispatch (`workflow_dispatch`, `game=hl2`, `simulator=true`, commit
`7afeab08…`, run создан 17:53:07 UTC; autostart `-gl_dump_strings`). Сборка,
подпись и установка прошли: этап `bundle` PASS (`platform IOSSIMULATOR minos
14.0 sdk 18.5`), процесс дошёл до `main()`. Вердикт gate run'а: `boot FAIL 1/19
markers in order`, `angle FAIL 0/34`, `terminal FAIL gameinfo.txt requirement
NOT reached`, `stability PASS` (0 crash reports). Lifecycle: `wait ended after
66s` (вывод консоли не рос 60 секунд), процесс был жив и завершён скриптом
(`simctl terminate`); `engine.log` не написан; screenshot чёрный — окно
`IOS_PrepareView()` не создавалось. `boot_diag.log` — ровно две строки:

```text
--- main() entered, pid=47148 ---
About to call execve() to re-exec with updated env (iOS sandbox may block this)
```

Дефект (VERIFIED по `runtime/system-log.txt`): пиновый
`launcher_main/main.cpp` безусловно вызывает `execve(argv[0], argv, environ)`.
На Simulator exec удался — тот же pid, второй образ процесса, — но второй образ
не известен FrontBoard/RunningBoard: в 18:51:24.631 UTC процесс печатает
`Error acquiring assertion: <Error Domain=RBSAssertionErrorDomain Code=2
"Specified target process 47148 does not exist" …>`, после чего scene client
FrontBoard повторяет `was interrupted` → `attempting immediate handshake from
interruption handler` → `sent handshake` 548 раз до 18:52:21.732 (каждые ~100
мс). `UIApplicationMain` второго образа не доходит до `SDL_main`: `--- main()
entered` не печатается повторно, `IOS_LaunchDialog()` не вызывается. Окна и
crash report нет. Внутренняя причина отказа RunningBoard (цепочка
UIKit-внутренностей) — UNKNOWN; внешнее поведение зафиксировано.

Исправление — `ci/phase3-ios/patch_ios_skip_reexec.py`: блок re-exec в `main()`
заключается в `#ifndef IOS` (операторы desktop-сборки сохранены дословно),
ветка `#else` пишет `BootDiag( "re-exec skipped on iOS" )`. Патч применяется в
обеих цепочках renderer workflow (device и Simulator) сразу после
`patch_ios_angle_bundle_load.py`; Phase 3 (macOS, `IOS` не определён) не
меняется. Допустимость: на iOS `liblauncher.dylib` грузится по абсолютному
пути (`IOS_GetExecDir()`), а её зависимости разрешаются через `@loader_path` и
`@executable_path/Frameworks`, а не через `LD_LIBRARY_PATH`; комментарий
пинового файла ожидает, что sandbox устройства откажет в exec и stub пойдёт
дальше — невыполнение вызова даёт тот же результат, не полагаясь на ответ
платформы.

Сопровождение:

- `check_simulator_runtime.py`: boot-маркер `re-exec skipped on iOS` стоит
  сразу после `--- main() entered` (всего 20 boot-маркеров); строка `About to
  call execve() to re-exec` — первая в `BOOT_FAILURES`, то есть сборка без
  фикса получает вердикт FAIL с этой строкой в отчёте.
- `test_ios_skip_reexec.py` — 15 тестов (трансформация на файле из pinned
  commit, идемпотентность, отказ при изменённом блоке, факты о `SDL_main` и
  UIKit). `test_check_simulator_runtime.py`: синтетический лог run'а
  `50354278638` не проходит этап `boot`; `test_ios_unattended.py` проверяет
  boot-маркеры по пропатченному `main.cpp`; `test_simulator_runtime_workflow.py`
  — порядок патчей в обоих jobs.
- Локально на момент commit `7a7a48ee…`: 133 теста `ci/phase3-ios` — OK
  (skipped=1), `bash -n` без ошибок. На тот момент и до overlay после commit
  `b502f752…` unit-тесты в CI не выполнялись; overlay добавляет Linux-job
  `.github/workflows/ios-phase3-unit-tests.yml` (в CI — NOT TESTED до push).
  Выполнено 2026-12-19: run `50431097690` (push на `b10aa71e…`) — job `unit-tests`
  success.

Статус: реализовано, протестировано локально и проверено прогоном — **VERIFIED**
в Simulator, run `50378640944` (следующий раздел): маркер `re-exec skipped on iOS`
напечатан, `boot 20/20`. Ожидание, высказанное до прогона (статически LIKELY),
подтвердилось: `dlopen("<bundle>/liblauncher.dylib")` проходит, `dlsym("LauncherMain")`
не равен NULL, маркер `LauncherMain() entered (liblauncher.dylib)` напечатан.
На физическом устройстве — NOT TESTED (signing/provisioning недоступны).

### Run `50378640944` — `LauncherMain()` и EGL/ANGLE launcher-этапа в Simulator (VERIFIED)

Dispatch (`workflow_dispatch`, `game=hl2`, `simulator=true`, commit `93891c6b…`,
autostart `-gl_dump_strings`; Simulator runtime `iOS-26-2`, `iPhone 17`). Вердикт
gate: **PASSED** — `bundle PASS platform IOSSIMULATOR minos 14.0 sdk 18.5`,
`boot PASS 20/20 markers in order`, `angle PASS 34/34 markers in order`,
`terminal PASS Setup file 'gameinfo.txt' doesn't exist in subdirectory 'hl2'.`,
`stability PASS crash reports: 0`. Что подтверждено (VERIFIED по консоли,
`boot_diag.log` через счётчик маркеров gate и `run.txt`):

- фикс re-exec работает: процесс не делает `execve`, маркер `re-exec skipped on
  iOS` идёт сразу после `--- main() entered`; unattended-старт выполнен
  (`IOS_LaunchDialog: unattended start, args="-gl_dump_strings"`);
- `liblauncher.dylib` загружена в реальном процессе, `LauncherMain()` вошёл;
  `CSourceAppSystemGroup::Create()` загрузил граф AppSystem (в консоли ---
  `LoadLibrary:` для `engine`, `inputsystem`, `materialsystem`, `datacache`,
  `studiorender`, `vphysics`, `video_services`, `vguimatsurface`, `vgui2`,
  `filesystem_stdio`, `shaderapidx9`; `sourcevr.dylib`, `video_quicktime` и
  `video_bink` не найдены и не являются обязательными), `SetShaderAPI()`
  вернулся, `PreInit()` вошёл, `DebugLogger initialized`;
- ANGLE загружен из bundle: `DIAG: IOS: dlopen("libEGL.framework/libEGL") =
  0x1c8a0 bundle: (loaded from the bundle)`, то же для `libGLESv2` (`0x44e410`);
- EGL-путь launcher'а в `CSDLMgr::CreateHiddenGameWindow()` (скрытое окно
  1280×720): `SDL_CreateWindow returned` (не NULL), `eglGetPlatformDisplay`,
  `eglInitialize`, `eglChooseConfig`, `glGenFramebuffers returned, m_readFBO=1`,
  три `SDL_GL_SwapWindow` вернулись;
- GL-строки: `GL_RENDERER="ANGLE (Apple, ANGLE Metal Renderer: Apple iOS
  simulator GPU, Version 26.2 (Build 23C54))"`, `GL_VERSION="OpenGL ES 3.0.0
  (ANGLE 2.1.25345 git hash: df9c59dcacff)"`, `GL_VENDOR="Google Inc. (Apple)"`
  (3.0.0);
- стадии групп: `[cssource] AppSystem stage=CONNECTION` → `CONNECTION complete`
  → `PREINITIALIZATION` → `Setup file 'gameinfo.txt' doesn't exist in
  subdirectory 'hl2'.` → `Check your -game parameter or VCONFIG setting.` →
  `AppSystem stage=SHUTDOWN`. Это первый выход на требование игрового каталога
  (`FileSystem_SetupSteamEnvironment()` → `LocateGameInfoFile()`); `Error()` не
  вызван --- режим ошибок `FS_ERRORMODE_NONE` (см. «Судьба процесса после
  `Error()`»).

Что этот прогон **не** подтверждает: `InitSystems()` (`Init()` систем) не
выполнялся, `ModInit()` и Material System `SetMode` не вызывались, shader device
Source не создан (создан в следующем прогоне — run `50409997806`, раздел ниже),
главный цикл не крутился. Созданные окно, EGL context и
present принадлежат launcher-этапу (`CSDLMgr`), а не Source Renderer; это не
M1B-D/E и не First Source Render.

Lifecycle (`run.txt`): data container с `Documents` существовал до старта;
`launch_started=2026-12-18 20:43:53`; NSLog unattended-старта --- `20:45:23.062`
(≈90 с между стартом и входом в `IOS_LaunchDialog()`; природа задержки ---
UNKNOWN); `wait ended after 160s: console output stopped growing for 60
seconds`; `the process was still running: terminating it`; `console_exit_status=0`
(статус `simctl` после terminate, не код движка); `copied boot_diag.log (1320
bytes)`, `copied engine.log (10915 bytes)`; crash reports 0; `launch attempts=1`.
После `stage=SHUTDOWN` UIKit дважды печатает `Unbalanced calls to begin/end
appearance transitions for <SDL_uikitviewcontroller: …>` --- причина UNKNOWN.
Probe подписи повторила результат run'а `50354278638`: `linker` и `adhoc`
стартуют, `adhoc-entitlements` убивается (`Taskgated Invalid Signature`).

Следующий дефект (VERIFIED этим прогоном): после возврата `LauncherMain()` процесс
остаётся живым --- `SDLUIKitDelegate` после `SDL_main` не вызывает `exit`. Процесс
завершён скриптом. Исправление (`ci/phase3-ios/patch_ios_exit_after_launcher.py`)
--- VERIFIED следующим прогоном (раздел ниже); решение и дальнейшая схема --- в
`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`.

### Run `50409997806` — два старта с завершением процесса и устройство ToGLES в Simulator (VERIFIED)

Dispatch `simulator=true` на remote commit `b502f752…` (создан 2026-12-18
23:24:39 UTC, завершён 2026-12-19 00:03:38 UTC, success; job `simulator-runtime`
`155540578217`, 13 шагов из 13; Simulator runtime `iOS-26-2`, `iPhone 17`, iOS
SDK 18.5). Job делает два старта, каждый судит свой gate.

Content-free (autostart `-gl_dump_strings`, без `gameinfo.txt`;
`launch_started=2026-12-18 23:57:01`, unattended-старт в `23:58:21.252`):
`bundle PASS platform IOSSIMULATOR minos 14.0 sdk 18.5`, `boot PASS 20/20`,
`angle PASS 34/34`, `terminal PASS`, `exit PASS the process ended by itself:
LauncherMain() returned 0 after steamApplication.Run() returned -1`,
`stability PASS`. Внешняя группа прошла все семь стадий, внутренняя ---
четыре: `CREATION [7.3886]`, `CONNECTION [7.3891]`, `CONNECTION complete
[7.3892]`, `PREINITIALIZATION [7.3892]`, затем `SHUTDOWN [7.3902]` внешней
группы. Процесс завершился сам через exit-патч: `wait ended after 90s: the
process ended`, `the process had ended before simctl terminate`, crash
report'ов нет; скопированы `boot_diag.log` (1368 байт) и `engine.log` (10963
байта). Дефект run `50378640944` закрыт.

Lifecycle (fixture `ci/phase3-ios/fixtures/hl2/gameinfo.txt` --- 816 байт,
SHA-256 `2b426195bee3dba8e07b41b76c9226850439dc770c8b1a6a4343d5b71f0dd632` ---
установлен в `Documents/hl2/gameinfo.txt`; autostart `-gl_dump_strings
-nomessagebox -nominidumps -profile`; `launch_started=2026-12-19 00:02:18`,
unattended-старт в `00:02:20.735`): `boot PASS 20/20`, `angle PASS 34/34`,
`gameinfo PASS filesystem BaseDir: …/Documents`, `exit PASS the process ended
by itself: Error() ends the process: Can't find background image
'materials/console/background01_widescreen.vtf'`, `stability PASS`. Что
подтверждено (VERIFIED по `engine.log`, `timestamped.log`, `run.txt` и консоли;
полный разбор --- `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, разделы 7.1–7.2):

- `PreInit()` внутренней группы принят (`PREINITIALIZATION complete [8.9580]`);
  в timestamped-логе `8.3334 COM_InitFilesystem( m_StartupInfo.m_pInitialMod )`
  стоит между `PREINITIALIZATION [7.9313]` и её завершением;
- `InitSystems()` выполнен: `INITIALIZATION [8.9580]`, `INITIALIZATION complete
  [9.0234]` --- `Init()` всех систем внутренней группы вернул `INIT_OK`;
- `CEngineAPI::Run()` вошёл в `Main()` → `ModInit()` → игровое окно (`DIAG:
  CSDLMgr::CreateGameWindow(0x0) entered`);
- устройство ToGLES создано: `materials->SetMode()` вернул `true`. Доказательство
  --- по коду pin'а: текст `Error()` заставки печатают только две инструкции
  `SetupStartupGraphic()` (`engine/sys_getmodes.cpp:815`, `:828`), а туда
  приходят лишь после цепочки `SetMode`, вернувших `true`, до
  `IDirect3DDevice9::Create()` → `S_OK` и созданного `GLMContext`. Строка
  `IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603` печатается
  на входе `Create()` и сама по себе доказывает только вход;
- старт остановлен на первом требовании Valve-контента; процесс завершился сам
  (`wait ended after 15s: the process ended`), message box его не держит, crash
  report'ов нет; скопирован `timestamped.log` (12704 байта).

Что этот прогон **не** подтверждает: кадр (startup graphic не нарисован,
clear/swap и `CEngineAPI::MainLoop()` не выполнялись), материалы из игровых
данных, освобождение после `Main()` (процесс завершён `Error()`), pause/resume,
повторный запуск в том же процессе. Полные `console.txt` (артефакт job'а ≈30 МБ)
скачать не удалось (`gh run download` --- сетевой таймаут): консоль известна
последними 60 строками каждого старта. На физическом устройстве --- NOT TESTED
(signing/provisioning недоступны).

## Статусы gates

| Gate | Статус | Фактическое свидетельство |
|---|---|---|
| M1B-A Dependency/source audit | **VERIFIED** | audit tool подтвердил exact upstream и thirdparty SHA, manifests (runs `49007239589`, `50276074837`); runtime claims остаются false |
| M1B-B0 ANGLE asset integrity | **VERIFIED** | device+Simulator SHA, license, platform, arm64 и Mach-O load commands проверены на macOS в runs `49007239589`, `50276074837` |
| M1B-B dependency build/link | **VERIFIED для `hl2` и `cstrike`** | run `50276074837` (`hl2`): 2207/2207 задач, 47 целей слинкованы с `-Wl,-undefined,error`, 26 файлов установлены, bundle подписан и упакован в IPA; run `50280717009` (`cstrike`): 2275/2275 задач, те же 47 целей, 0 ошибок, 26 файлов, `game-SourceEngine-cstrike.ipa`. По ADR 0004 gate считается пройденным при линковке обоих target'ов |
| M1B-C context/device/surface/present | **PARTIAL — launcher-этап и создание устройства VERIFIED в Simulator, кадр Source не получен** | iOS Simulator: run `50319061312` (commit `64bd169d…`) — kill при exec, подпись с entitlement `get-task-allow`; run `50354278638` (commit `7afeab08…`) — `boot 1/19`, процесс остановлен re-exec `main()`; run `50378640944` (commit `93891c6b…`) — gate PASSED: `boot 20/20`, `angle 34/34`, скрытое SDL-окно, EGL context и три `SDL_GL_SwapWindow` в `CSDLMgr::CreateHiddenGameWindow()`, ANGLE загружен из bundle (`GL_RENDERER` — ANGLE Metal Renderer). Это контекст launcher-этапа: старт остановлен на отсутствии `gameinfo.txt` до `InitSystems()` и `ModInit()`. Run `50409997806` (commit `b502f752…`, раздел выше) — два старта, каждый gate PASSED; в lifecycle-старте созданы игровое окно (`DIAG: CSDLMgr::CreateGameWindow(0x0) entered`) и устройство ToGLES за `materials->SetMode()`, вернувшим `true` (`IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603`). Surface и present кадра Source не подтверждены. На физическом устройстве — BLOCKED (signing/provisioning недоступны) |
| M1B-D Material System Source integration | **PARTIAL — VERIFIED в Simulator до заставки стартового экрана** | `EngineHost` регистрирует только CVar/filesystem. В run `50378640944` полный AppSystem graph (`CSourceAppSystemGroup`) создан в реальном процессе: `libmaterialsystem.dylib` и `libshaderapidx9.dylib` загружены, `SetShaderAPI()` вернул, `Connect()` систем выполнен (`AppSystem stage=CONNECTION complete`). В run `50409997806` (lifecycle-старт): `Init()` всех систем выполнен (`INITIALIZATION complete`), `ModInit()` дошёл до игрового окна, `materials->SetMode()` вернул `true` — устройство ToGLES создано, hardware config и стандартные render targets настроены по коду цепочки. Старт остановлен `Error()` в `SetupStartupGraphic()` на отсутствии Valve-контента. Не выполнялись: материалы из игровых данных, кадр, освобождение после `Main()` |
| M1B-E First Source Render | **BLOCKED** | нет Source render operations/present evidence; нужно: игровые данные пользователя (M2-G3, `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`) |

## Матрица используемых Source interfaces

| Интерфейс/слой | Состояние в upstream | Следующий доказательный gate |
|---|---|---|
| `IMaterialSystem`, `IMaterial`, `IMatRenderContext` | реальные интерфейсы и implementation есть | `libmaterialsystem.dylib` слинкован (run `50276074837`) и загружен в реальном процессе (run `50378640944`); `Init()` через AppSystem order и `SetMode` выполнены в run `50409997806` (`materials->SetMode()` вернул `true`); следующий gate — материалы из игровых данных и первый кадр |
| `IShaderAPI`, `IShaderDevice`, `IShaderDeviceMgr` | public contracts и `shaderapidx9` implementation есть | `libshaderapidx9.dylib` и `libstdshader_dx9.dylib` слинкованы по `DX_TO_GL_ABSTRACTION` path (run `50276074837`); `SetShaderAPI("shaderapidx9.dylib")` выполнен (run `50378640944`); в run `50409997806` `SetMode()` shader API создал устройство ToGLES и вернул `true`; далее — шейдеры на реальных материалах и кадр |
| ToGLES `IDirect3D9`/device/resources | implementation в `dxabstract.cpp`, GLM buffer/texture/FBO/program/query units | `libtogl.dylib` слинкован; в run `50409997806` в Simulator созданы `IDirect3DDevice9` и `GLMContext` (`IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603`); далее — текстуры и draw-операции на реальных материалах |
| `SDL_Window`/UIKit drawable | upstream `sdlmgr.cpp` содержит iOS path | `SDL2.framework` собран и встроен в bundle; скрытое окно `CSDLMgr::CreateHiddenGameWindow()` создано в Simulator run `50378640944`; игровое окно (`CreateGameWindow`) создано в run `50409997806` (`DIAG: CSDLMgr::CreateGameWindow(0x0) entered`); после возврата `SDL_main` процесс завершается exit-патчем (тот же run). Кадры в игровое окно не выводились |
| EGL/ANGLE | upstream `fetch-angle.sh`, tag `chromium-7151_rev1`, kivy `angle-builder` release asset | device SHA-256 `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564`; Simulator SHA-256 `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b`; archive LICENSE inspected | both downloaded archive hashes match release digests; frameworks require iOS 16.0 while upstream target is 12.0; Mach-O inspected on macOS; в Simulator загружены из bundle в run `50378640944` (`dlopen` — `loaded from the bundle`, `GL_VERSION="OpenGL ES 3.0.0 (ANGLE 2.1.25345 git hash: df9c59dcacff)"`); на устройстве — NOT TESTED |
| Source draw/frame/present | есть render context и `ShowPixels`/swap path в upstream | зарегистрировать полный Source graphics AppSystem graph и доказать Source-owned draw/present |

Временные заглушки renderer API не создавались и не допускаются в Source First
Render gate.

## Ограничения и blockers

1. Runtime пройден частично и только в Simulator: bundle запускался четырежды
   (runs `50319061312`, `50354278638`, `50378640944`, `50409997806`); первые два
   запуска остановились в `launcher_main/main.cpp` — до загрузки
   `liblauncher.dylib`; в третьем dylib движка и ANGLE frameworks загружены в
   реальном процессе, созданы скрытое SDL-окно и EGL context launcher-этапа, а
   после возврата `LauncherMain()` процесс остался живым (завершён скриптом); в
   четвёртом оба старта завершили процесс сами, и lifecycle-старт дошёл до
   игрового окна и устройства ToGLES за `materials->SetMode()`, вернувшим
   `true`. Не подтверждены: draw-операции ToGLES device, кадр и кадровый цикл,
   материалы из игровых данных, освобождение после `Main()`. На физическом
   устройстве bundle не
   запускался (signing/provisioning недоступны — BLOCKED). Runs
   `49010561780`/`49010562107` (SHA `3ede954c…`) не стартовали из-за billing — это
   не compile/link результат; с 18.12.2026 macOS runners снова выполняются.
2. Автоматический запуск реализован патчами только для job `simulator-runtime`;
   runtime-результат — в «Статусы gates». В upstream `IOS_LaunchDialog()` в
   `launcher_main/ios/Launchdiag.m` блокирует main run loop до нажатия кнопки
   «Start» в `UIAlertView` (аргументы командной строки вводятся в текстовом поле,
   по умолчанию `-dev 2 -log`). `ci/phase3-ios/patch_ios_unattended.py` при
   заданном `IOS_AUTOSTART_ARGS` обходит alert, `settings.bin` и ожидание run
   loop, командная строка берётся из переменной; без переменной файл ведёт себя
   как раньше. `patch_ios_simulator.py` retarget'ит `scripts/ios/build-deps.sh`,
   `package-ipa.sh`, `ios.toolchain.cmake` и `Info.plist` на Simulator
   (`xcrun --sdk iphonesimulator`, `aarch64-apple-ios-simulator`,
   `./waf configure --ios --simulator --togles --angle`). Device job компилирует
   немодифицированный диалог; на физическом устройстве signing/provisioning
   недоступны, диалоговый запуск не проверялся.
3. Upstream ANGLE fetch script tag не закрепляет checksum. Project verifier
   закрепляет оба release digest. Frameworks требуют iOS 16.0, upstream compile
   flags/SDL target равны 12.0; движок грузит их через `dlopen`, поэтому
   несовпадение deployment target проявится в runtime на устройствах с iOS < 16.
4. Локальный Windows checkout не содержит Xcode/SDK/Simulator. Remote macOS runs
   используют SHA-256-safe GitHub tarball transport; renderer gates выполняются
   в GitHub Actions.
5. Mach-O metadata собранного движка и engine-only IPA зафиксированы в
   artifacts runs `50286426404` и `50315233019` (`reports/engine-mach-o.txt`,
   `reports/engine-bundle.txt`, `reports/engine-SHA256SUMS.txt`, IPA в
   `build/phase3/ipa/`) — VERIFIED, PENDING снят: 29 бинарников `arm64`,
   platform `IOS`, install names `@rpath/<name>.dylib`, rpath `@loader_path`,
   ad-hoc подпись валидна. Полный граф (launcher/engine AppSystems, filesystem,
   cvar, `shaderlib`/`stdshaders`, VTF, bitmap, tiers) слинкован без фиктивных
   symbols, но это не runtime evidence.
6. UIKit event loop: по исходникам pin'а и vendored SDL 2.0.17 второй event
   loop движок не создаёт — `SDL_main` (переименованный `main()` из
   `launcher_main/main.cpp`) выполняется на главном потоке внутри
   `UIKit`-приложения (`SDL_uikitappdelegate.m:341–361, 421–422`), после
   возврата `SDL_main` процесс остаётся в run loop (`exit` закомментирован,
   `:360`). Наблюдено в run `50378640944`: после `AppSystem stage=SHUTDOWN`
   процесс жил, пока его не завершил `simctl terminate`. Закрыто
   `ci/phase3-ios/patch_ios_exit_after_launcher.py` — VERIFIED в Simulator run
   `50409997806` (`the process ended by itself` в обоих стартах; разбор — в
   `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, ADR 0007). Открытый runtime-вопрос:
   удерживает ли alert `Error()` (`UIAlertController` во вложенном run loop,
   `SDL_uikitmessagebox.m:39–53`) главный поток в headless Simulator так же,
   как на устройстве. На unattended-старте message box SDL пропускается
   (`patch_ios_unattended.py` при заданном `IOS_AUTOSTART_ARGS`) — VERIFIED в
   Simulator run `50409997806`: lifecycle-старт с `Error()` на пути launcher'а
   message box не держит.

## Следующий технический этап

1. Выполнено: reports runs `50286426404` и `50315233019` разобраны
   (`reports/engine-mach-o.txt`: `lipo -archs`, `vtool -show-build`, `otool -L`,
   `otool -l`, `nm -u`; `reports/engine-bundle.txt`: `codesign`;
   `reports/engine-SHA256SUMS.txt`) — факты в `MILESTONE_1B_FINAL_RESULTS.md`,
   раздел C.
2. Simulator runtime gate (M1B-C): Simulator-сборки зависимостей и
   `SDL2.framework`, ANGLE Simulator frameworks, `./waf configure --ios
   --simulator --togles --angle` и unattended-запуск без диалога реализованы и
   выполнены в runs `50319061312`, `50354278638`, `50378640944`; `boot_diag.log`,
   unified logs, screenshot и crash reports собираются через `simctl`. Закрытые
   дефекты запуска, каждый проверен следующим прогоном: подпись Simulator bundle
   без entitlements (`7afeab08…`; run `50354278638` дошёл до `main()`), re-exec
   `main()` (`7a7a48ee…`; run `50378640944` дошёл до `LauncherMain()`).
   Порядок ранней инициализации (pinned `launcher/launcher.cpp`), VERIFIED в run
   `50378640944` до `PreInit()`: `CSourceAppSystemGroup::Create()` загружает все
   AppSystem-dylib и вызывает `SetShaderAPI("shaderapidx9.dylib")` ещё до того,
   как нужен game-контент, и пишет маркер в `Documents/boot_diag.log` на каждом
   шаге; `PreInit()` первым требует `gameinfo.txt` (рабочий каталог ---
   `Documents`). То есть загрузка полного AppSystem graph проверяется в CI без
   Valve-контента, а Material System `SetMode`/shader device — только после
   игрового каталога. Второй старт job'а `simulator-runtime` с fixture
   `ci/phase3-ios/fixtures/hl2/gameinfo.txt` и gate `--profile lifecycle`
   выполнен в run `50409997806`: `Init()` всех систем, игровое окно и
   устройство ToGLES пройдены, старт остановлен `Error()` на отсутствии
   материалов заставки (раздел об этом run'е выше). Дальше — стадия `order`
   gate и session gate в CI (NOT TESTED до push overlay), затем
   `CEngineAPI::MainLoop()` и освобождение после `Main()` — по игровым данным
   пользователя; план и статусы --- в
   `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`.
3. Только после реального создания graphics context/device/present с логами
   backend/API/renderer подключать Source AppSystems к существующему EngineHost.
   Source first frame остаётся отдельным gate и потребует Source-owned render
   operations, present, unified logs, screenshot и clean relaunch.

## Состояние на срез Milestone 2.1 (2026-12-19): путь ToGL+ANGLE и профиль D3D9METAL

Этот отчёт описывает путь ToGL+ANGLE (`./waf configure --ios --togles --angle`, вариант A по
`исторического задания M2.1–M3 (локальный архив)`). Он остаётся сборкой по умолчанию (`RENDERER=togles` в
`scripts/ios/package-ipa.sh`) и единственным путём, проверенным в CI: линковка и упаковка —
runs `50276074837`, `50280717009`; запуск в Simulator — runs `50378640944`, `50409997806`.
Статусы gates выше в Milestone 2.1 не менялись.

Milestone 2.1 выбрал целевой архитектурой Direct3D 9 → Metal через `libd3d9metal.a`
(`kanapitsas/mtld3d`, Zlib) и подготовил профиль D3D9METAL дерева upstream
(`ci/phase3-ios/patch_d3d9metal_profile.py`): `materialsystem/shaderapidx9` собирается как
настоящий D3D9-путь — без `DX_TO_GL_ABSTRACTION`, ToGL и ANGLE. Профиль проверен только
компиляцией на Linux-хосте без Apple SDK и unit-тестами; сборка для iOS, создание устройства
Direct3D 9 и кадр — **NOT TESTED**. Устройство ToGLES из run `50409997806` к профилю отношения
не имеет. Параметры и команды приведены в [руководстве по сборке](IOS_BUILD.md), архитектурное решение — в [ADR 0008](ADR/0008-device-d3d9metal.md).
