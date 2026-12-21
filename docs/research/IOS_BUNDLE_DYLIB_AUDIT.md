# Аудит IPA и загрузки игровых модулей Source Engine на iOS

Дата среза: 2026-12-20. Статус: **VERIFIED** для путей, наблюдавшихся в логе, и статического состава проверенной IPA; **UNKNOWN** для причины отсутствия возврата из `dlopen` на устройстве.

## 1. Краткий вывод

`GAMEBIN` действительно сначала проверяет `Documents/cstrike/bin`: это унаследованный поиск Source по путям из `gameinfo.txt`. Затем действующий iOS fallback находит встроенный `SourceEngine.app/libclient.dylib`. Свежий `boot_diag.log` подтверждает, что именно этот абсолютный путь передан в `dlopen`. Лог не фиксирует возврат из вызова. Отсутствующий клиент в `Documents`, неверное имя встроенной библиотеки и отсутствующая внутренняя зависимость IPA эту остановку не объясняют.

## 2. Исследованная сборка

| Параметр | Значение |
|---|---|
| GitHub Actions | [50526090888](https://github.com/GeORgick777/cssource-ios/actions/runs/50526090888), номер workflow 42, попытка 1, `success` |
| Commit сборки | `5034d7069e99e9d48cf2ddabb54c597e065559c259aabb7438179145e1c76902` |
| Upstream | `efda7d36c57215bcb0f1e676341e77c448b91a90`; mtld3d `101f37d3d45c760e95e20176f758b9d309c23885` |
| Время | 2026-12-19 18:51:29 UTC — начало прогона; 19:09:36 UTC — последнее обновление завершённого прогона |
| IPA | `game-SourceEngine-cstrike.ipa`, 20 997 782 байта; `CFBundleShortVersionString=1.0`, `CFBundleVersion=1` |
| SHA‑256 | `41e69cc1851e2b128e6e7a5d758f5c06edc895a63c1cd555d6f802143147c448` |
| Получение | Последний успешный диагностический dispatch по GitHub CLI. Использована локальная расшифрованная копия уже скачанного артефакта; SHA‑256 пересчитан. Распаковка: `build/device-delivery/50526090888/audit/`. |

## 3. Инвентаризация `.app`

[Приложение к аудиту](./IOS_BUNDLE_DYLIB_INVENTORY.md) содержит все 214 записи ZIP (206 файлов и 8 каталогов), полный список 26 Mach‑O и путь каждого файла. Корень `.app` содержит `hl2_launcher`, 24 `.dylib`, `Info.plist` и каталог `_CodeSignature/`. В `Frameworks/` — только `SDL2.framework`, с бинарником, `Info.plist`, подписью и двумя деревьями заголовков. Нет `PlugIns/`, отдельного `Resources/`, VPK, карт, каталога `cstrike/bin` или вложенного провижининг-профиля. `Documents` — отдельный контейнер устройства, его содержимое из IPA установить нельзя.

Основные библиотеки находятся в корне `.app`: `libclient.dylib`, `libserver.dylib`, `liblauncher.dylib`, `libengine.dylib`, `libtier0.dylib`, `libvstdlib.dylib`, `libsteam_api.dylib`, `libshaderapidx9.dylib`, `libstdshader_dx9.dylib`, `libfilesystem_stdio.dylib`. Полные имена важны: в архиве у `shaderapidx9` и `stdshader_dx9` есть префикс `lib`.

## 4. Mach‑O и архитектуры

Все 26 образов — тонкий ARM64, subtype ALL, `platform=2` (iPhoneOS), SDK 18.5. `hl2_launcher` — `MH_EXECUTE`, остальные 25 — `MH_DYLIB`. Deployment target — 16.0 для executable и всех библиотек в корне; у SDL2 — 12.0, что совместимо с минимумом приложения 16.0. В приложении к аудиту приведены типы, UUID, install names, rpath, команды загрузки и числа записей инициализации по каждому образу. Использованы разбор Mach‑O на Python 3.13 и LLVM 21.1.8 в WSL.

## 5. Полный граф dylib dependencies

199 команд `LC_LOAD_DYLIB`, одна `LC_LOAD_WEAK_DYLIB` (`CoreHaptics` у SDL2). Всего 55 рёбер ведут к единственному файлу в IPA, 145 — к системным install names. Все 55 внутренних рёбер разрешаются по собственным `LC_RPATH` импортёров; для этого результата не понадобился унаследованный rpath главного образа. Нет циклов во внутреннем графе, повторяющихся `LC_ID_DYLIB`, отсутствующих внутрипакетных библиотек, путей в рабочий каталог runner, `Documents`, старый macOS SDK или Linux. `/usr/lib/dyld` — `LC_LOAD_DYLINKER` executable, не ребро зависимости `.dylib`. Полный граф — в [приложении](./IOS_BUNDLE_DYLIB_INVENTORY.md).

Рекурсивное замыкание `libclient` в IPA:

```text
libclient.dylib
├── @rpath/libvstdlib.dylib
│   └── @rpath/libtier0.dylib
├── @rpath/libtier0.dylib
└── @rpath/libsteam_api.dylib
```

`libclient` имеет ID `@rpath/libclient.dylib`; у клиента и `libvstdlib` `LC_RPATH=@loader_path`. Системные листья замыкания: `libiconv.2.dylib`, `libSystem.B.dylib`, `libc++.1.dylib`, `CoreFoundation`, а также `CoreServices` транзитивно через `libvstdlib` (`vstdlib/wscript:55`). `llvm-nm -m -u` и export trie подтвердили 82 импорта клиента из встроенных библиотек (59 из `tier0`, 13 из `vstdlib`, 10 из `steam_api`) и 54 импорта `vstdlib` из `tier0`: все присутствуют в указанных экспортных таблицах. Те же три встроенных поставщика — прямые зависимости `libengine`, который уже загрузился на устройстве в наблюдавшемся процессе. Системные листья не распакованы в IPA: совместимость конкретного dyld shared cache и системных символов на устройстве статикой архива не проверяется.

## 6. Исследование `GAMEBIN`

Номера строк ниже относятся к upstream pin из раздела 2. `public/filesystem_init.cpp:364–375` (`FileSystem_GetBaseDir`) берёт `VALVE_GAME_PATH` из окружения. `FileSystem_LoadSearchPaths()` (`:542–557`, `:600–631`) читает `SearchPaths` из `gameinfo.txt` и превращает относительные записи в абсолютные через `V_MakeAbsolutePath`; `|gameinfo_path|` выбирает каталог мода. Затем `:718–740` разбивает список path ID по `+`, монтирует их через `FileSystem_AddLoadedSearchPath()` (`:476–535`) и помечает `gamebin` как доступный только по запросу. Лог фиксирует фактический корень `Documents` и проверку `Documents/cstrike/bin`. Оригинальный пользовательский `gameinfo.txt` не входит в IPA: точное написание его строки `GAMEBIN` не установлено, и для объяснения наблюдаемого абсолютного пути оно не требуется.

`filesystem/basefilesystem.cpp:5032–5080`, `CBaseFileSystem::LoadModule()`, при отсутствии path ID использует `EXECUTABLE_PATH`, иначе перебирает пути, прошедшие `FilterByPathID`. Условие `#if !ANDROID || !IOS` на iOS истинно (`ANDROID=0`, `IOS=1`), поэтому этот цикл не исключён. Он строит `%s%s` и на POSIX `%slib%s`, пропуская `GetPackFile()`, и возвращает первый успешно загруженный модуль. При отсутствии результата вызывает `Sys_LoadModule(pFileName)` с исходным относительным именем. Rewrite глобального условия затронул бы другие подсистемы и не исправил бы зафиксированный вызов `dlopen` внутри bundle.

## 7. Цепочка `ClientDLL_Load` → `dlopen`

| Этап | Исходник и поведение |
|---|---|
| Запрос клиента | `engine/cdll_engine_int.cpp:1714–1739`: `LoadModule("client", "GAMEBIN", false)`. Предыдущая проверка `Host_AllowLoadModule("client.dll", ...)` в `engine/host.cpp:4004–4008` возвращает `true` для `APPLE`; это не проверка подписи iOS. |
| Проба `GAMEBIN` | `filesystem/basefilesystem.cpp:5059–5072`: абсолютные имена `Documents/cstrike/bin/client` и `.../libclient`; `tier1/interface.cpp:382–396` здесь делает `stat` после добавления `.dylib`. Оба `Can't find module` относятся к этим пробам; лог печатает исходное имя без расширения. |
| Fallback Source | `basefilesystem.cpp:5077–5078` вызывает `Sys_LoadModule("client")`. Относительная iOS ветка в `tier1/interface.cpp:317–381` выбирает `APP_MOD_LIB` прежде `APP_LIB_PATH`. `foundLibraryWithPrefix()` (`:278–307`) пробует `bin/libclient.dylib`, `bin/client.dylib`, `libclient.dylib`, `client.dylib` относительно переданного каталога. |
| Системный загрузчик | `tier1/interface.cpp:194–218`, `:248–265`: `Sys_LoadLibrary` нормализует расширение и вызывает `dlopen(str, RTLD_NOW)`; `SYS_NOLOAD` не передаётся обычным вызовом клиента. При пустом результате читает `dlerror()`. Патч сборки сохраняет его в `boot_diag.log`; исходный код сообщения `LoadLibrary: pModule: …` расположен **после** первого `Sys_LoadLibrary` в ветке `APP_MOD_LIB`. |

Наблюдённый абсолютный аргумент системы: `…/SourceEngine.app/libclient.dylib` (строка 24 `boot_diag.log`). Здесь заканчивается поиск Source. Затем dyld проверяет образ и его зависимости, разрешает импорты и запускает инициализаторы до возврата из `dlopen`. `@rpath` действует на системные зависимости после выбора клиентского образа и не может переписать `GAMEBIN`.

## 8. Роль `APP_MOD_LIB` и `APP_LIB_PATH`

Переменные действуют в `Sys_LoadModule` для **относительных** имён. Абсолютные кандидаты `GAMEBIN` проходят отдельную ветку, их переменные не перенаправляют. `APP_LIB_PATH` также служит источником `FileSystem_GetExecutableDir` (`public/filesystem_init.cpp:308–312`), из которого регистрируется `EXECUTABLE_PATH` (`:1095–1101`); это отдельный path ID. `VALVE_GAME_PATH` используется для `GetBaseDirectory()` (`launcher/launcher.cpp:294–298`) и предварительной настройки ресурсов. В закреплённом upstream и применённых к этим участкам патчах запись для `APP_MOD_LIB` и `APP_LIB_PATH` найдена в `IOS_LaunchDialog` — поздней подмены не обнаружено.

## 9. `Launchdiag.m`, bundle и сборочная цепочка

`IOS_GetExecDir()` (`launcher_main/ios/Launchdiag.m:73–83`) получает путь через `[[NSBundle mainBundle] bundleURL]`. `IOS_LaunchDialog` (`:121–127`, `:142–146`) устанавливает `APP_LIB_PATH`, `APP_MOD_LIB`, `EXTRAS_VPK_PATH`, `VALVE_GAME_PATH` и переводит CWD в `Documents`. В `Info.plist`: `CFBundleExecutable=hl2_launcher`, `CFBundleIdentifier=com.v0idx9.sourceengine.cstrike`, `CFBundlePackageType=APPL`, `MinimumOSVersion=16.0`, `CSSourceDefaultGame=cstrike`. `EXTRAS_VPK_PATH` — сформированный путь; самого `extras_dir.vpk` в архиве нет.

Device job `cstrike-d3d9metal` вызывает `ci/phase3-ios/build_cstrike_device.sh`; CMake собирает нативные сторонние зависимости через `build-deps.sh`, Make/Cargo (`native-ios`) — `libd3d9metal.a`; игровые модули собирает **waf**. `package-ipa.sh:94–104` передаёт `--build-games="$GAME"` и `--prefix="$APP_DIR"`, затем `waf build` и `waf install`. `game/client/wscript:9–36,75–97` и `game/server/wscript:9–29,68–85` собирают модуль для выбранной игры и на iOS устанавливают в `PREFIX`: дописывание `<game>/bin` исключено условием `not bld.env.IOS`. ZIP подтверждает это расположение. Упаковка нормализует IDs и зависимости (`package-ipa.sh:141–167`, `:198–222`), задаёт plist, подписывает каждый dylib, executable, SDL2 и `.app`, выполняет `codesign --verify --deep --strict`, затем архивирует (`:224–246`). Номера строк здесь — по pin, профиль добавляет собственные условия и метаданные.

Другие модули: `liblauncher` — абсолютный путь в `launcher_main/main.cpp:290–299`; `libengine` и AppSystems — `AddSystems()` → `CAppSystemGroup::LoadModule()` (`launcher/launcher.cpp:736`, `appframework/AppSystemGroup.cpp:40–80,218,528`). `shaderapidx9` — `SetShaderAPI()` → `Sys_LoadModule` (`launcher/launcher.cpp:809–811`, `materialsystem/cmaterialsystem.cpp:589`); `stdshader_dx9` — `LoadShaderDLL` → `IFileSystem::LoadModule`, обычно `EXECUTABLE_PATH` (`materialsystem/shadersystem.cpp:334–354,434–436,494–506`). `server` аналогичен клиенту: `LoadThisDll("server" DLL_EXT_STRING, …)` → `GAMEBIN` (`engine/sys_dll.cpp:1122–1136,1254`); наличие файла подтверждено, его загрузки в этих логах нет. `libd3d9metal.a` линкуется в `shaderapidx9`, отдельной dylib в IPA нет. `sourcevr`, QuickTime/Bink и старые stdshader отсутствуют; наблюдавшийся запуск прошёл их предупреждения и успешно загрузил `libstdshader_dx9.dylib`.

## 10. Интерфейсы клиента

В export trie `libclient` есть публичный `_CreateInterface` (`0x00466BA8`), бинарник содержит нуль-терминированные строки `VClient017` и `VClientDllSharedAppSystems001`. В upstream `public/cdll_int.h:796,809` их объявляет, `game/client/cdll_client_int.cpp:476,749` их регистрирует. `InterfaceReg` и `CreateInterfaceInternal` (`tier1/interface.cpp:46–96`) связывают имя с фабрикой; `Sys_GetFactory` (`:517–539`, `:145–155`) получает `CreateInterface` через `dlsym` из дескриптора образа. Регистрация глобальных объектов и успешный вызов `CHLClient::Init` (`cdll_client_int.cpp:863`) из наличия строк и экспорта не следуют. Согласованность pin и экспортов подтверждена; полный ABI и успешное получение указателей на устройстве — **NOT TESTED**.

## 11. Найденная граница отказа и подпись

`engine.log` подтверждает завершение `PREINITIALIZATION` и `INITIALIZATION` (3.2951 с), затем создание следующей группы и два отрицательных `stat` кандидатов `GAMEBIN` (4.4131 с). `boot_diag.log:24` подтверждает достижение `dlopen` правильно найденного встроенного клиента. Нет `dlopen succeeded`, `dlopen failed` или маркера штатного выхода для этого процесса. Внутри того же вызова возможны отказ dyld/системной проверки, сбой, зависание или остановка во время инициализации. `__TEXT,__init_offsets` клиента: `0x740` байт, 464 записи, первая указывает на `__GLOBAL__sub_I_in_touch.cpp`; это порядок записей в файле, не доказательство срабатывания первой записи и не указание виновника. Замыкание `vstdlib/tier0/steam_api` содержит 8/6/0 собственных записей соответственно.

**Подпись исходной IPA (VERIFIED):** есть `LC_CODE_SIGNATURE` у всех 26 образов, основной CodeDirectory у всех отмечен ad-hoc, хеши страниц совпали. Хеши `Info.plist` и `CodeResources` совпали для `.app` и SDL2, совпали 203 записи `files2/hash2` приложения и 176 у SDL2. XML entitlement `get-task-allow=true` обнаружен у `hl2_launcher`, соответствующие XML/DER записи привязаны специальными слотами CodeDirectory. Наличие слота CMS само по себе не означает профиль Apple. Успешный job подтверждает предварительную строгую проверку `codesign`; распакованный ZIP проверен отдельно. Это данные **до переподписи** и не заменяют проверку подписи, Team ID и entitlements установленного экземпляра. Не установлено, завершился процесс или остался висеть на этом шаге, и какое было решение iOS при загрузке клиента.

## 12. Ответ по гипотезе

**Частично подтверждена как наблюдение об архитектуре и опровергнута как объяснение остановки.** `GAMEBIN` действительно пробует пользовательский путь раньше bundle. Но собственный механизм позволяет найти клиент в `.app` и в исследованном запуске это сделал. Устранять сбой сменой rpath, переносом клиента либо перепривязкой `GAMEBIN` оснований нет. Причина отсутствия возврата **UNKNOWN**; подтверждённая граница — вызов `dlopen(RTLD_NOW)` для `.app/libclient.dylib`, до наблюдаемого `CreateInterface`. Внутренние зависимости и экспорты для них присутствуют. Это не исключает ошибку исполнения или политики установленной сборки.

| Вариант | Вывод |
|---|---|
| A. Корень `.app` | Текущая раскладка согласована с `--prefix`, `APP_MOD_LIB`, `APP_LIB_PATH`, `@loader_path` и подписью job. Сохранить для текущей диагностики. |
| B. `Frameworks` | SDL2 уже использует этот вариант. Перенос модулей потребует согласованно изменить поиск Source, rpath, install names и порядок вложенной подписи. IPA не дала доказательства, что перенос исправит наблюдаемый сбой. |
| C. Адаптировать `GAMEBIN` | Отдельно имеет смысл политика «только bundle» для известных нативных `client/server`, чтобы данные в `Documents` не участвовали в выборе исполняемого модуля. Это изменение приоритета, не исправление наблюдаемого отсутствия возврата. Глобально не менять монтирование `GAME`, `MOD`, VPK и других path ID. |

## 13. Выполненные изменения

Созданы этот отчёт и [приложение с полными таблицами](./IOS_BUNDLE_DYLIB_INVENTORY.md); актуальные ссылки внесены в состояние и handoff. Код загрузчика, renderer, рабочие файлы пользователя и CI не изменялись для аудита. Оснований для исправления загрузчика или новой сборки по результатам статики пока нет. Уже внесённая схема уникальных имён и версий последующих IPA сохраняется.

## 14. Проверки и воспроизведение

- `gh run list … -s success -e workflow_dispatch` и `gh api repos/GeORgick777/cssource-ios/actions/runs/50526090888` — сверка последнего диагностического запуска.
- `zipfile.ZipFile.testzip()` — успешно; ZIP распакован, перечень членов проверен на дубли и выход за корень. SHA‑256 совпал с отчётом runner.
- `llvm-objdump --macho --exports-trie libclient.dylib`, `llvm-nm -m -u libclient.dylib`, `llvm-objdump --macho --chained-fixups libclient.dylib` — экспорт, двухуровневые импорты, 213 записей import table chained fixups. Таблицы load commands и подписи построены чтением структур Mach‑O.
- Нового поведения нет, поэтому тесты разрешения `GAMEBIN` не добавлялись. Для состояния кода до аудита последний полный прогон — 396 тестов без ошибок и пропусков.

## 15. Что не проверено на физическом iPhone

Новый запуск не выполнялся. Статика не показывает последствия переподписи конкретной копии, содержимое dyld cache, состояние процесса во время `dlopen`, PC и стек активного потока, факт регистрации интерфейсов, вызов фабрики, запуск клиента или сервера и первый кадр Source. Использованы только уже предоставленные логи; пользовательские ресурсы не переустанавливались и не копировались.

## 16. Следующий конкретный эксперимент

Следующая диагностическая сборка, когда понадобится продолжение runtime-проверки: сохранить текущий аргумент `dlopen`, добавить различимые маркеры загрузки самого образа и начала/окончания ранней инициализации, сохранить UUID и символы `libclient` для сопоставления адресов. Системное событие dyld/AMFI или символизированный стек позволит отделить проверку подписи/привязку импортов от инициализатора; появление маркера начала без окончания сузит окно до инициализации. До такого результата патч не должен перемещать библиотеки или отключать конструкторы. Если отдельно принимается политика bundle-only, покрыть `client`, `server`, вызов без `GAMEBIN`, отсутствующий bundle-файл и сохранение ресурсных путей тестами, затем повторить проверку упаковки.
