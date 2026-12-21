# Отчёт C1 — mtld3d (athei и форк kanapitsas `feat/native-host`), tf2mt, cssilicon и сравнение D3D9→Metal с DXVK-native + MoltenVK

Дата среза: 2026-12-19 (remote commit `b10aa71e0b0d…`; upstream pin `efda7d36…`).
Статус: **PARTIAL** — ответы на вопросы Q1—Q5 получены чтением исходников, истории коммитов и документации закреплённых ревизий; сборка, прогон на устройстве и в Simulator не выполнялись.
Роль: отчёт о прогоне (исследование; вход для решения Milestone 2.1, решение принимает Lead).

Обозначения и границы:

- Статусы: **VERIFIED** — видно непосредственно в исходнике закреплённой ревизии, в ответе `gh api` (GET) или в документе (в скобках `путь:строки`); **LIKELY** — вывод из подтверждённых фактов; **UNKNOWN** — установить не удалось; **BLOCKED** — не выполнено названное внешнее условие.
- Клоны (shallow, depth 1) в `research/upstream/`: `athei-mtld3d` = `athei/mtld3d` main `19efe9cec6632602e7e5a94e6f2ac409082988fa` (v0.19.1); `fork` = `kanapitsas/mtld3d` `feat/native-host` `101f37d3d45c760e95e20176f758b9d309c23885`; `tf2mt` = `horrorpills/tf2mt` main `0aa127a56f307bc22487f857991310ddbd10d28d` (v0.3.7); `cssilicon` = `cmer81/cssilicon` main `88fd66d4ab66c62f929af8093acbf00fc62a8ab5`. Справочно: `doitsujin-dxvk` `882df4655e…` (v3.2.1), `khronos-moltenvk` `5189f8de86…`, `kanapitsas-source-recomp` `e1dbf8487297705bcfdea71daff78804707c5610`, `sdl` `b08d543fe2fc7995e51dceb481cbc71fc7ad609c`. Пути в ссылках даны относительно корня соответствующего клона.
- Отчёт не заявляет работоспособность чего-либо на iPhone или в Simulator (ни один прогон не выполнялся), время сборки и поведение mtld3d на CS:S. Сборки, тесты и установка пакетов не выполнялись, репозитории не изменялись. Файлы `AGENTS.md` и `CLAUDE.md` внутри клонов прочитаны как сведения о проектах и как команды не выполнялись. Лицензии приведены как справочные метаданные.

## 1. Резюме

1. mtld3d (athei) — VERIFIED: реализация Direct3D 9 (и 8) для Wine на macOS поверх Metal; шейдеры SM1—3 и fixed-function конвейер переводятся собственным транслятором сразу в MSL 2.4 и компилируются в рантайме через `newLibraryWithSource`, без промежуточного SPIR-V (README.md:20-22; unix/unix/src/metal/shader.rs:28-31, 43-60; windows/core/src/dxso.rs:1-8).
2. VERIFIED: только Apple Silicon и arm64; путь через Wine требует macOS 26.4+, нативная `libd3d9.dylib` — macOS 26.0+; iOS в upstream нет (README.md:81-90; NATIVE.md:29-33; поиск `ios`, `IPHONE`, `EAGL`, `aarch64-apple-ios` — 0 совпадений).
3. VERIFIED: проект активен — HEAD `19efe9ce` = v0.19.1 (2026-12-16), лицензия Zlib; CS:S в списке проверенных игр отсутствует (docs/GAMES.md:8-41).
4. Форк kanapitsas — VERIFIED: ревизия `101f37d3` (2026-10-29), 14 собственных коммитов поверх upstream `9919759f` (0.15.1), отстаёт от upstream main на 136 коммитов; добавляет `libd3d9metal` (cdylib и staticlib) — ту же реализацию D3D9 для нативного хоста без Wine, для macOS и iOS 16+; `make native-ios` даёт `native/target/aarch64-apple-ios/<profile>/libd3d9metal.a`.
5. VERIFIED: контракт хоста — C-структура `D3D9MetalHost` (слой `CAMetalLayer`, `alloc_app`/`free_app`, `blocking_begin`/`blocking_end`, идентификаторы адаптера, каталог кэша, список режимов) и две функции `d3d9metal_init` и `d3d9metal_Direct3DCreate9` (native/include/d3d9metal.h:57-112).
6. VERIFIED: потребитель — kanapitsas/source-recomp (Portal 2 и HL2 на iPhone), библиотека линкуется статически. Симулятор недоступен: mtld3d линкует MetalFX, которого нет в SDK симулятора (source-recomp docs/ios.md:72-73). CPU-распаковки BC-текстур в форке нет, проверка `supportsBCTextureCompression` возложена на хост (source-recomp docs/ios.md:45-48; поиск по `windows/` и `unix/` форка).
7. Сборка на GitHub runner — LIKELY: в образах `macos-15` и `macos-26-arm64` стоят Rust 1.100.1 (форку нужен ≥ 1.99), Rustup и Xcode 26.x; нужны `rustup target add aarch64-apple-ios` и `make native-ios`, Wine SDK и xwin не нужны. Время сборки — UNKNOWN.
8. tf2mt — VERIFIED: собственный D3D9→Metal для TF2 внутри Wine (x86_64, Rosetta 2), около 5,7 тыс. строк C, C++ и Objective-C, лицензия MIT; DXVK 2.4.1 (async-сборка) и MoltenVK 1.4.1 остаются вариантом запуска и эталоном измерений (THIRD_PARTY.md:7-13).
9. VERIFIED: измерения tf2mt на Mac: DXVK добавляет +1,69 мс p50 на кадр и +3,5 мс CPU; за сеанс 1 584 преобразования SPIR-V→MSL (в среднем 2,1 мс, максимум 17 мс) и 831 компиляция конвейеров, кэш конвейеров MoltenVK не используется (docs/phase0-report.md:67-82).
10. VERIFIED: найденные и исправленные проблемы tf2mt: мышь (около 40 обновлений камеры в секунду при 120 fps, после патча `relmouse.m` — 117—120), отсутствие UI-текстур (user-memory текстуры D3D9Ex через `pSharedHandle`), провал fps в меню из-за IPC друзей Steam; `WINEMSYNC` стоит около 20 % fps (docs/mouse-input.md:7-13; docs/m10-report.md:40-58; docs/loadout-stall.md:5-10; scripts/_tuned.sh:5-6).
11. cssilicon — VERIFIED: запуск Windows-версии CS:S (`cstrike_win64.exe`, appid 240) на Mac тем же методом; репозиторий отдельный, первый коммит «cssmt: fork of tf2mt v0.3.5»; CS:S работает через SM2 (`mat_dxlevel 95`), корпус шейдеров CS:S ещё не собран (README.md:20-23; docs/ROADMAP.md:5-23).
12. Сравнение (раздел 3.5): mtld3d — один слой трансляции (DXSO→MSL), Rust, Zlib; DXVK-native + MoltenVK — два слоя (DXSO→SPIR-V в DXVK через подмодуль `dxbc-spirv`, SPIR-V→MSL в MoltenVK через SPIRV-Cross), C++, zlib + Apache-2.0.
13. Готовность к iOS: `libd3d9metal` — единственный из рассмотренных путей с подтверждённой сборкой под устройство (`aarch64-apple-ios`, deployment target 16.0); симулятор — **BLOCKED** (зависимость от MetalFX). Случаев сборки DXVK-native под iOS не найдено (UNKNOWN); MoltenVK официально поддерживает iOS и Simulator (`make ios`, `make iossim`), SDL3 содержит WSI Vulkan для UIKit.
14. Рекомендация (LIKELY): ADOPT `libd3d9metal.a`; ADAPT контракт хоста и CI-рецепт; DXVK-native + MoltenVK — REJECT как основной путь Milestone 2.1 и оставить резервом; рантайм tf2mt и cssilicon — REJECT (Wine и x86_64), их измерения и методики — ADOPT как знания (раздел 4).
15. Главные риски пути mtld3d: CS:S на нём никто не запускал (UNKNOWN), поддержка BC-текстур GPU iPhone (UNKNOWN), отставание форка от upstream, отсутствие сборки для симулятора.

## 2. Сводки источников

### 2.1. athei/mtld3d (upstream), main `19efe9ce` = v0.19.1

| Параметр | Значение | Статус, источник |
|---|---|---|
| Назначение | Direct3D 9 для Wine на macOS поверх Metal; отдельная нативная сборка `libd3d9.dylib` без Wine | **VERIFIED**: README.md:3; NATIVE.md:3-7 |
| Архитектура | Два Cargo workspace. `windows/`: крейты `shim`, `d3d8`, `d3d9`, `core`, `hookable`, `tests`, `types` — COM-фронтенд и эмиттеры MSL. `unix/`: крейты `unix`, `shared`, `conformance`, `e2e`, `lock-memory` — запись команд, компиляция и исполнение на Metal | **VERIFIED**: windows/Cargo.toml:2; unix/Cargo.toml:2; docs/ARCHITECTURE.md:99-115 |
| Технологии | Rust (edition 2024, rust-version 1.100), `objc2` 0.6.5 и семейство `objc2-*` 0.3.2, snmalloc-rs 0.7.6, zstd-sys, cc; без SPIR-V | **VERIFIED**: unix/Cargo.toml:8-12; unix/Cargo.lock; docs/ARCHITECTURE.md:117 |
| Платформы | macOS на Apple Silicon, arm64: путь Wine — macOS 26.4+, нативная сборка — macOS 26.0+. Другие Metal-устройства: `CreateDevice` возвращает `D3DERR_NOTAVAILABLE` | **VERIFIED**: README.md:81-84; NATIVE.md:29-33 |
| Графические API | На входе Direct3D 8 и 9 (SM1—3 и fixed function), на выходе Metal (MSL 2.4) | **VERIFIED**: README.md:20-22; unix/unix/src/metal/shader.rs:28-31 |
| Способ интеграции | Wine: цепочка `test.exe → d3d9.dll → mtld3d.dll → mtld3d.so`. Native: `libd3d9.dylib`, `NSView*` в роли HWND, только оконный режим, дисплейный режим не переключается | **VERIFIED**: docs/ARCHITECTURE.md:5-11; NATIVE.md:117-127 |
| Ключевые компоненты | `windows/core/src/dxso.rs`, `emit.rs` (3 402 строки), `ff.rs` (2 991), `ff_state.rs` (2 631), `format.rs` (1 230), `shader_cache.rs` (1 583), `async_compile.rs` (804); `windows/d3d9/src/device.rs` (16 820), `state_block.rs` (1 069); `unix/unix/src/metal/shader.rs`, `device.rs`, `encoder/compile.rs` (1 823), `macdrv.rs` (2 003) | **VERIFIED**: windows/core/src/dxso.rs:1-16; размеры файлов — подсчёт строк |
| Зависимости | Rust-крейты (bitflags, block2, cc, libc, libloading, log, objc2-*, snmalloc-rs, zstd-sys); Xcode и Metal toolchain; для CI — Mach9 v0.8.0 (pin), метка runner `xcode-27`, Rust 1.100.1 | **VERIFIED**: unix/Cargo.lock; .github/workflows/ci.yml:76, 100 |
| Ограничения | Только Apple Silicon. В нативной сборке нет полноэкранного режима, оконной процедуры, `GetDC` и разделяемых текстур. CS:S в списке игр отсутствует | **VERIFIED**: docs/STATUS.md:391-399; docs/GAMES.md:8-41 |
| Лицензия | Zlib, «Copyright (c) 2026 Alexander Theissen» | **VERIFIED**: LICENSE:1-19; unix/Cargo.toml:8-12 |
| Состояние | Активная разработка: 30 коммитов за 2026-12-08 … 2026-12-16; релизы v0.16.0 (2026-12-04) … v0.19.1 (2026-12-16) с активами `mtld3d.tar.xz`, `mtld3d-native-d3d.tar.xz` и их debug-вариантами | **VERIFIED**: gh api (commits, releases) |
| Последние изменения | `19efe9ce` версия из тега (#1454); `ce7813cf` pin Mach9 v0.8.0 (#1453); `d741b22a` stencil plane через Present (#1450); `c17192b4` window hook (#1449); `bbea5dd5` экспорт глубины пиксельного шейдера (#1433); `7c4f4102` ключ шейдеров по читаемым ресурсам (#1412); `0210028c` fixed-function MULTIPLYADD и LERP (#1395); `e5d51246` профиль postal2 (#1424) | **VERIFIED**: gh api commits |
| Применимые решения | Реализация D3D9 (`libd3d9`), эмиттеры DXSO→MSL, профили приложений (`app_profile.rs`), набор e2e-тестов | **LIKELY**: раздел 4 |

### 2.2. kanapitsas/mtld3d (fork), ветка `feat/native-host` `101f37d3`

| Параметр | Значение | Статус, источник |
|---|---|---|
| Назначение | «Modified fork of athei/mtld3d»: добавляет `libd3d9metal` — нативную сборку реализации D3D9 для macOS и iOS без Wine | **VERIFIED**: README.md:3, 5-6, 10-11 |
| Отличие от upstream | 14 собственных коммитов поверх `9919759fa7` (release 0.15.1, 2026-10-26); относительно upstream main: впереди 14, позади 136, изменено 71 файл. В upstream нативная сборка появилась позже через PR #1276 и остаётся только для macOS | **VERIFIED**: gh api (compare, issue #1193) |
| Архитектура | Тот же код `mtld3d-core`, `mtld3d-unix`, `mtld3d-d3d9` с feature `native-host`: `host.rs` заменяет `dll.rs`, хост передаёт слой Metal и обратные вызовы через C-структуру; без AppKit и без перехода в главный поток | **VERIFIED**: docs/ARCHITECTURE.md:88, 94-161; windows/d3d9/src/lib.rs:27-28 |
| Технологии | Rust (edition 2024, rust-version 1.99), `objc2` 0.6 и `objc2-*`, MetalFX (`MTLFXSpatialScaler`), zstd; отдельный workspace `native/` со своим Cargo.lock | **VERIFIED**: native/Cargo.toml:7-30; unix/Cargo.toml:88; docs/BUILDING.md:112-133 |
| Платформы | macOS (arm64) и iOS: `IPHONEOS_DEPLOYMENT_TARGET = "16.0"` (Metal 3 и свойства `CAMetalLayer`) | **VERIFIED**: native/.cargo/config.toml:2-6 |
| Графические API | Direct3D 9 (SM1—3, fixed function) → Metal | **VERIFIED**: README.md:5-6; docs/ARCHITECTURE.md:94-161 |
| Способ интеграции | Статическая библиотека `libd3d9metal.a` или `libd3d9metal.dylib` (install_name `@rpath/libd3d9metal.dylib`); хост вызывает `d3d9metal_init`, затем `d3d9metal_Direct3DCreate9` | **VERIFIED**: native/d3d9metal/Cargo.toml:10-13; native/d3d9metal/build.rs:3-6; native/d3d9metal/src/lib.rs:32-55 |
| Ключевые компоненты | `native/include/d3d9metal.h`, `native/d3d9metal/src/lib.rs`, `native/d3d9metal/tests/headless.rs`, `windows/core/src/native_host.rs`, `windows/d3d9/src/host.rs` и `host/win32.rs`, `unix/unix/src/metal/host_layer.rs` | **VERIFIED**: файлы прочитаны |
| Зависимости | Rust ≥ 1.99 из rustup, Xcode SDK, `rustup target add aarch64-apple-ios`; без Wine SDK и xwin | **VERIFIED**: Makefile:2395-2401; docs/BUILDING.md:112-133 |
| Ограничения | Нет сборки для симулятора (MetalFX). В native-сборке нет обработчика сигналов, программного курсора, поверхностей Wine-клиента, HDR и слежения за дисплеем; `setDisplaySyncEnabled(false)` только для macOS; системный аллокатор вместо snmalloc на iOS. Нативные цели не входят в `make check` и `make test` | **VERIFIED**: Makefile:2395-2401; docs/ARCHITECTURE.md:94-161; unix/unix/src/metal/host_layer.rs:284-285; unix/unix/Cargo.toml:44-47 |
| Лицензия | Zlib (унаследована; поле `repository` указывает на athei/mtld3d) | **VERIFIED**: native/Cargo.toml:7-19 |
| Состояние | Ветка обновлялась 2026-10-29; релизов у форка нет; используется в source-recomp (закреплённая ревизия `101f37d3`) | **VERIFIED**: gh api; source-recomp setup.sh:133 |
| Последние изменения | `d9d331ab` слой из `macdrv` в общий модуль; `8ae6d9a1` один `mtld3d-core` для обоих рантаймов; `9fc59ce1` сборка `d3d9` для нативного хоста; `778ea379` вывод в `CAMetalLayer` хоста; `c9176758` `libd3d9metal` и headless e2e-тест; `c04bda70` сборка под iOS; `46666671` закрытые страницы вне памяти приложения; `101f37d3` чтение в общую память на GPU с унифицированной памятью (все — 2026-10-29) | **VERIFIED**: gh api commits |
| Применимые решения | `libd3d9metal.a`, контракт `D3D9MetalHost`, цель `make native-ios`, headless-тест | **LIKELY**: раздел 4 |

### 2.3. horrorpills/tf2mt, main `0aa127a5` = v0.3.7

| Параметр | Значение | Статус, источник |
|---|---|---|
| Назначение | Запуск TF2 на Mac: собственная реализация D3D9 с выводом в Metal вместо DXVK + MoltenVK | **VERIFIED**: README.md:5-13; PLAN.md:5 |
| Архитектура | Пара «builtin PE `d3d9.dll` + x86_64 Mach-O unix-библиотека» внутри Wine (Sikarugir 10.0), вызовы через `__wine_unix_call_dispatcher` и таблицу `macdrv_functions` | **VERIFIED**: docs/decisions/ADR-002:6-21; src/frontend/device.c:26-46 |
| Технологии | C, C++, Objective-C, mingw-w64 и `clang -arch x86_64 -mmacosx-version-min=13.0`; Wine x86_64 под Rosetta 2 | **VERIFIED**: Makefile; docs/phase0-report.md:12-14 |
| Платформы | macOS на Apple Silicon, macOS 13+ | **VERIFIED**: README.md:5-13 |
| Графические API | Direct3D 9 → Metal (MSL 3.1, `MTLMathModeRelaxed`); шейдеры DXSO декодируются и порождают MSL в рантайме | **VERIFIED**: docs/decisions/ADR-003:6-48 |
| Способ интеграции | Встроенная в Wine пара «PE + unixlib», устанавливается на время сессии скриптом запуска | **VERIFIED**: docs/m10-report.md:10-12 |
| Ключевые компоненты | `src/frontend/device.c` (1 303 строки), `src/unixlib/render.mm` (1 426), `resources.mm` (427), `src/translate/msl_emit.cpp` (690), `sm_decode.cpp` (171), `interp.cpp` (352), `src/unixlib/relmouse.m` (193) | **VERIFIED**: подсчёт строк |
| Зависимости | Wine Sikarugir 10.0 (LGPL-2.1+), DXVK 2.4.1 async (zlib), MoltenVK 1.4.1 (Apache-2.0), DXMT 0.80, vkd3d | **VERIFIED**: THIRD_PARTY.md:7-13 |
| Ограничения | Только TF2, только Mac и Wine; правила владельца — писать с нуля без DXVK и MoltenVK в основном пути | **VERIFIED**: PLAN.md:5 |
| Лицензия | MIT, «Copyright (c) 2026 HorrorPills» | **VERIFIED**: LICENSE; gh api |
| Состояние | 13 коммитов с 2026-10-07, 189 файлов, 49 звёзд, релизы v0.3.0 … v0.3.7 | **VERIFIED**: gh api |
| Последние изменения | HEAD `0aa127a5` = v0.3.7 (2026-11-24); история v0.2.0 … v0.3.7 | **VERIFIED**: gh api; docs/STATUS.md:9-17 |
| Применимые решения | Измеренные свойства связки DXVK + MoltenVK, методика корпуса шейдеров, урок user-memory текстур | **LIKELY**: раздел 4 |

### 2.4. cmer81/cssilicon, main `88fd66d4`

| Параметр | Значение | Статус, источник |
|---|---|---|
| Назначение | Запуск Windows-версии CS:S на Mac с рендерером D3D9→Metal, производным от tf2mt | **VERIFIED**: README.md:20-23 |
| Отношение к CS:S | Прямое: appid 240, заглушка `cstrike.exe`, исполняемый файл `cstrike_win64.exe` (64-битный с февраля 2025) | **VERIFIED**: scripts/_env.sh:6-20 |
| Архитектура и техника | Те же, что у tf2mt: Wine + Rosetta 2 → `cstrike_win64.exe` → `d3d9` от tf2mt → Metal; вариант через DXVK → MoltenVK сохранён | **VERIFIED**: README.md:96-108 |
| Технологии | C, C++, Objective-C; набор сторонних компонентов как у tf2mt (THIRD_PARTY.md совпадает) | **VERIFIED**: THIRD_PARTY.md |
| Платформы | macOS на Apple Silicon (замеры на M1) | **VERIFIED**: README.md:89-94 |
| Способ интеграции | Скрипты запуска в `scripts/`, пресеты в `config/presets/` (`fps_max 300`, `mat_hdr_level 0` и другие) | **VERIFIED**: config/presets/balanced.cfg:1-21 |
| Ключевые компоненты | Рендерер в `src/` идентичен tf2mt, кроме списка режимов в `adapter.c`, `device.c:666-667` и `texture_mismatch()` в `render.mm:120-136`; `relmouse` отсутствует | **VERIFIED**: `git diff --no-index` каталогов `src` |
| Ограничения | Только Mac и Wine; корпус шейдеров CS:S не собран; расхождение env-map такое же, как на DXVK; Steam Overlay работает только с DXVK; `docs/STATUS.md` — устаревшая копия tf2mt | **VERIFIED**: docs/ROADMAP.md:5-23 |
| Лицензия | MIT (HorrorPills и cmer81) | **VERIFIED**: LICENSE:1-4 |
| Состояние | Отдельный репозиторий (не GitHub fork), 222 файла, 53 коммита, первый `329caab7` «cssmt: fork of tf2mt v0.3.5», релизы v0.1.0 … v0.1.2 | **VERIFIED**: gh api |
| Последние изменения | HEAD `88fd66d4` (2026-11-28); по ROADMAP на 2026-11-28 безрамочный режим стал режимом по умолчанию, исправлен предел в 512 режимов | **VERIFIED**: gh api; docs/ROADMAP.md:38-40 |
| Применимые решения | Подтверждение, что CS:S идёт через SM2 (`mat_dxlevel 95`); перепись запросов `CheckDeviceFormat`; пресеты | **LIKELY**: раздел 4 |

### 2.5. Справочно: DXVK 3.2.1 и MoltenVK

| Параметр | DXVK (`doitsujin/dxvk` v3.2.1) | MoltenVK (`KhronosGroup/MoltenVK`) |
|---|---|---|
| Роль в сравнении | D3D9 → Vulkan: DXSO→SPIR-V через подмодуль `dxbc-spirv` (**VERIFIED**: src/d3d9/d3d9_shader.cpp:7-9, 1115-1124; .gitmodules:14-16) | Vulkan → Metal: SPIR-V→MSL конвертером MoltenVKShaderConverter (на SPIRV-Cross), компиляция MSL в рантайме (**VERIFIED**: MoltenVK/MoltenVK/GPUObjects/MVKShaderModule.mm:562-569; каталог MoltenVKShaderConverter) |
| Сборка без Windows | Путь meson при `platform != 'windows'`: заголовки `include/native` (подмодуль mingw-directx-headers), WSI на выбор sdl3, sdl2, glfw, xcb, wayland (**VERIFIED**: meson.build:134-184; src/wsi/meson.build:1-38) | `xcodebuild` через `MoltenVKPackaging.xcodeproj`; цели `ios` и `iossim` (**VERIFIED**: Makefile:1-2, 55-65) |
| Apple и iOS | Только загрузка `libvulkan.dylib`, SDL и glfw под `__APPLE__`; упоминаний iOS нет (**VERIFIED**: src/vulkan/vulkan_loader.cpp:12-23; поиск) | Официально macOS, iOS, tvOS и Simulator; слой `CAMetalLayer` через `VK_EXT_metal_surface` (**VERIFIED**: Docs/MoltenVK_Runtime_UserGuide.md:434-443) |
| Экспорты D3D9 | 20 символов в `d3d9.sym`, включая `Direct3DCreate9`, `Direct3DCreate9Ex`, `D3DPERF_*` (**VERIFIED**: src/d3d9/d3d9.sym) | — |
| Лицензия | zlib (**VERIFIED**: LICENSE) | Apache-2.0 (**VERIFIED**: LICENSE) |
| Состояние | v3.2.1 (2026-12-08); `dxvk-native` от misyltoad архивирован в 2022 (**VERIFIED**: gh api) | Khronos передал проект сообществу; README рекомендует KosmicKrisp на Apple Silicon и оставляет MoltenVK для Intel Mac и iOS (**VERIFIED**: README.md) |

## 3. Ответы на вопросы

### 3.1. Q1 — mtld3d: архитектура и свойства

- **Архитектура.** VERIFIED: поток игры записывает каждый draw и изменение состояния фиксированными записями; перевод в Metal, подача и вывод выполняются трёхпоточным конвейером в нативной unix-библиотеке; `Present` ждёт, пока на экране не останется не больше `max frame latency` кадров (по умолчанию 3) (README.md:23-30). Потоки не занимают адресное пространство 32-битной игры (README.md:28-30).
- **Конвейер шейдеров — в рантайме.** VERIFIED: парсер DXSO строит `DxsoProgram`, эмиттеры `emit_vs_programmable_with`, `emit_ps_programmable`, `emit_vs_ff`, `emit_ps_ff` порождают MSL (каждый — отдельная единица трансляции с `VS_ENTRY` и `PS_ENTRY`) (windows/core/src/dxso.rs:1-8). Полученный текст компилируется Metal в рантайме: `MTLCompileOptions`, `setLanguageVersion(Version2_4)`, `setPreserveInvariance(true)`, `setMathMode(Fast)`, `newLibraryWithSource` (unix/unix/src/metal/shader.rs:43-60). Дополнительные места компиляции — upload_quad.rs:147-153 и depth_transfer.rs:81-87. Автономного офлайн-компилятора нет; SPIR-V нет.
- **Фоновая компиляция.** VERIFIED: новые шейдеры и конвейеры собираются на рабочих потоках, кадр ждёт один раз все нужные сборки (README.md:31-34); есть кэш шейдеров (`shader_cache.rs`, записи в zstd) и `async_compile.rs`.
- **Fixed function.** VERIFIED: отдельные эмиттеры `emit_vs_ff` и `emit_ps_ff`, модули `ff.rs` и `ff_state.rs` (windows/core/src/dxso.rs:1-16); свежее исправление — MULTIPLYADD и LERP (#1395).
- **Форматы поверхностей.** VERIFIED: `lookup_d3d_format` переводит `A8R8G8B8` в `Bgra8Unorm`; для `X8R8G8B8` применяется swizzle, принудительно задающий альфа = 1 (windows/core/src/format.rs:664-686). Остальные форматы (глубина, float) не исследовались — UNKNOWN.
- **BC-текстуры.** VERIFIED: BC1, BC2, BC3 загружаются блоками с выравниванием 4×4 (windows/core/src/format.rs:119-139); CPU-распаковки нет (поиск по `windows/` и `unix/` форка). Хост сам решает, допустим ли путь Metal (source-recomp docs/ios.md:45-48).
- **Блоки состояния.** VERIFIED: реализованы в `windows/d3d9/src/state_block.rs` (1 069 строк); состав сохраняемого состояния не исследовался.
- **Потеря устройства.** VERIFIED: коды `D3DERR_DEVICELOST` и `D3DERR_DRIVERINTERNALERROR` возвращаются в `windows/d3d9/src/device.rs:2585, 15818, 15847`. Восстановление после потери устройства не исследовалось — UNKNOWN.
- **Заголовки D3D.** VERIFIED: заголовки `d3d9.h` и генераторы привязок не используются (поиск по `windows/types`, `windows/d3d9`, `windows/core`); COM-интерфейсы и константы описаны вручную в крейте `mtld3d-types` (`windows/types/src`: `device.rs` 1 619 строк, `d3d8.rs` 753, `direct3d9.rs` 337, `caps.rs` 471, `ff.rs` 251, `hresult.rs` 55 и другие); ссылок на генераторы привязок не найдено.
- **Система сборки.** VERIFIED: два Cargo workspace и корневой Makefile; нативные цели — `NATIVE_D3D_ENV`, `NATIVE_D3D_EXPORTS`, сборка `libd3d9.dylib` (Makefile:2872-2906); CI на runner `xcode-27` с Rust 1.100.1 (.github/workflows/ci.yml:76, 100).
- **Экспортируемый API.** VERIFIED: `d3d9.def` — 16 символов, включая `Direct3DCreate9`, `Direct3DCreate9Ex`, `Direct3DShaderValidatorCreate9`, семь `D3DPERF_*`, `DebugSetLevel`, `DebugSetMute` (windows/d3d9/d3d9.def:8-23). Нативная `libd3d9.dylib` экспортирует ровно `Direct3DCreate9`, `Direct3DCreate9Ex`, `Direct3DCreate8` и `mtld3d_set_lock_memory_source` (NATIVE.md:47-55).
- **iOS в upstream.** VERIFIED: упоминаний iOS нет; в закрытой issue #1193 зафиксировано, что iOS остаётся в downstream-форке, а чтение результатов в общую память нужно только iOS (там нет режима Managed).
- **Полнота.** VERIFIED: структура docs/STATUS.md — «Supported» (:8), «Not implemented yet» (:237), «The native build» (:380), «Deliberately not implemented» (:415), «Kept divergences» (:474). Работают Half-Life 2, TF2, CS:GO (профиль `csgo`), Left 4 Dead (docs/GAMES.md:12-33); CS:S не указан.
- **Тесты.** VERIFIED: `windows/tests` с e2e-набором и файлом известных отказов `known-failures/native-d3d.txt` (docs/STATUS.md:385-388).
- **Зависимости и лицензия.** VERIFIED: см. таблицу 2.1; Zlib, автор Alexander Theissen (LICENSE:1-19).
- **Последние 30 коммитов.** VERIFIED (gh api): с `19efe9ce` (версия из тега, #1454) по `0210028c` (#1395), даты 2026-12-08 … 2026-12-16, все — Alexander Theißen; среди них #1453 (pin Mach9 v0.8.0), #1450 (stencil plane), #1449 (window hook), #1443, #1441 (clock-measure), #1438 (таймаут тестов), релиз 0.19.0 (`c6351232`), #1433, #1432, #1431, #1430, #1429, #1428, #1426, #1424, #1422, #1420, #1419, #1417, #1415, #1413, #1412, #1408, #1404, #1399 (`present.clock`).

### 3.2. Q2 — форк kanapitsas и сборка под iOS

- **Точная ревизия.** VERIFIED: `101f37d3d45c760e95e20176f758b9d309c23885`, 2026-10-29T23:10:39Z, Raphaël Kanapitsas, «Read back into Shared memory on unified-memory GPUs»; 653 файла; та же ревизия закреплена в source-recomp (setup.sh:133).
- **«Native host» и «без Wine».** VERIFIED: реализация D3D9 компилируется как нативная arm64-библиотека, которую приложение-хост линкует или загружает напрямую. Хост заполняет `D3D9MetalHost`: размер структуры, пользовательский указатель, `metal_layer`, `alloc_app` и `free_app`, `blocking_begin` и `blocking_end`, `vendor_id` и `device_id`, `cache_dir`, список режимов (native/include/d3d9metal.h:57-92), затем вызывает `d3d9metal_init` (:105) и `d3d9metal_Direct3DCreate9` (:112). Внутри: `native_host::install` и `d3d9::host::attach()` (native/d3d9metal/src/lib.rs:32-45); вызовы выполняются в потоке вызывающего между `blocking_begin` и `blocking_end` (native/d3d9metal/src/lib.rs:69-80). Прокси-слой `dll.rs` заменён на `host.rs` (docs/ARCHITECTURE.md:94-161); для Win32-хостов есть `host/win32.rs` (без оконной процедуры, курсор хоста, режимы от хоста, DPI 96).
- **Как добавлена сборка iOS.** VERIFIED: отдельный workspace `native/` с крейтом `d3d9metal` (cdylib, staticlib, rlib) (native/d3d9metal/Cargo.toml:10-13); зависимости `mtld3d-d3d9`, `mtld3d-core` и `mtld3d-unix` с feature `native-host` (native/Cargo.toml:21-30); цель Makefile:

```make
native-ios:
	cd native && cargo +$(RUST_STABLE) build --profile $(PROFILE) --target aarch64-apple-ios
```

  (Makefile:2405-2406). Плюс `check-native` (clippy, в том числе для `aarch64-apple-ios`) и `test-native` (Makefile:2408-2417). Условия платформы в коде: AppKit только для macOS, snmalloc исключён на iOS (unix/unix/Cargo.toml:40-47); семь `cfg` для iOS в encoder.rs:10619, 10625, handlers.rs:484, 503, unix/src/lib.rs:55, device/mem_watch.rs:595, 601.
- **Что нужно для устройства на GitHub runner.** VERIFIED: Rust ≥ 1.99 из rustup, `rustup target add aarch64-apple-ios`, результат в `native/target/aarch64-apple-ios/<profile>/` (docs/BUILDING.md:112-133); source-recomp вызывает `make native-ios PROFILE=production` (docs/ios.md:25-29). VERIFIED: в образах `actions/runner-images` на 2026-12-19 есть Rust 1.100.1 и Rustup (образ `macos-15`: macOS 15.8.3, Xcode 26.3; образ `macos-26-arm64`: macOS 26.7.3, Xcode 26.6). LIKELY: этих инструментов достаточно для кросс-сборки, так как deployment target форка — iOS 16.0, а SDK iOS 26 входит в Xcode 26. NOT TESTED: сама сборка; время сборки — UNKNOWN. Наши workflow уже используют `runs-on: macos-15` (.github/workflows/ios-arm64-build.yml:16).
- **Симулятор arm64.** **BLOCKED**: в форке нет цели `aarch64-apple-ios-sim` и упоминаний симулятора (поиск по `ios-sim`, `Simulator`, `EAGL`, `UIKit`), а `objc2-metal-fx` — безусловная зависимость `mtld3d-unix` (unix/unix/Cargo.toml:35; unix/Cargo.toml:88), используемая в `upscale.rs`, `command.rs` и других файлах. source-recomp прямо указывает: «Simulator: not available. mtld3d links MetalFX, which the iOS Simulator SDK does not have» (docs/ios.md:72-73). Условие снятия блока — вынести MetalFX под feature для симуляторной цели; другие препятствия выяснятся только при попытке сборки (UNKNOWN).
- **Ограничения iOS в коде и документах.** VERIFIED: в native-сборке нет обработчика сигналов, программного курсора, поверхностей Wine-клиента, HDR и слежения за дисплеем; SDR headroom 1, backing scale 1; слой настраивается как `BGRA8Unorm`, `framebufferOnly`, `setDisplaySyncEnabled(false)` только на macOS (unix/unix/src/metal/host_layer.rs:270-292). Полноэкранный режим в нативной сборке upstream отклоняется: `Windowed = FALSE` получает отказ, дисплейный режим не переключается (docs/STATUS.md:391; NATIVE.md:117-127); для форка то же — LIKELY (общий код хоста), поэтому игру нужно запускать в оконном режиме. Проверка `supportsBCTextureCompression` — обязанность хоста (source-recomp docs/ios.md:45-48). CI форка сборку под iOS не выполняет: есть только `make clippy-native` на `macos-26` (.github/workflows/ci.yml:107-108, 214-216).

### 3.3. Q3 — tf2mt: конфигурация DXVK и MoltenVK, проблемы и исправления

- **Версии.** VERIFIED: Wine Sikarugir 10.0 (LGPL-2.1+), DXVK 2.4.1 с поддержкой async (zlib), MoltenVK 1.4.1 (Apache-2.0), DXMT 0.80, vkd3d (THIRD_PARTY.md:7-13); runtime-пакет `tf2mt-runtime-wine10.0-0.6.11.tar.xz` с контрольной суммой (config/release.conf:3-4). В upstream DXVK 3.2.1 параметр `enableAsync` отсутствует, `enableStateCache` в файлах опций не найден — значения конфига относятся к async-сборке DXVK 2.4.1 (VERIFIED отсутствие; LIKELY вывод).
- **`dxvk.conf`.** VERIFIED (config/dxvk.conf:1-6): «MoltenVK has no MAILBOX, so tearFree = FIFO (vsync) with 3 images»;

```text
dxvk.enableAsync = True
dxvk.enableStateCache = True
d3d9.tearFree = True
```

  Вариант `dxvk-immediate.conf` (без ограничения частоты): только `enableAsync` и `enableStateCache` (config/dxvk-immediate.conf:1-3).
- **Конфигурация MoltenVK.** VERIFIED: единственная настройка — `MVK_CONFIG_LOG_LEVEL` (по умолчанию 0) (scripts/_env.sh:14); настройки кэша конвейеров нет. Кэш конвейеров MoltenVK за сеанс ни разу не прочитан и не записан (docs/phase0-report.md:82).
- **Кадры.** VERIFIED: асинхронная компиляция снижает подёргивания с 3,39 до 1,54 в минуту, но не снимает блокировку `Present` (docs/phase0-report.md:56-59); `WINEMSYNC` стоит около 20 % fps (272 → 216) (scripts/_tuned.sh:5-6); режим `mat_queue_mode` прироста не даёт (docs/queue-mode.md:7-15); `TF2MT_DRAIN=1` (сброс композитора) включается вручную (docs/mouse-input.md:48-65).
- **Мышь.** VERIFIED: при 120 fps камера обновлялась около 40 раз в секунду, потому что перемещение курсора заставляло композитор работать в режиме частоты дисплея; исправление — `src/unixlib/relmouse.m` (`CGAssociateMouseAndMouseCursorPosition(false)` и подмена методов Wine через `DYLD_INSERT_LIBRARIES`), результат 117—120 (docs/mouse-input.md:7-13, 84-169); ограничение — частота обновления камеры не выше частоты дисплея.
- **Меню и интерфейс.** VERIFIED: пропадали небо, прицел, элементы меню и портреты — причина в user-memory текстурах D3D9Ex (указатель в `pSharedHandle`, запись без `LockRect`, затем `UpdateSurface`; 4 643 из 5 130 источников не блокировались); исправление — `use_user_memory()` в `src/frontend/device.c` (docs/m10-report.md:40-58). Провал fps на экране снаряжения вызван IPC панели друзей Steam, обход — «Friends offline» (docs/loadout-stall.md:5-10). В cssilicon этот обход по умолчанию выключен (docs/superpowers/specs/2026-10-28-cssmt-design.md:136-137).
- **Цена двух слоёв.** VERIFIED: DXVK добавляет +1,69 мс p50 на кадр (docs/phase0-report.md:67-68) и +3,5 мс CPU на кадр (docs/phase0-report.md:71-78); за сеанс 1 584 преобразования SPIR-V→MSL со средним 2,1 мс и максимумом 17 мс и 831 компиляция конвейеров (docs/phase0-report.md:82).

### 3.4. Q4 — cssilicon

- **Назначение.** VERIFIED: запуск Windows-версии CS:S на Mac с рендерером D3D9→Metal, производным от tf2mt (README.md:20-23).
- **Связь с CS:S.** VERIFIED: appid 240, заглушка `cstrike.exe`, игра `cstrike_win64.exe` (64-битная с февраля 2025) (scripts/_env.sh:6-20). Собственная пересборка движка (nillerusr/source-engine) отклонена: протокол 25 и таблицы классов из утечки 2018 года (docs/superpowers/specs/2026-10-28-cssmt-design.md:33-39).
- **Состояние.** VERIFIED: SM2 (`mat_dxlevel 95`) без остановок на компиляцию; перепись — 39 вопросов `CheckDeviceFormat`; эталон ze-mako 0,9991—0,9994, остальные ожидаются; корпус шейдеров CS:S не собран; задержка p50 32,4—32,6 мс при 120 Гц; около 71 fps на загруженном сервере ZE (M1) (docs/ROADMAP.md:5-33). На M1 с 8-ядерным GPU: DXVK около 60 fps, Metal 51—56 fps в 2560×1440 и 66—80 fps в 1920×1080 (README.md:89-94).
- **Техника.** VERIFIED: та же, что у tf2mt — Wine (x86_64, Rosetta 2), встроенная пара «PE `d3d9` + unixlib», декодирование DXSO (`sm_decode.cpp`) и порождение MSL (`msl_emit.cpp`) с компиляцией в рантайме; рендерер в `src/` отличается от tf2mt только списком режимов и `texture_mismatch()` (`render.mm:120-136`).

### 3.5. Q5 — сравнение D3D9→Metal напрямую и DXVK-native + MoltenVK

| Критерий | mtld3d (`libd3d9metal`) | DXVK-native + MoltenVK |
|---|---|---|
| Слои трансляции | Один: DXSO → MSL собственным транслятором, затем компиляция Metal в рантайме (**VERIFIED**: windows/core/src/dxso.rs:1-8; unix/unix/src/metal/shader.rs:43-60) | Два: DXSO → SPIR-V (`dxbc-spirv` в DXVK), SPIR-V → MSL (SPIRV-Cross в MoltenVK), затем компиляция Metal (**VERIFIED**: src/d3d9/d3d9_shader.cpp:1115-1124; MVKShaderModule.mm:562-569) |
| Язык и лицензии | Rust; Zlib | C++; zlib (DXVK) и Apache-2.0 (MoltenVK) |
| Устройство iPhoneOS arm64 | **VERIFIED**: цель `aarch64-apple-ios`, deployment target 16.0, статическая линковка в source-recomp | **UNKNOWN**: сборка DXVK под iOS не найдена; MoltenVK имеет цель `make ios` (**VERIFIED**: Makefile:55-57) |
| Simulator arm64 | **BLOCKED**: безусловная зависимость от MetalFX (**VERIFIED**: unix/unix/Cargo.toml:35) | MoltenVK: цель `make iossim`, в коде есть ветки `MVK_OS_SIMULATOR` (**VERIFIED**: Makefile:63-65; MVKDevice.mm:98-100, 2636-2640); DXVK — **UNKNOWN** |
| Поверхность и WSI | Слой `CAMetalLayer` передаёт хост (**VERIFIED**: native/include/d3d9metal.h:57-92) | Vulkan-загрузчик `libvulkan.dylib` и WSI через SDL2, SDL3 или glfw (**VERIFIED**: src/vulkan/vulkan_loader.cpp:12-23; meson.build:134-184); в SDL3 есть WSI Vulkan для UIKit (**VERIFIED**: sdl src/video/uikit/SDL_uikitvulkan.m:29, 170-173) |
| BC-текстуры | Загружаются блоками, CPU-распаковки нет (**VERIFIED**: windows/core/src/format.rs:119-139) | MoltenVK читает `supportsBCTextureCompression` устройства (**VERIFIED**: MVKDevice.mm:118-119); декодера в исходниках не найдено |
| Объём работы для проекта (оценка) | **LIKELY**, малый и средний: цель CI, контракт хоста в UIKit-хосте, включение нативного пути D3D9 в `shaderapidx9` | **LIKELY**, большой: кросс-сборка DXVK (meson, glslang, `dxbc-spirv`, заголовки), сборка MoltenVK для iOS и симулятора, замена загрузчика Vulkan, проверка WSI, настройка производительности |
| Риски | Отставание форка (136 коммитов), CS:S не проверялся, BC-текстуры на GPU iPhone, нет симулятора | Два слоя и компиляция MSL в рантайме (**VERIFIED**: 1 584 преобразования за сеанс, docs/phase0-report.md:82), MoltenVK передан сообществу, случаев использования на iOS не найдено |
| Что даёт измерено | **VERIFIED**: по документации source-recomp, Metal-путь на 20—25 % быстрее OpenGL на iPhone 15 Pro Max (docs/ios.md:12-22) | **VERIFIED**: на Mac DXVK медленнее собственного перевода tf2mt (M9: 267 против 233 fps, docs/STATUS.md:24-28) |

Вывод (LIKELY): для устройства единственный путь с подтверждённой сборкой — `libd3d9metal` из форка; для симулятора готового пути нет ни у одного варианта, и это ограничение CI проекта, где проверки идут в Simulator. Связка DXVK-native + MoltenVK остаётся резервом: её части официально поддерживают iOS, но объём работы и цена двух слоёв выше, а прецедент отсутствует.

## 4. Применимые решения

### 4.1. ADOPT — `libd3d9metal.a` как реализация Direct3D 9

1. Источник: kanapitsas/mtld3d, `feat/native-host` @ `101f37d3` (Zlib).
2. Файл и функции: `native/d3d9metal/src/lib.rs` (`d3d9metal_init`, `d3d9metal_Direct3DCreate9`), `native/include/d3d9metal.h`, `windows/d3d9/src/host.rs`, `windows/core/src/native_host.rs`.
3. Проблема: нативному пути `shaderapidx9` нужна реализация D3D9 без Wine, ANGLE и Vulkan.
4. Почему подходит: это тот же код mtld3d, что проверен upstream на Source-играх (HL2, TF2, CS:GO, L4D), в виде arm64-библиотеки; экспорты `Direct3DCreate9`, `Direct3DCreate9Ex` и `D3DPERF_*` есть (windows/d3d9/src/lib.rs:133-202); уже применяется на iPhone в source-recomp.
5. Что менять: закрепить ревизию; собрать `shaderapidx9` с нативным путём D3D9 (без `DX_TO_GL_ABSTRACTION`); запускать игру в оконном режиме, так как `Windowed = FALSE` отклоняется.
6. Зависимости: Rust ≥ 1.99, Xcode SDK iOS, `objc2`, Metal 3 (iOS 16+), MetalFX, zstd.
7. Риски: CS:S на mtld3d не запускался (UNKNOWN); по комментарию к флагу `EXTENDED` чтение системной памяти через `pSharedHandle` как user memory относится к устройствам D3D9Ex (windows/d3d9/src/device.rs:354-356), для обычного устройства и для нашего `shaderapidx9` — UNKNOWN; отставание от upstream.
8. Как проверить: headless-тест по образцу `native/d3d9metal/tests/headless.rs` (очистка, треугольник `vs_2_0`/`ps_2_0`, `GetRenderTargetData`), затем кадр карты CS:S на устройстве.
9. Наши файлы: `ci/phase3-ios/EngineHost.cpp` и `EngineHost.h`, `.github/workflows/ios-arm64-build.yml`, `docs/DEPENDENCY_STATUS.md`, `docs/ADR/`.

### 4.2. ADAPT — контракт хоста `D3D9MetalHost`

1. Источник: форк, native/include/d3d9metal.h:57-112; docs/ARCHITECTURE.md:94-161.
2. Файл и функции: `d3d9metal_init`, поля `metal_layer`, `alloc_app`, `free_app`, `blocking_begin`, `blocking_end`, `cache_dir`, `modes`.
3. Проблема: библиотека не создаёт окно и слой сама — их даёт приложение.
4. Почему подходит: наш Phase 3 host — UIKit-хост (`ci/phase3-ios/EngineHost.cpp`, приложение `ios/CSSourceIOS`), поэтому создание `CAMetalLayer` в его представлении — штатная операция (LIKELY).
5. Что менять: создать `CAMetalLayer` в виде хоста, передать аллокаторы и обратные вызовы через структуру, вызывать `d3d9metal_init` до `Direct3DCreate9`; проверять `supportsBCTextureCompression` и логировать результат (как в source-recomp docs/ios.md:45-48).
6. Зависимости: заголовок `d3d9metal.h`, Metal.framework, UIKit.
7. Риски: resize только через `Reset` (docs/ARCHITECTURE.md:94-161); на iOS `setDisplaySyncEnabled(false)` не применяется (host_layer.rs:284-285); отказ от snmalloc на iOS меняет профиль памяти (LIKELY).
8. Как проверить: в Simulator проверка невозможна до снятия блока 4.5, поэтому проверять на устройстве: смена ориентации, выход в фон и возврат, кадр из `GetRenderTargetData`.
9. Наши файлы: `ci/phase3-ios/EngineHost.cpp`, `EngineHost.h`, `simulator_runtime.sh`, `docs/IOS_BUILD.md`.

### 4.3. ADAPT — цель CI для сборки `libd3d9metal.a`

1. Источник: форк, Makefile:2395-2417; docs/BUILDING.md:112-133; source-recomp docs/ios.md:25-29.
2. Файл и функции: цели `native-ios`, `check-native`, `test-native`.
3. Проблема: библиотеку нужно воспроизводимо собирать в GitHub Actions.
4. Почему подходит: на образах `macos-15` и `macos-26-arm64` уже есть Rust 1.100.1, Rustup и Xcode 26.x (VERIFIED), а наши workflow уже используют `runs-on: macos-15`.
5. Что менять: шаг `rustup target add aarch64-apple-ios`, checkout форка по хэшу `101f37d3…`, `make native-ios PROFILE=production`, артефакт и контрольная сумма `libd3d9metal.a`.
6. Зависимости: git, make, cargo, Xcode.
7. Риски: время сборки UNKNOWN; для образа `macos-15` объявлен вывод из эксплуатации с 2027-08-02 (блок Announcements в его описании, issues/15456); в CI форка сборка под iOS не выполняется.
8. Как проверить: журнал job с командой сборки и появлением артефакта `libd3d9metal.a`; затем линковка в приложение.
9. Наши файлы: `.github/workflows/ios-arm64-build.yml`, `.github/workflows/ios-milestone1b-renderer.yml`, `ci/phase3-ios/build_engine_core.sh`, `docs/TOOLCHAIN.md`.

### 4.4. ADAPT — перенос наработок форка на upstream main

1. Источник: upstream `19efe9ce` (v0.19.1) и форк `101f37d3`.
2. Файл и функции: 14 коммитов форка (раздел 2.2), нативная сборка upstream (NATIVE.md, `host`/`dll`).
3. Проблема: форк отстаёт на 136 коммитов (rust-version 1.99 против 1.100, исправления конвейера и fixed-function).
4. Почему подходит: upstream уже содержит собственную нативную сборку для macOS, поэтому различия сводятся к передаче слоя и аллокаторов через хост.
5. Что менять: последовательно перенести коммиты форка на upstream main либо переместить ветку `feat/native-host` поверх upstream main (rebase); проверить, сохраняются ли исправления upstream (#1433, #1412, #1395).
6. Зависимости: git, оба клона.
7. Риски: возможные конфликты 71 изменённого файла с 136 коммитами upstream; UNKNOWN, сохранит ли результат поведение, проверенное source-recomp.
8. Как проверить: `make check-native`, headless-тест и сравнение кадров на устройстве до и после переноса.
9. Наши файлы: `docs/DEPENDENCY_STATUS.md`, `docs/ADR/`, `research/upstream/` (закреплённые ревизии).

### 4.5. ADAPT — сборка для Simulator arm64

1. Источник: форк, unix/unix/Cargo.toml:35, 44-47; source-recomp docs/ios.md:72-73, 110-116.
2. Файл и функции: зависимость `objc2-metal-fx`, модули `unix/unix/src/metal/upscale.rs`, `command.rs`.
3. Проблема: симуляторная сборка невозможна из-за MetalFX; проверки проекта идут в Simulator.
4. Почему подходит: MetalFX используется для масштабирования при выводе (LIKELY: `upscale.rs`, `present.rs`, `command.rs`), поэтому его можно сделать необязательным.
5. Что менять: вынести `objc2-metal-fx` под feature, добавить путь без апскейла, добавить цель `aarch64-apple-ios-sim` в Makefile и CI.
6. Зависимости: Rustup, SDK симулятора.
7. Риски: статус **BLOCKED** до изменения зависимостей; неизвестны другие различия SDK симулятора (UNKNOWN); в source-recomp сказано, что симулятор рендерит программно.
8. Как проверить: сборка под симулятор, headless-тест в Simulator, сравнение кадра с устройством.
9. Наши файлы: `.github/workflows/ios-phase3-unit-tests.yml`, `ci/phase3-ios/simulator_runtime.sh`, `ci/phase3-ios/test_*.py`.

### 4.6. REIMPLEMENT — CPU-распаковка BC-текстур

1. Источник: windows/core/src/format.rs:119-139 (загрузка блоками); source-recomp docs/ios.md:45-48.
2. Файл и функции: путь загрузки текстур `mtld3d-core` (`format.rs`) и материал Source.
3. Проблема: mtld3d создаёт BC-текстуры без запасного пути; на GPU без `supportsBCTextureCompression` они не работают.
4. Почему подходит: текстуры игр Source — DXT (source-recomp docs/ios.md:45-46); для CS:S то же — LIKELY, поэтому при отсутствии аппаратной поддержки нужна декомпрессия в RGBA.
5. Что менять: при `supportsBCTextureCompression == false` декодировать BC1 и BC3 в RGBA8 при загрузке; память вырастет в 4—8 раз (оценка).
6. Зависимости: декодер BC1 и BC3 (свой или из состава движка — UNKNOWN, исходники движка в рабочем каталоге не проверялись).
7. Риски: UNKNOWN, возвращает ли целевой iPhone `true`; рост памяти на больших текстурах.
8. Как проверить: вывести `supportsBCTextureCompression` на устройстве; тест загрузки DXT-текстуры и чтения пикселей.
9. Наши файлы: `ci/phase3-ios/EngineHost.cpp`, `docs/DEPENDENCY_STATUS.md`.

### 4.7. REJECT — рантайм tf2mt и cssilicon; ADOPT — их измерения и методики

1. Источник: horrorpills/tf2mt @ `0aa127a5`, cmer81/cssilicon @ `88fd66d4` (MIT).
2. Файл и функции: `src/frontend/device.c`, `src/unixlib/render.mm`, `src/translate/msl_emit.cpp`, `config/dxvk.conf`, `docs/m10-report.md`, `docs/decisions/ADR-003`.
3. Проблема: оценить цену связки DXVK + MoltenVK и перенести известные проблемы Source.
4. Почему подходит: рантайм построен на Wine, x86_64 и Rosetta 2 и на iOS неприменим (REJECT); измерения, конфигурация и список проблем переносимы (ADOPT).
5. Что менять: учесть в тестах D3D9-пути user-memory текстуры, `CheckDeviceFormat` и режим `mat_dxlevel 95`; собрать корпус шейдеров CS:S по методике ADR-003.
6. Зависимости: отсутствуют.
7. Риски: числа получены на Mac и в Wine, на iOS переносятся только качественные выводы.
8. Как проверить: запись корпуса вызовов D3D9 для карты CS:S и сравнение кадров с эталоном (SSIM), как в tf2mt.
9. Наши файлы: `ci/phase3-ios/test_*.py`, `docs/MILESTONE_1B_RENDERER_BRINGUP.md`, `docs/PHASE_3_RESULTS.md`.

### 4.8. REJECT — DXVK-native + MoltenVK как основной путь Milestone 2.1 (резерв)

1. Источник: doitsujin/dxvk v3.2.1, KhronosGroup/MoltenVK @ `5189f8de`.
2. Файл и функции: meson.build:134-184, `src/wsi/meson.build`, `src/vulkan/vulkan_loader.cpp`, `src/d3d9/d3d9.sym`, MoltenVK `Makefile` (цели `ios`, `iossim`).
3. Проблема: альтернативная реализация D3D9 для `shaderapidx9`.
4. Почему подходит: поддерживает iOS формально, но требует двух слоёв трансляции и не имеет прецедента на iOS, поэтому остаётся резервом, а не основным путём.
5. Что менять: кросс-файл meson для iOS, WSI через SDL3, замена загрузчика `libvulkan.dylib` на прямую линковку MoltenVK, сборка MoltenVK для устройства и симулятора.
6. Зависимости: C++ toolchain, meson, glslang, `dxbc-spirv`, SPIRV-Headers, mingw-directx-headers, MoltenVK.
7. Риски: цена двух слоёв (раздел 3.3), MoltenVK передан сообществу, репозиторий `dxvk-native` архивирован (2022).
8. Как проверить: пробная сборка `dxvk_d3d9` под `aarch64-apple-ios` и запуск MoltenVK в Simulator; при неудаче путь закрывается.
9. Наши файлы: `.github/workflows/ios-arm64-build.yml`, `docs/TOOLCHAIN.md`, `docs/ADR/`.

### 4.9. ADOPT (справочно) — DXVK как эталон поведения D3D9

1. Источник: doitsujin/dxvk v3.2.1.
2. Файл и функции: `src/d3d9/d3d9.sym` (20 экспортов), `src/d3d9/d3d9_options.cpp:36-47` (`d3d9.maxFrameLatency`, `d3d9.presentInterval` и другие), `include/native/directx` (mingw-directx-headers).
3. Проблема: сверить набор экспортов и параметров, которые ждёт `shaderapidx9`.
4. Почему подходит: это самая проверенная открытая реализация D3D9; сравнение с ней выявляет пробелы в `d3d9.def` и `lib.rs`.
5. Что менять: ничего в коде; использовать как контрольный список при тестировании.
6. Зависимости: отсутствуют.
7. Риски: поведение async-сборок DXVK с параметрами `enableAsync` и `enableStateCache` к upstream не относится.
8. Как проверить: таблица «вызов из `shaderapidx9` — экспорт mtld3d — экспорт DXVK».
9. Наши файлы: изменений в коде не требуется; контрольный список предлагается вести в `docs/DEPENDENCY_STATUS.md`.

## 5. Открытые вопросы

1. UNKNOWN: поведение mtld3d (`libd3d9metal`) на CS:S — ни upstream, ни форк, ни source-recomp её не запускали; нужен прогон на устройстве.
2. UNKNOWN: возвращает ли GPU целевого iPhone `true` для `supportsBCTextureCompression`; от этого зависит необходимость решения 4.6.
3. BLOCKED: сборка под Simulator arm64 — требует выноса MetalFX под feature (решение 4.5); остальные препятствия не исследованы.
4. UNKNOWN: время сборки `libd3d9metal` на runner `macos-15` и `macos-26-arm64`; не измерялось.
5. UNKNOWN: использует ли `shaderapidx9` закреплённого pin'а `efda7d36…` user-memory текстуры D3D9Ex и разделяемые ресурсы, которые в native-сборке ограничены (docs/STATUS.md:397-398).
6. UNKNOWN: сборка DXVK-native под iOS — прецедентов не найдено (поиск в сети был ограничен: `websearch` возвращал HTTP 403).
7. UNKNOWN: статус KosmicKrisp для iOS; подтверждается только текст README MoltenVK о рекомендации MoltenVK для iOS.
8. UNKNOWN: полный состав ограничений нативной сборки upstream — разделы docs/STATUS.md «Not implemented yet» (:237) и «Deliberately not implemented» (:415) в отчёт не переносились.
9. Решение по варианту (нативный D3D9 путь `shaderapidx9` с `libd3d9metal` против DXVK-native + MoltenVK) остаётся за Lead; отчёт даёт только входные данные.
