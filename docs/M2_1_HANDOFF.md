# M2.1 — передача состояния: профиль D3D9METAL

Дата среза: 2026-12-19 (локальная ветка `main` — commit `ee1bca5cdbdb935ba31c7adba3f8cb79638aa5a0`, не опубликован; tip `origin/main` — `b10aa71e0b0dfa30e752fe43709a3887401fb46547d0b9c8dc67c7449ade9b93`; upstream pin `efda7d36c57215bcb0f1e676341e77c448b91a90`, submodule `thirdparty` — `c5b901ecef515ea068fa8b8a19ca5cd5353905cb`; `kanapitsas/mtld3d` — `101f37d3d45c760e95e20176f758b9d309c23885`).
Статус: **PARTIAL** — аудит, исследование и сравнение вариантов сделаны, целевой вариант B (Direct3D 9 → Metal через `libd3d9metal.a`) выбран, профиль дерева upstream подготовлен и проверен unit-тестами и компиляцией на Linux-хосте; ADR 0008: `docs/ADR/0008-device-d3d9metal.md`, сборка для iOS, создание устройства Direct3D 9 и кадр не выполнялись.
Роль: документ передачи — состояние Milestone 2.1 и доказательства решения [ADR 0008](./ADR/0008-device-d3d9metal.md).

Документ следует `docs/REPORT_FORMAT.md` добровольно (тест формата его не читает). Задание о безопасной остановке просит разделять «VERIFIED, INFERRED и UNRESOLVED»; здесь это термины словаря проекта: VERIFIED — **VERIFIED**, INFERRED — **LIKELY** (вывод из кода, которого не показал ни один прогон), UNRESOLVED — **UNKNOWN** (не исследовано) либо **BLOCKED** (не выполнено внешнее условие). Уровень доказательства указан рядом с каждым **VERIFIED**; всё, что ниже названо «Linux-хост», получено на Windows-машине в WSL Ubuntu (`clang++` 21.1.8, `python3` 3.14.4) без Apple SDK.
> Исторический срез. Текущая приёмка устройства: [Milestone 3](MILESTONE_3_RESULTS.md).

## 1. Границы: что этот документ не заявляет

- Сборки для iOS нет. Всё, что скомпилировано, собрано `clang++` под LP64 на Linux-хосте: это те же решения препроцессора и тот же C++, что у цели `aarch64-apple-ios`, а не сборка приложения.
- Профиль D3D9METAL не является рабочим renderer'ом: устройство Direct3D 9 не создавалось ни разу, кадр не получен — **NOT TESTED**.
- `libd3d9metal.a` в этой итерации не собиралась: `ci/phase3-ios/build_d3d9metal.sh` выполнялся только на стенде unit-тестов с подставными инструментами.
- Ни один job ни одного workflow профиль не применяет и не собирает.
- Результаты CI и Simulator (runs `50276074837`, `50280717009`, `50378640944`, `50409997806`) относятся к пути ToGL+ANGLE и на профиль не переносятся.
- Решение о варианте B и цели iPhoneOS ARM64 принято в [ADR 0008](./ADR/0008-device-d3d9metal.md).
- Числа тестов и прогонов — из прогонов на дату среза (раздел 12), а не из памяти.

## 2. Критерии Milestone 2.1

Обязательные результаты — `исторического задания M2.1–M3 (локальный архив)`.

| Критерий | Статус | Доказательство |
|---|---|---|
| Завершённый аудит существующей графической подсистемы | **VERIFIED** | `docs/research/m2_1/report-D-graphics-audit.md`: закреплённое дерево `efda7d36…`, патчи CI, workflow'ы |
| Исследование основных источников | **VERIFIED** | отчёты A, B, C1, C2 (`docs/research/m2_1/README.md`): чтение исходников закреплённых ревизий, без сборок и запусков |
| Сравнительный анализ графических технологий | **VERIFIED** | отчёты C1 и C2: варианты A–E (`исторического задания M2.1–M3 (локальный архив)`) |
| Принятое архитектурное решение | **VERIFIED** | вариант B закреплён в [ADR 0008](./ADR/0008-device-d3d9metal.md) |
| ADR | **VERIFIED** | Решение записано в [ADR 0008](./ADR/0008-device-d3d9metal.md); запуск на устройстве остаётся непроверенным |
| Реальные изменения в исходниках | **PARTIAL** | профиль применяется к экспорту pin'а и даёт одно дерево в любом порядке с патчами workflow (**VERIFIED**, Linux-хост: композиция rc=0, `a1_a2_differ` 0); в сборке и в CI не применялся (**NOT TESTED**) |
| Необходимые тесты | **PARTIAL** | 47 unit-тестов профиля проходят, 24 мутанта обнаружены (**VERIFIED**, хост); запуск на устройстве **NOT TESTED** |
| Проверка сборки доступными инструментами | **PARTIAL** | компиляция 330 из 333 unit профиля на Linux-хосте (**VERIFIED**); сборка waf для iOS — **BLOCKED** (нет macOS, раздел 13) |
| Обновлённый отчёт о состоянии Renderer | **VERIFIED** | `docs/MILESTONE_1B_RENDERER_BRINGUP.md:858-873`, строка Milestone 2.1 в `README.md`, `README.en.md`, `PROJECT_PLAN.md` |

Критерий завершения этапа — «реально внедрённая и проверяемая основа выбранного решения» (`исторического задания M2.1–M3 (локальный архив)`) — не достигнут: основа внедрена в дерево (патчем), но не в сборку.

## 3. Архитектура renderer pipeline (пункт 1 задания)

### 3.1. Два пути в закреплённом дереве

В дереве pin'а `materialsystem/shaderapidx9` умеет два способа рисовать. Windows-сборка говорит с Direct3D 9 через заголовки `dx9sdk` (`public/togl/rendermechanism.h`, ветка `USE_ACTUAL_DX` под `WIN32`). POSIX-сборка компилирует тот же код с `DX_TO_GL_ABSTRACTION` против ToGL (`togl`/`togles`) — C++-реализации интерфейсов D3D9 поверх OpenGL ES.

| | ToGL+ANGLE | D3D9METAL |
|---|---|---|
| Вариант по `исторического задания M2.1–M3 (локальный архив)` | A — ToGL / OpenGL compatibility (`:430`) | B — Direct3D 9 → Metal (`:434`) |
| Как собран `shaderapidx9` | `DX_TO_GL_ABSTRACTION`, `TOGLES`, `ANGLE` | настоящий D3D9-путь: заголовки `dx9sdk` + база Win32 модуля профиля |
| Слои между движком и Metal | ToGL → GLES3 → ANGLE → Metal | `libd3d9metal.a` (D3D9 и Metal в одной библиотеке) → `CAMetalLayer` |
| Команда waf | `./waf configure --ios --togles --angle` | `./waf configure --ios --d3d9metal` |
| `scripts/ios/package-ipa.sh` | `RENDERER=togles` (по умолчанию) | `RENDERER=d3d9metal` |
| Минимальная iOS | 12.0 (`scripts/waifulib/xcompile.py` pin'а) | 16.0 (раздел 9) |
| Фреймворки в bundle | SDL2, libEGL, libGLESv2 | SDL2; на линковке — Metal, QuartzCore, Foundation, MetalFX, CoreVideo, CoreFoundation |
| Уровень проверки | CI: линковка и упаковка для `hl2`/`cstrike` — **VERIFIED** (runs `50276074837`, `50280717009`); в Simulator (run `50409997806`) игровое окно и устройство ToGLES за `materials->SetMode()`; кадр Source не получен; устройство — **BLOCKED** | Linux-хост: компиляция unit и unit-тесты — **VERIFIED**; сборка для iOS, устройство и кадр — **NOT TESTED** |

Путь ToGL+ANGLE остаётся сборкой по умолчанию и единственным, проверенным в CI (`docs/MILESTONE_1B_RENDERER_BRINGUP.md:858-864`).

### 3.2. Цепочка D3D9METAL

`materialsystem` → `shaderapidx9` (настоящий D3D9-путь движка) → `libd3d9metal.a` (через обычные vtable `d3d9.h`, с ABI Win32) → `CAMetalLayer` игрового окна → Metal. Движок ставит библиотеке одну таблицу callback'ов хоста: `host.cpp` (`D3D9Metal_InitHost()` → `d3d9metal_init`), её вызов добавлен в `CShaderDeviceMgrDx8::Connect` перед `Direct3DCreate9Hook`, на жизнь процесса. Окно игры создаётся в `appframework/sdlmgr.cpp` пригодным для Metal-вида и несёт вид (`D3D9Metal_CreateWindowView`). ToGL, GL и ANGLE профилю не нужны; `thirdparty/angle` он не использует (**VERIFIED**, Linux-хост: pass'ы профиля компилируются в дереве без `thirdparty/angle/include`).

Состав профиля — каталог `ci/phase3-ios/d3d9metal/` (13 файлов, 72 635 байт), который патч ставит как `materialsystem/shaderapidx9/d3d9metal/`:

| Файл | Строк | Назначение |
|---|---|---|
| `d3d9metal.h` | 118 | контракт хоста библиотеки; единственный перенесённый файл — байт-в-байт `native/include/d3d9metal.h` mtld3d (`101f37d3…`, Zlib); реестр — `docs/LEGAL_AND_LICENSES.md`, запись 5.2.6 |
| `d3d9metal_host.h`, `host.cpp` | 21, 137 | таблица хоста: `metal_layer` — `CAMetalLayer` вида окна и его размер в пикселях — и остальное, что библиотека не делает сама |
| `d3d9metal_view.h` | 89 | Metal-вид игрового окна (`SDL_Window*` → `CAMetalLayer`) |
| `d3d9metal_apple.h`, `d3d9metal_apple.mm` | 36, 104 | то, что требует UIKit и Foundation: физический размер экрана (`UIScreen.nativeBounds`) и каталог, в который приложение пишет (кэш шейдеров); собирается и в `shaderapidx9`, и в `appframework` |
| `d3d9metal_d3d9.h` | 50 | D3D9-типы движка: заголовки `dx9sdk/include` pin'а плюс база Win32 модуля; `_WIN32` определён на время include |
| `win32/windows.h`, `win32/objbase.h` | 411, 86 | база Win32 и основа COM, против которых написаны заголовки `dx9sdk` (`d3d9.h` включает `<objbase.h>` и `<windows.h>` безусловно) |
| `d3d9metal_win32.h`, `winutils.cpp` | 26, 139 | Win32-вызовы D3D9-пути: `Sleep`, `IsIconic`, `ClientToScreen`, `GetCurrentThread`, `SetThreadAffinityMask`, `GlobalMemoryStatus`, `GetClientRect` |
| `d3dx.cpp` | 745 | функции D3DX, которые объекты `shaderapidx9` запрашивают, не inline и не экспортируемые библиотекой |
| `abi/abi_check.cpp` | 160 | статические проверки ABI: смещения D3D9-структур со стороны движка против определений Win32, из которых собрана библиотека |

Остальные 12 файлов — оригинальный код проекта (**VERIFIED**: сравнение blob id с HEAD клонов mtld3d, pin'а и `thirdparty`; `docs/LEGAL_AND_LICENSES.md:365`).

### 3.3. Что патч меняет в дереве

`ci/phase3-ios/patch_d3d9metal_profile.py` применяет к экспорту pin'а 49 точных правок в 20 файлах, 11 правок в `shaderapidx8.cpp` и устанавливает модуль. Номера строк — первых и последних строк якоря в pin'е (пересчитаны по `git show HEAD:<файл>`); каждая правка требует ровно одного вхождения якоря и узнаёт уже применённое состояние, поэтому повторное применение ничего не меняет.

| Файл pin'а | Правок | Строки pin'а | Что делает |
|---|---|---|---|
| `public/togl/rendermechanism.h` | 1 | 57-59 | ветка `D3D9METAL` рядом с Windows-веткой: вместо ToGL включает `d3d9metal/d3d9metal_d3d9.h`, `typedef HWND VD3DHWND`; если `bitmap/imageformat.h` уже включён — объявления двух преобразований ImageLoader (тот файл объявляет их только при объявленном `D3DFORMAT`) |
| `public/tier0/platform.h` | 1 | 175-179 | `IsPlatformOpenGL()` — `false` в профиле (в POSIX-сборке `true`) |
| `public/tier0/basetypes.h` | 1 | 150 | `typedef unsigned int ULONG` — 32 бита Win32 ABI в профиле (в POSIX-сборке `unsigned long`, 64 бита под LP64): интерфейсы D3D9 возвращают `ULONG`, `libd3d9metal` — 32 бита |
| `public/bitmap/imageformat.h` | 3 | 24-26, 111-112, 413-414 | фиктивный enum `_D3DFORMAT` POSIX-сборки в профиле не определяется — используется настоящий из `dx9sdk/include/d3d9types.h`; прямая ссылка на enum и объявления преобразований ImageLoader — только при уже включённом `d3d9types.h` |
| `bitmap/imageformat.cpp` | 1 | 7-10 | преобразование `ImageFormat` ↔ настоящий `D3DFORMAT` |
| `materialsystem/shaderapidx9/shaderapidx8.cpp` | 11 блоков | — | одиннадцать `#if POSIX` перед `AddRef`/`Release` с аргументами трассировки ToGL становятся `#if defined( DX_TO_GL_ABSTRACTION )` (функция `patch_shaderapidx8`; в этом файле `Direct3DCreate9` нет) |
| `materialsystem/shaderapidx9/shaderdevicebase.cpp` | 1 | 1240-1244 | `GetClientRect` ветки Windows-сборки вместо `toglGetClientRect` |
| `materialsystem/shaderapidx9/shaderdevicedx8.cpp` | 2 | 26, 192-193 | `:26` — include `d3d9metal/d3d9metal_host.h`; `:192-193` — `D3D9Metal_InitHost()` перед `Direct3DCreate9Hook(D3D_SDK_VERSION)` в `CShaderDeviceMgrDx8::Connect` |
| `materialsystem/shaderapidx9/vertexshaderdx8.cpp` | 1 | 84-87 | распаковка блоков шейдеров `.vcs` через настоящий `utils/bzip2` (`#ifdef USE_ACTUAL_DX` → `#if defined( USE_ACTUAL_DX ) \|\| defined( D3D9METAL )`); в ToGL-сборке `BZ2_bzBuffToBuffDecompress` — stub, возвращающий 0 (pin `:89-101`) |
| `materialsystem/shaderapidx9/meshdx8.cpp` | 1 | 1194-1199 | из `CIndexBufferDx8::Allocate` убрана ловушка отладчика Mac OS 9 (`Debugger()` под `APPLE`) |
| `engine/sys_getmodes.cpp` | 2 | 13-17, 1120-1124 | Win32-типы файла (`GUID`, `RECT`, `DWORD`) приходят из базы Win32 профиля по пути в дереве; собственные `typedef signed long LONG` / `unsigned long ULONG` POSIX-ветки в профиле не компилируются |
| `engine/sys_mainwind.cpp` | 1 | 1551-1552 | дескриптор окна — `m_pSDLWindow` и для профиля |
| `appframework/sdlmgr.cpp` | 6 | 15, 28-34, 767-773, 888-889, 895-898, 2297 | `:15` — include `d3d9metal_view.h`; `:28-34` — заголовки EGL только для ToGL-сборки, профиль берёт `SDL_rect.h`, `SDL_video.h`, `SDL_syswm.h` по именам в дереве; `:767-773` — `SDL_WINDOW_METAL` и `SDL_WINDOW_ALLOW_HIGHDPI` перед `SDL_CreateWindow`; `:888-889` — `D3D9Metal_CreateWindowView` после создания окна; `:895-898` — `D3D9Metal_DestroyWindowView` до разрушения окна; `:2297` — удаление FBO ToGL только при `DX_TO_GL_ABSTRACTION` |
| `bitmap/wscript` | 1 | 52 | include-пути `D3D9METAL_API` |
| `materialsystem/wscript` | 1 | 62 | include-пути `D3D9METAL_API` (`cmatrendercontext.cpp` включает `rendermechanism.h`) |
| `materialsystem/shaderapidx9/wscript` | 2 | 56-57, 70 | вместо `winutils.cpp` ToGL — `d3d9metal/winutils.cpp`, `host.cpp`, `d3dx.cpp`, `d3d9metal_apple.mm`; `libs += ['D3D9METAL', 'SDL2', 'bzip2', 'UIKIT', 'FOUNDATION']` вместо `togl` |
| `appframework/wscript` | 2 | 30-31, 58 | `d3d9metal_apple.mm` вместо `glmrendererinfo_ios.mm`; `D3D9METAL_API` вместо `OPENGLES` |
| `launcher/wscript` | 1 | 46 | без `togl` в профиле |
| `wscript` | 9 | 184, 187, 222-223, 347-348, 448-449, 482-483, 515-516, 660-661, 695-697 | `:347-348` — опции `--d3d9metal`, `--d3d9metal-lib`; `:482-483` — `conf.env.D3D9METAL` в начале `configure()` и функция `configure_d3d9metal`; `:187` — пять `conf.fatal` в `define_platform`; `:184` — GL выключен; `:222-223` — define `D3D9METAL`; `:448-449` — без `gl4es`; `:515-516`, `:695-697` — `utils/bzip2` в проекте `game` (configure и build); `:660-661` — вызов `configure_d3d9metal` |
| `scripts/waifulib/xcompile.py` | 2 | 43-45, 50 | `version_min()`: 16.0 для компиляции и линковки профиля |
| `scripts/ios/package-ipa.sh` | 10 | 2-3, 19-21, 26, 28, 37-39, 94-95, 170-171, 175-177, 183-184, 227-229 | переключатель `RENDERER` (раздел 10) |

### 3.4. Конфигурация waf

- `--d3d9metal` попадает в среду в начале `configure()` корневого `wscript` (`conf.env.D3D9METAL = conf.options.D3D9METAL`; якорь правки — pin `wscript:482-483`, первая строка `configure()` и её первый `conf.load('fwgslib reconfigure compiler_optimizations')`; присвоение стоит сразу за ним) — до того load'а, через который настраивается `xcompile` и строятся флаги цели iOS.
- `define_platform` (вызывается после этого load, когда известно, что сообщили компиляторы; якорь правки — pin `wscript:187`) останавливает конфигурацию (`conf.fatal`), если: заданы `--togles` или `--angle`; `DEST_OS` не `darwin`; задан `--simulator`; не задан `--ios`; заданы `--tests` или `--dedicated`.
- `xcompile.py` (`iOS.version_min`) читает `self.ctx.env.D3D9METAL`; `--d3d9metal`, не дошедший до среды, останавливает конфигурацию, а не строит для 12.0.
- `configure_d3d9metal` проверяет, что модуль установлен и библиотека существует, и задаёт `INCLUDES_D3D9METAL_API` (каталог, в котором стоит модуль — `materialsystem/shaderapidx9/`, откуда разрешается `#include "d3d9metal/…"`, — его `win32/`, `dx9sdk/include`), `LIBPATH_D3D9METAL`, `STLIB_D3D9METAL` и `FRAMEWORK_D3D9METAL`.
- Всё, что меняет патч, стоит за `D3D9METAL` (C++) или `conf.env.D3D9METAL` (waf): сборка без `--d3d9metal` компилирует то же, что и раньше (**VERIFIED** unit-тестами `test_every_edit_is_behind_the_flag` и `test_every_other_build_keeps_12_0`).

### 3.5. Что D3D9-единицы профиля запрашивают извне

Из объектов, которые чекер оставляет после компиляции (`--symbols`, Linux-хост, **VERIFIED**):

- экспорты библиотеки — 3: `D3DPERF_SetOptions`, `Direct3DCreate9`, `d3d9metal_init`;
- файл Apple модуля — 2: `D3D9Metal_GetCacheDirectory`, `D3D9Metal_GetScreenMode` (`d3d9metal_apple.mm`);
- SDL — 5: `SDL_GetWindowData`, `SDL_GetWindowFlags`, `SDL_GetWindowPosition`, `SDL_Metal_GetDrawableSize`, `SDL_Metal_GetLayer`;
- прочее — 162: tier0, tier1, vstdlib, `bitmap`, `BZ2_bzBuffToBuffDecompress` (отсюда `utils/bzip2` в проекте `game`).

Это запросы неслинкованных объектов, а не ошибки: реальная линковка образа `shaderapidx9` на macOS — единственная проверка достаточности списка фреймворков.

## 4. Изменения этой итерации (пункт 2 задания)

1. Раздел 0 перезапуска и базовая линия — локальными коммитами (`локальный архив исходной линии 2026-12-19`).
2. Исследование: пять отчётов в `docs/research/m2_1/` (перенесены байт-в-байт из протоколов исследовательских сессий).
3. Профиль D3D9METAL: `patch_d3d9metal_profile.py`, модуль из 13 файлов, `build_d3d9metal.sh`, чекер компиляции `check_d3d9metal_profile.py`, проверка композиции `check_d3d9metal_composition.py`, `test_d3d9metal_profile.py`, `mutation_check_d3d9metal.py`.
4. Безопасная остановка, пункт A: конфликт `LONG`/`signed long` снят — базовые Win32-типы даёт модуль профиля (`win32/windows.h`), а не локальные `typedef` POSIX-ветки; `engine/sys_getmodes.cpp` включает базу по пути в дереве.
5. Пункт B: `conf.env.D3D9METAL` ставится в начале `configure()`; пять `conf.fatal` в `define_platform`; `version_min()` читает среду и останавливает конфигурацию, если флаг не дошёл.
6. Пункт C: зафиксировано требование iOS 16.0 (раздел 9); target не понижен; обещания iOS 12–15 для профиля нет. Сверка MetalFX: библиотека использует его в исходнике (`unix/unix/src/metal/upscale.rs`), а комментарий в тексте, который патч пишет в `xcompile.py`, называет причину требования словами mtld3d (`native/.cargo/config.toml`).
7. Пункт D: `package-ipa.sh` разделён по `RENDERER` (10 правок, раздел 10); путь ToGL+ANGLE сохранён и остаётся значением по умолчанию.
8. Инструменты и экспорт pin'а: экспорт содержит шесть символических ссылок (все под `thirdparty/`); копии деревьев в `check_d3d9metal_composition.py` и `check_d3d9metal_profile.py` сохраняют их как ссылки, сравнение идёт по цели. Прежний вывод «workflow изменил 26 файлов» был ошибкой разыменования (18 реальных + 8 Java-файлов каталога за ссылкой).
9. Тесты: добавлен класс `TreeCopyTest` (5 тестов, под bash) и класс `PatchCommandTest` (3 теста).
10. Команда патча: аргумент проверяется до любой записи (раздел 6, пункт 8).
11. Документация: `docs/LEGAL_AND_LICENSES.md` (запись 5.2.6, разделы 5.1 и 6), `NOTICE`, обе README, `PROJECT_PLAN.md`, раздел о срезе M2.1 в `docs/MILESTONE_1B_RENDERER_BRINGUP.md`, этот документ.

В итерации нет ни одного коммита и ни одной отправки в remote: изменения лежат в рабочем дереве (раздел 16).

## 5. Файлы и зачем (пункт 3 задания)

Новые файлы (не отслеживаются):

| Путь | Зачем |
|---|---|
| `ci/phase3-ios/patch_d3d9metal_profile.py` | преобразование экспорта pin'а в профиль (раздел 3.3); проверяет контракт хоста по хэшу и blob id при каждом применении |
| `ci/phase3-ios/d3d9metal/` (13 файлов) | модуль профиля (раздел 3.2) |
| `ci/phase3-ios/build_d3d9metal.sh` | сборка `libd3d9metal.a` на macOS из checkout'а mtld3d на `101f37d3…`; кладёт архив в `lib/darwin/aarch64/` дерева движка |
| `ci/phase3-ios/check_d3d9metal_profile.py` | компиляция unit профиля `clang++` под LP64 без Apple SDK, с baseline ToGL-сборки; отчёт о `apple-sdk`, сужении `ULONG` и внешних символах |
| `ci/phase3-ios/check_d3d9metal_composition.py` | профиль поверх шага патчей workflow renderer'а: `compose`, `a1`, `a2` из одного экспорта; `a1` и `a2` должны совпасть байт-в-байт |
| `ci/phase3-ios/test_d3d9metal_profile.py` | 45 unit-тестов: преобразование (9), порядок конфигурации waf (3), версия iOS (6), `package-ipa.sh` (7), `build_d3d9metal.sh` (10), команда патча (3), база Win32 (2), копии деревьев со ссылками (5) |
| `ci/phase3-ios/mutation_check_d3d9metal.py` | 24 дефекта, внесённых обратно, каждый должен ронять хотя бы один тест |
| `docs/research/m2_1/README.md` и пять отчётов | исследовательские материалы M2.1 (вход сравнения вариантов) |
| `docs/M2_1_HANDOFF.md` | этот документ |

Изменённые отслеживаемые файлы:

| Путь | Зачем |
|---|---|
| `README.md`, `README.en.md` | строка Milestone 2.1 (**PARTIAL**), счётчик regression-тестов, упоминание профиля и этого документа |
| `PROJECT_PLAN.md` | статус M2.1 — **PARTIAL** с доказательствами |
| `docs/LEGAL_AND_LICENSES.md` | запись 5.2.6 `kanapitsas/mtld3d`, дополнения 5.1, 5.2.1, 5.4 и раздела 6 (профиль в CI не собирается) |
| `NOTICE` | уведомление об авторских правах mtld3d (Zlib) |
| `docs/MILESTONE_1B_RENDERER_BRINGUP.md` | раздел «Состояние на срез Milestone 2.1» в конце файла |

## 6. Закрытые проблемы (пункт 4 задания)

| Проблема | Решение | Доказательство |
|---|---|---|
| Конфликт `LONG` / `signed long` (A) | базовые Win32-типы — из `d3d9metal/win32/windows.h` модуля; локальные `typedef` в `engine/sys_getmodes.cpp` в профиле не компилируются; скаляры Win32 — 32 бита при любой модели данных | **VERIFIED** (Linux-хост): pass `linux`, `engine` — 269 unit скомпилировано; unit-тесты `test_the_engine_file_takes_its_win32_types_from_the_profile_module`, `Win32BaseTest` |
| Порядок инициализации `conf.env.D3D9METAL` (B) | значение ставится в начале `configure()`, до load, достигающего `xcompile` | **VERIFIED** unit-тестами `WafConfigurationOrderTest` на настоящем `ConfigSet` waf из архива pin'а; мутанты `early_assignment_removed`, `flag_decided_a_second_time` убиты |
| Молчаливое значение по умолчанию (B) | пять `conf.fatal` в `define_platform`; `version_min()` останавливает конфигурацию, если флаг не дошёл до среды | **VERIFIED** unit-тестами; мутанты `missing_flag_falls_back_to_12_0`, `tests_flag_quietly_drops_the_renderer` убиты |
| Требование iOS 16 (C) | `version_min()` → `-mios-version-min=16.0` для компиляции и линковки; `MinimumOSVersion` 16.0 в bundle | **VERIFIED** на уровне текста `xcompile.py`, `package-ipa.sh` и unit-тестов; на инструментальной цепочке macOS — **NOT TESTED** |
| Зависимость MetalFX (C) | `MetalFX` остаётся в `FRAMEWORK_D3D9METAL`: крейт `mtld3d-unix`, который линкует `libd3d9metal.a`, компилирует `metal/upscale.rs` (`MTLFXSpatialScaler`) без условия; на GPU без MetalFX библиотека сама уходит на обычную копию (`windows/d3d9/src/direct3d9.rs:2482`) | **VERIFIED** в исходнике mtld3d `101f37d3…`: `unix/unix/src/metal.rs:28`, `unix/Cargo.toml:88`, `native/d3d9metal/Cargo.toml:113`; нужен ли фреймворк на линковке — **LIKELY** (проверит первая линковка) |
| `package-ipa.sh` (D) | десять правок (раздел 10); ToGL+ANGLE сохранён | **VERIFIED** unit-тестами `PackageScriptTest` (в том числе «каждая ANGLE-строка pin'а сохранена для ToGL-сборки»); `bash -n` на составленном дереве |
| Конфликт композиции в `appframework/sdlmgr.cpp` | якорь правки переставлен на блок, который `patch_ios_angle_bundle_load.py` не трогает; правки коммутируют | **VERIFIED** (Linux-хост): `a1_a2_differ` 0; unit-тест композиции в обоих порядках |
| Ссылки экспорта | копии сохраняют ссылки; сравнение по цели | **VERIFIED**: ключ `symbolic_links` с 6 записями в отчёте; `TreeCopyTest`; 3 мутанта ссылок убиты (`copy()` без `symlinks=True`, `differing()` без сравнения целей, чекер без `symlinks=True`) |
| Неправильный аргумент команды патча | аргумент-опция → usage (rc=2); путь, не являющийся каталогом, → отказ до записи (rc=1) | **VERIFIED**: `PatchCommandTest`; мутант `a_path_that_is_no_tree_is_patched` убит; прогон команды (раздел 12) |
| Вызовы нереализованных методов D3D9 | `GetAdapterMonitor` — единственный вызов в pin'е `utils/smp/smp.cpp:591`, вне сборки; `RegisterSoftwareDevice` и `GetPresentStats` в `materialsystem`, `engine`, `public`, `appframework`, `utils` не вызываются | **VERIFIED** (поиск `git grep` по pin'у) |

## 7. Оставшиеся проблемы (пункт 5 задания)

1. [ADR 0008](./ADR/0008-device-d3d9metal.md); macOS: 11.3, 17.
2. Сборка для iOS, линковка и упаковка профиля — **NOT TESTED**; блокер — раздел 13, Б1.
3. Устройство Direct3D 9 и кадр — **NOT TESTED**; блокеры Б1 и Б2.
4. Профиль не входит ни в один job workflow — **NOT STARTED** (ждёт ADR и решения о публикации, Б3).
5. Достаточность списка `FRAMEWORK_D3D9METAL` — **UNKNOWN**: проверяется только линковкой `shaderapidx9` на macOS; сверить с `nm -u` библиотеки. Сама зависимость от MetalFX сомнения не вызывает: библиотека использует его в исходнике (**VERIFIED**, раздел 6); понадобится ли объявлять фреймворк линковщику — покажет первая линковка (**LIKELY**).
6. `PLIST_SED` в `package-ipa.sh` под BSD `sed` macOS — **UNKNOWN**: проверялось только на стенде unit-тестов.
7. Сайты сужения `ULONG`: чекер сообщает «0 of … units report something» для скомпилированных unit (**VERIFIED**, Linux-хост), но контексты `#ifdef` шести адресов вне этих unit не прочитаны — **UNKNOWN**: `engine/sys_dll.cpp:1271`, `:1342`, `:1397`, `public/registry.cpp:278`, `tier1/interface.cpp:643`, `game/server/util.cpp:1326`.
8. Поддержка BC-текстур GPU устройства — **UNKNOWN**: от неё зависит, как библиотека обслужит форматы сжатия, которые движок запросит.
9. Соответствие заднего буфера и режима окна: библиотека ставит `drawableSize` слоя сама и ресемплит буфер другого размера; поведение при смене разрешения движком — **UNKNOWN**.
10. Форматы глубины D16 и D24S8 на устройстве — **UNKNOWN**.
11. `Debugger()` (`common/quicktime_win32/Debugging.h`): убран из одного места (`meshdx8.cpp`); достигают ли другие unit профиля этого заголовка с iOS SDK — **UNKNOWN**.
12. Заголовок Apple `malloc/malloc.h`: движок включает его второй раз внутри тела класса; stand-in чекера имеет собственный guard — **UNKNOWN** для настоящего заголовка.
13. Заголовки SDL: профиль включает `"SDL_rect.h"` и соседние по именам в дереве, а ToGL-сборка — с префиксом `SDL2/` внутри фреймворка SDK. `scripts/ios/build-deps.sh` собирает `Frameworks/SDL2.framework` с двумя раскладками — `Headers/` и `Headers/SDL2/` (pin `:258-262`), поэтому обе формы должны разрешаться — **LIKELY**; на macOS не проверялось.
14. Комментарий pin'а `scripts/ios/package-ipa.sh:12` («Requires: scripts/ios/fetch-angle.sh and build-deps.sh already run») неточен для профиля; верно сказано в добавленном блоке патча. Мелочь, не правилась (меняет счётчик правок).
15. Экспорт pin'а содержит шесть символических ссылок под `thirdparty/`; checkout на Windows с `core.symlinks=false` их не воспроизводит (`thirdparty/SDL-src/android-project-ant/src` — обычный файл с текстом цели). Для сборки неважно, важно для побайтных сравнений.
16. `ios-baseline` чекера не выполняется: в экспортированном дереве нет `thirdparty/angle/include` (его кладёт `scripts/ios/fetch-angle.sh`).
17. `finalize_b_docs.py` падает на якоре — к профилю отношения не имеет, отнесено к M2.5.

## 8. Параметры D3D9METAL (пункт 8 задания)

| Параметр | Значение |
|---|---|
| Патч | `python3 ci/phase3-ios/patch_d3d9metal_profile.py <дерево>`; ровно один аргумент — существующий каталог; rc 0 — применён или уже установлен, 1 — якорь не найден или путь не каталог, 2 — неверное число аргументов или аргумент-опция |
| Установка модуля | `ci/phase3-ios/d3d9metal/` → `materialsystem/shaderapidx9/d3d9metal/` |
| Контракт хоста | `MTLD3D_COMMIT = 101f37d3d45c760e95e20176f758b9d309c23885`; `d3d9metal.h`: blob `f1936c77fd6489a81d4ce716e5def2958dcaf7f4`, SHA-256 `c45f02357dc4d36a218e3b88fdca67c43ccc6bba1e6f306123a0dc1360d19a89`; проверяется при каждом применении |
| Библиотека | `lib/darwin/aarch64/libd3d9metal.a`; waf-опция `--d3d9metal-lib` (по умолчанию этот путь); линкуется только целью `materialsystem/shaderapidx9` |
| Сборка библиотеки | `ci/phase3-ios/build_d3d9metal.sh <дерево движка> [<checkout mtld3d>]` → `make -C <checkout> native-ios PROD=<0\|1>`; рецепт цели (Makefile mtld3d `:2405-2406`): `cd native && cargo +stable build --profile <release\|production> --target aarch64-apple-ios`; по умолчанию `release`, с `PROD=1` — `production`; нужны macOS, Xcode, Rust stable не ниже 1.99 (`rust-version` в `native/Cargo.toml`), `rustup target add --toolchain stable aarch64-apple-ios`; отказ при другом commit или локальных изменениях checkout'а |
| Опции waf | `--d3d9metal`; исключает `--togles`, `--angle`, `--simulator`, `--tests`, `--dedicated`; требует `DEST_OS=darwin` и `--ios` |
| Среда waf | `conf.env.D3D9METAL` (из опции, в начале `configure()`); define `D3D9METAL` для C++ |
| Include-пути | `D3D9METAL_API` (только пути): каталог, в котором стоит модуль (`materialsystem/shaderapidx9/`), его `win32/`, `dx9sdk/include`; `D3D9METAL` — те же пути плюс библиотека |
| Фреймворки | `FRAMEWORK_D3D9METAL = ['Metal', 'QuartzCore', 'Foundation', 'MetalFX', 'CoreVideo', 'CoreFoundation']` |
| Дополнительно | `projects['game'] += ['utils/bzip2']`; `shaderapidx9` линкует `SDL2`, `bzip2`, `UIKIT`, `FOUNDATION` и не линкует `togl` |
| Упаковка | `RENDERER=d3d9metal scripts/ios/package-ipa.sh` (нужны `build-deps.sh` и `build_d3d9metal.sh`, не `fetch-angle.sh`) |

Если патч остановился на отсутствующем якоре (rc=1), применённая часть остаётся в дереве; после исправления дерева повторный запуск продолжает, а не начинает заново (**LIKELY**: по коду `replace_once` и `install_module`; прогоном не показано).

## 9. Требуемая минимальная версия iOS (пункт 9 задания)

16.0 — для профиля D3D9METAL; 12.0 — для всех остальных сборок.

- Причина: mtld3d закрепляет `IPHONEOS_DEPLOYMENT_TARGET = "16.0"` (`native/.cargo/config.toml`, commit `101f37d3…`; комментарий файла: Metal 3 и свойства `CAMetalLayer`, которые ставит native host build, требуют iOS 16) — **VERIFIED** в исходнике.
- `-mios-version-min=16.0` — для компиляции и линковки каждого образа профиля (`scripts/waifulib/xcompile.py`, `iOS.version_min`) — **VERIFIED** на уровне текста.
- `MinimumOSVersion` 16.0 в `Info.plist` bundle — `PLIST_SED` в `package-ipa.sh`, только для `RENDERER=d3d9metal` — **VERIFIED** на уровне текста; на BSD `sed` — **UNKNOWN**.
- MetalFX: библиотека зависит от `objc2-metal-fx` 0.3 (`unix/Cargo.toml:88`) и использует `MTLFXSpatialScaler` — API iOS 16; на GPU без MetalFX она сама уходит на масштабирование шейдером (**VERIFIED** в исходнике). Требования версии сверх 16.0 фреймворк не вводит; в `FRAMEWORK_D3D9METAL` он есть (раздел 7, пункт 5). Согласованность трёх мест (`-mios-version-min`, `MinimumOSVersion`, зависимость MetalFX) — одно значение 16.0 (**VERIFIED** на уровне текста; `test_the_profile_bundle_requires_ios_16`).
- Поддержка iOS 12–15 для профиля не обещается; deployment target не понижался.

## 10. Состояние `package-ipa.sh` (пункт 10 задания)

Скрипт pin'а — 248 строк, после патча — 281. `RENDERER="${RENDERER:-togles}"`: по умолчанию собирается то же, что и раньше. Шесть мест задания (пункт D), связанные с ToGL и ANGLE, — это шесть групп строк pin'а: обязательные файлы (`:26-28`), установка ANGLE в SDK (`:33-39`), configure (`:94-95`), сборка bundle (`:170-188`), install names (`:190-222`), codesign (`:227-229`). В таблице — они и примыкающие строки:

| Строки pin'а | Что в pin'е | Что делает профиль |
|---|---|---|
| `:2-3` | заголовок: «device, arm64, togles+ANGLE» | комментарий дополнен |
| `:12` | «Requires: scripts/ios/fetch-angle.sh and scripts/ios/build-deps.sh already run» | не тронуто (раздел 7, пункт 14) |
| `:19-21` | `BUILD_VARIANT` … `FRAMEWORKS_DIR` | после них добавлены блок комментария и `RENDERER="${RENDERER:-togles}"` |
| `:26` | `for f in "$FRAMEWORKS_DIR/SDL2.framework/SDL2" "$FRAMEWORKS_DIR/libEGL.framework/libEGL" …` — `REQUIRED_FILES` | общие — SDL2 и `libz.a`; для `d3d9metal` — плюс `lib/darwin/aarch64/libd3d9metal.a`, иначе — libEGL и libGLESv2 |
| `:28` | `echo "error: missing $f -- run fetch-angle.sh and build-deps.sh first"` | дополнено упоминанием `build_d3d9metal.sh` |
| `:37-39` | `echo "=== Installing ANGLE frameworks into SDK …"`, два `sudo cp -R` | под `if [ "$RENDERER" != d3d9metal ]` (комментарий `:33-36` не тронут) |
| `:94-95` | `./waf configure -T "$BUILD_VARIANT" \` / `--ios --togles --angle \` | `--ios $RENDERER_FLAGS`: `--d3d9metal` либо `--togles --angle` |
| `:130-131` | комментарий об истории с `libtogl.dylib` | не тронут; проход install names dylib → dylib (`:141-167`) общий для обоих путей |
| `:170-171` | `sed -e "s/__BUNDLE_ID__/…" -e "s/__BUNDLE_NAME__/…"` — шаблон `Info.plist` | `PLIST_SED`; для `d3d9metal` плюс `MinimumOSVersion` 16.0 |
| `:175-177` | `cp -R` SDL2, libEGL, libGLESv2 в bundle | SDL2 всегда; ANGLE — под `if [ "$RENDERER" != d3d9metal ]` |
| `:179-180`, `:191` | комментарии про ANGLE | не тронуты |
| `:183-184` | `base="$(basename "$extra")"`, `if [ ! -d "$APP_DIR/Frameworks/$base" ]` — цикл по дополнительным фреймворкам (`:181-188`) | для `d3d9metal` — `continue`: фреймворки ANGLE, оставшиеся от `fetch-angle.sh`, в bundle не попадают |
| `:198-202`, `:209-222` | циклы `for fw in SDL2 libEGL libGLESv2` (`install_name_tool -id` и `-change` по `otool -L`) | не тронуты: решают по наличию файла (`:200` — `[ -f "$fw_bin" ] \|\| continue`), для профиля обрабатывают только SDL2 |
| `:227-229` | `codesign` SDL2, libEGL, libGLESv2 | SDL2 всегда; ANGLE — под `if [ "$RENDERER" != d3d9metal ]` |

Временные патчи скрипта в workflow (только `ivp/`, pin `:46-90`) профиль не затрагивает. Для `RENDERER=d3d9metal` профиль доходит до всех стадий скрипта: проверка файлов, configure, plist, bundle, codesign. До самого скрипта на macOS дело не доходило — **NOT TESTED**; на Simulator профиль не рассчитан: `patch_ios_simulator.py` переориентирует скрипт на Simulator SDK, и там патч профиля останавливается на якоре (граница задана осознанно: `--d3d9metal` отказывает `--simulator`).

## 11. Команды воспроизведения (пункт 6 задания)

### 11.1. Хост Windows, из корня репозитория

Нужны клон pin'а в `research/upstream/source-engine-ios-render-build` (каталог исключён из git) с инициализированным submodule `thirdparty`; для тестов под bash — WSL.

```
py -X utf8 ci\phase3-ios\run_unit_tests.py
py -X utf8 ci\phase3-ios\run_unit_tests.py ci\phase3-ios test_d3d9metal_profile.py
py -X utf8 ci\phase3-ios\mutation_check_d3d9metal.py
py -X utf8 Scripts\validate_audit.py
py -X utf8 Scripts\validate_commit_messages.py
wsl -d Ubuntu -- bash -n ci/phase3-ios/build_d3d9metal.sh
git diff --check
git status --short -uall
```

### 11.2. Linux-хост или WSL, из корня репозитория

Нужны `python3`, `clang++`, `git`. Ожидаемый результат: композиция rc=0; оба чека rc=2 только из-за невыполняемого `ios-baseline`; `bash -n` без вывода.

```
compose_work=$(mktemp -d "$HOME/cssource-composition.XXXXXX")
python3 ci/phase3-ios/check_d3d9metal_composition.py \
  --upstream research/upstream/source-engine-ios-render-build \
  --work "$compose_work" --keep
python3 ci/phase3-ios/check_d3d9metal_profile.py \
  --source-tree "$compose_work/compose" --work ~/cssource-ios-work/check \
  --jobs 8 --pass all --symbols --baseline --engine all
rm -rf ~/cssource-ios-work/check/linux ~/cssource-ios-work/check/ios \
  ~/cssource-ios-work/check/linux-baseline ~/cssource-ios-work/check/ios-baseline
python3 ci/phase3-ios/check_d3d9metal_profile.py \
  --source-tree "$compose_work/pristine" --work ~/cssource-ios-work/check \
  --jobs 8 --pass all --symbols --baseline --engine all
bash -n ~/cssource-ios-work/check/linux/scripts/ios/package-ipa.sh
```

Последовательность прогона этой сессии сохранена в резервной копии (`tooling/wsl_final_state.sh`).

### 11.3. macOS — не выполнялись

То же, что делает job `renderer-build` (`.github/workflows/ios-milestone1b-renderer.yml:43-153`), с тремя отличиями: не нужны релиз ANGLE, его фреймворки и `thirdparty/angle/include` (шаг `:123-128` и копирование `:146-149`); добавлены патч профиля и сборка библиотеки; `package-ipa.sh` вызывается с `RENDERER=d3d9metal`. Всё ниже — **NOT TESTED**; команды — из корня репозитория CSSource-iOS.

```
# дерево pin'а и submodule — как шаг job (:79-92)
git clone https://github.com/IHateNumber3/source-engine-ios-render-build.git engine
git -C engine checkout --detach efda7d36c57215bcb0f1e676341e77c448b91a90
git -C engine submodule update --init --depth 1
test "$(git -C engine/thirdparty rev-parse HEAD)" = c5b901ecef515ea068fa8b8a19ca5cd5353905cb
# тринадцать скриптов шага патчей job — в его порядке (:93-121)
python3 ci/tier1-ios/apply_ios_patches.py engine
python3 ci/phase3-ios/apply_phase3_patches.py engine
python3 ci/phase3-ios/patch_waf_missing_vscript.py engine
python3 ci/phase3-ios/patch_vscript_guard.py engine
python3 ci/phase3-ios/generate_spawn_helper_header.py engine
python3 ci/phase3-ios/patch_devshot_local_player.py engine
python3 ci/phase3-ios/patch_point_template_portal_apis.py engine
python3 ci/phase3-ios/patch_non_portal_vscript.py engine
python3 ci/phase3-ios/patch_waf_continue_on_error.py engine
python3 ci/phase3-ios/patch_ios_angle_bundle_load.py engine
python3 ci/phase3-ios/patch_ios_skip_reexec.py engine
python3 ci/phase3-ios/patch_ios_exit_after_launcher.py engine
python3 ci/phase3-ios/patch_ios_fatal_error_markers.py engine
# профиль и библиотека
git clone https://github.com/kanapitsas/mtld3d.git mtld3d
git -C mtld3d checkout --detach 101f37d3d45c760e95e20176f758b9d309c23885
rustup target add --toolchain stable aarch64-apple-ios
python3 ci/phase3-ios/patch_d3d9metal_profile.py engine
ci/phase3-ios/build_d3d9metal.sh engine mtld3d
# зависимости и упаковка (build-deps.sh сам собирает Frameworks/SDL2.framework)
( cd engine && bash scripts/ios/build-deps.sh )
( cd engine && RENDERER=d3d9metal bash scripts/ios/package-ipa.sh )
```

Что здесь опущено против job, и почему:

- два audit-скрипта шага патчей (`audit_renderer_backend.py`, `audit_togles_surface.py`, `:102-107`) — по вызову только читают дерево и пишут отчёты в `build/phase3/` (**LIKELY**: их код в этой итерации не читался);
- `ci/phase3-ios/build_sdl_matrix.sh` (шаг `:130-135`) — для устройства `Frameworks/SDL2.framework` собирает сам `scripts/ios/build-deps.sh` (pin `:176-265`); нужен ли waf'у ещё архив этого шага — **UNKNOWN**;
- `GAME` — по умолчанию `hl2` (`package-ipa.sh` pin `:16`), как в job.

Первый же запуск — это проверка пунктов 5, 12 и 13 раздела 7: линковка `shaderapidx9` покажет, хватает ли фреймворков и заголовков.

## 12. Результаты проверок (пункт 7 задания)

Все прогоны — 2026-12-19, на файлах рабочего дерева в состоянии среза. WSL-прогоны повторялись трижды по мере правки инструментов; последние два различаются только комментарием в тексте патча для `xcompile.py` и дали одинаковые числа unit и внешних символов (время чека 135–137 с). В таблице — последний прогон.

| Проверка | Результат | Уровень |
|---|---|---|
| Unit-тесты профиля (`run_unit_tests.py ci/phase3-ios test_d3d9metal_profile.py`) | `tests=45 failures=0 errors=0 skipped=0` — `Ran 45 tests … OK` | **VERIFIED** (хост) |
| Полный suite (`run_unit_tests.py`) | `tests=369 failures=0 errors=0 skipped=0` | **VERIFIED** (хост) |
| Мутации модуля (`mutation_check_d3d9metal.py`) | 24 мутанта, `MUTANTS SURVIVED: none` | **VERIFIED** (хост) |
| Мутации ссылок (`link_mutation.py`, инструмент сессии) | 3 мутанта, убиты: 3, 1 и 1 падение тестов | **VERIFIED** (WSL) |
| Команда патча | `--help`, `-h`, `--d3d9metal`, без аргументов, `--help extra` → rc=2 и usage; несуществующий путь → rc=1 «is not a directory»; в каталоге, откуда команда запущена, не остаётся ничего (6 вариантов, расхождений 0) | **VERIFIED** (хост) |
| `validate_audit.py` | `Phase 0 audit validation passed (16 files checked).` | **VERIFIED** |
| `validate_commit_messages.py` | `Commit message validation passed (37 reachable commits).` | **VERIFIED** |
| `bash -n build_d3d9metal.sh` | без вывода | **VERIFIED** (WSL) |
| Композиция (job `renderer-build`, 13 скриптов) | rc=0, `COMPOSITION: OK (both orders, identical trees)`; `workflow_changed` 18, `profile_changed` 21, `module_files` 13, `touched_by_both` 3 (`appframework/sdlmgr.cpp`, `scripts/ios/package-ipa.sh`, `wscript`), `a1_a2_differ` 0, `symbolic_links` 6 | **VERIFIED** (Linux-хост) |
| Чек составленного дерева `compose` | rc=2 за 136 с; pass `linux`: `units=333 compiled=329 failed=0 apple-sdk=4`; `linux-baseline`: `329/325/0/4`; pass `ios`: `333/325/0/8`; `ios-baseline`: NOT RUN | **VERIFIED** (Linux-хост) |
| Чек профиля на чистом экспорте `pristine` | rc=2 за 135 с; pass `linux`: `333/330/0/3`; `linux-baseline`: `329/326/0/3`; pass `ios`: `333/326/0/7`; `ios-baseline`: NOT RUN | **VERIFIED** (Linux-хост) |
| Сужение `ULONG` | `0 of 329` и `0 of 325` (compose), `0 of 330` и `0 of 326` (pristine) unit сообщают о чём-либо | **VERIFIED** (Linux-хост) |
| `bash -n` на `package-ipa.sh` составленного дерева | ok | **VERIFIED** (WSL) |
| `git diff --check` | без замечаний | **VERIFIED** |

Пояснения к числам:

- rc=2 чекера — «один проход не выполнен целиком», а не сбой unit: `ios-baseline` не запускается из-за отсутствующего `thirdparty/angle/include`.
- `apple-sdk` — «не pass», а не ошибка: unit требует заголовок iOS SDK. На чистом экспорте в pass `linux` это `d3d9metal_apple.mm` (дважды: в `shaderapidx9` и в `appframework`) и `engine/audio/voice_record_openal.cpp`; в pass `ios` добавляются четыре unit движка (`sys_dll.cpp`, `sys_dll2.cpp`, `bugreporter.cpp`, `audio/voice_mixer_controls_openal.cpp`).
- Разница между составленным деревом и чистым экспортом в один unit — `appframework/AppSystemGroup.cpp`: шаг патчей workflow добавляет в него `<os/log.h>`.
- pass `ios` вне Darwin получает один stand-in — `malloc/malloc.h` (объявление `malloc_size`).
- Сборка для iOS, `build_d3d9metal.sh` на настоящей машине, устройство и кадр — **NOT TESTED** (раздел 13).

## 13. Блокеры (пункт 11 задания)

### Б1. Нет macOS, Xcode и Apple SDK — **BLOCKED**

- Что заблокировано: сборка `shaderapidx9` и движка для `aarch64-apple-ios`, `build_d3d9metal.sh`, `./waf configure --ios --d3d9metal`, линковка образов, IPA профиля.
- Почему: машина — Windows без инструментальной цепочки Apple; библиотека собирается только под `aarch64-apple-ios`.
- Что сделано: компиляция всех unit профиля `clang++` под LP64; `build_d3d9metal.sh` и порядок конфигурации — на стендах unit-тестов; список того, что проверит первая линковка (раздел 7).
- GitHub Actions `macos-15`: see `docs/IOS_BUILD.md`. The local Mac referenced in this historical handoff is unavailable.
- Следующий шаг: первый запуск по 11.3 на любом Mac; читать лог линковки `shaderapidx9`, затем ошибки waf.

### Б2. Устройство: подпись и provisioning — **BLOCKED**

- Что заблокировано: установка на iPhone, создание устройства Direct3D 9, кадр.
- Почему: нет устройства с подписанным bundle; CI делает только ad-hoc codesign.
- Что сделано: `MinimumOSVersion` 16.0 в bundle профиля; codesign SDL2 сохранён; Metal-вид окна и таблица хоста написаны и компилируются.
- Альтернативы: устройство владельца с development-подписью. Simulator исключён: `--d3d9metal` отказывает `--simulator`, а сборка mtld3d для Simulator — **BLOCKED**: `objc2-metal-fx` — безусловная зависимость `mtld3d-unix`, которого нет в SDK симулятора (`docs/research/m2_1/report-C1-d3d9-to-metal.md`, пункт 4.5).
- Следующий шаг: после Б1 — установить, снять лог загрузки, подтвердить создание устройства и первый кадр; до этого профиль не называть рабочим renderer'ом.

### Б3. CI на macOS требует публикации — **BLOCKED**

- Что заблокировано: прогон профиля в GitHub Actions; до этого — любой job, собирающий `libd3d9metal.a`.
- Почему: локальная история не происходит от remote tip. Коммит `d967076` воспроизводит дерево tip'а `b10aa71e…` (92 файла; `локальный архив исходной линии 2026-12-19:134`), следующие 6 коммитов (`518669a` … `ee1bca5`) не опубликованы; у ветки нет upstream (`git branch -vv`); rebase и force push запрещены; публикация — отдельная операция с решением владельца (`исторического задания M2.1–M3 (локальный архив)`, `:120`).
- Что сделано: профиль композиционируется с шагом патчей workflow (раздел 12); для входа в CI достаточно трёх шагов после шага патчей: применить патч, собрать библиотеку, вызвать `package-ipa.sh` с `RENDERER=d3d9metal`.
- GitHub Actions is the selected device build environment. The current checkout is not available as a GitHub ref.
- The new job is opt-in. Public CI retains diagnostics only; the IPA needs an authorised distribution channel.

## 14. Разрывы

| Что препятствует | Условие, которое закрывает |
|---|---|
| Сборка для iOS | Mac с Xcode и stable Rust с target `aarch64-apple-ios` (Б1) |
| Устройство и кадр | устройство с signing (Б2) — после сборки |
| Профиль в CI | решение владельца о публикации историй (Б3) |
| Неизвестные пункты раздела 7 | первый прогон на macOS: линковка, `nm -u` библиотеки, лог загрузки устройства |

## 15. Следующие действия и точка продолжения (пункт 12 задания)

Следующие проверки идут от выбора мода и чтения VPK к жизненному циклу и первому кадру.

1. [ADR 0008](./ADR/0008-device-d3d9metal.md); macOS: 11.3, 17.
2. GitHub Actions `macos-15`: the owner has no Mac. See `docs/IOS_BUILD.md` for the current workflow.
3. Review the first iPhoneOS link log and close items 5, 12 and 13 in section 7.
4. После решения о публикации: вход `RENDERER` в job `renderer-build` workflow (или отдельный job) — три шага из раздела 13, Б3; прогон CI; артефакт IPA профиля.
5. Устройство: установка, лог, создание устройства, кадр — отдельный gate по правилам `docs/MILESTONE_1B_RENDERER_BRINGUP.md`.
6. Мелочи без спешки: комментарий `package-ipa.sh:12` (в дереве pin'а), чтение шести адресов `ULONG` (раздел 7, пункт 7), нужна ли waf'у сборка SDL2 из шага `build_sdl_matrix.sh` (раздел 11.3). Симуляторная цель mtld3d — **BLOCKED** до выноса MetalFX под feature; к профилю это не относится.

Точка продолжения для следующей сессии:

```
git -C <project-root> status --short -uall     # ожидается 35 путей: 6 изменённых, 29 новых
py -X utf8 ci\phase3-ios\run_unit_tests.py      # ожидается tests=374, failures=0
```

На Mac — разделы 11.3 и 17. Изменения после этого среза сначала сверить с `git status`.

Что читать, по порядку: этот документ; docstring `ci/phase3-ios/patch_d3d9metal_profile.py:1-53`; `docs/research/m2_1/README.md`; раздел 4 `исторического задания M2.1–M3 (локальный архив)`; правила работы — `PROJECT_PLAN.md`, раздел 9.

## 16. Состояние Git и резервные копии

- Ветка `main`, HEAD `ee1bca5cdbdb935ba31c7adba3f8cb79638aa5a0`, 37 коммитов, у ветки нет upstream; stash и worktree пусты.
- Рабочее дерево: 6 изменённых отслеживаемых файлов (`NOTICE`, `PROJECT_PLAN.md`, `README.en.md`, `README.md`, `docs/LEGAL_AND_LICENSES.md`, `docs/MILESTONE_1B_RENDERER_BRINGUP.md`; 87 строк добавлено, 11 удалено) и 26 новых файлов (6 инструментов, 13 файлов модуля, 6 файлов исследования, этот документ). Удалений нет. Ничего не закоммичено и не отправлено.
- Коммит в этой итерации не делался: по заданию он не нужен ради процедуры. Если следующая сессия решит зафиксировать состояние локальными коммитами, проверить состав каждого (`git status --short -uall`, `git diff --stat`): в коммит не должны попасть резервные копии, `research/upstream/` (исключён `.gitignore:33`), игровые данные и секреты.
- Клон pin'а: `research/upstream/source-engine-ios-render-build` на `efda7d36…`, submodule `thirdparty` на `c5b901ec…` (submodule `ivp` и `lib` не инициализированы); клон mtld3d: `research/upstream/kanapitsas-mtld3d-native` на `101f37d3…`. Оба исключены из git.
- Резервная копия «до правок безопасной остановки» (после §1, до §3 задания): `<local-backup>/` и рядом `.zip` (2 967 646 байт, 910 записей, SHA-256 `ac29227f3c04d309b0b6d815553246ae73ef08fe20f9280354143a487db40390`), вторая копия — `<secondary-local-backup>` (**VERIFIED**: `verify_backup.py` — 13 проверок из 13, хеши копий равны).
- Копия финального состояния создаётся после этого документа тем же инструментом (`backup_checkpoint.py` с каталогом `<project-root>-backup`, вторая копия — `<secondary-local-backup>`, имя `m21-checkpoint-<время UTC>`); её путь и хеш — в финальном отчёте сессии, а не в этом файле. Копия содержит дерево проекта, `.git`, bundle всех ссылок, инструменты сессии (`tooling/`) и не содержит игровых данных и секретов.

## 17. Продолжение: M2.1 и начало M2.2 (device ARM64)

- **VERIFIED** (Windows/WSL): исходный набор 369 тестов и оба валидатора воспроизведены. У архива `…T133507Z` совпали 998 файлов манифеста и обе копии; все файлы рабочего дерева совпали. При сравнении живого `.git` обнаружен один добавившийся недостижимый пустой blob; проверка состава `.git` в этом повторе дала FAIL, `git bundle verify` — PASS. Игровых данных проверка в архиве не обнаружила.
- **VERIFIED** (WSL): `python3 ci/phase3-ios/check_d3d9metal_composition.py` вернул 0, все шесть Git-ссылок сохранили цели, оба порядка дали одинаковое дерево. Оба инструмента используют один способ копирования. Добавлены проверки пустого каталога, висячей ссылки и отказа заменить ранее созданный каталог; `--work` для композиции должен быть новым. Профиль: 47 тестов без пропусков; 24 мутанта обнаружены.
- **VERIFIED** (Windows): `py -X utf8 ci/phase3-ios/run_unit_tests.py` — 374 теста, 0 ошибок, падений и пропусков; `validate_audit.py` — 16 файлов; `validate_commit_messages.py` — 37 коммитов.
- **VERIFIED** (исходник pin'а): `GAME=cstrike` передавался в waf, но при отсутствии `-game` launcher выбирал `hl2`. `ci/phase3-ios/patch_ios_default_game.py` добавляет значение из bundle для сборки CS:S; явный `-game` приоритетнее. Патч предназначен для частной локальной device-сборки и не включён в CI. Исходные файлы закреплённого дерева не переносятся в репозиторий, правовая оговорка записи 5.2.1 сохраняется.
- На Mac применить `python3 ci/phase3-ios/patch_ios_default_game.py engine` после патча профиля и запустить упаковку `( cd engine && GAME=cstrike RENDERER=d3d9metal bash scripts/ios/package-ipa.sh )`. Для ручной проверки скопировать свой `cstrike/` целиком в `Documents` приложения через Files; `gameinfo.txt` должен находиться внутри `cstrike/`. Каталог импорта из плана не реализован; копирование пользовательского контента в IPA не предусмотрено.
- **BLOCKED** (нужны Mac/Xcode и подписанное приложение на iPhone): подтвердить значение `CSSourceDefaultGame` в готовом plist, выбор `cstrike` без аргументов, сохранение явного `-game` и открытие файла, существующего только в тестовом VPK. Строки `filesystem BaseDir` недостаточно: сравнить фактические прочитанные байты через `IFileSystem` и повторить с удалённым тестовым VPK. Затем проверять полноценный shutdown и повторный запуск. Отдельная Simulator-проверка не относится к новой цели.
