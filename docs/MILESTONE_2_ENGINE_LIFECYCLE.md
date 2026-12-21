# Milestone 2: Engine lifecycle --- аудит и статус

Дата: 2026-12-19. Срез: remote commit `b502f7522c7a…` («Record Simulator run
50378640944 and the Milestone 2 audit»). На нём выполнены push-run'ы Audit
`50407561861`, renderer `50407561899` и Phase 3 `50407562004` (все success,
2026-12-18 23:07–23:23 UTC) и dispatch `50409997806` (`simulator=true`,
2026-12-18 23:24:39 -- 2026-12-19 00:03:38 UTC, success): job `simulator-runtime`
(`155540578217`) сделал оба старта схемы M2-G1/G2, каждый gate --- PASSED по
критериям commit'а `b502f752…`. Этот документ публикуется следующим
overlay-коммитом поверх `b502f752…`.

Дополнение (срез закрытия M2): remote commit
`b10aa71e0b0dfa30e752fe43709a3887401fb46547d0b9c8dc67c7449ade9b93`. На нём
push-run'ы Audit `50431097653`, unit tests `50431097690`, renderer `50431097648`
и Phase 3 `50431097660` (все success) и dispatch `50433050222`
(`simulator=true`, 2026-12-19 02:40:43 -- 03:16:18 UTC, success): job
`simulator-runtime` (`155616772934`) сделал оба старта, и оба gate --- PASSED
уже по критериям commit'а `b10aa71e…`, со стадией `order` (раздел 7.3).

Статус M2: **PARTIAL** --- M2-G3/G4 BLOCKED без игровых данных пользователя,
M2-G5 BLOCKED без signing/provisioning; главный цикл, повторный запуск и
pause/resume --- NOT TESTED. Проверено в Simulator run `50409997806`:

- content-free старт (без `gameinfo.txt`): процесс доходит до `LauncherMain()`,
  грузит граф AppSystem, внешняя группа проходит все семь стадий, внутренняя
  --- четыре, до отказа `PreInit()`; процесс завершается сам
  (`steamApplication.Run() returned -1`, `LauncherMain() returned 0`), crash
  report'ов нет;
- lifecycle-старт (собственный `gameinfo.txt`): внутренняя группа проходит
  `PreInit()` и `InitSystems()` (`Init()` всех систем), `ModInit()` создаёт
  игровое окно, `materials->SetMode()` возвращает `true` --- устройство ToGLES
  создано (доказательство --- раздел 7.2); движок завершает процесс через
  `Error()` на первом требовании Valve-контента (`Can't find background image
  …`), crash report'ов нет.

Сделано после прогона `50409997806` и проверено в GitHub Actions на commit'е
`b10aa71e…`: стадия `order` Simulator gate (полная последовательность стадий и
событий консоли; ожидания привязаны к исходникам pin'а) --- VERIFIED dispatch
`50433050222`, оба профиля; gate двух сессий Phase 3 --- VERIFIED run
`50431097660`; unit-тесты в CI --- VERIFIED run `50431097690` (282 теста на том
commit'е). Освобождение после `Main()`, повторный запуск внутри процесса и
pause/resume подтверждены чтением исходников pinned upstream
(`efda7d36c57215bcb0f1e676341e77c448b91a90`), а не выполнением.
Роль: живой отчёт; словарь статусов --- `docs/REPORT_FORMAT.md`.

## 1. Критерии и статус

| Критерий | Статус | Основание |
|---|---|---|
| C++ runtime линкуется | **VERIFIED** | все модули движка слинкованы без ошибок в run `50276074837` (`hl2`, 2207/2207 задач waf) и `50280717009` (`cstrike`, 2275/2275); 29 Mach-O в IPA; IPA собран для device и Simulator |
| Реальный главный цикл, не заглушка | **NOT TESTED** | код цикла входит в IPA (`hl2_launcher`, `liblauncher.dylib`, `libengine.dylib`); в Simulator run `50409997806` (dispatch на `b502f752…`) lifecycle-старт прошёл `LauncherMain()` → `steamApplication.Run()` → `OnStartup()` обеих групп до `INITIALIZATION complete` → `Main()` → `CEngineAPI::Run()` → `RunListenServer()` → `ModInit()` и остановлен `Error()` в `SetupStartupGraphic()`; `CModAppSystemGroup::Run()` (нужны client/server DLL игры) и `CEngineAPI::MainLoop()` не выполнялись |
| Порядок инициализации и освобождения | **PARTIAL** | порядок upstream не патчится (диагностические `Msg()` вызовов не меняют); для группы из двух AppSystem (`EngineHost`) VERIFIED в Simulator run `48989373764`; для графа движка VERIFIED в Simulator run `50409997806` по `engine.log` обоих стартов: content-free --- семь стадий внешней группы, `CREATION` → `CONNECTION` → `CONNECTION complete` → `PREINITIALIZATION` внутренней и один `SHUTDOWN` внешней; lifecycle --- семь и семь стадий, без `SHUTDOWN`; `InitSystems()` выполнен (`INITIALIZATION complete`). Полный порядок в консоли (стадии, `filesystem BaseDir:`, игровое окно, `Error()`) --- VERIFIED стадией `order` gate'а: dispatch `50433050222`, оба профиля; освобождение после `Main()` --- NOT TESTED (нужны игровые библиотеки) |
| Ошибки частичной инициализации | **PARTIAL** | разбор в разделе 4; оба пути наблюдены в Simulator run `50409997806`: нефатальный (content-free: процесс завершился сам, `LauncherMain() returned 0 after steamApplication.Run() returned -1`) и фатальный через `Error()` обработчика launcher'а (lifecycle: `Error() ends the process: Can't find background image …`; message box старт не держит); crash report'ов нет в обоих стартах. NOT TESTED: путь `Sys_Error()` движка (`_exit( 100 )`), освобождение после `Main()` |
| Повторный запуск | **NOT TESTED** | разбор в разделе 5; на уровне процесса VERIFIED только для Phase 3 host (две сессии в одном Simulator: runs `48989373764` и `50407562004`) |
| pause/resume | **NOT TESTED** | разбор в разделе 6 |
| Regression-тесты | **VERIFIED** | 282 теста `ci/phase3-ios` проходят локально на Windows и на Linux (WSL), 0 skipped; в CI --- Linux-job `.github/workflows/ios-phase3-unit-tests.yml`. В GitHub Actions VERIFIED run `50431097690` (push на `b10aa71e…`): job `unit-tests` success, 282 теста того дерева; текущее число тестов --- в `README.md` |
| CI без ложноположительных результатов | **PARTIAL** | Simulator gate судит по маркерам pinned кода и патчей, а не по коду завершения; этап `exit` обоих профилей VERIFIED в run `50409997806`; Phase 3 gate требует две упорядоченные сессии по 11 маркеров и стадия `order` Simulator gate требует полную цепочку консоли. Выполнено: run `50431097660` (Phase 3 gate, 16 шагов success) и dispatch `50433050222` (стадия `order`, оба профиля). Остаток: `console_exit_status=0` в обоих стартах --- статус `simctl`, код завершения процесса нигде не зафиксирован |

## 2. Реальный lifecycle pinned upstream (VERIFIED по исходникам)

### 2.1 Точка входа

`launcher_main/main.cpp:253–373`. На iOS `main()` переименован в `SDL_main`
(`SDL_main.h`). Stub вызывает `IOS_LaunchDialog()`, берёт аргументы через
`IOS_GetArgs()`, грузит `<каталог исполняемого файла>/liblauncher.dylib` по
абсолютному пути, находит `LauncherMain` и делает `return launchermain(argc,
argv)`. С commit `7a7a48ee…` на iOS stub не делает `execve`.

### 2.2 Цикл launcher'а

`LauncherMain()`, `launcher/launcher.cpp:1543–1567`:

```text
while ( bRestart )
    bRestart = false
    CSourceAppSystemGroup sourceSystems            // новый стек на каждую итерацию
    CSteamApplication steamApplication( &sourceSystems )
    nRetval = steamApplication.Run()
    если стадия ошибки INITIALIZATION: bRestart = ( nRetval == INIT_RESTART )
    иначе если nRetval == RUN_RESTART:   bRestart = true
```

То есть повторный запуск внутри процесса в upstream есть, и это единственная
его форма: следующая итерация цикла строит группы заново, все модули
предыдущей итерации к этому моменту выгружены.

### 2.3 Две группы AppSystem

`CSteamApplication` (`appframework/posixapp.cpp:95–181`) --- внешняя группа: в
`Create()` (`:105–126`) подключает vstdlib (`VStdLib_GetICVarFactory`) и
filesystem, в `Main()` (`:154–159`) передаёт filesystem внутренней группе и
вызывает её `Run()`, в `Shutdown()` (`:177–181`) сначала останавливает
внутреннюю группу, затем себя.

`CSourceAppSystemGroup` (`launcher/launcher.cpp:652–930`) --- внутренняя группа,
с ней работает `CEngineAPI`:

- `Create()` (`:692–818`): `CSDLMgr`, затем `AddSystems()` в порядке
  engine (CVAR_QUERY), inputsystem, materialsystem, datacache ×3, studiorender,
  vphysics, video_services, vguimatsurface, vgui2, engine
  (VENGINE_LAUNCHER_API); filesystem для QueuedLoader; последним ---
  `pMaterialSystem->SetShaderAPI( "shaderapidx9" DLL_EXT_STRING )` (`:810`);
- `PreInit()` (`:820–901`): `DebugLogger`, `ConnectTier1/2/3Libraries`,
  `ConVar_Register`, `FileSystem_SetupSteamEnvironment`,
  `FileSystem_MountContent` (первое требование `gameinfo.txt`), search path
  `platform`, `g_pEngineAPI->SetStartupInfo( info )`;
- `Main()` (`:903–906`): `return g_pEngineAPI->Run();`
- `PostShutdown()` (`:908–919`): `g_LogFiles.Shutdown()`,
  `reslistgenerator->Shutdown()`, `DisconnectTier3/2Libraries`,
  `ConVar_Unregister`, `DisconnectTier1Libraries` --- в порядке, обратном
  `PreInit()`;
- `Destroy()` (`:921–930`): обнуляет `g_pEngineAPI`, `g_pMaterialSystem`.

### 2.4 Стадии `CAppSystemGroup`

`appframework/AppSystemGroup.cpp`, перечисление стадий --- в
`public/appframework/IAppSystemGroup.h:94–106`.

`Run()` (`:368–389`): `OnStartup()`; если стадия ошибки не `NONE` --- возврат
**без** `OnShutdown()`; иначе `Main()` и `OnShutdown()`.

`OnStartup()` (`:410–447`), четыре стадии по порядку:

| Стадия | Вызов | Порядок для систем | При отказе |
|---|---|---|---|
| CREATION | `Create()` | --- | `m_nErrorStage = CREATION`, возврат −1 |
| CONNECTION | `ConnectSystems()` (`:278–291`) | по порядку добавления | `ReportStartupFailure( CONNECTION, i )`, `false` |
| PREINITIALIZATION | `PreInit()` | --- | возврат −1 |
| INITIALIZATION | `InitSystems()` (`:306–318`) | по порядку, до первого `Init() != INIT_OK` | `ReportStartupFailure( INITIALIZATION, i )`, возврат кода |

`ReportStartupFailure()` (`:166–186`) только пишет
`Warning( "System (%s) failed during stage %s\n" )` с именем интерфейса.

`OnShutdown()` (`:449–492`) --- освобождение по стадии ошибки:

| Стадия ошибки | Что выполняется |
|---|---|
| NONE | `ShutdownSystems()` (обратный порядок, `:320–327`), `PostShutdown()`, `DisconnectSystems()` (обратный порядок, `:293–300`), `RemoveAllSystems()`, `UnloadAllModules()` (обратный порядок загрузки, `:105–121`), `Destroy()` |
| PREINITIALIZATION, INITIALIZATION | `DisconnectSystems()`, `RemoveAllSystems()`, `UnloadAllModules()`, `Destroy()`; `Shutdown()` не вызывается ни у одной системы |
| CREATION, CONNECTION | `RemoveAllSystems()`, `UnloadAllModules()`, `Destroy()` |

У класса нет деструктора (конструктор `:29–32` единственный): при отказе внутри
`Run()` ничего не освобождается, загруженные dylib остаются в процессе. Upstream
полагается на то, что процесс вслед за этим завершится.

### 2.5 Внутри `CEngineAPI::Run()`

`engine/sys_dll2.cpp`:

```text
CEngineAPI::Run()                             :1877  → RunListenServer() на POSIX
  RunListenServer()                           :1800
    ModInit( mod, game )                      :1708  … videomode->CreateGameWindow() :1739
    CModAppSystemGroup::Run()
      Create()                                :1960  ClientDLL_Load(), ServerDLL_Load()
      Main()                                  :2078  eng->Load() → MainLoop() → eng->Unload()
      результат MainLoop() == true            :2111  → RUN_RESTART
    ModShutdown()                             :1747
    OnShutdown()                              :1678  videomode->Shutdown(), game->Shutdown(), materials->ModShutdown()
```

Главный цикл --- `CEngineAPI::MainLoop()` (`:1500–1550`): `while ( true )` {
если `eng->GetQuitting() != QUIT_NOTQUITTING` --- выход; `PumpMessages()` (`:1320`,
на USE_SDL --- `g_pLauncherMgr->PumpWindowsMessageLoop()` `:1333`);
`eng->Frame()` }.

`CEngine::Frame()` (`engine/sys_engine.cpp:290–469`) держит состояние
`m_nDLLState` из `IEngine::EngineState_t` (`engine/iengine.h:31–38`):
`DLL_INACTIVE`, `DLL_ACTIVE`, `DLL_CLOSE`, `DLL_RESTART`, `DLL_PAUSED`. В
состоянии `DLL_ACTIVE`/`DLL_CLOSE`/`DLL_RESTART` вызывается `HostState_Frame()`;
при переходе в `DLL_CLOSE` --- `SetQuitting( QUIT_TODESKTOP )`, в `DLL_RESTART` ---
`SetQuitting( QUIT_RESTART )` (`:437–451`).

## 3. Что реализовано в репозитории

| Код | Что это | Статус |
|---|---|---|
| `ci/phase3-ios/EngineHost.cpp` (148 строк) + `ios/CSSourceIOS/AppDelegate.mm` | `CEngineAppSystemGroup : CAppSystemGroup` из двух AppSystem (vstdlib, filesystem); `CSSEngineHostStart/Stop/LastError`; `Main()` возвращает 0 | Это bootstrap-граница Phase 3, не главный цикл движка. VERIFIED в Simulator: run `48989373764`, две сессии, маркеры от `IOS_HOST_STARTED` до `SOURCE_SHUTDOWN_COMPLETE` |
| `ci/phase3-ios/engine_core_bootstrap_probe.cpp` | то же без UIKit, `main()` для Simulator-прогона macOS | VERIFIED (линковка и прогон, run `48989373764`) |
| `ci/phase3-ios/apply_phase3_patches.py` | диагностические `Msg()`/`os_log` в переходы стадий `CAppSystemGroup` (применяется в обеих job renderer workflow; те же маркеры `[cssource] AppSystem stage=` видны в консоли run `50378640944` и в `engine.log` обоих стартов run `50409997806` --- 12 и 14 строк) | порядок вызовов не меняет |
| `hl2_launcher` + dylib движка (renderer workflow; 29 Mach-O в IPA вместе с `SDL2` и двумя ANGLE frameworks) | настоящий цикл из раздела 2 | собран (M1B-B VERIFIED); выполнялся в Simulator: run `50378640944` --- до `PreInit()` внутренней группы, процесс завершён скриптом; run `50409997806` --- оба старта до конца: content-free до `PreInit()` с завершением процессом, lifecycle через `InitSystems()` и `ModInit()` до `Error()` в `SetupStartupGraphic()`; `CEngineAPI::MainLoop()` не выполнялся |
| `Bridge/EngineBridge.h/.mm`, `@interface EngineBridge` | целевой интерфейс из [описания архитектуры](ARCHITECTURE.md) | не реализован; файлов в репозитории нет |

`EngineHost` не заменяет цикл движка и не должен им считаться: `Main()` там
пустой, `eng->Frame()` не вызывается.

## 4. Ошибки частичной инициализации

Upstream различает два пути отказа, и только один из них завершает процесс.

**Фатальный путь.** `Error()` (`tier0/dbg.cpp:657–663`) --- это сообщение
`SPEW_ERROR` через установленный spew-обработчик, и оба обработчика процесс
завершают. Обработчик движка `Sys_SpewFunc` (`engine/sys_dll.cpp:859–943`, ставится
в `Sys_Init`, `:1023`) направляет ошибку в `Sys_Error()` (`:930–933`), а
`Sys_Error_Internal()` (`:378–486`) пишет в лог, вызывает `videomode->Shutdown()`,
показывает message box (пока нет `-nomessagebox`) и делает `_exit( 100 )` (`:484`).
Пока обработчик движка не установлен, действует обработчик launcher'а
(`launcher/launcher.cpp:192–230`): message box «Error!» и `_exit( 1 )` (`:229`).
Освобождения нет --- процесс завершается. Для iOS это корректное поведение:
полузапущенного движка не остаётся. Message box на этом пути не должен держать
процесс: lifecycle-старт передаёт `-nomessagebox` (ветка message box в
`Sys_Error_Internal()` пропускается), а `patch_ios_unattended.py` при заданном
`IOS_AUTOSTART_ARGS` возвращает управление и из `UIKit_ShowMessageBox()`
vendored SDL 2.0.17, так что `SDL_ShowSimpleMessageBox()` не крутит главный
поток в alert'е. Второй механизм (пропуск message box внутри SDL) **VERIFIED в
Simulator** run `50409997806`: lifecycle-старт с `-nomessagebox -nominidumps
-profile` дошёл до `Error()` на пути launcher'а --- gate читает `Error() ends
the process: Can't find background image
'materials/console/background01_widescreen.vtf'` --- и процесс завершился сам
(`wait ended after 15s: the process ended`, crash report'ов нет). Первый
(ветка `-nomessagebox` в `Sys_Error_Internal()`) NOT TESTED: в этих стартах
`Error()` попадал в обработчик launcher'а (маркер `Error() ends the process`
печатает только он), обработчик движка не достигнут. Обработчик launcher'а
(`LauncherDefaultSpewFunc`, `launcher.cpp:224–229`) `-nomessagebox` не
проверяет: для `SPEW_ERROR` он идёт в `SDL_ShowSimpleMessageBox()` напрямую и
завершает процесс лишь после возврата из него, поэтому на пути launcher'а
процесс держит только пропуск message box внутри SDL.

Отсутствие client DLL игры --- тоже фатальный путь:
`CModAppSystemGroup::Create()` (`engine/sys_dll2.cpp:1960–1967`) вызывает
`ClientDLL_Load()` (`engine/cdll_engine_int.cpp:1714–1771`), а он при незагрузившейся
библиотеке делает `Sys_Error( "Could not load library client. …" )` (`:1763`).

**Нефатальный путь.** Когда `Create()`, `ConnectSystems()`, `PreInit()` или
`InitSystems()` возвращают отказ без вызова `Error()` (например, `AddSystems()`
не создал один из интерфейсов --- `Warning( "Unable to load interface %s from
%s\n" )`, `AppSystemGroup.cpp:214–229`, и `CSourceAppSystemGroup::Create()`
возвращает `false`, `launcher.cpp:737–741`; `CEngineAPI::Connect()` не нашёл
обязательные интерфейсы, `sys_dll2.cpp:1026–1030`),
`CAppSystemGroup::Run()` возвращает −1 без `OnShutdown()` (раздел 2.4),
`LauncherMain()` выходит из цикла, `launchermain()` возвращает код в `SDL_main`.
Без exit-патча процесс дальше **не завершается**: `SDLUIKitDelegate
postFinishLaunch` (`thirdparty/SDL-src/src/video/uikit/SDL_uikitappdelegate.m:341–361`)
вызывает `SDL_main` и не делает `exit` (вызов закомментирован): живой процесс с
загруженными dylib, без окна движка и без возможности запуститься снова. Это был
разрыв M2 (на desktop launcher после отказа завершает процесс, на iOS с SDL
2.0.17 свойство потеряно); после штатного выхода из цикла (`quit`) происходило
то же: `LauncherMain()` вернулся, процесс жив. С exit-патчем процесс завершает
stub (ниже, «Решение»).

Первый конкретный случай --- старт без `gameinfo.txt` (наблюдён в Simulator:
run `50378640944` без exit-патча, run `50409997806` с ним).
`CSteamApplication::Create()` (`appframework/posixapp.cpp:107`) ставит
`FileSystem_SetErrorMode( FS_ERRORMODE_NONE )` до `PreInit()`, поэтому
`SetupFileSystemError()` (`public/filesystem_init.cpp:406–428`) ограничивается
`Warning()` и возвратом кода; `PreInit()` внутренней группы возвращает `false`
(`launcher.cpp:852–853`), и путь идёт по нефатальной ветке. Отсутствие client
DLL --- не такой случай: там `Sys_Error()`. В консоли прогона: `Setup file
'gameinfo.txt' doesn't exist in subdirectory 'hl2'.`, `Check your -game
parameter or VCONFIG setting.`, затем `[cssource] AppSystem stage=SHUTDOWN`;
`Error()` не вызван. Через 60 секунд после последнего вывода процесс был жив
(`wait ended after 160s`) и завершён скриптом (`the process was still running:
terminating it`); `console_exit_status=0` --- статус `simctl` после terminate, а
не код движка. По коду (`AppSystemGroup.cpp:374–376`) `steamApplication.Run()`
возвращает −1, а `LauncherMain()` выходит из цикла и завершается безусловным
`return 0;` (`launcher.cpp:1655`): код завершения 0 не отличает неудачный старт
от штатного выхода. В run `50378640944` значение `nRetval` в сохранённом job log
не приводилось (gate печатал только счётчик маркеров); в run `50409997806` этап
`exit` gate его называет: `steamApplication.Run() returned -1`, `LauncherMain()
returned 0`.

Освобождение на этом пути (VERIFIED по коду, согласуется с прогоном):
внутренняя группа выходит из `Run()` с −1 и **без** `OnShutdown()`, то есть
`PostShutdown()` систем внутренней группы (`g_LogFiles.Shutdown()`,
`DisconnectTier3/2/1Libraries`, `ConVar_Unregister`) не выполняется. Маркер
`SHUTDOWN` печатает внешняя группа --- `CSteamApplication` после возврата из
`Main()` (`AppSystemGroup.cpp:380–383`); её стадия ошибки `NONE`, и её
`OnShutdown()` проходит весь путь до `Destroy()` (`SOURCE_SHUTDOWN_COMPLETE`).

Решение --- `ci/phase3-ios/patch_ios_exit_after_launcher.py`: stub на iOS после
возврата `launchermain()` пишет в `boot_diag.log` строку
`launchermain() returned <код> -- ending the process` и вызывает `exit( <код> )`.
Это восстанавливает семантику upstream («движок остановился --- процесс
завершился») и делает повторный запуск на уровне процесса честным; тем же способом
процесс завершает кнопка «Exit» самого порта (`Launchdiag.m:210–214`). Патч применяют
оба iOS-build renderer workflow. Статус: 19 regression-тестов
(`test_ios_exit_after_launcher.py`); **VERIFIED в Simulator** run `50409997806`
(content-free-старт): gate прочитал `the process ended by itself:
LauncherMain() returned 0 after steamApplication.Run() returned -1`, в `run.txt`
--- `the process had ended before simctl terminate`, crash report'ов нет.
`exit()` после возврата `launchermain()` не завис: процесс завершился, не дойдя
до `simctl terminate`. Код 0 --- тот, что возвращает `LauncherMain()`
(безусловный `return 0`), а не признак успешного старта: gate судит по маркерам.

Фатальные пути по умолчанию не оставляют текста: `Sys_Error()` пишет в stderr
только при `developer != 0`, затем показывает message box (пока нет
`-nomessagebox`) и делает `_exit( 100 )`; `Sys_Exit()` делает `_exit( 100 )`;
`Error()` launcher'а печатает текст в stderr и завершает процесс `_exit( 1 )`
после message box. Поэтому `ci/phase3-ios/patch_ios_fatal_error_markers.py`
(общий для device и Simulator, ставится сразу после exit-патча; по редактируемым
файлам не пересекается ни с одним патчем последовательности) добавляет в
`engine/sys_dll.cpp` под `#if defined( IOS )` хелпер
`IOS_BootDiagFatal( const char *kind, const char *text )` и его вызов после
`bReentry = true;` в `Sys_Error_Internal()`, а в `launcher/launcher.cpp` ---
`BOOTDIAG2( "Error() ends the process: %s", pMsg )` в
`LauncherDefaultSpewFunc()`. Маркеры `boot_diag.log`: `Sys_Error: `, `Sys_Exit: `,
`Error() ends the process: `. 20 regression-тестов
(`test_ios_fatal_error_markers.py`). Маркер `Error() ends the process: `
**VERIFIED в Simulator** run `50409997806` (lifecycle-старт): `Error() ends the
process: Can't find background image
'materials/console/background01_widescreen.vtf'`; маркеры `Sys_Error: ` и
`Sys_Exit: ` --- NOT TESTED (обработчик движка в этих стартах не достигнут).

## 5. Повторный запуск

В архитектуре есть два механизма, оба не проверены на iOS.

**Внутри процесса --- цикл `LauncherMain()` (раздел 2.2).** Запускается
консольной командой `_restart` (`engine/host_cmd.cpp:302–315` →
`HostState_Restart()`, `host_state.cpp:233–236` → `HS_RESTART` →
`State_Restart()` `:593–600`: штатный shutdown плюс
`eng->SetNextState( DLL_RESTART )`), а также `playrecapvid`
(`engine/cl_main.cpp:2353–2359`) и генератор reslist'ов
(`engine/MapReslistGenerator.cpp:592`). Вторая форма --- `INIT_RESTART` из
`CEngineAPI::HandleSetModeError()` (`sys_dll2.cpp:1768–1794`): после отказа
видеорежима и согласия пользователя в message box команда `-autoconfig`
добавляется к командной строке, и цикл launcher'а повторяет инициализацию.

**На уровне процесса.** iOS завершает процесс и запускает приложение заново;
движок об этом не знает. Для Phase 3 host это VERIFIED: в run `48989373764`
приложение установлено, запущено, остановлено и запущено повторно, обе сессии
дали полный набор маркеров; то же в run `50407562004` (push на `b502f752…`;
строки обеих сессий --- fixture `ci/phase3-ios/fixtures/phase3-simulator/session-1.txt`
и `session-2.txt`, по 11 маркеров).

**Повторный вызов `LauncherMain()` в том же процессе** (так работал бы
`EngineBridge` `startWithGameDataPath:` после `stop`) --- это не путь upstream:
в цикле launcher'а каждая итерация подготавливается кодом до и после `Run()`
(например, `LauncherMain` снимает параметры командной строки `-w`, `-h`,
`-width` … после итерации, `launcher.cpp:1569–1584`). Работа статического
состояния движка при повторном входе --- UNKNOWN; заявлять такую возможность
нельзя, пока она не проверена прогоном.

Вывод для M2: повторный запуск подтверждается двумя способами --- цикл
launcher'а (команда `_restart`) и перезапуск процесса. `EngineBridge` не должен
предлагать третий способ (`LauncherMain()` дважды), пока тот не проверен.

## 6. pause / resume

В Source 1 нет API приостановки движка. То, что есть, --- реакция на потерю и
возврат фокуса, и SDL доставляет UIKit lifecycle в эту же точку.

Цепочка (VERIFIED по исходникам):

```text
UIApplicationDelegate SDLUIKitDelegate          SDL_uikitappdelegate.m:464–482
  applicationWillResignActive:  → SDL_OnApplicationWillResignActive()
                                  SDL_video.c:4354–4363
                                    SDL_WINDOWEVENT_FOCUS_LOST, SDL_WINDOWEVENT_MINIMIZED,
                                    SDL_APP_WILLENTERBACKGROUND
  applicationDidBecomeActive:   → SDL_OnApplicationDidBecomeActive()
                                  SDL_video.c:4376–4384
                                    SDL_APP_DIDENTERFOREGROUND,
                                    SDL_WINDOWEVENT_FOCUS_GAINED, SDL_WINDOWEVENT_RESTORED
```

Эти callback'и приходят только когда крутится main run loop, а он крутится
внутри кадра движка: `CEngineAPI::PumpMessages()` →
`CSDLMgr::PumpWindowsMessageLoop()` (`appframework/sdlmgr.cpp:1990`) →
`SDL_PollEvent` → `UIKit_PumpEvents` (`SDL_uikitevents.m:49–78`):
`CFRunLoopRunInMode( kCFRunLoopDefaultMode, 0.000002, … )`, пока источник
main run loop не перестанет отвечать. Отсюда следствие: пока движок качает
события, UIKit lifecycle до него доходит.

Что делает движок с этими событиями (`sdlmgr.cpp:2140–2188`):

- `SDL_WINDOWEVENT_FOCUS_LOST` (`:2165–2174`) → `CocoaEvent_AppActivate( 0 )` →
  `CInputSystem` (`inputsystem/inputsystem.cpp:842–859`) → `IE_AppActivated` →
  `CGame::AppActivate( false )` (`engine/sys_mainwind.cpp:266–341`):
  `videomode->ReleaseVideo()`, `ClearIOStates()`,
  `g_ClientDLL->IN_DeactivateMouse()`, `SetActiveApp( false )`;
- `SDL_WINDOWEVENT_FOCUS_GAINED` (`:2154–2164`) → то же с `true`:
  `videomode->RestoreVideo()`, `ClearIOStates()`,
  `UpdateMaterialSystemConfig()`;
- пока приложение не активно, `CEngine::Frame()` (`sys_engine.cpp:294–301`)
  спит `engine_no_focus_sleep` миллисекунд между кадрами (default 50, `:54`);
- `SDL_APP_*` и `SDL_WINDOWEVENT_MINIMIZED`/`RESTORED` попадают в
  `default: break;` (`:2236–2237`) --- движок их не обрабатывает.

`IEngine::DLL_PAUSED` и `CEngineAPI::ActivateSimulation()` (`sys_dll2.cpp:1265–1294`)
к этому отношения не имеют: это состояние режима редактора
(`CEngine::Load()`: `InEditMode() ? DLL_PAUSED : DLL_ACTIVE`,
`sys_engine.cpp:216`).

Вывод для M2: pause/resume, соответствующий архитектуре, --- это цепочка
«потеря фокуса → сброс ввода, освобождение видео, сон кадров → возврат фокуса
→ восстановление». Чего в ней не проверено (UNKNOWN): что `ReleaseVideo()` и
`RestoreVideo()` делают с EGL context и ANGLE framebuffer на iOS; что увидит
движок после приостановки процесса системой (скачок `m_flFrameTime`); доходят ли
UIKit callback'и до `SDL_PollEvent` в реальном запуске. Вводить собственное
состояние «пауза движка» не требуется и не планируется.

Модель Phase 3 host --- `applicationWillResignActive:` вызывает
`CSSEngineHostStop()` (`ios/CSSourceIOS/AppDelegate.mm:47–52`) --- для движка
непригодна: она уничтожает состояние при любой потере активности (шторка
управления, входящий звонок). Для приложения движка lifecycle идёт через SDL,
как в разделе выше.

## 7. Что blocking и что проверяемо в CI

Главный цикл требует игровые библиотеки: `CModAppSystemGroup::Create()`
(`sys_dll2.cpp:1960–1970`) грузит client и server DLL игры до входа в `Main()`, а
`eng->Load()` внутри `Main()` (`sys_engine.cpp:210–230`) вызывает `Sys_InitGame()`
--- инициализацию хоста. Игровых библиотек в репозитории нет и быть не должно
(игровые данные отдельно от кода; см. [руководство по сборке](IOS_BUILD.md)). Поэтому M2 делится на то, что
проверяется в CI без игрового контента, и то, что требует данных пользователя.

| Gate | Что подтверждает | Где | Статус |
|---|---|---|---|
| M2-G0 | процесс доходит до `LauncherMain()`; `Create()` грузит граф AppSystem, `SetShaderAPI` выполняется | Simulator, без контента | **VERIFIED** --- run `50378640944` (dispatch на `93891c6b…`): gate PASSED, `boot 20/20`, `angle 34/34`; повторён в обоих стартах run `50409997806` (dispatch на `b502f752…`): `boot 20/20`, `angle 34/34`, и с exit-патчем процесс больше не остаётся живым |
| M2-G1 | `PreInit()` проходит с собственным минимальным `gameinfo.txt` (только search paths, без Valve-контента); `InitSystems()` выполняет `Init()` всех систем по порядку; `ModInit()` создаёт окно | Simulator, без Valve-контента | **VERIFIED в Simulator** run `50409997806`, lifecycle-старт: `gameinfo PASS  filesystem BaseDir: …/Documents` (fixture `ci/phase3-ios/fixtures/hl2/gameinfo.txt` --- авторский файл проекта, 816 байт, без AppID и игровых данных; аргументы `-gl_dump_strings -nomessagebox -nominidumps -profile`), в `engine.log` --- `INITIALIZATION complete` внутренней группы, в консоли --- `DIAG: CSDLMgr::CreateGameWindow(0x0) entered` и `IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603`; `game->CreateGameWindow()` и `materials->SetMode()` вернули `true` (доказательство по коду pin'а --- раздел 7.2). Gate судил по критериям commit'а `b502f752…` (без стадии `order`); полный порядок стадий и событий в консоли --- VERIFIED стадией `order` gate'а в dispatch `50433050222` (commit `b10aa71e…`, job `155616772934`): в lifecycle-старте 17 событий и строка устройства |
| M2-G2 | отказ без `Error()` завершает процесс кодом `LauncherMain()`; отказ с `Error()` завершает процесс; crash report отсутствует в обоих случаях; стадии освобождения `OnShutdown()` идут в ожидаемом порядке | Simulator | **PARTIAL --- VERIFIED в Simulator** run `50409997806`: content-free --- `exit PASS the process ended by itself: LauncherMain() returned 0 after steamApplication.Run() returned -1`, fatal-маркеров нет; lifecycle --- `exit PASS the process ended by itself: Error() ends the process: Can't find background image '…'`; crash report'ов нет в обоих стартах (`stability PASS`). NOT TESTED: путь `Sys_Error()` движка (`_exit( 100 )`; в обоих стартах `Error()` обрабатывает launcher) и освобождение после `Main()` (нужны игровые библиотеки): внутренняя группа в `OnShutdown()` не входила ни в одном старте --- в content-free один `SHUTDOWN` внешней группы, в lifecycle ни одного |
| M2-G3 | `MainLoop()` крутится; `_restart` проходит полный цикл освобождения и повторной инициализации в том же процессе (два входа в `Create()`); повторный запуск процесса даёт вторую полную сессию | Simulator + игровые библиотеки | BLOCKED: нужны игровые данные пользователя; в CI их нет |
| M2-G4 | потеря фокуса и возврат: `CGame::AppActivate( false )` / `( true )` в логе, кадры остановились и возобновились, EGL context жив после возврата | Simulator | NOT STARTED, зависит от M2-G3 |
| M2-G5 | то же на физическом iPhone | device | BLOCKED: signing/provisioning недоступны |

M2-G1 и M2-G2 --- это же вход M3 («Source Renderer init»): `ModInit()` создаёт
окно, `materials->SetMode` --- устройство ToGLES с его `GLMContext`. В run
`50409997806` этот вход пройден до созданного устройства (`materials->SetMode()`
вернул `true`, раздел 7.2), дальше старт остановлен первым требованием
Valve-контента. Первый кадр Source (M3) зависит от M2-G3 так же, как и цикл
кадров.

### 7.1. Где открывается `gameinfo.txt` и что за ним (VERIFIED по коду pin'а)

- Рабочий каталог процесса --- `Documents`: `IOS_LaunchDialog()` делает
  `changeCurrentDirectoryPath:` с `IOS_GetDocsDir()` (`launcher_main/ios/Launchdiag.m:146`),
  и unattended-блок `patch_ios_unattended.py` делает то же до своего `return`.
  `LauncherMain()` его не меняет: вне `WIN32` `GetExecutableName()` возвращает
  `false` (`launcher/launcher.cpp:277–288`), `GetBaseDirectory()` пуст, и
  `_chdir( GetBaseDirectory() )` (`:1539`) ничего не меняет.
- `VALVE_GAME_PATH` --- тот же `Documents` (`setenv`, `Launchdiag.m:127`); в
  `GetBaseDirectory()` его читает только ветка `ANDROID`.
- Мод --- `DetermineDefaultMod()`, то есть `hl2` (`-game` не передаётся).
  `PreInit()` задаёт `steamInfo.m_bOnlyUseDirectoryName = true` и
  `m_pDirectoryName = DetermineDefaultMod()`; `FileSystem_SetupSteamEnvironment()`
  → `LocateGameInfoFile()` → `LoadGameInfoFile()` (`public/filesystem_init.cpp:430–443`)
  → `ReadKeyValuesFile()` открывает файл прямым `fopen( "hl2/gameinfo.txt", "rb" )`
  (`:266`) относительно рабочего каталога. Поэтому fixture кладётся в
  `Documents/hl2/gameinfo.txt` независимо от `GAME` job'а.
- Принятый файл --- это `COM_InitFilesystem()` (`engine/common.cpp:871–940`):
  `FileSystem_LoadSearchPaths()` (`:933`) печатает `filesystem BaseDir: %s`
  (`filesystem_init.cpp:557`) --- единственный положительный маркер этапа
  `gameinfo`; результат вызова в `COM_InitFilesystem()` игнорируется, строка
  появляется только при реально принятом файле.
- `FileSystem_MountContent()` → `FileSystem_SetBasePaths()`: ветка Steam неактивна
  (`filesystem_stdio` --- `IsSteam()` false); `FileSystem_AddLoadedSearchPath()`
  добавляет путь, не проверяя существование каталога.
- Далее `InitSystems()` (стадия `INITIALIZATION`), затем `CEngineAPI::Run()` →
  `RunListenServer()` → `ModInit()` → `videomode->CreateGameWindow()`. Неудачный
  `ModInit()` оставляет `nRunResult = RUN_OK` (`sys_dll2.cpp:1808–1834`), поэтому
  `LauncherMain()` возвращает 0 и старт, который не состоялся, выглядит как
  штатный выход --- gate lifecycle-профиля не принимает 0 без fatal-маркера.
- За игровым окном (`CVideoMode_Common::CreateGameWindow()`,
  `engine/sys_getmodes.cpp`: `game->CreateGameWindow()` `:631` → `SetMode()`
  `:640` → `DrawStartupGraphic()` `:662`) движок рисует стартовую заставку:
  `SetupStartupGraphic()` (`:782`) ищет `materials/console/background01.vtf`
  или `background01_widescreen.vtf` (при aspect ratio ≥ 1.6) и вызывает
  `Error( "Can't find background image '%s'\n", material );` (`:815`; вторая
  проверка `:828`). Это первое требование Valve-контента за устройством.
- По факту lifecycle-прогона run `50409997806`: старт остановился именно здесь;
  текст `Error()` записан обработчиком launcher'а, процесс завершился сам без
  crash report (по коду за message box стоит `_exit( 1 )`; сам код завершения
  процесса не зафиксирован). `exit()` в деструкторах загруженных dylib в этом
  старте не вызывался; в content-free-старте `exit()` кода `launchermain()` (0)
  выполнен без зависания (раздел 4).

### 7.2. Run `50409997806`: что показали два старта (VERIFIED по журналу job'а)

Dispatch `simulator=true` на `b502f752…`, job `simulator-runtime` `155540578217`
(13 шагов из 13), Simulator runtime `com.apple.CoreSimulator.SimRuntime.iOS-26-2`,
устройство `iPhone 17`, iOS SDK
18.5, `minos 14.0`. Артефакт job'а (≈30 МБ) скачать не удалось (`gh run download`
--- сетевой таймаут), поэтому полные `console.txt` недоступны: консоль известна
последними 60 строками каждого старта, стадии --- по `engine.log` с метками
времени.

| | content-free | lifecycle |
|---|---|---|
| Аргументы | `-gl_dump_strings` | `-gl_dump_strings -nomessagebox -nominidumps -profile` |
| Fixture | нет | `hl2/gameinfo.txt`, sha256 `2b426195…`, 816 байт |
| `launch_started` | 2026-12-18 23:57:01 | 2026-12-19 00:02:18 |
| Unattended-старт | 23:58:21.252, pid 45586 | 00:02:20.735, pid 51526 |
| Ожидание | `wait ended after 90s: the process ended` | `wait ended after 15s: the process ended` |
| Gate (критерии `b502f752…`) | PASSED: `boot 20/20`, `angle 34/34`, `terminal PASS`, `exit PASS`, `stability PASS` | PASSED: `boot 20/20`, `angle 34/34`, `gameinfo PASS`, `exit PASS`, `stability PASS` |
| `exit` | `LauncherMain() returned 0 after steamApplication.Run() returned -1` | `Error() ends the process: Can't find background image 'materials/console/background01_widescreen.vtf'` |
| Стадии в `engine.log` | внешняя группа: семь (`[7.3885]`–`[7.3886]`); внутренняя: `CREATION [7.3886]`, `CONNECTION [7.3891]`, `CONNECTION complete [7.3892]`, `PREINITIALIZATION [7.3892]`; `SHUTDOWN [7.3902]` | внешняя: семь (`[7.9295]`–`[7.9296]`); внутренняя: `CREATION [7.9297]`, `CONNECTION [7.9312]`, `CONNECTION complete [7.9313]`, `PREINITIALIZATION [7.9313]`, `PREINITIALIZATION complete [8.9580]`, `INITIALIZATION [8.9580]`, `INITIALIZATION complete [9.0234]`; `SHUTDOWN` нет |
| Хвост консоли | `stage=CONNECTION` → `Can't find module - video_quicktime` / `video_bink` → `stage=CONNECTION complete` → `stage=PREINITIALIZATION` → жалоба о `gameinfo.txt` (две строки) → `stage=SHUTDOWN` | `Requested non-existent write path MOD!` ×48 → `stage=INITIALIZATION complete` → `DIAG: CSDLMgr::CreateGameWindow(0x0) entered` → `IDirect3DDevice9::Create: BackBufWidth: 1311, BackBufHeight: 603, D3DFMT: 3, BackBufCount: 1, …` → `GL sampler object usage: DISABLED` → `CTexture::LoadTextureBitsFromFile couldn't find …` ×3 (`materials/debug/debugluxelsnoalpha.vtf`, `materials/dev/identitylightwarp.vtf`, `materials/engine/normalizedrandomdirections2d.vtf`) → `Can't find background image …` |
| Crash report'ы | 0 | 0 |

Что из этого следует:

- exit-патч, fatal-маркер обработчика launcher'а и пропуск message box
  работают в реальном процессе (раздел 4);
- `Init()` всех AppSystem внутренней группы вернул `INIT_OK`: за
  `INITIALIZATION complete` группа вошла в `Main()`, а `Run()` входит в `Main()`
  только при стадии ошибки `NONE`;
- игровое окно создано, и `materials->SetMode()` вернул `true`, то есть
  устройство ToGLES создано. Консоль даёт вход в цепочку: `DIAG:
  CSDLMgr::CreateGameWindow(0x0) entered`, затем `IDirect3DDevice9::Create:
  BackBufWidth: 1311, BackBufHeight: 603, D3DFMT: 3, BackBufCount: 1` (строка
  печатается в начале `IDirect3DDevice9::Create()`,
  `togles/linuxwin/dxabstract.cpp:2304` --- до создания контекста, сама по себе
  ничего не доказывает) и `GL sampler object usage: DISABLED` (конструктор
  `GLMContext`, `glmgr.cpp:2397`). Результат доказывает текст `Error()`:
  `Can't find background image '` печатают только две инструкции
  `SetupStartupGraphic()` (`engine/sys_getmodes.cpp:815`, `:828`), а туда
  приходят только после `CVideoMode_Common::CreateGameWindow()` `:640–642` →
  `CVideoMode_MaterialSystem::SetMode()` `:2446–2449`, который возвращает `false`
  при отказе `materials->SetMode()`; тот возвращает `false` при отказе
  `g_pShaderAPI->SetMode` (`materialsystem/cmaterialsystem.cpp:1291–1293`), а
  `CShaderAPIDx8::SetMode()` (`shaderapidx9/shaderapidx8.cpp:2460–2465`) ---
  без устройства или при отказе `OnDeviceInit()`; `CShaderDeviceDx8::
  CreateD3DDevice()` возвращает `false` без устройства
  (`shaderdevicedx8.cpp:2327–2330`), а ToGLES выдаёт устройство только при
  `IDirect3DDevice9::Create()` → `S_OK` (`IDirect3D9::CreateDevice`,
  `dxabstract.cpp:1798–1802`), то есть после `GLMgr::NewContext()` (`:2379`) и
  созданного и привязанного default render target. Тем же путём выполнены
  `g_pHardwareConfig->SetupHardwareCaps()` (`shaderdevicedx8.cpp:2414`),
  `OnDeviceInit()`, стандартные render targets и
  `RestoreNonRenderTargetTextures()` (`cmaterialsystem.cpp:1302–1313`).
  Цепочка закреплена тестом
  `test_ios_unattended.py::GateMarkerSourceTest::test_the_background_image_error_is_printed_only_behind_a_mode_that_was_set`.
  Не выполнено: сам `SetupStartupGraphic()` (остановлен на поиске материала
  заставки), кадр, `CEngineAPI::MainLoop()`. Происхождение размера back buffer
  1311×603 --- UNKNOWN (скрытое окно launcher-этапа --- 1280×720). Три строки
  `CTexture::LoadTextureBitsFromFile couldn't find …` --- отсутствующие VTF
  (`debug/debugluxelsnoalpha`, `dev/identitylightwarp`,
  `engine/normalizedrandomdirections2d`); объекты этих текстур создаёт
  `CTextureManager::Init()` (`texturemanager.cpp:1563–1574`, вызывается из
  `CMaterialSystem::Init()`), но файл читается только при `Download()` с
  устройством (`CanDownloadTextures()` → `IsActive()` → `g_pD3DDevice != NULL`,
  `ctexture.cpp:2333`, `shaderapidx8.cpp:2048–2054`, `shaderdevicedx8.h:370`;
  указатель ставится в `CreateD3DDevice()`, `shaderdevicedx8.cpp:2338`), поэтому
  при `Init()` системы этих строк быть не могло: они напечатаны уже после
  создания устройства. Порядок строк (`debug`, `dev`, `engine`) совпадает с
  проходом по `m_TextureList` (`CUtlDict`) в `RestoreNonRenderTargetTextures()`
  (`texturemanager.cpp:1853`, `cmaterialsystem.cpp:1313`) --- LIKELY, другие
  вызовы `Download()` до `Error()` не исключены. Старт они не остановили:
  `GetFileHandle()` печатает строку и возвращает `false` (`ctexture.cpp:3897`),
  текстура получает error-биты (`HandleFileLoadFailedTexture()`);
- освобождение не выполнялось ни в одном старте: внутренняя группа не входит в
  `OnShutdown()` (content-free --- отказ `PreInit()`; lifecycle --- `Error()`
  внутри `Main()`), внешний `SHUTDOWN` есть только в content-free;
- timestamped-лог lifecycle-старта (`-profile`) согласуется с порядком кода:
  `[7.9313] PREINITIALIZATION` → `8.3332 Steam3Client().Activate()` → `8.3334
  COM_InitFilesystem( m_StartupInfo.m_pInitialMod )` → `[8.9580]
  PREINITIALIZATION complete`.

UNKNOWN после этого run'а: природа ≈80 с между `launch_started` 23:57:01 и
unattended-стартом 23:58:21 в content-free-старте (в lifecycle-старте --- 2.7 с;
LIKELY --- первый запуск после установки на «прогреваемом» Simulator'е: amfid в
это время оценивал системные демоны, `host-system-log.txt`); связь
`console_exit_status=0` с кодом завершения процесса (в lifecycle-старте процесс
должен завершиться `_exit( 1 )`, статус `simctl` --- всё равно 0);
`Unbalanced calls to begin/end appearance transitions` после `stage=SHUTDOWN` в
run `50378640944`.

### 7.3. Стадия `order` gate (реализована; в CI VERIFIED --- dispatch `50433050222`)

По фактам run `50409997806` `check_simulator_runtime.py` получил в каждом
профиле стадию `order`: консоль (`console.txt` --- stdout/stderr процесса,
`simctl launch --console`) должна содержать строго этот список имён событий
по порядку и без пропусков; строки без дедупликации, `\r\n` допустим, поиск ---
внутри строки. Отчёт хранит `expected`, `events` и `first_difference`
(позиция, ожидаемое и найденное).

- content-free (13): семь стадий внешней группы, `CREATION`, `CONNECTION`,
  `CONNECTION complete`, `PREINITIALIZATION` внутренней, жалоба о `gameinfo.txt`
  (`Setup file 'gameinfo.txt' doesn't exist in subdirectory '`), один `SHUTDOWN`.
- lifecycle (17): семь и семь стадий обеих групп, `filesystem BaseDir:` между
  `PREINITIALIZATION` и `PREINITIALIZATION complete`, `DIAG:
  CSDLMgr::CreateGameWindow(` и `Can't find background image '` за
  `INITIALIZATION complete`; `SHUTDOWN` нет. Дополнительно требуется наличие
  `IDirect3DDevice9::Create:` (строка `printf()` в stdout, позицию gate не
  судит).

Ожидания привязаны к исходникам pin'а тестами
`test_ios_unattended.py::GateMarkerSourceTest`: `apply_phase3_patches.py`
применяется к копии `appframework/AppSystemGroup.cpp`, и по коду проверено, что
обе группы проходят один и тот же невиртуальный `OnStartup()`; что `Run()`
возвращается без `OnShutdown()` при отказе `PreInit()`; что жалоба о
`gameinfo.txt` печатается `Warning()` в `PreInit()` внутренней группы; что
`filesystem BaseDir:` печатает `FileSystem_LoadSearchPaths()` из
`CEngineAPI::SetStartupInfo()` в конце того же `PreInit()`; что игровое окно
создаётся цепочкой `Main()` → `CEngineAPI::Run()` → `RunListenServer()` →
`ModInit()` → `CVideoMode_Common::CreateGameWindow()` → `CGame::CreateGameWindow()`
→ `CSDLMgr::CreateGameWindow()`; что `Error()` о фоновой картинке стоит в
`SetupStartupGraphic()` за созданием окна. `test_check_simulator_runtime.py`
(56 тестов) проверяет оценку стадии на fixture по консолям run `50409997806`:
перестановки, лишний `SHUTDOWN`, другой fatal-текст, `\r\n`, обрезанная консоль.

Полное подтверждение порядка --- следующим dispatch'ем с `simulator=true` на
commit'е с этой стадией.

Подтверждено 2026-12-19: dispatch `50433050222` (commit `b10aa71e…`,
`simulator=true`, run success) --- job `simulator-runtime` `155616772934`
(macOS runner, 02:58:59 -- 03:16:18 UTC), 13 шагов success. Шаги `Evaluate the
content-free Simulator runtime gate` и `Evaluate the lifecycle Simulator runtime
gate` выполняют `check_simulator_runtime.py` под `set -o pipefail` без
`continue-on-error`; скрипт выходит с 0, только когда прошли все стадии профиля.
Значит, в обоих профилях `order` --- PASS: content-free --- 13 событий, lifecycle
--- 17 событий и строка устройства. Тексты отчётов gate
(`simulator-runtime-gate.json`, `simulator-lifecycle-gate.txt`) из этой сети не
читались (хранилище логов GitHub Actions недоступно): факт установлен по коду
завершения шагов. Артефакты run'а: `ios-milestone1b-simulator-b10aa71e…`
(30 031 745 байт) и `ios-milestone1b-renderer-b10aa71e…` (48 662 371 байт).

## 8. Разрывы CI

1. Phase 3 Simulator gate (`ios-phase3-bootstrap.yml`) искал девять маркеров в
   объединении снимков unified log двух запусков: наличие, без порядка, и
   маркеров одного старта было достаточно. Закрыто в коде
   (`ci/phase3-ios/check_phase3_sessions.py`, 31 тест, fixture --- строки двух
   стартов run `50407562004`): две сессии, в каждой 11 маркеров по порядку за
   одним процессом; exit 0/1/2. В GitHub Actions NOT TESTED до push. Выполнено:
   run `50431097660` (push на `b10aa71e…`) --- шаг `Run UIKit and Source
   bootstrap in iOS Simulator` success, gate вызывается в нём безусловно.
2. Unit-тесты `ci/phase3-ios` в CI не запускались. Закрыто в коде
   (`.github/workflows/ios-phase3-unit-tests.yml`, `run_unit_tests.py`): Linux-job
   без concurrency-группы, 282 теста через runner (skip, ошибка или пустой
   discovery --- провал). В GitHub Actions NOT TESTED до push. Выполнено: run
   `50431097690` (push на `b10aa71e…`) --- job `unit-tests` success.
3. Код завершения движка нигде не фиксировался: единственный старт run
   `50378640944` завершал процесс скрипт. Закрыто и проверено прогоном
   `50409997806`: этап `exit` обоих профилей судит по маркерам `boot_diag.log`
   (`LauncherMain() returned 0 after steamApplication.Run() returned -1`;
   `Error() ends the process: …`), оба процесса завершились сами
   (`the process had ended before simctl terminate`). Остаток: код завершения
   самого процесса не известен (`console_exit_status=0` --- статус `simctl`).
4. Двухпрогонная схема gate M2-G1/G2 и патчи exit, fatal-маркеров и пропуска
   message box проверены прогоном `50409997806` (раздел 7.2). Новый остаток:
   gate commit'а `b502f752…` перечислял стадии `AppSystem` в отчёте, но не
   требовал их порядка и не связывал с ними события между ними; закрыто в коде
   стадией `order` (раздел 7.3) --- в CI NOT TESTED до следующего dispatch.
   Выполнено: dispatch `50433050222` --- стадия `order` PASS в обоих профилях
   (раздел 7.3).
5. Артефакт run `50409997806` (≈30 МБ) не скачан (`gh run download` --- сетевой
   таймаут `dial tcp …:443`): полные `console.txt` недоступны, известны хвосты
   по 60 строк и `engine.log`. Порядок первых 11 стадий выведен из кода и
   подтверждён метками `engine.log`; реальную консоль судит стадия `order` ---
   VERIFIED dispatch `50433050222` (раздел 7.3); артефакты этого run'а (30 031 745 и
   48 662 371 байт) из этой сети не скачаны, полные `console.txt` по-прежнему не
   читались.

## 9. План M2

1. Выполнено: Simulator-прогон на `93891c6b…` (run `50378640944`) --- M2-G0
   VERIFIED; зафиксирован дефект: после отказа `PreInit()` процесс остаётся
   живым, а код завершения 0 маскирует неудачный старт.
2. Выполнено и проверено прогоном `50409997806` на `b502f752…` (оба gate
   PASSED, 13/13 шагов job'а `simulator-runtime`): stub завершает процесс после
   `launchermain()`; текст fatal-пути launcher'а попадает в `boot_diag.log`;
   message box не держит unattended-старт; lifecycle-старт с собственным
   `gameinfo.txt` проходит `InitSystems()` и создаёт игровое окно и устройство
   ToGLES; процесс завершает сам движок через `Error()` на отсутствии
   Valve-контента. M2-G1 --- VERIFIED в Simulator, M2-G2 --- PARTIAL.
3. Выполнено в коде (282 теста локально, Windows и Linux; в CI NOT TESTED до
   push): стадия `order` Simulator gate с привязкой к исходникам pin'а; gate
   двух сессий Phase 3; unit-тесты в CI. В CI выполнено: runs `50431097660`
   (Phase 3), `50431097690` (unit tests), `50433050222` (dispatch, стадия
   `order`).
4. Опубликовать overlay одним обновлением `refs/heads/main`, дождаться push-run'ов
   (Audit, Phase 3, renderer, unit-tests) и при пустой группе `ios-macos-build`
   сделать dispatch с `simulator=true`: подтвердить стадию `order` на реальных
   консолях обоих стартов. По этим run'ам --- M2-кандидат и фиксация commit'а M2.
   Выполнено: overlay №2 опубликован (tip `b10aa71e…`), его push-run'ы и
   dispatch `50433050222` --- success.
5. M2-G3/G4 --- после того, как появится способ запустить движок с игровыми
   библиотеками (данные пользователя). До этого пункт фиксируется как BLOCKED, а
   M2 --- как не завершённый; работы, не зависящие от него, продолжаются в M2.5
   и в части M3, доступной без игрового контента (инициализация Source Renderer
   до первого требования контента уже выполняется в Simulator). Состояние на
   2026-12-19: M2 закрыт как PARTIAL (пункт 6); сам пункт остаётся BLOCKED до
   появления игровых данных.
6. Закрытие M2 (2026-12-19): M2 закрыт со статусом PARTIAL --- commit «Close
   Milestone 2 as partial with the order stage verified» overlay'а поверх
   `b10aa71e…`; его SHA и run'ы публикации фиксируются в `README.md` следующим
   docs-commit'ом. M2-G0 --- VERIFIED, M2-G1 --- VERIFIED в Simulator, M2-G2 ---
   PARTIAL, M2-G3/G4 --- BLOCKED (игровые данные пользователя), M2-G5 ---
   BLOCKED (signing/provisioning).

## 10. Источники

Все ссылки --- pinned upstream `efda7d36…`, если не указано иное:

- `launcher/launcher.cpp`, `launcher_main/main.cpp`,
  `launcher_main/ios/Launchdiag.m`;
- `appframework/AppSystemGroup.cpp`, `appframework/posixapp.cpp`,
  `appframework/sdlmgr.cpp`, `public/appframework/IAppSystemGroup.h`;
- `public/filesystem_init.cpp`, `public/filesystem_init.h`;
- `engine/sys_dll2.cpp`, `engine/sys_dll.cpp`, `engine/sys_engine.cpp`,
  `engine/sys_mainwind.cpp`, `engine/sys_getmodes.cpp`, `engine/igame.h`,
  `engine/host_state.cpp`, `engine/host_cmd.cpp`,
  `engine/cl_main.cpp`, `engine/common.cpp`, `engine/iengine.h`;
- `public/appframework/ilaunchermgr.h`;
- `togles/linuxwin/dxabstract.cpp`, `togles/linuxwin/glmgr.cpp`, `togles/wscript`;
- `tier0/dbg.cpp`;
- `inputsystem/inputsystem.cpp`;
- `thirdparty/SDL-src/src/video/uikit/SDL_uikitappdelegate.m`,
  `thirdparty/SDL-src/src/video/uikit/SDL_uikitevents.m`,
  `thirdparty/SDL-src/src/video/uikit/SDL_uikitmessagebox.m`,
  `thirdparty/SDL-src/src/video/SDL_video.c`.

Репозиторий: `ci/phase3-ios/EngineHost.cpp`, `ci/phase3-ios/EngineHost.h`,
`ci/phase3-ios/engine_core_bootstrap_probe.cpp`,
`ci/phase3-ios/apply_phase3_patches.py`,
`ci/phase3-ios/patch_ios_exit_after_launcher.py`,
`ci/phase3-ios/patch_ios_fatal_error_markers.py`,
`ci/phase3-ios/patch_ios_unattended.py`,
`ci/phase3-ios/check_simulator_runtime.py`,
`ci/phase3-ios/simulator_runtime.sh`,
`ci/phase3-ios/check_phase3_sessions.py`, `ci/phase3-ios/run_unit_tests.py`,
`ci/phase3-ios/fixtures/hl2/gameinfo.txt`, `ios/CSSourceIOS/AppDelegate.mm`,
`.github/workflows/ios-phase3-bootstrap.yml`,
`.github/workflows/ios-phase3-unit-tests.yml`,
`.github/workflows/ios-milestone1b-renderer.yml`, `docs/PHASE_3_RESULTS.md`.

### iPhoneOS D3D9Metal: early launch checks

`ci/phase3-ios/patch_ios_default_game.py` fixes the lifetime of `argv[0]`, returns a defined failure when arguments are absent and stops before `dlopen` if any argument allocation failed. It also closes the input settings stream. **VERIFIED**: five patch tests against the pin on Windows, including composition with the launcher re-exec and exit patches. **NOT TESTED** in this run: signed device startup, shutdown and relaunch. See [later device results](MILESTONE_3_RESULTS.md).

### Device run 50526090888: client load boundary

The device log at 02:23:19 advances through content pre-initialization and
`INITIALIZATION complete`. The persistent trace records
`CSSOURCE_GAME_MODULE before dlopen .../SourceEngine.app/libclient.dylib`.
It records neither the success nor the returned-error branch. The new build was
therefore installed and reached the load of the bundled client; there is no
observed return from that call. The current evidence cannot distinguish dyld,
a client initializer, or an external termination during loading. The client
Mach-O has a 0x740-byte `__init_offsets` section (464 four-byte entries), so the
section alone does not identify a failing initializer. No first frame or
successful client factory call is confirmed by these logs.
