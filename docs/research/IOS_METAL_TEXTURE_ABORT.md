# SIGABRT при предварительном создании текстуры на iPhone

Срез: 2026-12-20, mtld3d `101f37d3d45c760e95e20176f758b9d309c23885`.
Статус: **VERIFIED на iPhone** — авария DXT5/BC3 устранена в контрольном запуске 2.49.1; первый игровой кадр ещё не проверен.
Роль: блокер первого кадра D3D9Metal.

## Сопоставление всех отчётов

Оба JSON-объекта каждого `.ips` прочитаны полностью. По 18 UUID прикладных Mach-O из `usedImages` в каждом отчёте найдено единственное полное совпадение с локальным IPA. Время указано по имени отчёта; для сравнения с логом используются PID и метаданные сборки.

| Отчёт | PID | Версия / GitHub run | Аварийный поток | Главный поток при аварии | Вызов из `WarmupTexture` / адрес возврата из создания Metal-текстуры |
|---|---:|---|---:|---|---|
| 01:40:51 | 3463 | 1.0/1, #50517023423 | 11 | `dyld`: `registerSignature` → `fcntl` внутри штатного `ClientDLL_Load` | `0xe6154` / `0xf1af4` |
| 02:23:23 | 3579 | 1.0/1, #50526090888 | 10 | `dyld`: выбор Mach-O slice внутри штатного `ClientDLL_Load` | `0xe6320` / `0xf1cc0` |
| 19:18:56 | 6131 | 1.1/2.44.1, #50565022018 | 9 | `open` в `IOS_WriteGameModuleTrace`, из `IOS_RegisterGameImageObserver` до регистрации callback | `0xe624c` / `0xf1bec` |
| 20:55:00 | 6525 | 1.1/2.46.1, #50628471564 | 8 | `dyld`: `stat` внутри `dlopen` через новый `CBaseFileSystem::LoadModule` | `0xe6248` / `0xf1be8` |

Во всех случаях устройство `iPhone15,2`, система из отчётов `iPhone OS 27.2.1 (24B156)`; `EXC_CRASH`, `SIGABRT`, `SIGNAL 6`, сигнал от собственного PID. Приложение прожило примерно 7–9 секунд от запуска. Поток `mtld3d-encoder` проходит через `AGXTexture initWithDevice:desc:isSuballocDisabled:` → `MTLTextureDescriptorInternal validateWithDevice:` → `MTLReportFailure` → `__assert_rtn` → `abort`. Потоки presenter, submit и четыре compiler worker находятся в ожидании; файловые worker — в ожидании или sleep. `libclient.dylib` отсутствует в списке образов всех четырёх отчётов. Наличие кадров `registerSignature` и `stat` у главного потока не означает ошибку подписи или поиска: команда, завершившая весь процесс, находится в другом стеке. Загрузка клиента и работа фабрики после устранения SIGABRT ещё не проверены.

## Причина и граница доказательств

`llvm-objdump -d` и чтение таблиц переходов `execute_command` в каждом IPA связывают адреса вызова с opcode 42 (`WarmupTexture`). Маршрут: `ops.rs::execute_control` → `FrameEncoder::get_or_create_texture_record` → `get_or_create_texture_view` → `create_textures` → `create_texture` → `newTextureWithDescriptor:`. Это выделение базовой текстуры до создания sRGB/swizzle view и до загрузки пикселей. В этой ветке encoder запрашивает `Private`; D3D9 `MANAGED` сам по себе не означает Metal `Managed`. Варианты формата, геометрии, mip-уровней и usage ещё не различены.

На каждом адресе возврата из таблицы предыдущая ARM64-инструкция отправляет `newTextureWithDescriptor:`; селектор подтверждён по символу `MTLDevice…newTextureWithDescriptor…CACHED_SEL` через `llvm-nm -n`. Для `2.44.1` адрес `libtier0+0x6198` в родительском кадре главного потока — возврат из логгера; вызов регистрации dyld находится позже, по `0x61a0`. Для PID `6525` цепочка с `CBaseFileSystem::LoadModule` и совпадение UUID `libfilesystem_stdio` подтверждают проверку маршрута именно в `2.46.1`.

В отчётах нет текста assertion или дампа памяти с полями дескриптора; регистры сняты при `__pthread_kill`, не при входе в Metal. Нет оснований менять конкретный pixel format, отключать проверку Metal или убирать `WarmupTexture`. Повтор запуска старого IPA не восстанавливает эти данные.

## Следующая проверка

**VERIFIED на хосте:** `py -X utf8 ci/phase3-ios/run_unit_tests.py` — 400 тестов, без падений, ошибок и пропусков. `git --no-optional-locks diff --check` и `bash -n` для обоих сборочных скриптов прошли.

**VERIFIED на `macos-15`:** сборка трассировки [GitHub Actions #50640098078](https://github.com/GeORgick777/cssource-ios/actions/runs/50640098078), commit `d07c9f780e4d6210894be35bcfff26d18f35faac827a69ae1d616b4d5dfd289b`, завершилась успешно. IPA: `build/device-delivery/50640098078/CSSource-iOS-cstrike-1.1-build-2.47.1.ipa`, 21 000 388 байт, SHA-256 `fb9d98eadc2eacc0835debfb6a0df56d8ae76efa628fdcba0ce5e104c69c607e`. Проверены архив ZIP, `Info.plist`, iPhoneOS ARM64 с минимумом iOS 16.0 и наличие флага в `liblauncher.dylib` и меток в `libshaderapidx9.dylib` (UUID `0292ea6a25f137d1a050fc4b43433f85`). Подпись CI ad-hoc; для обновления поверх установленной версии нужна та же пользовательская идентичность подписи. Запуск 2.47.1 на iPhone ещё не проверен.

Патч `ci/phase3-ios/patch_mtld3d_ios_texture_trace.py` добавляет трассировку в одноразовой копии закреплённого mtld3d. Аргумент `-cssource-metal-texture-trace` включает target `cssource::metal_texture` и направляет существующий файловый вывод mtld3d (без буферизации в userspace) в `Documents/mtld3d-logs/hl2_launcher-<PID>.log`. `texture.record` фиксирует исходный D3D-формат и usage, `texture.create.before` — итоговые поля непосредственно перед выделением, `texture.create.return` — возврат с тем же ID.

## Аппаратная трасса 2.47.1 и исправление

- `boot_diag.log:21–22`: PID `6967`, `ModInit` завершён, `dlopen.before` указывает на клиент в `.app`; возврата нет. `engine.log:42,58,60–62`: `PREINITIALIZATION` завершён, `libstdshader_dx9.dylib` загружен, `INITIALIZATION` завершён, клиент передан загрузчику. Сообщения об отсутствующих VR, video и DX6–DX8 модулях предшествуют успешным стадиям; `CreateGameWindow(0x0)` — входные параметры вызова, фактический слой выделен в 2556×1179.
- `hl2_launcher-6967.log:43–65`: Metal device, очередь, слой и D3D9 device созданы. Строки 68–76: три BGRA8 текстуры вернулись с `created=true`, включая 2556×1179 `RenderTarget` и 1×1 `ShaderRead`. Строки 77–78: последнее выделение `id=0x4`, FourCC `0x35545844` (`DXT5`), `Bc3Rgba` / `MTLPixelFormat` 134, `16×16×1`, обычная 2D, один mip, одна выборка, `ShaderRead`, `Private`. Возврата нет. При выделении драйвер ещё не читает пиксели VTF. Имя текстуры из этих записей не выводится.
- `hl2_launcher-2026-12-20-232630.ips`: PID `6967`, версия `1.1/2.47.1`, совпали все 18 прикладных UUID из IPA #50640098078. Thread 8 `mtld3d-encoder`: AGX → `MTLTextureDescriptorInternal validateWithDevice:` → `__assert_rtn` → `SIGABRT`; адрес рендерера `+0xf2c28`. `llvm-objdump` и `llvm-nm` подтвердили вызовы `WarmupTexture` по `0xe6988` и `newTextureWithDescriptor:` по `0xf2c24`. Thread 0 в `dyld::mapFileReadOnly` внутри `dlopen` через `CBaseFileSystem::LoadModule`. Остальные потоки не аварийные. Строки assertion и значения `supportsBCTextureCompression` в старой сборке нет.

**Причина в коде:** в `windows/d3d9/src/direct3d9.rs` `CheckDeviceFormat` считал DXT5 доступным по таблице отображения D3D → Metal без проверки устройства. Source использует ответ для `D3DSupportsCompressedTextures`; при положительном ответе оставляет VTF в DXT5. `create_texture` передавал BC3 напрямую в Metal. Поэтому нормальный дескриптор 16×16 с одним mip и `ShaderRead` дошёл до драйвера без проверки поддержки BC. Apple документирует [`MTLDevice.supportsBCTextureCompression`](https://developer.apple.com/documentation/metal/mtldevice/supportsbctexturecompression) начиная с iOS 16.4. [Независимый отчёт о A16](https://github.com/seedds/nxnative/issues/570) также указывает отрицательный ответ этого API на iPhone 14 Pro/Pro Max; значение на экземпляре пользователя покажет исправленная сборка.

**Правка:** iPhoneOS-ветка mtld3d передаёт результат проверки через существующий `GetDeviceInfo`, возвращает `D3DERR_NOTAVAILABLE` для неподдерживаемых BC-запросов и проверяет формат перед выделением GPU-текстур. На iOS 16.0–16.3, где этого API нет, поддержка BC не объявляется. Source использует существующий путь `LoadTextureBitsFromFile → ConvertToActualFormat → CVTFTexture::ConvertImageFormat` перед выделением GPU-текстуры; при отсутствии BC в качестве формата загрузки выбирается BGRA8 с сохранением альфы. Для этого пути дополнены декодирование DXT3 и обработка алиасов DXT; исходный DXT5-декодер использует четыре цвета независимо от порядка RGB565 endpoints. Текстурный compositor при отрицательной возможности выбирает свой существующий RGBA8-вариант. Файлы VTF на диске не изменяются. При загрузке неподдерживаемый BC3 заменяется декодированными пикселями, а не пустой текстурой.

**Проверки:** `wsl -d Ubuntu -- python3 ci/phase3-ios/check_d3d9metal_profile.py --pass ios --target bitmap --target materialsystem --jobs 4` — 37/37 единиц компиляции с iOS defines на хосте; первый прогон обнаружил неполный тип `IHardwareConfigInternal` в compositor, исправлено подключением его заголовка. Rust-правки применены к закреплённым файлам, проверены на идемпотентность и разобраны `rustfmt`. Тест декодера проверяет четыре цвета BC2/BC3, явную альфу BC2, альфу BC3, BC1 с прозрачностью и границу записи mip 1×1. В mtld3d не добавлены конфиги, глобальное состояние, новые зависимости или поля ABI; добавлен бит в существующую маску `GetDeviceInfo`. Conformance Wine неприменим к этому iPhoneOS-патчу на Windows/WSL; отдельная сборка iPhoneOS выполняется в Actions.

**Приёмка на iPhone:** запустить новую сборку с `-cssource-client-probe -cssource-metal-texture-trace`. Сопоставить `Metal BC texture compression supported=…`, создание 16×16 с `created=true`, возврат `dlopen`, `factory.return` и `probe.complete`, либо зафиксировать следующий конкретный отказ. Только затем проверять обычный запуск и первый кадр.

`wsl -d Ubuntu -- python3 ci/phase3-ios/check_d3d9metal_composition.py` — PASS: оба порядка применения патчей дают одинаковые деревья; шесть символических ссылок сохранены. Первая сборка BC, [#50652342426](https://github.com/GeORgick777/cssource-ios/actions/runs/50652342426), завершилась ошибкой компиляции `ctexturecompositor.cpp:1320:25: member access into incomplete type 'IHardwareConfigInternal'`, IPA не получен. После подключения `IHardwareConfigInternal.h` `py -X utf8 ci/phase3-ios/run_unit_tests.py` — 401/401, без падений, ошибок и пропусков. Запущен прогон [#50653099790](https://github.com/GeORgick777/cssource-ios/actions/runs/50653099790), commit `0177d931ce2cf96141fd2d1e669de781406b57dda10a90bf2e7fed6b677b5eed`, с зашифрованной выдачей IPA на изолированной ветке.

**Сборка с исправлением VERIFIED:** #50653099790 завершился успешно, IPA `build/device-delivery/50653099790/CSSource-iOS-cstrike-1.1-build-2.49.1.ipa` расшифрован. Размер 21 013 181 байт, SHA-256 `d0ec7b286e9480d71dc1b41d5a19ac64d9cfb1611dc405b22f036f75a1fc7be7`. Проверены ZIP, `Info.plist`, минимум iOS 16.0, ARM64 iPhoneOS и наличие `supportsBCTextureCompression` и защитной ветки в `libshaderapidx9.dylib` (UUID `d3a70d100f453f379eec8c54e82ebb29`). IPA подписан ad-hoc в CI; для обновления требуется прежняя пользовательская идентичность подписи.

## Приёмка 2.49.1 на iPhone, 2026-12-21

PID `7254`, `engine.log:1` — старт 00:25:34 по местному времени, `hl2_launcher-7254.log:1` — 17:25:34 UTC накануне. В логах UUID клиента `d7e370839b593455a758447e7104d2de` и рендерера `d3a70d100f453f379eec8c54e82ebb29` совпадают с `LC_UUID` в IPA #50653099790.

| Проверка | Свидетельство | Результат |
|---|---|---|
| GPU не поддерживает BC | `hl2_launcher-7254.log:40`: `Metal BC texture compression supported=false` | VERIFIED |
| Пройден прежний аварийный запрос 16×16 | `hl2_launcher-7254.log:78–80`: `id=0x4`, `d3d_format=0x15`, `Bgra8Unorm`, `created=true`; у всех 25 записей `texture.create.before` есть успешная парная запись | VERIFIED |
| Клиент загружен из `.app` | `boot_diag.log:21–25`: инициализатор `in_touch` отмечен с обеих сторон, `dlopen.return success` через 71,432 мс по монотонным меткам до и после вызова | VERIFIED |
| Оба интерфейса получены | `boot_diag.log:26–32`: `dlsym` нашёл `CreateInterface`; `VClient017` и `VClientDllSharedAppSystems001` вернули `non-null`, `code=0`; затем `probe.complete` | VERIFIED |
| Завершение пробы штатное | `engine.log:63–66`: два `SHUTDOWN`, `Engine closed`; `hl2_launcher-7254.log:145–146`: release устройства и очереди Metal; `boot_diag.log:33–34`: `steamApplication.Run() returned 3` (`RUN_OK`), launcher вернул `0` | VERIFIED |

Проба пропускает `modAppSystemGroup.Run()` и не вызывает игровые интерфейсы. Создание текстур и сообщение о пропуске отдельных draw при асинхронной компиляции (`hl2_launcher-7254.log:141`) не доказывают, что кадр показан. Следующая проверка: один обычный запуск **того же IPA** без `-cssource-client-probe`, оставить `-cssource-metal-texture-trace`. Если появится меню — зафиксировать его скриншотом; при остановке сопоставить свежие журналы и `.ips`, если он появится. Чтение контрольного VPK, игровой цикл, карта и повторный штатный выход проверяются отдельно.
