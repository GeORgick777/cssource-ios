# Отчёт Research C2 — слои Vulkan/GL и ограничения платформы iOS

Дата среза: 2026-12-19 (локальная ветка `main` проекта `af93129cba049e81e915587db03190cfe111cd37`; upstream pin `efda7d36c57215bcb0f1e676341e77c448b91a90`).
Роль: исследовательский отчёт группы источников Milestone 2.1 — входные данные для сравнения цепочек A-E (историческое задание M2.1–M3 (вне публичного дерева)); выбор цепочки остаётся за Lead.
Режим: read-only — клоны в `research/upstream/` не изменялись, сборок, тестов и запусков не было, сеть — только GET.
Статус: факты с указанием `файл:строки` или URL получены 2026-12-19 и отмечены **VERIFIED**; выводы без прогона — **LIKELY**; недоказуемое сейчас — **UNKNOWN**. Заявления сторонних проектов о работоспособности приведены как «заявлено» и не являются VERIFIED.
Методика: объёмы кода — файлы `.cpp/.h/.c` (для MoltenVK — все файлы каталога), строки включая пустые; каждая цитата `файл:строки` повторно сверена с источником 2026-12-19.

## Прочитанные клоны

| Клон | Ветка | HEAD | Дата HEAD | Тип клона |
|---|---|---|---|---|
| khronos-moltenvk | main | 5189f8de86ec365860f63bf1da736815cfaea5cd | 2026-10-13 | shallow (1 commit) |
| doitsujin-dxvk | master | 882df4655e72c71a1a3da22405c86104b0357878 | 2026-12-14 | shallow (1 commit); сабмодули не выкачаны — читались через `git ls-tree HEAD` и GitHub API |
| sdl | main | b08d543fe2fc7995e51dceb481cbc71fc7ad609c | 2026-12-11 | полный (23349 commits), раскладка SDL3 |
| source-engine-ios-render-build (pin проекта, справочно) | — | efda7d36c57215bcb0f1e676341e77c448b91a90 | 2026-12-02 | полный (1097 commits); сабмодули thirdparty `c5b901ec…` (выкачан), ivp `47533475…`, lib `86a66ee9…` (не выкачаны) |

Вне клонов (только сетевое чтение): ANGLE на `chromium.googlesource.com/angle/angle` (ветка `chromium/7151`, HEAD `df9c59dcacff7d186d00e3263a1aa68f8059137c`; `main` — `dd43f14fc4a2c80a01bf622e8d41a5bdb0e09342`), репозитории `kivy/angle-builder`, `ammaarreshi/Generals-Mac-iOS-iPad`, `fbraz3/dxvk`, `dedsec-reth0/mafia2-ios`, `actions/runner-images`, документация Apple.

## 1. Резюме

1. **VERIFIED** — MoltenVK остаётся рекомендованным Khronos вариантом Vulkan на iOS, хотя объявлен deprecated (`khronos-moltenvk/README.md:6-9`); HEAD `5189f8de…`, версия 1.4.3 (в разработке), Vulkan 1.4, Apache 2.0, минимальный iOS 15.0.
2. **VERIFIED** — MoltenVK компилирует шейдеры в рантайме: SPIR-V → MSL → `newLibraryWithSource:options:completionHandler:` (`MoltenVK/MoltenVK/GPUObjects/MVKShaderModule.mm:582-587`); Apple задаёт для этого вызова доступность с iOS 8.0. `MTLBinaryArchive` в исходниках MoltenVK не используется (grep, 0 совпадений).
3. **VERIFIED** — `bufferDeviceAddress` в MoltenVK доступен только на iOS 16.0+ (`MoltenVK/MoltenVK/Utility/MVKFoundation.cpp:139`); на более старых системах выводится предупреждение (`MVKInstance.mm:329-332`).
4. **VERIFIED** — DXVK 3.2.1 (`doitsujin-dxvk`, zlib) требует Vulkan 1.3 (`src/dxvk/dxvk_instance.h:12`) и жёстко требует ряд features, среди них `bufferDeviceAddress`, `vulkanMemoryModel`, `depthClipEnable`, `robustBufferAccess2`, `nullDescriptor` (`src/dxvk/dxvk_device_info.cpp:922,949,977,1038,1040`; проверка — `:791-816`). Следствие (**LIKELY**): связка DXVK + MoltenVK на iOS рассчитана на iOS 16+ и в нашем проекте не запускалась.
5. **VERIFIED** — DXVK не реализует D3DX (`src/d3d9/d3d9_util.cpp:7-27`), а Source 1 вызывает `D3DXCompileShader`, `D3DXCreateMatrixStack`, `D3DXCreateFont` и др. (`materialsystem/shaderapidx9/shaderapidx8.cpp:2212,2485,9599`); в pin проекта эти функции реализует только ToGL (`public/togles/linuxwin/dxabstract.h:1349-1410`).
6. **VERIFIED** — `shaderapidx9` в pin проекта Windows-ориентирован (60 строк условий препроцессора с `WIN32`, `LoadLibraryA("d3d9.dll")` — `materialsystem/shaderapidx9/shaderdevicedx8.cpp:150-158`); для iOS он собирался только в режиме `DX_TO_GL_ABSTRACTION` (ToGLES).
7. **VERIFIED** (файлы репозитория) — сторонний прецедент: `ammaarreshi/Generals-Mac-iOS-iPad` собирает DXVK 2.6.0 (fork `fbraz3/dxvk`) под iPhoneOS через meson cross-file и патч загрузчика (`Patches/dxvk-ios.patch`, `cmake/meson-arm64-ios-cross.ini.in`), MoltenVK закреплён на `v1.4.1`, минимум iOS 16.0; работоспособность — заявлено.
8. **VERIFIED** — наш CI берёт ANGLE из готового релиза `kivy/angle-builder` `chromium-7151_rev1` (2025-06-26) с проверкой SHA-256 (`ci/phase3-ios/verify_angle_assets.py:16-29`); на iOS включается только Metal backend (`gni/angle.gni:183-186,188-193,201,204`).
9. **VERIFIED** — фреймворки ANGLE объявляют minimum iOS 16.0 при целевых 12.0 у движка (`docs/DEPENDENCY_STATUS.md:102`); ES 2.0/3.0 на Metal заявлены полными, ES 3.1 — нет (`README.md:11-16` ветки `chromium/7151`).
10. **VERIFIED** — движок использует SDL 2.0.17 (`thirdparty/SDL-src/include/SDL_version.h:60-62`); клон `sdl` — SDL3 3.5.0 (`include/SDL3/SDL_version.h:47,56,65`). SDL генерирует события жизненного цикла (`SDL_APP_WILLENTERBACKGROUND` и др.), но движок их не обрабатывает (0 совпадений вне `thirdparty/` и `dx9sdk/`).
11. **VERIFIED** — SDL 2.0.17 на iOS ищет `libvulkan.dylib` по голому имени или берёт путь из `SDL_VULKAN_LIBRARY` (`thirdparty/SDL-src/src/video/uikit/SDL_uikitvulkan.m:41-47,62-71`); для bundle нужен явный путь.
12. **VERIFIED** (Apple) — runtime-компиляция Metal-шейдеров разрешена (`makeLibrary(source:…)`, iOS 8.0+); entitlement'ы JIT (`com.apple.security.cs.allow-jit` и др.) существуют только для macOS; сторонний код на iOS выполняется только по provisioning profile (TN3125).
13. **VERIFIED** (Apple) — в фоне `applicationDidEnterBackground` даёт 5 секунд, затем приложение приостанавливается; после ухода в фон новые command buffers Metal завершаются ошибкой; лимит памяти зависит от устройства; `com.apple.developer.kernel.increased-memory-limit` — iOS 15.0+ и не на всех моделях.
14. **VERIFIED** (Apple) — Simulator исполняет Metal на GPU хоста с возможностями «похожими на Apple family 2», без отдельных depth/stencil-форматов и MSAA x2; проверка в Simulator не равна проверке на устройстве.
15. **VERIFIED** — runner `macos-15`: Xcode 16.4 по умолчанию, iOS SDK 18.0-18.5 и 26.0-26.2, симуляторы iOS 18.5/18.6/26.0/26.1/26.2, x64; meson, glslang и Vulkan SDK в описании образа не перечислены.
16. **LIKELY** — цепочка A (ToGLES → ANGLE → Metal) требует наименьшего объёма новой работы: графический граф слинкован, устройство создано в Simulator (`docs/DEPENDENCY_STATUS.md:26,103,106`); первый кадр — **NOT TESTED** (останов на `Error()` из-за отсутствующего фонового изображения).
17. **LIKELY** — цепочка C1 (D3D9 → DXVK → MoltenVK → Metal) реализуема на iOS 16+ и даёт более зрелый транслятор SM2/SM3, но требует cross-сборку DXVK и MoltenVK, патч загрузчика, D3DX-заглушки и сборку `shaderapidx9` без GL-абстракции — в проекте **NOT STARTED**.
18. **VERIFIED** — в pin проекта нет Vulkan- и Metal-шейдерного API (в `materialsystem/` только `shaderapidx9`, `shaderapiempty`, `shaderlib`, `stdshaders`, `xbox`): цепочки C2 и D означают написание нового `IShaderAPI`.
19. **UNKNOWN** — потребности в памяти и производительность всех цепочек на устройстве, холодное время сборки MoltenVK, точный commit ANGLE внутри бинарника `kivy/angle-builder`, прохождение проверок DXVK 3.2.1 поверх MoltenVK.

## 2. Сводка источников

### 2.1 MoltenVK (`khronos-moltenvk`, HEAD `5189f8de…`, 2026-10-13)

| Поле | Значение |
|---|---|
| Назначение | Реализация Vulkan 1.4 поверх Metal (`README.md:52-62`) |
| Архитектура | Слой: объекты Vulkan → объекты Metal (`MVKDevice.mm`, `MVKPipeline.mm`, `MVKShaderModule.mm` в `MoltenVK/MoltenVK/GPUObjects/`); SPIR-V → MSL автоматически (`README.md:60-62`), зависимость SPIRV-Cross закреплена (`ExternalRevisions/SPIRV-Cross_repo_revision`) |
| Технологии | Objective-C++, C++17 (`CMakeLists.txt:76`); проект Xcode либо CMake (`CMakeLists.txt:10`) |
| Платформы | macOS, iOS, tvOS, visionOS, Simulator, Mac Catalyst (`README.md:52-58,189-190`) |
| Графические API | Вход — Vulkan 1.4 (`MoltenVK/MoltenVK/Utility/MVKEnvironment.h:65`), выход — Metal; поверхность через `VK_EXT_metal_surface` над `CAMetalLayer` (`Docs/MoltenVK_Runtime_UserGuide.md:434-438`); расширение `VK_KHR_portability_subset` в списке поддерживаемых (`Docs/MoltenVK_Runtime_UserGuide.md:283,456-462`) |
| Способ интеграции | Динамический `MoltenVK.framework` в `Frameworks/` приложения; готовый архив `MoltenVK-ios.tar` в релизах (GitHub API, v1.4.2); сборка `make ios` и `make iossim` (`Makefile:55-69`) |
| Ключевые компоненты | `MoltenVK/MoltenVK` — 117 файлов (64 `.h`, 42 `.mm`, 5 `.def`, 3 `.m`, 2 `.cpp`, 1 `.hpp`), 60 838 строк; `MVKShaderModule.mm` (`:499-544` разбор magic number, `:582-587` компиляция), `MVKPipeline.mm:3034` (`newRenderPipelineStateWithDescriptor`), `MVKDevice.mm:4970-5015` (`getMTLCompileOptions`) |
| Зависимости | cereal, Vulkan-Headers, SPIRV-Cross, SPIRV-Tools, SPIRV-Headers, Vulkan-Tools, Volk (`ExternalRevisions/README.md:30-38`); SHA закреплены в `ExternalRevisions/*_repo_revision`; Xcode >= 15.0.1 (`README.md:186`) |
| Ограничения | Минимальный iOS 15.0 (`Docs/MoltenVK_Runtime_UserGuide.md:193`, `MoltenVK/MoltenVK.xcodeproj/project.pbxproj:2626`); `bufferDeviceAddress` только iOS 16.0+ (`MVKFoundation.cpp:139`); PVRTC только через host-visible memory, нет pipeline statistics query, `VkAllocationCallbacks` игнорируются, Vulkan Layers не загружаются (`Docs/MoltenVK_Runtime_UserGuide.md:689-700`) |
| Лицензия | Apache 2.0 (`LICENSE:1-3`) |
| Состояние | Deprecated (объявление Khronos), поддержка сообществом; для iOS — рекомендованный вариант (`README.md:6-9`) |
| Последние изменения | HEAD `5189f8de…` 2026-10-13 (merge #2832); GitHub releases: v1.4.2 — 2026-07-24, v1.4.1 — 2025-11-30, v1.4.0 — 2025-08-20; `Docs/Whats_New.md` указывает 2026-07-20, 2025-11-24 и 2025-08-20 (`:38,104,175`); 1.4.3 — «Released TBD» (`Docs/Whats_New.md:16-19`) |
| Применимые решения | Vulkan-слой цепочки C (раздел 4.1) |

### 2.2 DXVK (`doitsujin-dxvk`, HEAD `882df465…`, 2026-12-14)

| Поле | Значение |
|---|---|
| Назначение | Реализация D3D8/9/10/11 и DXGI поверх Vulkan (`meson_options.txt:1-5`) |
| Архитектура | Клиентские модули (`d3d9`, `d3d11`, `dxgi`, …) → общий слой `dxvk` (ресурсы, pipeline'ы, синхронизация) → `vulkan` (загрузчик) → WSI-драйвер на выбор (структура каталога `src`, `git ls-tree HEAD`) |
| Технологии | C++17, meson >= 0.58 (`meson.build:1`), glslang на этапе сборки (`meson.build:199-216`) |
| Платформы | Windows (основная) и native-сборки (`meson.build:55-184`); поддержки iOS в `src` нет (grep: нет `__iOS` и `TARGET_OS_`) |
| Графические API | Вход — D3D8/9/10/11, DXGI; выход — Vulkan >= 1.3 (`src/dxvk/dxvk_instance.h:12`) |
| Способ интеграции | DXVK Native: `DXVK_WSI_DRIVER` = `SDL3`, `SDL2` или `GLFW` (`README.md:167-184`); не-Windows ветка `meson.build:136-184` |
| Ключевые компоненты | `src/d3d9` (80 файлов, 31 267 строк), `src/dxvk` (132 файла, 73 512 строк); весь `src` — 480 файлов, 170 803 строки; `subprojects/dxbc-spirv` (транслятор SM2/SM3); `include/native/windows` (11 заголовков Windows-типов); `include/native/directx` (mingw-directx-headers) |
| Зависимости | Vulkan-Headers `6802bb47…`, SPIRV-Headers `04f10f65…`, mingw-directx-headers `9df86f23…`, dxbc-spirv `2ecf5bc9…` (MIT), glslang, libdisplay-info (`meson.build:51-53`) |
| Ограничения | Жёсткие требования к features (`src/dxvk/dxvk_device_info.cpp:791-816`); D3DX не реализован (`src/d3d9/d3d9_util.cpp:7-27`); загрузчик под `__APPLE__` знает только `libvulkan.1.dylib` и `libvulkan.dylib` (`src/vulkan/vulkan_loader.cpp:17-19`) |
| Лицензия | zlib (`LICENSE`) |
| Состояние | Активен: HEAD `882df465…` 2026-12-14; релиз v3.2.1 2026-12-08 (GitHub API) |
| Последние изменения | 3.2.1 — `meson.build:1`; в HEAD нет каталога `src/dxso` (транслятор вынесен в dxbc-spirv), он сохраняется в ветке 2.x |
| Применимые решения | Транслятор D3D9 для цепочки C1 (раздел 4.2) |

### 2.3 ANGLE и сборщик `kivy/angle-builder`

| Поле | Значение |
|---|---|
| Назначение | OpenGL ES 2.0/3.0/3.1 поверх Vulkan, desktop GL, D3D9/11 (`README.md:3-7` ветки `chromium/7151`); в таблице поддержки Metal — `complete` для ES 2.0/3.0 и пустая ячейка для ES 3.1 (`README.md:11-16`) |
| Архитектура | EGL/GLES front-end → translator GLSL → backend; на Apple включается Metal backend (`gni/angle.gni:204`) |
| Технологии | C++, GN/Ninja, Objective-C++; сборка под iOS-симулятор — «This is currently possible only from Chromium checkout» (`doc/DevSetup.md:182`, gn args — `:187-193`) |
| Платформы | macOS и iOS подтверждены конфигурацией сборки (`is_apple = is_mac \|\| is_ios`, `gni/angle.gni:90`); остальные в этой сессии не сверялись |
| Графические API | Вход — EGL, GLES 2.0/3.0 (ES 3.1 на Metal не заявлен — `README.md:15`); выход — Metal; Vulkan backend для iOS не включается (`gni/angle.gni:188-193`) |
| Способ интеграции | Готовые `libEGL.framework`, `libGLESv2.framework` в `Frameworks/` приложения, загрузка через `dlopen` (`appframework/sdlmgr.cpp:659-660`) |
| Ключевые компоненты | `src/libANGLE/renderer/metal/mtl_utils.mm` (`CreateShaderLibrary`, `:876-920`), `DisplayMtl.mm` (`:422-435`, `:719-722`) |
| Зависимости | Metal.framework, QuartzCore.framework (проверяются `otool -l` — `ci/phase3-ios/verify_angle_assets.py:111-113`) |
| Ограничения | Minimum iOS 16.0 в фреймворках (`docs/DEPENDENCY_STATUS.md:102`); на симуляторе ES <= 3.0 (`DisplayMtl.mm:424-428`), `max2DTextureSize` 8192 (`DisplayMtl.mm:721-722`) |
| Лицензия | BSD-style (`LICENSE`: «Copyright 2018 The ANGLE Project Authors»); сборщик — MIT |
| Состояние | В проекте **VERIFIED** (asset + Mach-O + загрузка в Simulator, run `50378640944`); кадр — **NOT TESTED** |
| Последние изменения | Релиз `chromium-7151_rev1` 2025-06-26; ветка `chromium/7151` — HEAD `df9c59dc…` 2025-05-07; `main` — `dd43f14f…` 2026-12-19 (не используется) |
| Применимые решения | GLES-слой цепочки A (раздел 4.4) |

### 2.4 SDL

| Поле | Клон `sdl` (HEAD `b08d543f…`) | Движок: `thirdparty/SDL-src` (`c5b901ec…`) |
|---|---|---|
| Назначение | Окно, ввод, звук, загрузка библиотек | То же |
| Версия | 3.5.0 (`include/SDL3/SDL_version.h:47,56,65`); релиз `release-3.4.22` 2026-12-01 | 2.0.17 (`include/SDL_version.h:60-62`) |
| Архитектура | C, видео-драйверы, в том числе `src/video/uikit/` | C, те же драйверы, API SDL2 |
| Технологии | C, CMake | C, CMake (`ci/phase3-ios/build_sdl_matrix.sh:45-58`) |
| Платформы | iOS — драйвер `uikit` (`src/video/uikit/`); полный перечень в этой сессии не сверялся | То же |
| Графические API (iOS) | EAGL/GLES <= 3.0 (`SDL_uikitopengles.m:112-133`), вид с `CAMetalLayer` (`SDL_uikitmetalview.m:41-44`), Vulkan через `vkCreateMetalSurfaceEXT` (`SDL_uikitvulkan.m:170-221`) | EAGL/GLES, вид с `CAMetalLayer`, `SDL_WINDOW_METAL = 0x20000000` (`include/SDL_video.h:128`), Vulkan (`SDL_uikitvulkan.m:41-97`) |
| Способ интеграции | В движок не интегрирован (справочник) | Статические библиотеки для iphoneos и iphonesimulator (`ci/phase3-ios/build_sdl_matrix.sh:45-60`) |
| Ключевые компоненты | `src/video/uikit/SDL_uikit{opengles,openglview,metalview,vulkan,appdelegate,events,viewcontroller}.m`, `src/events/SDL_events.c` | Те же файлы в раскладке SDL2 |
| Зависимости | — | UIKit, OpenGLES, QuartzCore, Metal; `VIDEO_VULKAN` по умолчанию ON на APPLE (`CMakeLists.txt:409`) |
| Ограничения | Загрузчик Vulkan — голое имя `libvulkan.dylib` (`SDL_uikitvulkan.m:40`) | Загрузчик Vulkan — `libvulkan.dylib` или `SDL_VULKAN_LIBRARY` (`SDL_uikitvulkan.m:41-47,62-64`); `SDL_GL_GetProcAddress` = `dlsym(RTLD_DEFAULT)` (`SDL_uikitopengles.m:61`) |
| Лицензия | В этой сессии не сверялась | zlib (`LICENSE.txt` — `docs/DEPENDENCY_STATUS.md:101`) |
| Состояние | Активен | Используется движком; **VERIFIED** (сборка, окно в Simulator) |
| Последние изменения | HEAD `b08d543f…` 2026-12-11 | Сабмодуль закреплён на `c5b901ec…` |
| Применимые решения | Эталон UIKit/Vulkan-кода; переход на SDL3 — REJECT (4.7) | 4.5 (жизненный цикл), 4.6 (Vulkan из bundle) |

### 2.5 Source 1 (pin `efda7d36…`) — графическая часть

| Поле | Значение |
|---|---|
| Назначение | Движок CS:S с iOS-сборкой: Material System + `shaderapidx9` + ToGLES |
| Архитектура | `IMaterialSystem` → `IShaderAPI` (`shaderapidx9`); при `DX_TO_GL_ABSTRACTION` вызовы D3D9 переводятся в GL/GLSL (`docs/ADR/0006-ios-renderer-backend.md:26-38`) |
| Технологии | C++, waf (`togles/wscript`), VPC (`materialsystem/shaderapidx9/shaderapidx9.vpc`); OpenGL ES через EGL |
| Платформы | Windows, Linux, macOS в upstream (условия `$WIN32` и `!$WIN32` в `shaderapidx9.vpc:62-75`, `#ifdef OSX` в `togles/linuxwin/glmgrbasics.cpp:36`); iOS — вилка `source-engine-ios-render-build` |
| Графические API | D3D9 (Windows), GL/GLES (ToGL/ToGLES); Vulkan- и Metal-шейдерного API нет |
| Способ интеграции | Собирается нашим CI: `libmaterialsystem.dylib`, `libshaderapidx9.dylib` (`docs/DEPENDENCY_STATUS.md:107`), `libtogl.dylib` (`docs/DEPENDENCY_STATUS.md:103`) |
| Ключевые компоненты | `materialsystem/shaderapidx9` (58 файлов, 55 725 строк), `togles/linuxwin` (19 файлов, 30 619 строк), `togl/linuxwin` (17 файлов, 28 810 строк), `materialsystem/stdshaders` (249 файлов, 49 836 строк) |
| Зависимости | SDL 2.0.17, ANGLE (EGL/GLES), заголовки `dx9sdk`, D3DX-функции из `public/togles/linuxwin/dxabstract.h:1349-1410` |
| Ограничения | D3D9-путь Windows-ориентирован: 60 строк условий препроцессора с `WIN32` в 36 файлах `shaderapidx9`, `LoadLibraryA("d3d9.dll")` (`shaderdevicedx8.cpp:150-158`); события жизненного цикла iOS движком не обрабатываются |
| Лицензия | В этом отчёте не исследовалась; см. `docs/LEGAL_AND_LICENSES.md` |
| Состояние | **PARTIAL**: compile + link **VERIFIED**, устройство ToGLES создано в Simulator (run `50409997806`), кадра нет (`docs/DEPENDENCY_STATUS.md:103,106`) |
| Последние изменения | Pin `efda7d36…` 2026-12-02 |
| Применимые решения | 4.3 (`shaderapidx9` на DXVK), 4.5 (жизненный цикл) |

### 2.6 Сторонние прецеденты DXVK → MoltenVK на iOS (заявлено, не VERIFIED)

| Поле | `ammaarreshi/Generals-Mac-iOS-iPad` | `dedsec-reth0/mafia2-ios` |
|---|---|---|
| Назначение | C&C Generals (D3D8) на iOS и iPadOS | Mafia II (D3D9) на iOS |
| Архитектура | D3D8 → DXVK → Vulkan → MoltenVK → Metal (`README.md:33-36`) | D3D9 → DXVK → MoltenVK → Metal (`apple/README.md:3-4`) |
| Технологии | meson cross-file, патч загрузчика | `apple/build-deps.sh macos ios iossim` (SDL2, DXVK d3d9 static, MoltenVK; `apple/README.md:7`) |
| Графические API | Вход D3D8, выход Metal | Вход D3D9, выход Metal |
| DXVK | Fork `fbraz3/dxvk`, branch `generalsx-macos-v2.6`, `46a3bc018bca…` (база 2.6.0, 4 коммита поверх upstream — GitHub compare; каталог `src/dxso` сохранён) | «Author's fork + `patches/dxvk-apple.patch`» (`apple/README.md:3-4`) |
| Способ интеграции | dylibs `libdxvk_d3d8`/`d3d9` и `MoltenVK.framework` в `Frameworks/` приложения (`Patches/dxvk-ios.patch:4-5`) | Статические DXVK d3d9 + MoltenVK (`apple/README.md:7`), Xcode-проект `apple/ios/MafiaII.xcodeproj` |
| Сборка | `cmake/meson-arm64-ios-cross.ini.in` (`-arch arm64 -isysroot @IOS_SDK@ -miphoneos-version-min=16.0`, `:21-24`) | Скрипты `apple/` |
| MoltenVK | `scripts/build/ios/fetch-moltenvk.sh:7-8` — `v1.4.1`, SHA-256 `54336b90…` | Входит в `build-deps.sh` |
| Конфигурация | `ios/config/dxvk.conf:5,10,14` (`d3d9.forceSamplerTypeSpecConstants = False`, `d3d9.samplerAnisotropy = 16`, `dxvk.logLevel = none`) | — |
| Ограничения | Минимальный iOS 16.0 задан в cross-file (`:21-24`); работает на iPhone/iPad — заявлено | iOS 17+; «Developed and tested on an iPhone 16 Pro Max» (`README.md:11,54`) |
| Лицензия | Код движка GPL v3 (`README.md:173`; GitHub API: `NOASSERTION`) | Не исследовалась |
| Состояние | Заявлено как работающее; 1759 звёзд (GitHub API, 2026-12-19) | Заявлено как работающее |
| Последние изменения | Fork `46a3bc018b…` — 2026-04-01; репозиторий `pushed_at` 2026-07-05 | Не сверялись |
| Применимое | Образец cross-file и патча загрузчика для 4.2 | Подтверждение применимости DXVK d3d9 на iOS (заявлено) |

## 3. Ответы на вопросы

### 3.1 Вопрос 1 — MoltenVK: поддержка iOS, сборка, шейдеры, ограничения, версия, лицензия, объём, время

- **VERIFIED** (поддержка iOS). Платформы и Simulator — `README.md:52-58,189-192`; минимальный iOS 15.0 — `Docs/MoltenVK_Runtime_UserGuide.md:193` и `IPHONEOS_DEPLOYMENT_TARGET = 15.0` — `MoltenVK/MoltenVK.xcodeproj/project.pbxproj:2626`.
- **VERIFIED** (сборка). `make ios` вызывает `xcodebuild … -scheme "MoltenVK (iOS only)" -destination generic/platform=iOS`, `make iossim` — для Simulator (`Makefile:55-69`); нужен Xcode >= 15.0.1 (`README.md:186`). Зависимости (`ExternalRevisions/README.md:30-38`) с закреплёнными SHA в `ExternalRevisions/*_repo_revision`: SPIRV-Cross `aa217aeb…`, Vulkan-Headers `e3b1eec0…`, SPIRV-Headers `29981f65…`, SPIRV-Tools `0d6fd73c…`, Volk `77689330…`, Vulkan-Tools `8c66b352…`, cereal `a56bad8b…`. Альтернатива — CMake (`CMakeLists.txt:10,63,76`).
- **VERIFIED** (время сборки). В CI самого MoltenVK (`.github/workflows/CI.yml:19-20`, кэш `External/build` — `:76-84`) для HEAD-коммита (run `38439630992`) job `MoltenVK (Xcode - ios)` занимает 138 с, из них «Fetch Dependencies (Use Built Cache)» 49 с и «Build MoltenVK» 73 с; job `all` — 722 с (GitHub API, 2026-12-19). Холодная сборка зависимостей — **UNKNOWN**. Без сборки: готовый `MoltenVK-ios.tar` релиза v1.4.2 (34 535 424 байта); так делает прецедент 2.6 (закреплены версия и SHA-256).
- **VERIFIED** (объём). `MoltenVK/MoltenVK` — 117 файлов, 60 838 строк (методика — в шапке).
- **VERIFIED** (шейдеры в рантайме). `vkCreateShaderModule` принимает SPIR-V, исходный текст MSL и скомпилированный бинарник MSL (`MoltenVK/MoltenVK/GPUObjects/MVKShaderModule.mm:499-544`: magic number `kMVKMagicNumberSPIRVCode` `:500`, `kMVKMagicNumberMSLSourceCode` `:511`, `kMVKMagicNumberMSLCompiledCode` `:527`, загрузка бинарника через `newLibraryWithData:` — `:263`). Для SPIR-V: преобразование в MSL, затем `newLibraryWithSource:options:completionHandler:` (`:582-587`); pipeline создаётся через `newRenderPipelineStateWithDescriptor` (`MVKPipeline.mm:3034`); `MTLCompileOptions` собираются на каждый шейдер (`MVKDevice.mm:4970-5015`). `VkPipelineCache` сериализует текст MSL, а не скомпилированные бинарники (`Docs/MoltenVK_Runtime_UserGuide.md:611-628`); `MTLBinaryArchive` в `MoltenVK/MoltenVK` не используется (grep по `.h/.cpp/.mm/.m`, 0 совпадений).
- **VERIFIED** (ограничения). Известные ограничения — `Docs/MoltenVK_Runtime_UserGuide.md:689-700`. Часть features зависит от ОС и GPU (`MoltenVK/MoltenVK/GPUObjects/MVKDevice.mm:155-244`): `subgroupSizeControl` и `computeFullSubgroups` — только при `simdPermute` или `quadPermute` (`:236-237`), `descriptorIndexing` (`:185`), `samplerMirrorClampToEdge` (`:176`). Расширения `VK_KHR_robustness2`, `VK_EXT_depth_clip_enable`, `VK_EXT_robustness2` объявлены (`MoltenVK/MoltenVK/Layers/MVKExtensions.def:97,139,174`); значения отдельных их features с требованиями DXVK не сверялись — **UNKNOWN**.
- **VERIFIED** (версия). 1.4.3 (`CMakeLists.txt:63`; `Docs/Whats_New.md:16-19`), Vulkan 1.4 (`MVKEnvironment.h:65`, `README.md:52`); заявленная приложению версия API ограничивается настройкой `apiVersionToAdvertise` (`MVKInstance.mm:302-306`).
- **VERIFIED** (лицензия). Apache 2.0 (`LICENSE:1-3`).

Предупреждение, которое получит Vulkan 1.3-приложение на iOS младше 16.0 — `MoltenVK/MoltenVK/GPUObjects/MVKInstance.mm:329-332`:

```cpp
// Warn if the Vulkan version requires buffer device address, but is not available.
if ( !mvkSupportsBufferDeviceAddress() && (MVK_VULKAN_API_VERSION_CONFORM(_appInfo.apiVersion) >= MVK_VULKAN_API_VERSION_CONFORM(VK_API_VERSION_1_3)) ) {
    reportWarning(VK_ERROR_FEATURE_NOT_PRESENT, "VkPhysicalDeviceVulkan12Features::bufferDeviceAddress is a mandatory feature as of Vulkan 1.3, but is not supported on this platform.");
}
```

### 3.2 Вопрос 2 — DXVK: состояние dxvk-native, заголовки Windows-типов, транслятор SM2/SM3, сборка, опции `d3d9.*`, связь с Source 1, пригодность для iOS arm64

- **VERIFIED** (состояние dxvk-native). «DXVK Native is a version of DXVK which allows it to be used natively without Wine»; WSI-драйвер задаётся явно через `DXVK_WSI_DRIVER` (`SDL3`, `SDL2`, `GLFW`) — `README.md:167-184`. Не-Windows ветка `meson.build:136-184`: include-пути `./include/native`, `./include/native/windows`, `./include/native/directx` (`:152-156`), WSI через pkg-config `sdl3`, `sdl2`, `glfw3` (`:158-169`), линковка `-static-libgcc -static-libstdc++` (`:180-183`). Опции — `meson_options.txt:1-11` (`enable_dxgi`, `enable_d3d8`…`enable_d3d11`, `native_glfw`, `native_sdl2`, `native_sdl3`, `native_xcb`, `native_wayland`). В комплекте есть `package-native.sh` и `build-arm64x.txt` (Windows ARM64EC); cross-file для iOS отсутствует.
- **VERIFIED** (заголовки Windows-типов). `include/native/windows` — 11 файлов; по `README.md:182` это «a slim set of Windows header definitions required for D3D9/11 and the MinGW headers for D3D9/11»; происхождение от Wine в этой сессии не подтверждалось — **UNKNOWN**. `LoadLibraryA` реализован как `dlopen(…, RTLD_NOW)`, `GetProcAddress` — как `dlsym` (`src/util/util_win32_compat.h:6-22`). Заголовки D3D9 приходят из сабмодуля `Joshua-Ashton/mingw-directx-headers` (`9df86f23…`), где `ID3DXConstantTable`, `D3DXDisassembleShader`, `D3DXGetShaderConstantTable`, `D3DXGetPixelShaderProfile`, `D3DXGetVertexShaderProfile` только объявлены (`d3dx9shader.h:128-130,351,354,377,412`).
- **VERIFIED** (транслятор SM2/SM3). Вынесен в сабмодуль `subprojects/dxbc-spirv` (`2ecf5bc9…`, MIT): namespace `dxbc_spv::sm3`, подключается в `src/d3d9/d3d9_shader.cpp:7-9`, используется в `src/d3d9/d3d9_device.cpp:7664-7669` и `src/d3d9/d3d9_fixed_function.cpp:100-101`. Каталога `src/dxso` в HEAD нет; он сохраняется в ветке 2.x (fork `fbraz3/dxvk` на базе 2.6.0: «macOS: avoid shadow sampler wrapper emission in DXSO path», 2026-03-13).
- **VERIFIED** (сборка). meson >= 0.58, C++17 (`meson.build:1`); glslang нужен на этапе сборки для встроенных шейдеров (`meson.build:199-216`, `--target-env vulkan1.3`). Флаги SSE (`-msse -msse2 -msse3 -mfpmath=sse`, `meson.build:12-16`) пропускаются через `get_supported_arguments` (`:191-192`) — на arm64 они отбрасываются (**LIKELY**). `dependency('libdisplay-info', fallback: …)` (`meson.build:51-53`) на iOS — **UNKNOWN**.
- **VERIFIED** (опции `d3d9.*`). Полный список читается в `src/d3d9/d3d9_options.cpp:36-113`: `d3d9.shaderModel` (по умолчанию 3, диапазон 0-3 — `:48,86`), `d3d9.maxAvailableMemory` 4096 (`:53`), `d3d9.floatEmulation` auto/strict/false/true (`:95-104`), `d3d9.useFP16` (`:106-111`), `DXVK_SHADER_DUMP_PATH` (`:113`). Пример рантайм-конфигурации из прецедента — `ios/config/dxvk.conf:5,10,14`.
- **VERIFIED** (связь с Source 1). D3D9-путь движка создаёт устройство через `Direct3DCreate9(D3D_SDK_VERSION)` (`materialsystem/shaderapidx9/shaderdevicedx8.cpp:187,195`), ветка с `LoadLibraryA("d3d9.dll")` для D3D9Ex действует только под Windows (`:150-182`). Движок вызывает D3DX-функции, которых в DXVK нет: `D3DXCompileShader` (`shaderapidx8.cpp:2212,2223`), `D3DXCreateMatrixStack` (`:2485`), `D3DXCreateFont` (`:9599`), `D3DXGetShaderVersion` (`vertexshaderdx8.cpp:312,435`), `D3DXDisassembleShader` (`:1972,2124`), `D3DXGetPixelShaderProfile` (`d3d_async.h:529`). Их реализации есть только у ToGL (`public/togles/linuxwin/dxabstract.h:1349-1410`).
- **VERIFIED** (готовность к Apple в коде). Ветви `__APPLE__` в `src` есть в загрузчике (`src/vulkan/vulkan_loader.cpp:17-19`: `libvulkan.1.dylib`, `libvulkan.dylib`), в `src/util/util_env.cpp:13-15,108-115,150-151` (`pthread_setname_np(name)` — сигнатура Darwin) и в WSI-драйверах SDL2/SDL3/GLFW (имена dylib). В `src` нет `__iOS` и `TARGET_OS_`. Единственный `thread_local` — `src/util/thread.cpp:98`. Архитектурные ветви: `DXVK_ARCH_X86` в `src/d3d9/d3d9_constant_copy.cpp:293-396`, `__aarch64__` — в `src/util/util_bit.h:3-9`.
- **LIKELY** (пригодность для iOS arm64). Сама библиотека собирается под iPhoneOS с cross-file — заявлено прецедентом 2.6, чей патч `Patches/dxvk-ios.patch` (57 строк) меняет три места: список библиотек загрузчика (`:12-25`; в fork 2.6 до патча — `libvulkan.dylib`, `libvulkan.1.dylib`, `libMoltenVK.dylib` — `:23-25`), `SDL_PROC` для `SDL_GetWindowSizeInPixels` (`:26-36`) и замену `SDL_GetWindowSize` на `SDL_GetWindowSizeInPixels` для high-DPI (`:38-57`). Комментарий патча (`:17-19`): на iOS `dlopen` по голому имени не видит `Frameworks/` приложения; добавляются `@executable_path/Frameworks/MoltenVK.framework/MoltenVK` и `@executable_path/Frameworks/libMoltenVK.dylib` (`:20-22`). WSI: драйвер SDL3 подгружает `libSDL3.0.dylib` (`src/wsi/sdl3/wsi_platform_sdl3.cpp:13-23`), драйвер SDL2 — `libSDL2-2.0.0.dylib` (`src/wsi/sdl2/wsi_platform_sdl2.cpp:13-23`); наша SDL2 статическая — потребуется своя сборка WSI (**UNKNOWN**, объём).
- **UNKNOWN** (главный риск). Пройдёт ли DXVK 3.2.1 проверку устройства поверх MoltenVK. Обязательные features задаются третьим аргументом макроса `ENABLE_FEATURE` (`src/dxvk/dxvk_device_info.cpp:848-852`); среди них `bufferDeviceAddress` (`:922`), `vulkanMemoryModel` (`:949`), `depthClipEnable` (`:977`), `robustBufferAccess2` и `nullDescriptor` (`:1038,1040`). Непрошедшее устройство отбрасывается. MoltenVK задаёт `vulkanMemoryModel = true` (`MVKDevice.mm:217`), но `bufferDeviceAddress` даёт только с iOS 16.0. Прецедент использует DXVK 2.6.0, а не 3.2.1.

Проверка обязательных features — `doitsujin-dxvk/src/dxvk/dxvk_device_info.cpp:801-810`:

```cpp
    for (const auto& f : getFeatureList()) {
      if (f.featureRequired && !(*f.featureEnabled)) {
        std::string message = str::format("Device does not support required feature '", f.readableName, "'");

        if (f.extensionEnabled)
          message += str::format(" (extension: ", f.extensionEnabled->extensionName, ")");

        return message;
      }
    }
```

### 3.3 Вопрос 3 — ANGLE: как берёт наш CI, версия, Metal backend, ограничения iOS

- **VERIFIED** (как берёт CI). `ci/phase3-ios/verify_angle_assets.py:16-29` закрепляет тег `chromium-7151_rev1` и SHA-256 архивов: `angle-iphoneos-arm64.tar.gz` — `d2f50d8a…`, `angle-iphonesimulator-arm64.tar.gz` — `dc9ea8ca…`; загрузка с проверкой хеша (`:50-59`), обязательные заголовки EGL/GLES2/GLES3/KHR (`:86-88`), для `libEGL.framework` и `libGLESv2.framework` проверяются архитектура ровно `arm64` (`:100-102`), `MinimumOSVersion` (предупреждение, если выше 12.0 — `:103-110`) и load commands Metal и QuartzCore (`:111-113`). Workflow `.github/workflows/ios-milestone1b-renderer.yml:44` (`runs-on: macos-15`) копирует фреймворки в `$upstream/thirdparty/angle/include` и `$upstream/Frameworks` (`:123-149` устройство, `:254,338-356` симулятор). Движок загружает их через `dlopen("libEGL.framework/libEGL")` и `dlopen("libGLESv2.framework/libGLESv2")` (`appframework/sdlmgr.cpp:659-660`), патч — `ci/phase3-ios/patch_ios_angle_bundle_load.py`.
- **VERIFIED** (версия). У сборщика ветка по умолчанию — `chromium/7151` (`src/angle_builder/builder.py:55-60`); закреплён ли commit — не проверялось (**UNKNOWN**). Релиз `chromium-7151_rev1` опубликован 2025-06-26 (активы: `angle-iphoneos-arm64.tar.gz` 2 139 992 байта, `angle-iphonesimulator-arm64.tar.gz` 2 195 582 байта и др.). Ветка ANGLE `chromium/7151` — HEAD `df9c59dc…`, 2025-05-07, «M137: Vulkan: Driver workarounds on Qualcomm». Что бинарник собран именно с этого commit — **LIKELY** (из архива не доказывается). GN-аргументы сборщика: `is_component_build=false`, `angle_enable_wgpu=false` (`src/angle_builder/angle.py:149-151`), для iOS `target_os="ios" target_environment="device"` или `"simulator"`, `ios_enable_code_signing=false` (`:189-191,206-208`).
- **VERIFIED** (Metal backend). `angle_enable_metal = is_apple` (`gni/angle.gni:204`), `angle_enable_gl` исключает `is_ios` (`:183-186`), `angle_enable_gl_desktop_backend = !is_android && !is_ios` (`:201`), в условии `angle_enable_vulkan` iOS отсутствует (`:188-193`). Шейдеры компилируются в рантайме: `CreateShaderLibrary` → `newLibraryWithSource:options:error:` (`src/libANGLE/renderer/metal/mtl_utils.mm:876-920`), `MTLCompileOptions.preserveInvariance` (`:893-896`), `fastMathEnabled = false` (`:898-900`); есть загрузка из бинарников `CreateShaderLibraryFromBinary` (`newLibraryWithData`, `:934-950`) и `CreateShaderLibraryFromStaticBinary` (`:952`). Отладка: `ANGLE_METAL_PRINT_MSL_ENABLE=1` печатает транслированный MSL (`doc/MetalBackendShaders.md:16-25`).
- **VERIFIED** (ограничения iOS). ES 2.0 и ES 3.0 на Metal заявлены полными, ES 3.1 — нет (`README.md:11-16` ветки). На симуляторе `getMaxSupportedESVersion` возвращает ES 3.0 с пометкой «FIXME: None of the feature conditions are checked for simulator support» (`DisplayMtl.mm:424-428`); `maxVaryingVectors = 31 - 1` (`:719`), `max2DTextureSize = 8192` под `TARGET_OS_SIMULATOR` (`:721-722`). Сборка варианта для симулятора — «currently possible only from Chromium checkout» (`doc/DevSetup.md:182`). Фреймворки объявляют minimum iOS 16.0 при целевых 12.0 у движка (`docs/DEPENDENCY_STATUS.md:102`, `docs/ADR/0006-ios-renderer-backend.md:54-57`).
- **VERIFIED** (состояние в проекте). Хеши, лицензия, платформа, arm64, load commands проверены; фреймворки загружены процессом движка в Simulator (run `50378640944`, iOS Simulator 26.2, ANGLE Metal Renderer); устройство ToGLES создано (run `50409997806`); кадра нет — старт остановлен на `Error()` из-за отсутствующего фонового изображения; физическое устройство — **BLOCKED** (подпись, провижининг) (`docs/DEPENDENCY_STATUS.md:26,102-103,106`).

### 3.4 Вопрос 4 — SDL: версии, видео-подсистема iOS, события жизненного цикла, ограничения

- **VERIFIED** (версии). Клон — SDL3 3.5.0 (`include/SDL3/SDL_version.h:47,56,65`), последний релиз `release-3.4.22` от 2026-12-01. Движок — SDL 2.0.17 (`thirdparty/SDL-src/include/SDL_version.h:60-62`), сабмодуль `c5b901ec…`; наш CI собирает её статически для iphoneos и iphonesimulator с deployment target 12.0 (`ci/phase3-ios/build_sdl_matrix.sh:8,11-17,45-60`).
- **VERIFIED** (видео-подсистема iOS, SDL3). `UIKit_GL_GetProcAddress` = `dlsym(RTLD_DEFAULT, proc)` (`src/video/uikit/SDL_uikitopengles.m:55-61`); `UIKit_GL_LoadLibrary` принимает только `NULL` в качестве пути (`:83-91`); `UIKit_GL_CreateContext` создаёт EAGL-контекст и отклоняет GLES старше 3.0 (`:112-133`), sharegroup (`:139-142`), масштаб для high-DPI (`:144-149`); swap не прокачивает события намеренно (`:93-110`). Форматы цвета `kEAGLColorFormatSRGBA8`, `RGBA8`, `RGB565` (`SDL_uikitopenglview.m:97-105`). Вид с `CAMetalLayer` (`SDL_uikitmetalview.m:41-44,65-82,86-123`). Vulkan-функции подключаются в `SDL_uikitvideo.m:129-134`: загрузчик `libvulkan.dylib` и поверхность через `vkCreateMetalSurfaceEXT` (`SDL_uikitvulkan.m:40,170-221`).
- **VERIFIED** (SDL 2.0.17 в движке). `SDL_WINDOW_METAL = 0x20000000` (`include/SDL_video.h:128`). `UIKit_Vulkan_LoadLibrary` (`src/video/uikit/SDL_uikitvulkan.m:49-97`): путь из `SDL_VULKAN_LIBRARY`, иначе статический `vkGetInstanceProcAddr` через `dlsym(RTLD_DEFAULT)`, иначе `libvulkan.dylib` (`:41-47,62-71`), загрузка через `SDL_LoadObject` (`:90-93`). `VIDEO_VULKAN` в CMake по умолчанию ON на APPLE (`CMakeLists.txt:409`), наш CI флаг не меняет (`build_sdl_matrix.sh:45-58`). Vulkan- и Metal-хуки — `src/video/uikit/SDL_uikitvideo.m:127-132,136-139`. `SDL_iPhoneSetAnimationCallback` (`SDL_uikitwindow.m:474`), `CADisplayLink` (`SDL_uikitviewcontroller.m:152,178`), `applicationWillTerminate` (`SDL_uikitappdelegate.m:454`), `SDL_WINDOW_ALLOW_HIGHDPI` (`SDL_uikitopengles.m:169`, `SDL_uikitmetalview.m:82`).
- **VERIFIED** (события жизненного цикла). SDL3: `sceneDidBecomeActive` → `SDL_OnApplicationDidEnterForeground`, `sceneWillResignActive` → `WillEnterBackground`, `sceneWillEnterForeground`, `sceneDidEnterBackground` (`SDL_uikitappdelegate.m:495-525`); `applicationWillTerminate` → `SDL_OnApplicationWillTerminate` (`SDL_uikitevents.m:61,98-100`); события `SDL_EVENT_TERMINATING`, `SDL_EVENT_LOW_MEMORY`, `SDL_EVENT_WILL_ENTER_BACKGROUND`, `SDL_EVENT_DID_ENTER_BACKGROUND`, `SDL_EVENT_WILL_ENTER_FOREGROUND`, `SDL_EVENT_DID_ENTER_FOREGROUND` (`src/events/SDL_events.c:529-539,2066-2071`). SDL 2.0.17: `SDL_OnApplicationWillTerminate`, `SDL_OnApplicationDidReceiveMemoryWarning` и соседние отправляют `SDL_APP_TERMINATING`, `SDL_APP_LOWMEMORY`, `SDL_APP_WILLENTERBACKGROUND` и др. (`src/video/SDL_video.c:4344-4354`). Движок: вне `thirdparty/` и `dx9sdk/` в 12 412 файлах `*.cpp,*.h,*.m,*.mm,*.c` нет ни одного обработчика `SDL_APP_*` и `os_proc_available_memory` — **VERIFIED** (grep).
- **VERIFIED** (использование движком). `SDL_Init(SDL_INIT_VIDEO)` (`appframework/sdlmgr.cpp:563-566`), `SDL_GL_LoadLibrary` (`:575-579`), окно с `SDL_WINDOW_HIDDEN`, `SDL_WINDOW_METAL`, `SDL_WINDOW_ALLOW_HIGHDPI` при ANGLE (`:880-890`), EGL через `EGL_PLATFORM_ANGLE_TYPE_METAL_ANGLE`, `eglGetPlatformDisplay`, `eglInitialize` (`:941-969`).
- **VERIFIED** (ограничения). Desktop GL на iOS через SDL недоступен — только EAGL/GLES; адреса GL-функций только через `dlsym(RTLD_DEFAULT)`; загрузчик Vulkan по голому имени. Обновление движка до SDL3 — вне объёма задачи (раздел 4.7).

### 3.5 Вопрос 5 — ограничения iOS, значимые для Source 1

- **VERIFIED** (Apple, `dlopen`). Страница ручной справки iOS: поиск библиотеки идёт по `$LD_LIBRARY_PATH`, `$DYLD_LIBRARY_PATH`, текущему каталогу, `$DYLD_FALLBACK_LIBRARY_PATH` (`https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/dlopen.3.html`). Прямого утверждения «только из bundle» в документации Apple не найдено — **LIKELY** по стороннему утверждению («iOS confines `dlopen` to the app bundle» — `Generals-Mac-iOS-iPad/README.md:36`) и по подписи кода: «Apple platforms, except macOS, won't run arbitrary third-party code. All execution of third-party code must be authorized by Apple» в форме provisioning profile (`https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles`). В проекте загрузка ANGLE из bundle **VERIFIED** в Simulator (run `50378640944`); на устройстве — **BLOCKED** (подпись).
- **VERIFIED** (Apple, JIT и W^X). Entitlement'ы `com.apple.security.cs.allow-jit` («may create writable and executable memory using the `MAP_JIT` flag»), `com.apple.security.cs.allow-unsigned-executable-memory`, `com.apple.security.cs.disable-executable-page-protection` имеют платформу только macOS 10.7 (метаданные страниц). Официальная формулировка про W^X на iOS не получена: страницы Apple Platform Security на `support.apple.com` отдают содержимое скриптом — **UNKNOWN**. Для задачи не критично: движку JIT не нужен, единственный код рантайм-патчинга `togles/linuxwin/mach_override.c` содержит только ветви x86 и ppc (`:26,113,121`) и его вызов закомментирован (`togles/linuxwin/glmgr.cpp:2711-2721`).
- **VERIFIED** (Apple, компиляция шейдеров Metal). «Asynchronously creates a Metal library instance by compiling the functions in a source string», iOS 8.0+ (`https://developer.apple.com/documentation/metal/mtldevice/makelibrary(source:options:completionhandler:)`); `MTLCompileOptions.preserveInvariance` и `MTLBinaryArchive` — iOS 14.0+. Этим пользуются и MoltenVK (`MVKShaderModule.mm:582-587`), и ANGLE (`mtl_utils.mm:919`).
- **VERIFIED** (Apple, память и jetsam). Лимит памяти зависит от устройства; при приближении к нему приложение получает уведомление (`https://developer.apple.com/documentation/xcode/reducing-your-app-s-memory-use`); «if you approach the memory limit of the device, you'll receive an EXC resource exception» (`https://developer.apple.com/videos/play/wwdc2018/416/`). `com.apple.developer.kernel.increased-memory-limit` — iOS 15.0+, «only available on some device models» (`https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.kernel.increased-memory-limit`). `os_proc_available_memory()` — iOS 13.0+, возвращает число байт до лимита (`https://developer.apple.com/documentation/os/os_proc_available_memory`). Числовые лимиты моделей — **UNKNOWN**.
- **VERIFIED** (Apple, фон). `applicationDidEnterBackground` «has five seconds to perform any tasks and return», продление через `beginBackgroundTask(withName:expirationHandler:)`, «If you don't end your tasks in a timely manner, the system terminates your app» (`https://developer.apple.com/documentation/uikit/extending-your-app-s-background-execution-time`). «iOS and tvOS restrict a background app's access to the GPU»; после ухода в фон новый command buffer завершается ошибкой (`https://developer.apple.com/documentation/metal/preparing-your-metal-app-to-run-in-the-background`).
- **VERIFIED** (Apple, Simulator). Simulator направляет вызовы Metal на GPU хоста, возможности «similar to an Apple family 2 GPU»; только unified depth/stencil-форматы, без MSAA с sample count 2, без `MTLPixelFormat.r8Unorm_srgb`, `b5g6r5Unorm`, `a1bgr5Unorm`, `abgr4Unorm` (`https://developer.apple.com/documentation/metal/developing-metal-apps-that-run-in-simulator`).
- **VERIFIED** (runner, 2026-12-19). `macos-15`: образ 20261207.0896.2, macOS 15.8.3, Xcode 16.4 по умолчанию, iOS SDK 18.0-18.5 и 26.0-26.2, симуляторы iOS 18.5/18.6/26.0/26.1/26.2 (`https://raw.githubusercontent.com/actions/runner-images/main/images/macos/macos-15-Readme.md`, строки 10,12,169,186-193,262-266); устаревание образа объявлено с 2027-08-02, поддержка прекращается 2027-11-29 (`:3`). `macos-26`: образ 20261208.0923.1, macOS 26.7.3, Xcode 26.6 по умолчанию, iOS SDK 26.0-26.5, симуляторы iOS 26.2/26.4/26.5 (`macos-26-Readme.md`, строки 10,12,166,182-186,231-233). Оба образа — x64; в том же README перечислены arm64-образы `macOS 15 Arm64` и `macOS 26 Arm64` (`https://raw.githubusercontent.com/actions/runner-images/main/README.md`, строки 31-34). Ни в одном из двух описаний образа нет упоминаний meson, glslang и Vulkan. Наши workflow используют только `macos-15` (`.github/workflows/ios-phase3-bootstrap.yml:31`, `ios-phase2-link.yml:19`, `ios-milestone1b-renderer.yml:44,254`, `ios-arm64-build.yml:16`); подтверждены Xcode 16.4 и iOS SDK 18.5 (`docs/DEPENDENCY_STATUS.md:19`); симулятор выбирается как последний доступный iPhone (`ios-phase3-bootstrap.yml:215-231`). Минимальные версии MoltenVK (iOS 15.0) и ANGLE (16.0) выше минимального SDK образа — совместимы, но минимальная ОС приложения становится 16.0 (**LIKELY**).

### 3.6 Вопрос 6 — сравнение цепочек (только входные данные)

Место трансляции шейдеров в таблице — **VERIFIED** по коду; момент вызова (при создании шейдера или pipeline) — **LIKELY**, в этой сессии не трассировался.

| Цепочка | Слои между движком и GPU | Где и когда транслируются шейдеры | Устройство | Simulator | Объём новой работы (**LIKELY**) | Риски корректности |
|---|---|---|---|---|---|---|
| A — ToGL/ToGLES | ToGLES → EGL/GLES (ANGLE) → Metal | Токены DX9 → GLSL ES в `D3DToGL::TranslateShader` (`togles/linuxwin/dx9asmtogl2.cpp:3175`) при создании шейдера; GLSL ES → MSL транслятором ANGLE (`doc/MetalBackendShaders.md:3-4`); MSL → AIR через `newLibraryWithSource` (`mtl_utils.mm:919`) | **BLOCKED** (подпись) | **VERIFIED** до создания устройства; кадр **NOT TESTED** | Наименьший: довести до кадра, жизненный цикл, производительность | Две последовательные трансляции DX9 → GLSL ES → MSL; ограничения GLES 3.0 и ANGLE (uniform, varying, precision); актуальность ToGLES в upstream — **UNKNOWN** |
| B — D3D9 → Metal (mtld3d, tf2mt, source-recomp) | Один слой трансляции | Внутри слоя | **NOT STARTED** | **NOT STARTED** | Вне области этого отчёта (другие агенты) | Вне области |
| C1 — D3D9 → DXVK → MoltenVK → Metal | `shaderapidx9` → DXVK → MoltenVK → Metal | Токены DX9 → SPIR-V (`dxbc-spirv`, `sm3`) при создании шейдера DXVK; SPIR-V → MSL (SPIRV-Cross) при создании pipeline; MSL → AIR через `newLibraryWithSource` (`MVKShaderModule.mm:582-587`) | **NOT STARTED**; сторонний прецедент заявлен | **NOT STARTED** | Большой: cross-сборка DXVK и MoltenVK, патч загрузчика, D3DX-заглушки, `shaderapidx9` без GL-абстракции | Обязательные features DXVK (`bufferDeviceAddress` → iOS 16+); ограничения MoltenVK; `d3d9.maxAvailableMemory` 4096 против jetsam; три слоя трансляции состояния |
| C2 — свой Vulkan backend → MoltenVK | Новый `IShaderAPI` на Vulkan → MoltenVK | Токены DX9 → SPIR-V своим транслятором | **NOT STARTED** | **NOT STARTED** | Очень большой: Vulkan-API в pin нет | Вся корректность на нас плюс слой MoltenVK |
| D — нативный Metal backend | Новый `IShaderAPI` на Metal | Токены DX9 → MSL своим транслятором; MSL → AIR средствами Metal | **NOT STARTED** | **NOT STARTED** | Очень большой; ориентир — `shaderapidx9` + ToGLES (55 725 + 30 619 строк) | Вся корректность на нас; минимум слоёв |

Вариант E (комбинированная схема) по заданию вне области. Откуда берутся токены шейдеров (`.vcs`) в этой сессии не трассировалось — **UNKNOWN**; для цепочек C2 и D это не меняет вывод: готового Vulkan- или Metal-шейдерного API в pin нет.

## 4. Применимые решения

### 4.1 ADOPT — MoltenVK как Vulkan-слой (только для цепочки C)

| Пункт | Содержание |
|---|---|
| Источник | `KhronosGroup/MoltenVK`, HEAD `5189f8de…`, релиз v1.4.2 (`MoltenVK-ios.tar`) — **VERIFIED** |
| Файл, класс, функция | `Makefile:55-69` (`ios`, `iossim`), схема «MoltenVK (iOS only)»; в приложении — `MoltenVK.framework`; поверхность `vkCreateMetalSurfaceEXT` над `CAMetalLayer` |
| Какую проблему решает | Даёт Vulkan 1.3/1.4 на iOS без своего backend'а, трансляцию SPIR-V → MSL и runtime-компиляцию |
| Почему подходит | Поддерживает iOS и Simulator (`README.md:52-58,189-190`); Apache 2.0; для iOS рекомендован Khronos (`README.md:9`); применяется в сторонних iOS-портах (заявлено) |
| Что изменить | Добавить в CI загрузку релиза с фиксацией версии и SHA-256 по образцу `verify_angle_assets.py`; упаковать в `.ipa`; зафиксировать целевой iOS (15.0 без BDA, 16.0 с BDA) |
| Зависимости | Metal.framework, QuartzCore.framework; при сборке из исходников — Xcode >= 15.0.1 и семь зависимостей с SHA |
| Риски | Deprecated; `bufferDeviceAddress` только с iOS 16.0; на iOS не загружаются Vulkan Layers (валидация недоступна); лишний слой между DXVK и Metal |
| Как проверить | В Simulator: `VkInstance` с `VK_KHR_portability_subset`, поверхность через SDL2, вывод списка расширений и features; затем тот же прогон на устройстве после снятия блокера подписи |
| Файлы проекта | `ci/phase3-ios/` (новый `fetch_moltenvk.py`), `.github/workflows/ios-milestone1b-renderer.yml`, `docs/DEPENDENCY_STATUS.md`, `docs/ADR/0006-ios-renderer-backend.md` |

### 4.2 ADAPT — DXVK Native (только `d3d9`) для iOS arm64

| Пункт | Содержание |
|---|---|
| Источник | `doitsujin/dxvk` master `882df465…` (3.2.1) либо проверенная сторонними портами версия 2.6 (`fbraz3/dxvk`, `46a3bc018bca…`) |
| Файл, класс, функция | `src/vulkan/vulkan_loader.cpp:12-45` (имена библиотек), `src/util/util_win32_compat.h:6-22`, `src/wsi/sdl2/wsi_platform_sdl2.cpp:13-23`, `src/wsi/sdl3/wsi_platform_sdl3.cpp:13-23`, `meson.build:136-184`, `meson_options.txt:1-11` |
| Какую проблему решает | Готовый `IDirect3D9` и `IDirect3DDevice9` с трансляцией SM2/SM3 и эмуляцией fixed-function |
| Почему подходит | Native-режим без Wine (`README.md:167-184`); zlib; ветви `__APPLE__` для загрузчика и pthread уже есть; прецедент сборки под iPhoneOS (заявлено) |
| Что изменить | Cross-file для устройства и симулятора (`-arch arm64 -isysroot $SDK -miphoneos-version-min=16.0`); в список загрузчика добавить `@executable_path/Frameworks/MoltenVK.framework/MoltenVK`; WSI — `native_sdl2` со статической SDL2 (нужен `sdl2.pc`) или SDL3 с заменой на `SDL_GetWindowSizeInPixels`; собирать только `d3d9` |
| Зависимости | meson >= 0.58 и glslang (в описании образа runner не перечислены — ставить и закреплять), Vulkan-Headers, SPIRV-Headers, mingw-directx-headers, dxbc-spirv; в рантайме — MoltenVK (4.1) |
| Риски | Обязательные features 3.2.1 поверх MoltenVK не проверялись ни разу (**UNKNOWN**); `libdisplay-info` на iOS — **UNKNOWN**; `-static-libstdc++`; `d3d9.maxAvailableMemory` 4096 против лимита jetsam; производительность на мобильном GPU |
| Как проверить | Минимальное D3D9-приложение (устройство + очистка экрана) на DXVK + MoltenVK в Simulator с логом `DxvkDeviceCapabilities::logDeviceInfo` (`src/dxvk/dxvk_device_info.cpp:212`); затем кадр движка |
| Файлы проекта | `ci/phase3-ios/` (новые `build_dxvk_ios.sh` и cross-файлы), `.github/workflows/` (шаг в `ios-milestone1b-renderer.yml`), `docs/DEPENDENCY_STATUS.md`, `docs/LEGAL_AND_LICENSES.md` |

### 4.3 ADAPT — `materialsystem/shaderapidx9` на DXVK без `DX_TO_GL_ABSTRACTION` и REIMPLEMENT D3DX-заглушек

| Пункт | Содержание |
|---|---|
| Источник | Pin проекта: `materialsystem/shaderapidx9` (58 файлов, 55 725 строк), `shaderapidx9.vpc` |
| Файл, класс, функция | `shaderdevicedx8.cpp:150-197` (`Direct3DCreate9`), `shaderapidx8.cpp:2212,2223,2485,9599`, `vertexshaderdx8.cpp:312,435,966,1852-1904,1972,2124`, `d3d_async.h:529`; готовые реализации — `public/togles/linuxwin/dxabstract.h:1349-1410` |
| Какую проблему решает | Переводит движок с эмуляции D3D9 через GL на настоящий D3D9-интерфейс, который потребляет DXVK |
| Почему подходит | Тот же `IShaderAPI`, что уже собирается и регистрируется в проекте; vpc уже различает `$WIN32` и `$GL` (`recording.cpp` и `wmi.cpp` — `[$WIN32 && !$GL]`, `:62,73`) |
| Что изменить | Include-пути `dx9sdk/include` (`shaderapidx9.vpc:80-89`) заменить заголовками DXVK; добавить заглушки `D3DXCompileShader`, `D3DXCreateMatrixStack`, `D3DXCreateFont`, `D3DXGetShaderVersion`, `D3DXDisassembleShader`, `D3DXGetPixelShaderProfile`; разобрать 60 строк условий препроцессора с `WIN32`; `LoadLibraryA("d3d9.dll")` заменить статической линковкой |
| Зависимости | 4.1, 4.2, SDL2 (WSI) |
| Риски | `shaderapidx9` без GL-абстракции на iOS не собирался ни разу — объём **UNKNOWN**; несовпадение ABI структур dx9sdk и mingw-заголовков |
| Как проверить | Компиляция и линковка `shaderapidx9.dylib` для Simulator с `-Wl,-undefined,error` (так линкуются цели движка — `docs/DEPENDENCY_STATUS.md:105`), затем запуск до `materials->SetMode()` |
| Файлы проекта | `ci/phase3-ios/apply_phase3_patches.py`, `ci/phase3-ios/audit_renderer_backend.py`, `.github/workflows/ios-milestone1b-renderer.yml`, `docs/ADR/` |

### 4.4 ADOPT — ANGLE (уже используется; зафиксировать ограничения)

| Пункт | Содержание |
|---|---|
| Источник | ANGLE, ветка `chromium/7151` (`df9c59dc…`); бинарники `kivy/angle-builder`, тег `chromium-7151_rev1` |
| Файл, класс, функция | `ci/phase3-ios/verify_angle_assets.py:16-123`, `ci/phase3-ios/patch_ios_angle_bundle_load.py`, `.github/workflows/ios-milestone1b-renderer.yml:123-149,338-356`, `appframework/sdlmgr.cpp:659-660,941-969` |
| Какую проблему решает | На iOS нет системного GLES — ANGLE даёт EGL/GLES 3.0 поверх Metal |
| Почему подходит | Уже проверен по хешам, Mach-O и загрузке в Simulator (run `50378640944`); лицензии BSD и MIT |
| Что изменить | Записать в ADR минимальную ОС приложения 16.0 (сейчас 12.0 — `docs/ADR/0006-ios-renderer-backend.md:54-57`); обновление ветки ANGLE не требуется до первого кадра |
| Зависимости | Metal.framework, QuartzCore.framework |
| Риски | Commit внутри бинарника — **LIKELY**, не доказан; ES 3.1 отсутствует; бинарник выпускается сторонним репозиторием |
| Как проверить | Первый Source-кадр в Simulator, затем прогон на устройстве |
| Файлы проекта | `docs/DEPENDENCY_STATUS.md`, `docs/ADR/0006-ios-renderer-backend.md`, `ci/phase3-ios/` |

### 4.5 ADAPT — обработка жизненного цикла iOS в движке через SDL2

| Пункт | Содержание |
|---|---|
| Источник | SDL 2.0.17 (`thirdparty/SDL-src`); документация Apple о фоне и памяти (3.5) |
| Файл, класс, функция | `thirdparty/SDL-src/src/video/SDL_video.c:4344-4354` (`SDL_OnApplication*`), `SDL_uikitappdelegate.m:454`; в проекте — `ci/phase3-ios/EngineHost.cpp` и цикл событий `appframework/sdlmgr.cpp` |
| Какую проблему решает | При уходе в фон надо за 5 секунд прекратить работу; после фона Metal отклоняет command buffers; `SDL_APP_LOWMEMORY` игнорируется — угроза jetsam |
| Почему подходит | События уже генерирует SDL, нужен только обработчик |
| Что изменить | На `SDL_APP_WILLENTERBACKGROUND` — пауза рендера и звука, дождаться завершения последнего command buffer; на `SDL_APP_LOWMEMORY` — освободить кэши; логировать `os_proc_available_memory()`; рассмотреть entitlement `com.apple.developer.kernel.increased-memory-limit` |
| Зависимости | Нет |
| Риски | Source не рассчитан на приостановку (таймеры, потоки) — **UNKNOWN** |
| Как проверить | Тест в Simulator: сворачивание и возврат без завершения процесса, разбор лога `simctl` |
| Файлы проекта | `ci/phase3-ios/EngineHost.cpp`, `ci/phase3-ios/simulator_runtime.sh`, `ci/phase3-ios/check_phase3_sessions.py`, `docs/MILESTONE_2_ENGINE_LIFECYCLE.md` |

### 4.6 ADAPT — Vulkan-поверхность SDL2 из bundle (только если цепочка C идёт через SDL)

| Пункт | Содержание |
|---|---|
| Источник | SDL 2.0.17, `thirdparty/SDL-src/src/video/uikit/SDL_uikitvulkan.m` |
| Файл, класс, функция | `UIKit_Vulkan_LoadLibrary` (`:49-97`), `UIKit_Vulkan_CreateSurface`, `SDL_uikitvideo.m:127-132` |
| Какую проблему решает | Голое имя `libvulkan.dylib` не находится в `Frameworks/` приложения iOS |
| Почему подходит | SDL уже поддерживает явный путь и `SDL_VULKAN_LIBRARY`; `VIDEO_VULKAN` включён по умолчанию |
| Что изменить | Вызывать `SDL_Vulkan_LoadLibrary` с путём внутри bundle; проверить, что `UIKit_Vulkan_*` попали в статическую библиотеку |
| Зависимости | 4.1 |
| Риски | Связка SDL2 + `VK_EXT_metal_surface` на iOS не запускалась — **UNKNOWN** |
| Как проверить | `SDL_Vulkan_GetInstanceExtensions` в Simulator возвращает `VK_EXT_metal_surface` |
| Файлы проекта | `ci/phase3-ios/build_sdl_matrix.sh`, `.github/workflows/ios-milestone1b-renderer.yml` |

### 4.7 REJECT — переход движка на SDL3 в рамках этой задачи

| Пункт | Содержание |
|---|---|
| Причина отказа | Движок собран против API SDL2 (`SDL_iPhoneSetAnimationCallback`, dynapi; сабмодуль закреплён на `c5b901ec…`); SDL3 меняет имена функций и событий (`SDL_EVENT_*` вместо `SDL_APP_*`) и потребует портировать `appframework/sdlmgr.cpp` и inputsystem; для выбора графической цепочки пользы не даёт |
| Что сохранить | Клон `sdl` как эталон UIKit-кода: `SDL_uikitvulkan.m:170-221`, `SDL_uikitmetalview.m:41-123` |
| Условие пересмотра | Lead выбирает C1 с WSI-драйвером DXVK `SDL3` вместо `SDL2` |

### 4.8 REJECT — отдельный «нативный Vulkan backend» для Source 1 (цепочка C2)

| Пункт | Содержание |
|---|---|
| Причина отказа | В pin проекта нет ни Vulkan-, ни Metal-шейдерного API; это не адаптация, а новый `IShaderAPI` объёмом порядка `shaderapidx9` + ToGLES (55 725 + 30 619 строк — ориентир, **LIKELY**). Те же усилия в цепочке D дают меньше слоёв и полный контроль, поэтому C2 уступает D; окончательное решение — за Lead |

## 5. Открытые вопросы

| Вопрос | Что неизвестно | Как узнать |
|---|---|---|
| DXVK 3.2.1 поверх MoltenVK | Проходит ли `checkDeviceCompatibility` (все обязательные features, значения `VK_EXT_robustness2`) | Минимальный D3D9-прогон в Simulator с логом `logDeviceInfo`; иначе собирать версию 2.6 |
| Холодная сборка MoltenVK | Время сборки зависимостей на runner | Job без кэша с замером |
| Commit ANGLE в бинарнике | Совпадает ли сборка с `df9c59dc…` | Строка версии в `libGLESv2` либо собственная сборка по закреплённому SHA |
| `dlopen` на устройстве | Работает ли загрузка из `Frameworks/` на iPhone | Прогон на устройстве после снятия блокера подписи |
| W^X и JIT на iOS | Официальная формулировка Apple | Открыть `https://support.apple.com/guide/security/operating-system-integrity-secfdb4611d0/web` в браузере или PDF-версию руководства; для задачи не критично |
| Лимиты памяти моделей | Число байт для нашего приложения | `os_proc_available_memory()` на устройстве с entitlement и без |
| Объём портирования `shaderapidx9` | Сколько кода за 60 строками условий `WIN32` придётся чинить без GL-абстракции | Пробная сборка для Simulator |
| Cross-сборка DXVK | `libdisplay-info`, `-static-libstdc++`, набор meson и glslang на runner | Пробная cross-сборка по образцу `meson-arm64-ios-cross.ini.in` |
| Происхождение `include/native/windows` | Свои заголовки DXVK Native или унаследованные от Wine | `git log` каталога в полном клоне DXVK |
| SDL2 и Vulkan на iOS | Поведение `UIKit_Vulkan_*` с MoltenVK в Simulator | Проверка из 4.6 |
| Цепочка B | mtld3d, tf2mt, source-recomp | Отчёты других агентов; в этот отчёт не входят |
