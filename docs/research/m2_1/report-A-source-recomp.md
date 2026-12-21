# Отчёт A — kanapitsas/source-recomp: нативный D3D9 → Metal через libd3d9metal на iOS

Дата: 2026-12-19. Статусы: **VERIFIED** — видно непосредственно в исходнике (в скобках путь и строки; пути относительно корня клона, если не сказано иного); **LIKELY** — вывод из подтверждённых фактов; **UNKNOWN** — установить не удалось.

Прочитанные клоны:
- `research/upstream/kanapitsas-source-recomp` — ветка `main`, HEAD `e1dbf8487297705bcfdea71daff78804707c5610`, клон shallow (depth 1); история взята через `gh api repos/kanapitsas/source-recomp/commits` (GET, только чтение).
- Дополнительно по сети (GET, без клонирования): `kanapitsas/mtld3d` @ `101f37d3d45c760e95e20176f758b9d309c23885` (ветка `feat/native-host`), `athei/mtld3d` main (`docs/ARCHITECTURE.md`, `docs/STATUS.md`, issues #1193, #1248). Ссылки «mtld3d@fork:путь» и «mtld3d upstream:путь» — содержимое, полученное через `gh api .../contents`.

Изменений в `<project-root>`, в клонах и во внешних репозиториях не вносилось; сборки, тесты и установка пакетов не выполнялись.

## 1. Резюме

1. **Что это.** VERIFIED: проект статически перекомпилирует Linux-i386 бинарники Source-игр (Portal 2, Half-Life 2, Portal, Portal Stories: Mel) в arm64-код и подменяет импорты рантайном; графика — гостевой `shaderapivk.so`, чьи вызовы Direct3D 9 пробрасываются в нативную библиотеку mtld3d (docs/d3d9-bridge.md:3-11, 244-257; setup.sh:99-119).
2. VERIFIED: из графики гость импортирует только `Direct3DCreate9` (Portal 2) и `Direct3DCreate9Ex` (HL2) (docs/d3d9-bridge.md:3-7; runtime/d3d9.c:23).
3. VERIFIED: мост принимает две ABI — форк `libd3d9metal` (`d3d9metal_init`, статическая линковка, iOS) и upstream `libd3d9` (только macOS 26+); различие — по экспортам при загрузке (docs/d3d9-bridge.md:106-119; runtime/d3d9.c:79-96).
4. VERIFIED: форк — `kanapitsas/mtld3d` (fork athei/mtld3d, Zlib), ветка `feat/native-host`, ревизия `101f37d3d45c760e95e20176f758b9d309c23885` (setup.sh:132-133; gh api: коммит 2026-10-29T23:10:39Z, автор Raphaël Kanapitsas).
5. VERIFIED: сборка под iOS — `cargo build --profile production --target aarch64-apple-ios` в `native/` форка → `libd3d9metal.a`; Rust 1.99+ из rustup; только устройство, симулятор невозможен (setup.sh:720-721, 756-761; docs/ios.md:20-32, 72-73).
6. VERIFIED: линковка статическая, фреймворки Metal, MetalFX, CoreVideo, CoreFoundation; `-DRT_D3D9METAL_STATIC` (tools/build_ios.py:41-44, 110, 130-137).
7. VERIFIED: контракт хоста — таблица `D3D9MetalHost` и 8 требований к библиотеке (runtime/d3d9/d3d9metal.h:55-86; docs/d3d9-bridge.md:302-357).
8. VERIFIED: измерения — Mac: 122 против 81 fps, загрузка карты 13 против 25 с; iPhone 15 Pro Max: 71–77 против 60 fps (STATUS.md:71-73, 102-104).
9. VERIFIED: на iPhone Portal 2 заявлен играбельным (стабильные 60 fps), HL2 — «experimental», короткий тест (README.md:44-47; docs/hl2.md:3-9).
10. VERIFIED: GPU без аппаратного BC-сжатия текстур → откат на OpenGL, так как mtld3d не имеет CPU-заменителя (docs/ios.md:45-48; runtime/ios/metal_ios.m:48-57).
11. VERIFIED: gl-audit — аудит togl против legacy OpenGL 2.1 macOS; блокирующих проблем для инициализации нет; «слишком тёмный образ» — проблема пути gl4es на iOS, устранённая переходом на Metal (docs/gl-audit.md:1-5, 105-114; docs/ios.md:14-18).
12. VERIFIED: fast-path.md — о производительности транслированного кода; к графике относится только предположение о сериализации гостевого кода глобальной блокировкой (docs/fast-path.md:3-6, 71-73).
13. LIKELY: для нашего `shaderapidx9`, компилируемого из исходников, мост i386→arm64 (`runtime/d3d9.c`, `tools/gen_d3d9.py`) не нужен — достаточно `libd3d9metal.a` с таблицей хоста; это и есть вариант B (D3D9 → Metal) Milestone 2.1.
14. LIKELY: SPIRV-Cross и Metal shader toolchain не нужны — mtld3d сам порождает MSL из DXSO и компилирует его в рантайме (mtld3d upstream:docs/ARCHITECTURE.md:117, 218-220); в `native/Cargo.lock` форка 79 пакетов, SPIRV-Cross и naga отсутствуют (gh api).
15. UNKNOWN: поведение на CS:S и на движке ветки 2017 не проверялось — проект не запускает CS:S; совпадение раскладки структур нашего `d3d9.h` с DXVK-native (HWND 64 бит) требует проверки.
16. Риски (VERIFIED, если не указано иное): deadlock upstream-ABI (docs/d3d9-bridge.md:192-223); форк старее upstream main (~7 недель между коммитами — LIKELY); лимиты памяти «оценки, не измерены» (docs/d3d9-bridge.md:96-97); MetalFX-апскейлинг не измерен (docs/ios.md:69).
17. Рекомендация: ADOPT `libd3d9metal.a`; ADAPT контракт хоста, рецепт сборки в CI, организацию iOS-приложения и работу со слоем Metal; REIMPLEMENT smoke-тест по образцу `tests/d3d9metal_native_check.c` (раздел 4).

## 2. Сводка источника

| Параметр | Значение | Статус, источник |
|---|---|---|
| Назначение | Нативные приложения macOS и iPhone из собственных копий Source-игр: Linux-i386 бинарники перекомпилируются, импорты подменяются рантаймом | VERIFIED: README.md:12; docs/d3d9-bridge.md:3-11 |
| Архитектура | «Гость» (переведённый код, образы `.so` по фиксированным адресам) + рантайм-хост (`runtime/<домен>.c`, `RT_SHIM_PROVIDER`, `rt_dynamic_import`, `rt_handle_*`) | VERIFIED: CLAUDE.md (Conventions); runtime/modules.c:6-11 |
| Технологии | C, Objective-C, Python (`tools/`), Rust (mtld3d), SDL2, OpenAL, gl4es; clang `-target arm64-apple-ios17.0` | VERIFIED: tools/build_ios.py:45-49, 99-117; mtld3d@fork:native/Cargo.toml |
| Платформы | macOS на Apple Silicon (upstream `libd3d9` — macOS 26+), iOS 17+ на iPhone и iPad, только arm64 | VERIFIED: setup.sh:131; ios/Info.plist.in:18-19; tools/build_ios.py:45-49 |
| Графические API | Direct3D 9 через нативную реализацию на Metal (путь по умолчанию); OpenGL 2.1 legacy на macOS и gl4es → OpenGL ES 3 на iOS (откат) | VERIFIED: docs/d3d9-bridge.md:1-11; docs/ios.md:14-18, 78-90 |
| Способ интеграции | iOS: `libd3d9metal.a` линкуется в исполняемый файл статически; macOS: `dlopen` dylib из `Frameworks/` приложения; гость получает COM-прокси; слой — `CAMetalLayer` из `SDL_MetalView` | VERIFIED: docs/ios.md:34-38; runtime/d3d9.c:91-124; runtime/sdl_video.c:600-647 |
| Ключевые компоненты | `runtime/d3d9.c`, `runtime/d3d9_generated.{c,h}` (`tools/gen_d3d9.py`), `runtime/d3d9_lock.c`, `runtime/d3d9_bridge.h`, `runtime/d3d9/d3d9metal.h`, `runtime/sdl_video.c`, `runtime/ios/metal_ios.m`, `tools/build_ios.py`, `ios/deps/build.sh`, `tests/checks_d3d9.c`, `tests/d3d9metal_native_check.c` | VERIFIED: файлы прочитаны |
| Зависимости | mtld3d (Zlib), SDL2 2.30.9 (zlib), FreeType 2.13.3 (FTL), gl4es (MIT), Rust 1.99+ из rustup, Xcode SDK 27.1+ | VERIFIED: ios/deps/build.sh:5-6, 25-26; setup.sh:720-721; tools/build_ios.py:85-91 |
| Ограничения | Нет сборки под симулятор; нужен GPU с BC-текстурами; гостевое адресное пространство ~1.2 GiB; у upstream-ABI полноэкранный режим отдан хосту и есть риск deadlock | VERIFIED: docs/ios.md:45-48, 72-73; docs/d3d9-bridge.md:96-97, 142-152, 192-223, 314-325 |
| Лицензия | GNU GPL v3.0 (source-recomp); mtld3d — Zlib | VERIFIED: README.md:609-613, 595-597; gh api `license.spdx_id=Zlib` |
| Состояние | Активная разработка; Metal-рендер — путь по умолчанию на Mac и iPhone | VERIFIED: docs/d3d9-bridge.md:1, 9-11; docs/ios.md:14; коммит `61bd83b3` (2026-12-17) |
| Последние изменения | HEAD `e1dbf848` 2026-12-17T22:18:20Z (merge PR #98 `docs/release-v0.5.2`); старейший из полученных 20 — `318d793b` 2026-12-11T09:05:27Z | VERIFIED: gh api commits (committer date, UTC) |
| Применимые решения | `libd3d9metal.a` как реализация D3D9 для `shaderapidx9`; контракт `D3D9MetalHost`; рецепт сборки под iOS; организация приложения (Info.plist, жизненный цикл); smoke-тест библиотеки | LIKELY: раздел 4 |

Последние 20 коммитов (gh api, только чтение; краткий список):
- `e1dbf848` 2026-12-17T22:18:20Z Merge PR #98 `docs/release-v0.5.2`; `61bd83b3` 2026-12-17T21:44:05Z Docs: v0.5.2 status
- `7bc88284` 2026-12-17T21:38:07Z Merge PR #97 (depot clean pin); `bf3a11f4` 2026-12-17T21:18:53Z Merge PR #91 (Steam controller data)
- `da9e80c6` 2026-12-17T21:15:34Z Pin the clean December `client.so` (#80); `8b0767b6` 2026-12-16T22:58:41Z Merge PR #93 (gcc bugs)
- `be835a13` 2026-12-16T22:58:34Z Merge PR #92 (PE plugin mtime); `6594267b` 2026-12-16T20:36:13Z Merge PR #90 (workshop OOM doc)
- `4d726366` 2026-12-16T20:36:09Z Merge PR #89 (depot diagnostics); `7bbdd76c`, `ffbb2a85`, `c41136ab`, `e5f5bef6` — 2026-12-16T20:10:13Z (Steam controller, `#version`, PE plugin, Steam SDK 1.60)
- `ddf138f0`, `7342a8c9` 2026-12-16T02:19Z, `5a13f356` 02:16:54Z, `c0b738ed` 02:12:19Z, `a199b35d` 02:07:20Z — депо, установщик, README
- `8dff31b6` 2026-12-11T09:15:02Z Merge PR #79; `318d793b` 2026-12-11T09:05:27Z Installer: scroll the steps (#78)
- Полные хэши всех 20 получены и совпадают с HEAD `e1dbf8487297705bcfdea71daff78804707c5610` (VERIFIED: `git rev-parse HEAD`).

## 3. Ответы на вопросы

### 3.1. Что это за источник

**Что перекомпилируется.** VERIFIED: Linux-бинарники i386 из Steam-депо (Portal 2: депо 661, manifest 6767451192724244061, SHA-256 каждого файла — config/game-depot.json:2-13); переписывание в C делает `tools/lift.py`, подготовку образов — `tools/gameprep.py` (docs/d3d9-bridge.md:61-62). Образы `.so` отображаются по фиксированным адресам при старте, `dlopen` лишь запускает инициализаторы, `dlclose` ничего не выгружает (runtime/modules.c:6-11). Файлы `config/*-roots.json` и `steam-sdk1.40-slots.json` — адреса корней и слотов Steam SDK для переписывания (VERIFIED: состав каталога `config/`), к графике отношения не имеют.

**Как хост-рантайм передаёт графический API гостю.** VERIFIED: Linux-релизы несут два рендерера — `shaderapidx9.so` + `libtogl.so` и `shaderapivk.so` (выбирается `-vulkan`, ждёт DXVK); единственные графические импорты последнего — `Direct3DCreate9` (Portal 2) и `Direct3DCreate9Ex` (HL2) (docs/d3d9-bridge.md:3-7; runtime/d3d9.c:23). Шим в `runtime/d3d9.c` грузит библиотеку, вызывает `d3d9metal_init` (форк) и оборачивает возвращённый `IDirect3D9*` в гостевой прокси (docs/d3d9-bridge.md:244-246). Окно: `launcher.so -vulkan` создаёт окно `SDL_WINDOW_VULKAN`, мост превращает его в `SDL_WINDOW_METAL` и создаёт `SDL_MetalView` (runtime/sdl_video.c:588-591, 600-617). Путь OpenGL: togl получает функции через `SDL_GL_GetProcAddress` → `rt_gl_proc_address`, на macOS адрес выдаётся для любого символа `OpenGL.framework` (runtime/gl.c:1-16; runtime/host_gl.h:1-16). По умолчанию рантайм добавляет `-vulkan` только если библиотека инициализировалась; иначе игра остаётся на OpenGL (docs/d3d9-bridge.md:64-72).

**Что заявлено работающим на iPhone.** VERIFIED: Portal 2 — играбелен, стабильные 60 fps на iPhone 15 Pro Max (README.md:44-46); HL2 — «experimental: 60 fps in a short test» (README.md:47; docs/hl2.md:8-9); Portal — до камеры 16 на iPhone 18 Pro (README.md:49). Metal — рендер по умолчанию, когда библиотека в сборке и GPU поддерживает BC-текстуры (docs/ios.md:14-18, 40-43). Симулятор: Metal недоступен (docs/ios.md:72-73).

**Что измерял STATUS.md (fps, Metal против OpenGL).**

| Условие | Metal | OpenGL | Источник |
|---|---|---|---|
| Mac, Portal 2, laser_over_goo, 2560×1440, MSAA 4 | 122 fps; загрузка 13 с | 81 fps; 25 с | VERIFIED: STATUS.md:71-73 |
| iPhone 15 Pro Max, MSAA 4, scale 2, без vsync | 71–77 fps | 60 fps | VERIFIED: STATUS.md:102-104 |
| iPhone, история OpenGL (laser_intro, 2796×1290) | — | ~5 → ~47 fps | VERIFIED: STATUS.md:85-93 |
| Mac, HL2, `--release` | 60–67 → 120 fps (лимит дисплея) с event queries | 77.0 → ~91–93 fps | VERIFIED: STATUS.md:108-118 |
| Mac, upstream `libd3d9`, laser_over_goo | 251 fps | — | VERIFIED: README.md:58 |

### 3.2. Мост D3D9

**Перехваченные импорты гостя.** VERIFIED: только `Direct3DCreate9` и `Direct3DCreate9Ex` (runtime/d3d9.c:23 `// SHIMS: Direct3DCreate9 Direct3DCreate9Ex`); `Direct3DCreate9Ex` вызывает одноимённый экспорт библиотеки, без него — `D3DERR_NOTAVAILABLE` (docs/d3d9-bridge.md:292-295). Внешние адреса методов COM выдаются `rt_dynamic_import("IDirect3DDevice9::SetRenderState")` (runtime/d3d9.c:529-540).

**Полные требования к нативной библиотеке.** VERIFIED: docs/d3d9-bridge.md:302-357 — (1) экспортировать `d3d9metal_init` и `d3d9metal_Direct3DCreate9` с C linkage, повторный init запрещён; (2) полные vtable `IDirect3D9`/`IDirect3DDevice9`/ресурсов в порядке `d3d9.h`, arm64 ABI, размеры типов DXVK-native (DWORD 32 бита, HWND 64), нереализованные слоты — `E_NOTIMPL`, не аварийный выход; (3) HWND = `SDL_Window*` хоста, слой брать из `metal_layer`; (4) `Lock`/`LockRect`/`LockBox` возвращают только память из `alloc_app` (страницы 16 KiB, нулевые, диапазон гостя ~1.2 GiB, 0x21000000–0x70000000); (5) каждое долгое ожидание оборачивать `blocking_begin`/`blocking_end`; (6) `Release` возвращает истинный счётчик, уровни пробрасывают AddRef/Release контейнеру; (7) `VendorId/DeviceId` из таблицы хоста, запись обратно в `D3DPRESENT_PARAMETERS`; (8) честный `CheckDeviceFormat`. Формат заголовка описан в runtime/d3d9/d3d9metal.h:1-37; таблица хоста — строки 55-76 (`size`, `user`, `metal_layer`, `alloc_app`, `free_app`, `blocking_begin/end`, `vendor_id`, `device_id`, `cache_dir`, `modes`, `mode_count`), коды ошибок — 79-82, экспорты — 85-86.

**«Two library ABIs», выбор библиотеки и инициализация.** VERIFIED (docs/d3d9-bridge.md:106-119):

| | Форк `libd3d9metal` | Upstream `libd3d9` |
|---|---|---|
| Точки входа | `d3d9metal_init(host)`, `d3d9metal_Direct3DCreate9`, `Direct3DCreate9Ex` | `Direct3DCreate9`, `Direct3DCreate9Ex` |
| HWND | `SDL_Window*`, слой из `host->metal_layer` | `SDL_MetalView` (`NSView*`), библиотека добавляет свою подвид |
| Настройки | таблица хоста и `MTLD3D_CONFIG` | только `MTLD3D_CONFIG` |
| Гостевая блокировка | библиотека сама освобождает вокруг ожиданий | мост освобождает вокруг каждого вызова (`D3D9_HOST`) |
| Память Lock | `alloc_app`, уже в памяти гостя | своя память, алиас через `vm_remap` |
| iOS | да (статически) | нет |

Определение ABI — по экспортам (runtime/d3d9.c:79-96, `RT_D3D9METAL_STATIC` — строка 91); порядок поиска dylib: `P2_D3D9METAL`, `../Frameworks`, `Frameworks/`, рядом с исполняемым файлом, затем `libd3d9.dylib` там же (runtime/d3d9.c:98-124; docs/d3d9-bridge.md:73-75). До инициализации мост ставит в начало `MTLD3D_CONFIG` лимиты памяти `memory.pageboxPoolCapMB=64;memory.vbibRetentionCapMB=192;memory.vramBudgetMB=1024` (runtime/d3d9.c:263-264), vendor id по умолчанию NVIDIA `10de`, так как с Apple `106b` `shaderapivk` отключает теневые depth-текстуры динамических источников света (runtime/d3d9.c:318-329; docs/d3d9-bridge.md:83-88). Настройки upstream-ABI (`adapter.spoof`, `log.dir`, `shaderCache.enable=false` внутри `.app`) — docs/d3d9-bridge.md:121-135.

**COM-интерфейсы и передача структур.** VERIFIED: прокси — 16 байт в куче гостя `{гостевая vtable, тег, u64 указатель на хост-объект}` (runtime/d3d9_bridge.h:4-10; docs/d3d9-bridge.md:247-257); один прокси на указатель интерфейса, хеш-таблица, освобождение при `Release == 0` (runtime/d3d9.c:449-457, 591-617, 667-671). Идентичность COM: `QueryInterface(IID_IUnknown)` всегда возвращает один прокси (runtime/d3d9.c:442-448, 1052-1084; тест tests/checks_d3d9.c:626-653). Число слотов: `IDirect3D9` 17, `IDirect3DDevice9` 119, `IDirect3DDevice9Ex` 134, `IDirect3DTexture9` 22 (tests/checks_d3d9.c:297-303). Переводимые структуры (i386 → arm64): `D3DPRESENT_PARAMETERS` 56 → 64 байта (HWND 0x1c → 0x20), `D3DADAPTER_IDENTIFIER9` 1100 → 1104, `D3DDEVICE_CREATION_PARAMETERS` 16 → 24, `D3DLOCKED_RECT` 8 → 16, `D3DLOCKED_BOX` 12 → 16; смещения закреплены `_Static_assert` (docs/d3d9-bridge.md:266-269; runtime/d3d9.c:46-68). Остальные структуры читаются и пишутся на месте. Не мостятся (лог + `E_NOTIMPL`): `RegisterSoftwareDevice`, `GetAdapterMonitor`, `DrawRectPatch`, `DrawTriPatch`, `GetDC`, `ReleaseDC`, `SetPrivateData` с `D3DSPD_IUNKNOWN`, `CheckResourceResidency`, `GetPresentStats`, `QueryInterface` для чужих IID (docs/d3d9-bridge.md:270-274). `pSharedHandle`: на Ex-устройстве одноразовая `SYSTEMMEM`-текстура или offscreen-поверхность получает «пользовательскую память» — гостевой HANDLE с адресом пикселей превращается в хостовый указатель (runtime/d3d9.c:717-747; docs/d3d9-bridge.md:275-280). Генератор thunk-функций — `tools/gen_d3d9.py` (таблица `SIGNATURES`, виды аргументов `u/i/f`, `in`, `out`, `if`, `pp`, `child` — строки 1-19); результат — `runtime/d3d9_generated.{c,h}` (enum идентификаторов интерфейсов — runtime/d3d9_generated.h:7-30).

**Потокобезопасность и `d3d9_lock`.** VERIFIED: состояние моста трогается только под «гостевыми воротами»; Source может звать D3D из потока material system (`mat_queue_mode`), поэтому вызовы сериализуются воротами, но библиотека видит их с разных потоков (docs/d3d9-bridge.md:28-31). Форк сам отпускает блокировку через `blocking_begin/end` (docs/d3d9-bridge.md:117; runtime/d3d9/d3d9metal.h:30-37). Для upstream мост отпускает блокировку вокруг каждого вызова (макрос `D3D9_HOST`, runtime/d3d9_bridge.h:66-80; docs/d3d9-bridge.md:153-172), состояние моста не трогается во время вызова, `d3d9_proxy` перечитывает запись после `GetType` (runtime/d3d9.c:599-603); гонка последнего `Release` решается ожиданием `find_settled` с `sched_yield` (runtime/d3d9.c:556-589). Известный риск deadlock для upstream-ABI (мьютекс устройства + ожидание главного потока) не обработан (docs/d3d9-bridge.md:192-223). `runtime/d3d9_lock.c` (416 строк): для форка память Lock уже в пространстве гостя и адрес возвращается как есть; для upstream страницы хоста алиасятся в гостевое пространство через `vm_remap(copy = FALSE)` до последнего `Unlock` той же подресурса (runtime/d3d9_lock.c:1-16, 103-135); размер области считается по формату (DXT, ATI2 — байт на тексел, NV12/YV12 — строки хромы после люмы) (строки 138-193); цена — 3.6 % против `alloc_app` (docs/d3d9-bridge.md:189-191).

**Потеря устройства.** VERIFIED: отдельной обработки потери устройства в мосте не найдено; upstream-библиотека сообщает `D3DERR_DEVICENOTRESET` только после неудачного `Reset` или изменения размера заднего буфера (docs/d3d9-bridge.md:205-207); для нативных плагинов предусмотрен маршрут `Reset` (runtime/d3d9.c:1427-1437). UNKNOWN: как форк сообщает о потере устройства на iOS после долгого фона; на iPhone это не описано.

**Форматы поверхностей и требование BC-текстур.** VERIFIED: `shaderapivk.so` содержит FOURCC `INTZ`, `DF24`, `DF16`, `RAWZ`, `NULL`, `ATI1`, `ATI2`, `ATOC`; ответ mtld3d (feat/native-host, d23f7dea, Apple M3 Pro): INTZ/DF24/DF16 — supported, RAWZ — нет, NULL — not implemented, ATI1/ATI2 — нет, ATOC — supported, `D3DQUERYTYPE_EVENT` — supported (docs/d3d9-bridge.md:343-357). На iOS сжатые текстуры Source — DXT, mtld3d создаёт BC-текстуры без CPU-заменителя (gl4es их распаковывал), поэтому при `supportsBCTextureCompression == false` приложение остаётся на OpenGL (docs/ios.md:45-48; runtime/ios/metal_ios.m:48-57).

**Окно и Present.** VERIFIED: `rt_sdl_window_flags` заменяет `SDL_WINDOW_VULKAN` на `SDL_WINDOW_METAL` (runtime/sdl_video.c:588-591); `SDL_MetalView` создаётся на главном потоке (600-617), `rt_sdl_metal_layer` отдаёт `CAMetalLayer` и размер drawable (637-647), upstream получает саму вью (652-662). На iOS вью получает масштаб приложения вместо нативного (`contentsScale`), чтобы drawable равнялся заднему буферу игры (runtime/ios/metal_ios.m:121-129; docs/ios.md:49-51). Полноэкранный режим: upstream отказывает в `Windowed = FALSE`, мост создаёт устройство оконным и пишет игре запрошенные `Windowed` и частоту (runtime/d3d9.c:790-894; docs/d3d9-bridge.md:142-152). Present: хук `rt_d3d9_on_present` (счётчик кадров, runtime/d3d9.c:1217-1220, 1412); оптимизация event queries — событие, выданное до последнего Present, считается достигнутым (HL2: 83 → 118 fps; `P2_D3D9_STRICT_EVENTS=1` возвращает ответ библиотеки; предполагает одно устройство) (runtime/d3d9.c:1284-1340; docs/d3d9-bridge.md:281-291). Гамма-рампа для оконного устройства пересылается в окно SDL (`SDL_SetWindowGammaRamp`) (runtime/d3d9.c:1341-1394; docs/d3d9-bridge.md:296-300). Тесты: `tests/checks_d3d9.c` (868 строк) гоняет мост против фейковой библиотеки — vtable, `CreateDevice`, идентичность, Lock, «горячий» путь, Present, гамма (строки 295-515, 850-868); запускается в `build/abi-smoke` (tests/abi_smoke.c:11-21; docs/d3d9-bridge.md:359-380).

### 3.3. libd3d9metal

**Происхождение.** VERIFIED: `kanapitsas/mtld3d` — форк `athei/mtld3d` («Direct3D9 implementation on top of Metal.»), лицензия Zlib, ветка `feat/native-host` = `101f37d3d45c760e95e20176f758b9d309c23885`, коммит 2026-10-29T23:10:39Z «Read back into Shared memory on unified-memory GPUs» (gh api). Закреплено в setup.sh:132-133 (`MTLD3D_FORK_URL`, `MTLD3D_FORK_REV`); upstream закреплён в setup.sh:129-130 (`MTLD3D_REV="8efd34e7044f6bdeeffefac80fb1b215b3878b46"`, main). Другие ветки форка: `feat/native-d3d`, `feat/platform-module`, `feat/recorder-native-d3d-main`, `main` (gh api).

**Сборка под iOS.** VERIFIED (setup.sh:720-721, 741-765; docs/ios.md:20-32):

```sh
rustup target add aarch64-apple-ios        # при наличии rustup
cd deps/mtld3d-native/native
CARGO_TARGET_DIR=<...>/native/target cargo build -q --profile production --target aarch64-apple-ios
# -> native/target/aarch64-apple-ios/production/libd3d9metal.a
# вручную: make native-ios PROFILE=production
```

Rust 1.99+ из rustup (у Homebrew-`rust` нет цели iOS — docs/ios.md:20-22); цель — только устройство; симулятор недоступен, так как mtld3d линкуется с MetalFX, которого нет в SDK симулятора (docs/ios.md:72-73). Для macOS форк собирается `cargo build -q --profile production` в `native/` (setup.sh:749-750), upstream — `cargo rustc --profile production -p d3d9 --target aarch64-apple-darwin` с `MTLD3D_NATIVE_D3D=1` (setup.sh:711-718; docs/d3d9-bridge.md:35-46). Линковка в приложение: `tools/build_ios.py --target device --release --d3d9metal <путь>/libd3d9metal.a` — статическая библиотека, фреймворки `Metal`, `MetalFX`, `CoreVideo`, `CoreFoundation`, triple `arm64-apple-ios17.0` (tools/build_ios.py:41-49, 110, 130-137). Инструмент — `cargo` (Rust); исходники — крейты `d3d9` (`../windows/d3d9`), `mtld3d-core` и `mtld3d-unix` с feature `native-host`, `mtld3d-shared`, `mtld3d-types` (mtld3d@fork:native/Cargo.toml: workspace, members `d3d9metal`, edition 2024, rust-version 1.99, version 0.15.1). Ключевые флаги: крейт `d3d9metal` с типами `cdylib`, `staticlib`, `rlib` (mtld3d@fork:native/d3d9metal/Cargo.toml); `build.rs` ставит `install_name` для macOS и iOS; `IPHONEOS_DEPLOYMENT_TARGET = "16.0"` (mtld3d@fork:native/.cargo/config.toml: «Metal 3 и свойства `CAMetalLayer` требуют iOS 16»); в `Makefile` форка `NATIVE_GOALS := native native-ios check-native test-native`, `PROFILE := production`, `RUST_STABLE ?= stable`.

**Что значит «built without Wine».** VERIFIED: Wine-сборка mtld3d состоит из трёх единиц линковки (`d3d9.dll` — COM и память приложения, `mtld3d.dll` — шим входа unix-call, `mtld3d.so` — Metal); крейт `d3d9metal` линкует их в один процесс, определяет символ `mtld3d_unix_call`, который вызывает `d3d9`, и запускает диспетчер нативного рантайма на вызывающем потоке с теми же кодами thunk и записями параметров, экспортируя C API `native/include/d3d9metal.h` (mtld3d@fork:native/d3d9metal/src/lib.rs:1-10). То есть ни Wine, ни PE-загрузчика, ни `d3d9.dll` в процессе нет — это обычная статическая/динамическая библиотека с COM-объектами arm64. Тема возникла в athei/mtld3d#1193 «Build d3d9 as a native macOS dylib (no Wine) for recompiled hosts» (закрыт, «the native build is on main (#1276)») — gh api.

**Зависимости.** VERIFIED: `native/Cargo.lock` форка — 79 пакетов; из заметных `objc2` 0.6 (core-foundation, foundation, metal, metal-fx, quartz-core, app-kit, io-surface), `snmalloc-rs`, `zstd`; SPIRV-Cross, naga, dxc отсутствуют (gh api). Фреймворки Apple при линковке: Metal, MetalFX, QuartzCore, CoreGraphics, CoreVideo, Foundation, CoreFoundation, objc, iconv (Makefile:133-134).

**Шейдеры: рантайм или офлайн.** VERIFIED: mtld3d сам транслирует DXSO в MSL (`mtld3d::dxso` — «DXSO to MSL emitter»; mtld3d upstream:docs/ARCHITECTURE.md:117, 1153); четыре рабочих потока компиляции (`mtld3d-compile`) строят библиотеки и pipeline state object при первом обращении отрисовки к шейдеру (ARCHITECTURE.md:218-220); кэш на диске помечен отпечатком эмиттера MSL, устаревший MSL перегенерируется (ARCHITECTURE.md:1668-1670). В проекте кэш — `P2_D3D9_CACHE` (`Library/Caches/d3d9metal` на iOS, runtime/ios/metal_ios.m:98-103), upstream пишет `mtld3d_shaders.bin` рядом с исполняемым файлом (docs/d3d9-bridge.md:88-89, 128-130). LIKELY: Metal shader toolchain (`xcrun metal`, `metallib`) и SPIRV-Cross не нужны — компиляция идёт из текста MSL в рантайме; конкретный вызов Metal API (`newLibraryWithSource` или иной) в исходниках форка не проверялся — UNKNOWN.

**Известные ограничения.** VERIFIED для upstream `libd3d9` (mtld3d upstream:docs/STATUS.md, раздел «The native build», строки 380+): нет полноэкранного режима (`Windowed = FALSE` отказ), нет оконной процедуры (задний буфер следует за размером вью), курсор — `NSCursor` только над вью устройства, `SetCursorPosition` без эффекта, окно устройства не-`NSView` отклоняется, `GetDC` отклоняется, общие текстуры не открываются и не создаются, горячая клавиша захвата не читается, профили приложений матчатся только по Steam app id. LIKELY: большая часть того же верна для форка (он предшествует upstream-сборке), но таблица ABI (docs/d3d9-bridge.md:106-119) показывает, что форк получает настройки и режимы от хоста, а не от CoreGraphics. Проверка библиотеки самой по себе: `tests/d3d9metal_native_check.c` — init с минимальной таблицей хоста, offscreen `CAMetalLayer`, Clear с чтением через `GetRenderTargetData`, DXT1/3/5-текстуры, Present, освобождение (строки 70-148); `make d3d9metal-check D3D9METAL_A=…/libd3d9metal.a` (Makefile:130-139). Расхождение: комментарий теста ссылается на `tools/ios_d3d9metal_check.sh` (строки 5-6), но такого файла в `tools/` на HEAD нет (40 записей, VERIFIED: листинг каталога) — UNKNOWN, удалён или ещё не добавлен.

### 3.4. docs/gl-audit.md

**Что это.** VERIFIED: аудит `libtogl.so` (Linux i386) против OpenGL платформы Apple от 25 октября 2026, до появления рендеринга; метод — дизассемблирование `COpenGLEntryPoints` (0x3b050–0x3d820) и `launcher.so`, замеры на M3 Pro, macOS 27.0.1 (docs/gl-audit.md:1-12). Итог аудита: togl работает на legacy-контексте 2.1 и остаётся OpenGL-путём проекта (строки 3-5).

**Как togl получает GL.** VERIFIED: `GetOpenGLEntryPoints(lookup)` получает колбэк лаунчера → `SDL_GL_GetProcAddress`, статических GL-импортов нет; 194 имени (+ `glXGetCurrentDisplay`, `glXQueryExtensionsString`); версия должна быть ≥ 2.0.0; расширения — `strstr` по `glGetString(GL_EXTENSIONS)`; фатально, если хоть одна из 124 функций группы «OpenGL» равна NULL; контекст без версии и профиля → legacy 2.1 (GLSL 1.20); шейдеры генерируются как `#version 120` + `GL_ARB_shader_texture_lod` (docs/gl-audit.md:14-36). Core-профиль исключён: togl зависит от fixed-function, ARB-программ, `GL_EXTENSIONS` и GLSL 1.20 (строки 38-50).

**Проблемы пути OpenGL/gl4es.** VERIFIED: на legacy 2.1 найдены 176/194 имён, отсутствующие 18 — необязательные (строки 72-77); `SDL_GL_GetProcAddress` на macOS возвращает адрес и для функций 3.x, которые в legacy-контексте отвечают `GL_INVALID_OPERATION`: `glGenSamplers` вызывается 512 раза при инициализации контекста (имена остаются 0, не блокирует), `glCopyBufferSubData` и `glQueryCounter` недостижимы, `glMapBufferRange` имеет откат (строки 78-95). Вывод: ничто на стороне Apple OpenGL не блокирует инициализацию togl при legacy 2.1 и `rt_gl_proc_address`, возвращающем адрес для каждого экспортируемого символа (строки 105-114). Требования к мосту: клиентские указатели без VBO (togl вызывает `glVertexAttribPointer` без привязанного VBO), `GLhandleARB` — `void *` на macOS и `unsigned int` на Linux (строки 116-122). О «слишком тёмном образе» сам gl-audit не говорит: docs/ios.md:16-18 лишь констатирует, что Metal-рендер «fixes the too-dark image of the gl4es path». Причины в коде iOS: ES 3 не имеет `EXT_texture_sRGB_decode` и `GL_FRAMEBUFFER_SRGB`, gl4es хранит sRGB-текстуры как обычные — эмуляция декодирования и кодирования через uniform (runtime/ios/srgb.c:1-14; runtime/ios/essl3.c:12-17); gl4es рендерит RGBA16 чёрным — формат страниц HDR-lightmap Source, отсюда чёрные стены; лечится полуплавающими форматами (runtime/ios/gl_ios.m:578-584); ~1400 шейдеров Portal 2 падали на GLSL ES 1.00 (нет 3D-текстур и shadow-семплеров) — переписывание в ES 3.00 (runtime/ios/essl3.c:1-10). LIKELY: «слишком тёмный образ» — следствие неполной эмуляции sRGB (фильтрация и смешение идут по закодированным значениям — srgb.c:13-14); точная причина в документах не названа.

**Что исправлено и что осталось.** VERIFIED: исправлено — переписывание шейдеров в ES 3.00, эмуляция sRGB и бордеров, RGBA16 → RGBA16F, несинхронные `glBufferSubData` (`glMapBufferRange` + `GL_MAP_UNSYNCHRONIZED_BIT`), BGRA-цвета со свизлом в шейдере (docs/ios.md:83-90; STATUS.md:85-93). Осталось: стоимость в драйвере ES Apple (ожидания при записи в летящий буфер, копии вершин из клиентской памяти), GPU — узкое место (STATUS.md:98-102); MetalFX недоступен на OpenGL (docs/ios.md:67-68).

**Выводы для нашего пути ToGL/GLES.** LIKELY: (1) наш `togl` компилируется из исходников — требования «legacy 2.1 + GLSL 1.20 + 124 обязательные функции» означают, что на чистом GLES 3 ToGL без прослойки уровня gl4es и переписывания шейдеров не запустится; (2) конкретные исправления (sRGB-эмуляция по юниформам, RGBA16F для lightmap, свизл BGRA, несинхронные записи буферов) воспроизводимы в нашем коде и проверены автором на устройстве; (3) путь D3D9 → Metal снимает весь этот класс проблем, что и объясняет +20–25 % fps на iPhone (docs/ios.md:16).

### 3.5. docs/fast-path.md

**Что это.** VERIFIED: «Fast paths in generated code» — о стоимости транслированного кода, не о графике: три главные статьи расходов — программные проверки памяти (10–14 инструкций на обращение), пропуск каждого вызова через `rt_call` → `rt_dispatch` → `rt_lookup` и перезагрузка гостевых регистров после каждой записи в память гостя (docs/fast-path.md:3-6). Что изменено: регистры (`RT_MEM`, `noescape`), прямые вызовы `rt_call_fn`/`rt_jump_fn` для фиксированных адресов, `rt_call_any`/`rt_jump_any` для косвенных, каждый быстрый путь уступает гостевую блокировку через `rt_poll` (строки 10-22); флаг сборки `-DRT_FAST_MEMORY` (`--fast-memory`, входит в `--release`) — tools/build_ios.py:56-58, 100-106; инвариант «страница без прав сразу после 4 ГиБ» — tests/checks_fastpath.c:7-21.

**Связь с графикой.** VERIFIED: единственная прямая связь — быстрые пути предполагают, что гостевой код сериализован блокировкой (`scheduler.c`), и ничего не делает сгенерированный код безопасным для параллельного выполнения (docs/fast-path.md:71-73). Мост D3D9 опирается на те же «гостевые ворота» (docs/d3d9-bridge.md:28-31, 256-257), а после первого вызова импорта маршрут идёт сразу в thunk, без поиска по имени и без мьютекса (docs/d3d9-bridge.md:249-250).

**Что стоит перенять.** LIKELY: напрямую — ничего, наш движок компилируется из C++ без транслирования и без программных проверок памяти. Косвенно: (1) дисциплина измерений — лог времени кадра `P2_FRAME_TIMES`, профилирование `P2_PROFILE_RAW=1` до любых догадок о цене (STATUS.md:99-102); (2) идея «маршрут разрешается один раз» применима к любым нашим таблицам импортов GL/D3D9 — кэшировать указатель, а не искать по имени при каждом вызове.

### 3.6. Применимость к проекту, компилирующему исходники движка

**(а) `libd3d9metal` как реализация D3D9 для естественного D3D9-пути `shaderapidx9`.** VERIFIED (предпосылки): библиотека реализует стандартные интерфейсы `d3d9.h` с arm64 ABI, vtable в порядке `d3d9.h`, `this` — первый аргумент, размеры типов DXVK-native (runtime/d3d9/d3d9metal.h:1-15); экспортирует `d3d9metal_init`, `d3d9metal_Direct3DCreate9`, `Direct3DCreate9Ex` (строки 85-86; docs/d3d9-bridge.md:114). LIKELY: нашему `shaderapidx9`, собранному без `DX_TO_GL_ABSTRACTION`, нужен только тонкий шим `Direct3DCreate9` → `d3d9metal_Direct3DCreate9` и заполненная таблица хоста; таблица прокси, перевод структур и алиасы Lock (`runtime/d3d9_lock.c`) не нужны, так как «гостя» нет и требование 4 (память из `alloc_app`) сводится к обычным страничным выделениям. HWND библиотека считает непрозрачным ключом, который передаётся в `metal_layer` (d3d9metal.h:19-21, 58-60) — наша реализация `metal_layer` должна отображать наш дескриптор окна в `CAMetalLayer`. `blocking_begin/end` можно сделать пустыми, если наши вызовы D3D не удерживают глобальную блокировку (в source-recomp они отпускают «гостевые ворота»). UNKNOWN: как в нашем дереве (ветка 2017, POSIX) определён `HWND` и совпадают ли размеры структур нашего `d3d9.h` с DXVK-native; использует ли CS:S `Direct3DCreate9Ex` и флаг `D3DCREATE_MULTITHREADED` (в source-recomp это тоже не проверено — docs/d3d9-bridge.md:169-171).

**(б) Рецепт сборки mtld3d под iOS.** VERIFIED: см. 3.3 — `rustup target add aarch64-apple-ios`, `cargo build --profile production --target aarch64-apple-ios` в `native/` форка @ `101f37d3d45c760e95e20176f758b9d309c23885`, Rust 1.99+, результат `libd3d9metal.a`, линковка с Metal, MetalFX, CoreVideo, CoreFoundation (setup.sh:756-761; tools/build_ios.py:44, 130-137). Для нашего CI на macOS-раннере: закрепить ревизию, собрать и артефактом передать `.a`; собрать macOS-вариант (`cargo build --profile production` в `native/`) и прогнать `make d3d9metal-check` как smoke-тест (Makefile:130-139). LIKELY: на раннере с Apple Silicon тест выполним (CI source-recomp использует `macos-15` с пометкой «Apple Silicon» — .github/workflows/ci.yml:16), но наличие Metal-устройства на раннере нами не проверялось — UNKNOWN. Симуляторная сборка невозможна (docs/ios.md:72-73), поэтому проверка на устройстве обязательна.

**(в) Организация iOS-приложения.**
- Info.plist (ios/Info.plist.in:5-51), VERIFIED: `MinimumOSVersion` 17.0; `UIDeviceFamily` [1, 2]; `UIRequiresFullScreen`; `CADisableMinimumFrameDurationOnPhone` (без неё iPhone ограничивает 60 Гц); ориентации landscape + portrait (портрет — только для широкого экрана «iPhone Duo», runtime/ios/scene_ios.m:26-55); `UIApplicationSceneManifest` с `UISceneDelegateClassName` = `P2SceneDelegate` (требуется SDK 27, иначе режим совместимости); пустой `UILaunchScreen`; `NSLocalNetworkUsageDescription`; `UIFileSharingEnabled`; `LSSupportsOpeningDocumentsInPlace`; своя клавиша `P2Game`.
- Точка входа `ios/main_ios.c`, VERIFIED: `libSDL2main` стартует UIKit и вызывает `main` на главном потоке (1-3); сначала настройки из «Настроек» iOS (79-80); журнал в файл `P2_LOG_FILE` под `HOME`, небуферизованный (82-91); ожидание сцены до 5 с (94); `RLIMIT_NOFILE` поднимается до ≤10240, так как движок держит открытыми архивы VPK (172 у Portal 2), а лимит iOS 256 недостаточен (95-103); окружение Steam-заглушки (118-121); аргументы из `launch.args` в бандле и в `Documents` (32-42, 124-133); каталоги по умолчанию `--user-dir`, `--images`, `--game-dir`, `--linux-root` в `Documents` (137-157); `-w`/`-h` по масштабу рендера (158-173); вызов `p2_main` (176).
- Память, VERIFIED: обработчика memory warning в клоне нет (grep `MemoryWarning|didReceiveMemory|os_proc_available_memory|jetsam` — единственное совпадение ios/probe/probe.c:56, диагностический зонд). Что есть: лимиты mtld3d в `MTLD3D_CONFIG` (runtime/d3d9.c:263-264), `RLIMIT_NOFILE`, исключение данных игры из бэкапа iCloud (main_ios.c:44-75), масштаб рендера по умолчанию 2 при нативном 3 (runtime/ios/sdl_ios.m:14-27; STATUS.md:95-102).
- Фон (runtime/ios/lifecycle_ios.m), VERIFIED: iOS убивает приложение, работающее с GPU в фоне через OpenGL ES, и отклоняет команды Metal (1-4); состояние `app_state` 0/1/2 в атомике (34-36); наблюдатели `WillResignActive`/`DidEnterBackground`/`DidBecomeActive` (46-53); `rt_ios_pause_while_inactive` вызывается на главном потоке при следующем `SDL_PollEvent` (sdl_ios.m:137): `glFinish`, контекст OpenAL приостанавливается и отсоединяется, цикл обслуживает CFRunLoop и спит по 20 мс с отпущенной гостевой блокировкой, возврат при активации (56-83); `P2_IOS_BACKGROUND_PAUSE=0` отключает всё (42-45).
- Энергосбережение (runtime/ios/power_ios.m), VERIFIED: потолок `P2_IOS_MAX_FPS` (по умолчанию 60), 30 fps в режиме экономии энергии и при серьёзном/критическом тепловом состоянии (11-27).
- Metal в приложении (runtime/ios/metal_ios.m), VERIFIED: Metal по умолчанию, `P2_RENDERER=opengl` сохраняет OpenGL (80-82); проверка, что библиотека влинкована (42-46, 84-89), проверка GPU (48-57), кэш в `Library/Caches/d3d9metal` (98-103), ключи `MTLD3D_CONFIG` `present.maxFps` и `render.scale` для MetalFX (59-71; docs/ios.md:52-69).
- `installer/Installer.swift`, VERIFIED: нативный установщик macOS (SwiftUI/AppKit) — обёртка над `setup.sh`: несёт снимок репозитория, распаковывает в Application Support, запускает `setup.sh` по каждой выбранной игре, игру не скачивает (1-10). К iOS-приложению отношения не имеет; для нашего лаунчера интересен сам паттерн.

### 3.7. Внешние компоненты, загружаемые setup.sh

| Компонент | Версия / ревизия | Назначение | Лицензия | Источник |
|---|---|---|---|---|
| mtld3d upstream (`athei/mtld3d`) | `8efd34e7044f6bdeeffefac80fb1b215b3878b46` (main); macOS 26+; Rust 1.100+ | `libd3d9.dylib` для Mac | Zlib | VERIFIED: setup.sh:125-131, 720-721 |
| mtld3d fork (`kanapitsas/mtld3d`) | `101f37d3d45c760e95e20176f758b9d309c23885` (`feat/native-host`); Rust 1.99+ | `libd3d9metal` для Mac и iOS | Zlib | VERIFIED: setup.sh:132-133; gh api |
| Steamworks.NET | 20.1.0 (Portal 2, Mel; SHA-256 `3be79e6b…`), 2024.8.0 (HL2, Portal; `0a8e9b8c…`) | `libsteam_api.dylib` Valve | MIT | VERIFIED: setup.sh:105-122; README.md:600-601 |
| Debian bullseye gcc-10 i386 | `libstdc++6_10.2.1-6`, `libgcc-s1_10.2.1-6`, SHA-256 в скрипте | только Portal Stories: Mel | UNKNOWN (в setup.sh не указана) | VERIFIED: setup.sh:549-562 |
| Готовые хост-библиотеки | `p2-host-deps-2-macos-arm64`, SHA-256 `bd9eb604…` | SDL2 (sdl2-compat), SDL3 3.4.20, sdl2-compat 2.32.74, FreeType 2.15.0, fontconfig, libpng, обе библиотеки mtld3d | по библиотеке, файлы в `licenses/` | VERIFIED: setup.sh:134-139; tools/build_host_deps.sh:5-12, 23-34 |
| Зависимости iOS (ios/deps/build.sh) | SDL2 2.30.9, FreeType 2.13.3, gl4es @ `a025615bc79ac43ec911dced8fe5b8eb45a0b72d` + `gl4es-ios.patch` | хост-библиотеки приложения | zlib, FTL, MIT | VERIFIED: ios/deps/build.sh:5-6, 16, 25-33; README.md:598-599 |
| Данные игры | Linux-депо Steam (Portal 2: депо 661, manifest 6767451192724244061) | копия пользователя | Valve, в репозиторий не входит | VERIFIED: config/game-depot.json:2-5; README.md:613 |

### 3.8. Риски, ограничения, открытые вопросы порта

- VERIFIED: upstream-ABI — известный, необработанный deadlock (мьютекс устройства против ожидания главного потока) и собственные ожидания моста с той же причиной (docs/d3d9-bridge.md:192-223); upstream-библиотека в игре не проверялась, только `abi-smoke` с offscreen-вью (строки 382-398).
- VERIFIED: лимиты памяти — «оценки, не измерялись в игре» (docs/d3d9-bridge.md:96-97); `alloc_app` ограничен ~1.2 GiB гостевого адресного пространства (строки 314-325) — для нативной сборки ограничение исчезает (LIKELY).
- VERIFIED: оптимизация event queries предполагает одно устройство и то, что `shaderapivk` создаёт event-запросы только для синхронизации кадров (docs/d3d9-bridge.md:287-291); F3-оверлей рисует без гостевой блокировки (строки 390-394).
- VERIFIED: на iPhone HL2 — только короткий тест (README.md:47, 86); MetalFX-апскейлинг не измерен (docs/ios.md:69); полноэкранный режим в Retina не проверен (docs/d3d9-bridge.md:395-398).
- LIKELY: форк закреплён на коммите от 2026-10-29, тогда как upstream main обновлялся 2026-12-16 (gh api `pushed_at`) — исправления upstream в закреплённый форк не входят.
- VERIFIED: комментарий `tests/d3d9metal_native_check.c:5-6` ссылается на отсутствующий `tools/ios_d3d9metal_check.sh`.
- UNKNOWN: CS:S и движок ветки 2017 проектом не запускались; поддержка конкретных версий шейдеров CS:S (SM 2.0/3.0) через эмиттер DXSO → MSL не проверена; поведение при потере устройства и при долговременном фоне на iOS не описано.

## 4. Применимые решения

### 4.1. ADOPT — `libd3d9metal.a` как реализация D3D9 для `shaderapidx9` (вариант B Milestone 2.1)
- Источник: mtld3d fork `kanapitsas/mtld3d` @ `101f37d3d45c760e95e20176f758b9d309c23885`, ветка `feat/native-host` (setup.sh:132-133).
- Файл/класс/функция: крейт `d3d9metal` (`native/d3d9metal/src/lib.rs`), экспорты `d3d9metal_init`, `d3d9metal_Direct3DCreate9`, `Direct3DCreate9Ex` (runtime/d3d9/d3d9metal.h:85-86).
- Задача: получить на iOS путь D3D9 → Metal без ANGLE, gl4es и DXVK.
- Почему подходит: это полноценная реализация COM-интерфейсов `d3d9.h` с arm64 ABI (d3d9metal.h:1-15), уже работающая на iPhone с Source-играми (README.md:44-47; STATUS.md:102-104), Zlib.
- Что изменить: ничего в самой библиотеке; в нашем дереве — шим `Direct3DCreate9`/`Direct3DCreate9Ex` и реализация таблицы хоста.
- Зависимости: Rust 1.99+ (rustup), Xcode SDK, фреймворки Metal, MetalFX, CoreVideo, CoreFoundation (tools/build_ios.py:44; Makefile:133-134).
- Риски: закреплённый форк старее upstream; CS:S не проверялся; нет сборки под симулятор; требуется GPU с BC-текстурами.
- Проверка: smoke-тест по образцу `tests/d3d9metal_native_check.c` на macOS-раннере, затем запуск на устройстве с логом `[ios] renderer: Metal (…)` (docs/ios.md:40-43).
- Файлы проекта: `ci/phase3-ios/` (сборка и артефакт), `.github/workflows/` (job на macOS), `docs/` (ADR о выборе варианта B).

### 4.2. ADAPT — контракт хоста `D3D9MetalHost` и ключи `MTLD3D_CONFIG`
- Источник: runtime/d3d9/d3d9metal.h:46-86; docs/d3d9-bridge.md:302-357, 83-97; runtime/ios/metal_ios.m:59-119.
- Файл/класс/функция: `D3D9MetalHost`, `d3d9metal_init`, переменная окружения `MTLD3D_CONFIG`.
- Задача: корректно инициализировать библиотеку и подстроить под iOS (память, vendor, кэш, потолок fps, апскейл).
- Почему подходит: контракт небольшой, версионирован (`D3D9METAL_HOST_VERSION 2`), все поля комментированы.
- Что изменить: `alloc_app/free_app` — страничные выделения нашего процесса; `blocking_begin/end` — пустые или отпустить нашу глобальную блокировку; `vendor_id = 0x10de` (иначе Source отключает тени динамических источников — runtime/d3d9.c:318-329); `cache_dir` в `Library/Caches`; `present.maxFps` и `render.scale` (MetalFX) — опционально.
- Зависимости: SDL2 (`SDL_GetDisplayMode` для списка режимов), Foundation.
- Риски: лимиты памяти подобраны под 32-битного гостя и не измерены (docs/d3d9-bridge.md:96-97) — для нашего 64-битного процесса подобрать по `os_proc_available_memory` и лимитам jetsam.
- Проверка: модульный тест инициализации таблицы (как tests/checks_d3d9.c:517-604: `alloc_app` — память процесса, режимы от SDL, отказ при неверной таблице).
- Файлы проекта: `ci/phase3-ios/` (проба инициализации), `docs/` (описание ключей).

### 4.3. ADAPT — рецепт сборки mtld3d под iOS для CI
- Источник: setup.sh:720-721, 741-765; docs/ios.md:20-32; mtld3d@fork:native/.cargo/config.toml.
- Файл/класс/функция: `cargo build --profile production --target aarch64-apple-ios` в `native/`, `make native-ios PROFILE=production`.
- Задача: воспроизводимо получать `libd3d9metal.a` на macOS-раннере GitHub Actions.
- Почему подходит: цель — статическая библиотека, определяется одним cargo-вызовом; ревизия закреплена.
- Что изменить: закрепить `MTLD3D_FORK_REV`, ставить `rustup` (stable ≥ 1.99) и цель `aarch64-apple-ios`, собирать в отдельном шаге, кэшировать `target/`.
- Зависимости: rustup, Xcode command line tools, сетевой доступ к github.com в CI.
- Риски: Homebrew-`rust` не содержит цели iOS (docs/ios.md:20-22); `IPHONEOS_DEPLOYMENT_TARGET=16.0` ниже нашего 17.0 — совместимо; сломанная сборка C-зависимостей (`zstd`, `snmalloc`) под iOS — в форке уже решено (config.toml), при смене ревизии возможно.
- Проверка: наличие артефакта и `make d3d9metal-check D3D9METAL_A=…` на macOS-сборке той же ревизии (Makefile:130-139).
- Файлы проекта: `.github/workflows/` (шаг на macOS), `ci/phase3-ios/` (скрипт сборки), `docs/` (инструкция).

### 4.4. ADAPT — организация iOS-приложения (Info.plist, точка входа, фон, энергия)
- Источник: ios/Info.plist.in:5-51; ios/main_ios.c:77-177; runtime/ios/lifecycle_ios.m:34-83; runtime/ios/power_ios.m:11-27; runtime/ios/scene_ios.m:26-55.
- Файл/класс/функция: шаблон `Info.plist.in`, `main`, `rt_ios_pause_while_inactive`, `rt_ios_lifecycle_init`, `P2SceneDelegate`.
- Задача: приложение, которое iOS не убивает в фоне, проходит требования SDK 27 (UIScene), открывает достаточно дескрипторов для VPK и не греет телефон.
- Почему подходит: готовый, проверенный на устройстве набор минимальных решений для Source-игры на iOS.
- Что изменить: имена клавиш и идентификаторы под CS:S; каталоги данных под нашу раскладку; добавить обработчик memory warning (в источнике его нет).
- Зависимости: SDL2 (`libSDL2main`), UIKit, OpenAL.
- Риски: остановка рендера в фоне обязательна для Metal (lifecycle_ios.m:1-4); портретная раскладка «Duo» — лишнее для нас.
- Проверка: лог `[ios] app inactive : jeu en pause` / `app active : reprise` при уходе в фон; отсутствие аварийного завершения в фоне.
- Файлы проекта: `ci/phase3-ios/` (шаблон plist и точка входа), `docs/` (правила жизненного цикла).

### 4.5. ADAPT — окно и слой Metal через SDL
- Источник: runtime/sdl_video.c:576-662; runtime/ios/metal_ios.m:121-129; docs/d3d9-bridge.md:237-243.
- Файл/класс/функция: `rt_sdl_window_flags`, `create_metal_view`, `rt_sdl_metal_layer`, `rt_ios_metal_view_created`.
- Задача: отдать библиотеке `CAMetalLayer` нужного размера и без ресэмплинга.
- Почему подходит: минимум кода — флаг `SDL_WINDOW_METAL`, вью на главном потоке, `SDL_Metal_GetLayer`; масштаб `contentsScale` равен масштабу рендера, поэтому drawable равен заднему буферу игры.
- Что изменить: наш лаунчер создаёт окно не с `SDL_WINDOW_VULKAN`, а сразу с `SDL_WINDOW_METAL` (или транслируем флаг); масштаб по настройке разрешения.
- Зависимости: SDL2 ≥ 2.0.14 (`SDL_MetalView`), QuartzCore.
- Риски: создание вью не на главном потоке невозможно (sdl_video.c:601); при изменении размера окна drawableSize меняет библиотека.
- Проверка: строка лога `[ios] Metal view: WxH points, scale S, drawable DxD` (metal_ios.m:126-127) и отсутствие размытия.
- Файлы проекта: `ci/phase3-ios/`, `docs/`.

### 4.6. ADAPT — приёмы корректности и производительности моста
- Источник: runtime/d3d9.c:1284-1340 (event queries), 1341-1394 (гамма); runtime/ios/gl_ios.m:578-584; docs/d3d9-bridge.md:281-300.
- Файл/класс/функция: обработка `IDirect3DQuery9::GetData` для `D3DQUERYTYPE_EVENT`; `rt_d3d9_window_gamma`.
- Задача: снять ожидание синхронизации кадров Source (HL2: 83 → 118 fps) и заставить работать ползунок яркости в оконном режиме.
- Почему подходит: причина ожидания — в самом движке (опрос event-запроса предыдущего кадра со сном 1 мс), а не в библиотеке.
- Что изменить: в нашем `shaderapidx9` считать событие, выданное до последнего `Present`, достигнутым после него; гамма-рампу для оконного устройства применять к окну SDL.
- Зависимости: нет внешних.
- Риски: предположение об одном устройстве и об использовании event-запросов только для синхронизации кадров (docs/d3d9-bridge.md:287-291); в CS:S это надо подтвердить чтением кода.
- Проверка: замер fps до/после (по образцу `tools/bench_renderer.py`), ползунок яркости на устройстве.
- Файлы проекта: `docs/` (заметка о приёме), тест в `ci/phase3-ios/`.

### 4.7. REIMPLEMENT — проверки раскладки и smoke-тест
- Источник: runtime/d3d9.c:46-68; tests/d3d9metal_native_check.c:70-148; tests/checks_d3d9.c:295-317; docs/d3d9-bridge.md:263-265.
- Файл/класс/функция: `_Static_assert` смещений структур, `main` проверки, `d3d9_generated_tables_match_d3d9_h`.
- Задача: убедиться, что наш `d3d9.h` и vtable совпадают с тем, что ждёт библиотека, и что статическая линковка работает.
- Почему подходит: независимая от игры проверка (offscreen `CAMetalLayer`, Clear, DXT-текстуры, Present) выполняется за секунды.
- Что изменить: подключения заголовков под наше дерево; свой набор assertions.
- Зависимости: фреймворки Metal, MetalFX, CoreVideo, CoreFoundation, QuartzCore, Foundation.
- Риски: нет сборки под симулятор — тест только на macOS или на устройстве.
- Проверка: `d3d9metal native check: OK` на macOS-раннере.
- Файлы проекта: `ci/phase3-ios/` (тест), `.github/workflows/` (шаг), `docs/`.

### 4.8. REJECT — мост i386→arm64 и путь gl4es/essl3 как компоненты
- Причина (VERIFIED): мост (`runtime/d3d9.c`, `runtime/d3d9_generated.*`, `runtime/d3d9_lock.c`, `tools/gen_d3d9.py`) решает задачу, которой у нас нет — вызов arm64-COM из транслированного i386-кода; движок CS:S мы компилируем из исходников. Путь gl4es → ES 3 с эмуляцией sRGB (`runtime/ios/essl3.c`, `runtime/ios/srgb.c`) нужен только для варианта A (ToGL/GL) и как источник знаний о проблемах GLES; для варианта B он не требуется.
- Что сохранить как справку: docs/gl-audit.md (зависимость togl от legacy 2.1), runtime/ios/gl_ios.m:578-584 (RGBA16 → RGBA16F для lightmap), STATUS.md:85-93 (история производительности OpenGL на iPhone).

## 5. Открытые вопросы

| Вопрос | Статус | Как выяснить |
|---|---|---|
| Совпадает ли раскладка структур нашего `d3d9.h` (HWND, `D3DPRESENT_PARAMETERS`, `D3DLOCKED_RECT`) с DXVK-native | UNKNOWN | Сравнить с runtime/d3d9/d3d9metal.h:1-15 и mtld3d@fork:native/include/d3d9metal.h; добавить `_Static_assert` по образцу runtime/d3d9.c:46-68 и unit-тест как docs/d3d9-bridge.md:263-265 |
| Как в нашем дереве определён `HWND` и что передаётся в `CreateDevice` | UNKNOWN | Прочитать `materialsystem/shaderapidx9` и лаунчер POSIX в `<project-root>` (в этой задаче не читалось) |
| Использует ли CS:S `Direct3DCreate9Ex` и `D3DCREATE_MULTITHREADED` | UNKNOWN | grep по нашему `shaderapidx9` и `materialsystem`; в source-recomp не проверено (docs/d3d9-bridge.md:169-171) |
| Как mtld3d ведёт себя при потере устройства и после долгого фона на iOS | UNKNOWN | Прочитать mtld3d@fork `unix/unix/src/metal/` (reset, device lost); прогнать на устройстве |
| Есть ли на macOS-раннере GitHub Metal-устройство для `d3d9metal-check` | UNKNOWN | Пробный job в `GeORgick777/cssource-ios` (только чтение исходников в этой задаче) |
| Какой вызов Metal API компилирует MSL и нужен ли инструментарий SDK | UNKNOWN (LIKELY: рантайм, без `xcrun metal`) | Прочитать `encoder/compile.rs` в mtld3d upstream |
| Почему образ gl4es «слишком тёмный» | UNKNOWN (LIKELY: эмуляция sRGB) | docs/ios.md:16-18 причину не называют; см. runtime/ios/srgb.c:1-14, essl3.c:12-17 |
| Почему отсутствует `tools/ios_d3d9metal_check.sh` | UNKNOWN | `gh api repos/kanapitsas/source-recomp/commits?path=tools/ios_d3d9metal_check.sh` |
| Что из ограничений upstream-сборки (mtld3d upstream:docs/STATUS.md:380+) верно для форка | UNKNOWN | Сравнить `native-host` ветку с main по `unix/unix/src/metal/macdrv.rs` |
| Лицензия Debian-пакетов `libstdc++6`/`libgcc-s1` из setup.sh | UNKNOWN | metadata пакета (`apt-cache show`), для нас нерелевантно (нужен только для Mel) |

Конец отчёта.
