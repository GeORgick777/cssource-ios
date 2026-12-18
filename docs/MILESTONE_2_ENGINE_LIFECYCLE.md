# Milestone 2: Engine lifecycle --- аудит и статус

Дата: 2026-12-19. Срез: remote commit `93891c6b0dc5…` («Record the Simulator runs
50319061312 and 50354278638 in the milestone documents»), следующая за фиксом
re-exec `7a7a48ee…`; этот документ и перечисленное ниже сопровождение
публикуются следующим overlay-коммитом поверх него.

Статус M2: **НЕ ЗАВЕРШЁН**. Gate M2-G0 пройден в Simulator (dispatch
`50378640944` на `93891c6b…`): процесс доходит до `LauncherMain()`, launcher
грузит граф AppSystem и проходит стадию `CONNECTION`; старт останавливается на
первом требовании `gameinfo.txt` (`PreInit()`), после чего процесс остаётся
живым. Сделано после этого прогона и покрыто тестами локально, но в Simulator
**NOT TESTED**: завершение процесса после `launchermain()`, пропуск message box
на unattended-старте, маркеры fatal-путей и двухпрогонная схема gate M2-G1/G2
с собственным `gameinfo.txt`. Порядок освобождения, повторный запуск и
pause/resume ниже подтверждены чтением исходников pinned upstream
(`efda7d36c57215bcb0f1e676341e77c448b91a90`), а не выполнением.

## 1. Критерии и статус

| Критерий | Статус | Основание |
|---|---|---|
| C++ runtime линкуется | **VERIFIED** | все модули движка слинкованы без ошибок в run `50276074837` (`hl2`, 2207/2207 задач waf) и `50280717009` (`cstrike`, 2275/2275); 29 Mach-O в IPA; IPA собран для device и Simulator |
| Реальный главный цикл, не заглушка | **NOT TESTED** | код цикла входит в IPA (`hl2_launcher`, `liblauncher.dylib`, `libengine.dylib`); в Simulator run `50378640944` (dispatch на `93891c6b…`) процесс дошёл до `LauncherMain()` и `steamApplication.Run()` (gate M2-G0, `boot 20/20`), старт остановлен на отсутствии `hl2/gameinfo.txt`; `InitSystems()`, `ModInit()` и `CEngineAPI::MainLoop()` не выполнялись |
| Порядок инициализации и освобождения | **PARTIAL** | порядок upstream не патчится (диагностические `Msg()` вызовов не меняют); для группы из двух AppSystem (`EngineHost`) VERIFIED в Simulator run `48989373764`; для графа движка в run `50378640944` VERIFIED до отказа `PreInit()`: маркеры `AppSystem stage=CONNECTION` → `CONNECTION complete` → `PREINITIALIZATION`, затем `SHUTDOWN`; `InitSystems()`, `ModInit()` и освобождение после `Main()` --- NOT TESTED |
| Ошибки частичной инициализации | **NOT TESTED** | разбор в разделе 4; первый случай (нет `gameinfo.txt`) наблюдён в Simulator run `50378640944`: нефатальный путь, процесс остаётся живым до `simctl terminate`; закрытие разрыва реализовано (`patch_ios_exit_after_launcher.py`, `patch_ios_fatal_error_markers.py`), в Simulator NOT TESTED |
| Повторный запуск | **NOT TESTED** | разбор в разделе 5; на уровне процесса VERIFIED только для Phase 3 host (две сессии в одном Simulator, run `48989373764`) |
| pause/resume | **NOT TESTED** | разбор в разделе 6 |
| Regression-тесты | **VERIFIED** | 207 тестов `ci/phase3-ios` проходят локально (0 skipped); в CI unit-тесты не запускаются |
| CI без ложноположительных результатов | **PARTIAL** | gate M1B-C судит только по маркерам, которые печатает pinned код или патчи; Phase 3 gate проверяет наличие маркеров, но не их порядок; код завершения движка не является вердиктом, пока exit-патч не проверен прогоном |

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
| `ci/phase3-ios/apply_phase3_patches.py` | диагностические `Msg()`/`os_log` в переходы стадий `CAppSystemGroup` (применяется в обеих job renderer workflow; те же маркеры `[cssource] AppSystem stage=` видны в консоли run `50378640944`) | порядок вызовов не меняет |
| `hl2_launcher` + dylib движка (renderer workflow; 29 Mach-O в IPA вместе с `SDL2` и двумя ANGLE frameworks) | настоящий цикл из раздела 2 | собран (M1B-B VERIFIED); выполнялся в Simulator (run `50378640944`) до `PreInit()` внутренней группы --- главный цикл не выполнялся |
| `Bridge/EngineBridge.h/.mm`, `@interface EngineBridge` | интерфейс из `PROJECT_PLAN.md` §4.1–4.2 | не реализован; файлов в репозитории нет |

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
поток в alert'е. Оба механизма в Simulator NOT TESTED. Обработчик launcher'а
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
Дальше процесс **не завершается**: `SDLUIKitDelegate postFinishLaunch`
(`thirdparty/SDL-src/src/video/uikit/SDL_uikitappdelegate.m:341–361`) вызывает
`SDL_main` и не делает `exit` (вызов закомментирован). Итог --- живой процесс с
загруженными dylib, без окна движка и без возможности запуститься снова.

Это разрыв M2: на desktop launcher после отказа завершает процесс, на iOS с
SDL 2.0.17 это свойство потеряно. То же самое происходит после штатного выхода из
цикла (`quit`): `LauncherMain()` вернулся, процесс жив.

Первый конкретный случай --- старт без `gameinfo.txt` (наблюдён в Simulator,
run `50378640944`).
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
от штатного выхода. Значение `nRetval`, напечатанное в `boot_diag.log` этого
прогона, в сохранённом job log не приводится (gate печатает только счётчик
маркеров) --- UNKNOWN.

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
оба iOS-build renderer workflow. Статус: реализовано, 19 regression-тестов
(`test_ios_exit_after_launcher.py`); в Simulator --- NOT TESTED. Проверяемые
признаки: маркер с кодом в `boot_diag.log`, в `run.txt` --- `the process had
ended before simctl terminate` (а не `terminating it`), crash report отсутствует.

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
(`test_ios_fatal_error_markers.py`); в Simulator --- NOT TESTED.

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
дали полный набор маркеров.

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
(`AGENTS.md`: игровые данные отдельно от кода). Поэтому M2 делится на то, что
проверяется в CI без игрового контента, и то, что требует данных пользователя.

| Gate | Что подтверждает | Где | Статус |
|---|---|---|---|
| M2-G0 | процесс доходит до `LauncherMain()`; `Create()` грузит граф AppSystem, `SetShaderAPI` выполняется | Simulator, без контента | **VERIFIED** --- run `50378640944` (dispatch на `93891c6b…`): gate PASSED, `boot 20/20`, `angle 34/34`; старт останавливается на `PreInit()` (нет `hl2/gameinfo.txt`), процесс остаётся живым |
| M2-G1 | `PreInit()` проходит с собственным минимальным `gameinfo.txt` (только search paths, без Valve-контента); `InitSystems()` выполняет `Init()` всех систем по порядку; `ModInit()` создаёт окно | Simulator, без Valve-контента | Схема реализована, в Simulator **NOT TESTED**: второй старт в job `simulator-runtime` получает `GAMEINFO_FILE` (fixture `ci/phase3-ios/fixtures/hl2/gameinfo.txt` --- авторский файл проекта, 816 байт, без AppID и игровых данных) и `-gl_dump_strings -nomessagebox -nominidumps -profile`; gate --- `--profile lifecycle`, этап `gameinfo` требует маркер `filesystem BaseDir: ` и отсутствие terminal-сообщения |
| M2-G2 | отказ без `Error()` завершает процесс кодом `LauncherMain()`; отказ с `Error()` даёт `_exit( 100 )`; crash report отсутствует в обоих случаях; стадии освобождения `OnShutdown()` идут в ожидаемом порядке | Simulator | Схема реализована, в Simulator **NOT TESTED**: этап `exit` обоих профилей (content-free: процесс завершился сам, `steamApplication.Run() returned -1`, код `launchermain()` записан, fatal-маркеров нет; lifecycle: процесс завершился сам с fatal-маркером либо с кодом `launchermain() != 0`; возврат 0 без fatal-маркера --- FAIL, потому что неудачный `ModInit()` возвращает `RUN_OK`, `sys_dll2.cpp:1808–1834`). Порядок стадий освобождения gate пока приводит в отчёте, но не требует: ожидаемая цепочка фиксируется по факту первого lifecycle-прогона |
| M2-G3 | `MainLoop()` крутится; `_restart` проходит полный цикл освобождения и повторной инициализации в том же процессе (два входа в `Create()`); повторный запуск процесса даёт вторую полную сессию | Simulator + игровые библиотеки | BLOCKED: нужны игровые данные пользователя; в CI их нет |
| M2-G4 | потеря фокуса и возврат: `CGame::AppActivate( false )` / `( true )` в логе, кадры остановились и возобновились, EGL context жив после возврата | Simulator | NOT STARTED, зависит от M2-G3 |
| M2-G5 | то же на физическом iPhone | device | BLOCKED: signing/provisioning недоступны |

M2-G1 и M2-G2 --- это же вход M3 («Source Renderer init»): `ModInit()` создаёт
окно и EGL context, `materials->SetMode` --- shader device. Первый кадр Source
(M3) зависит от M2-G3 так же, как и цикл кадров.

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
- UNKNOWN до первого lifecycle-прогона: где именно остановится старт, чем
  завершится процесс и не зависнет ли `exit()` в деструкторах загруженных dylib.

## 8. Разрывы CI

1. Phase 3 Simulator gate (`.github/workflows/ios-phase3-bootstrap.yml:232–262`)
   проверяет только наличие каждого из девяти маркеров в объединённом логе двух
   запусков. Порядок маркеров и то, что полная цепочка встречается дважды, gate не
   проверяет; вторая сессия может не состояться, а шаг останется зелёным.
2. Unit-тесты `ci/phase3-ios` (207) в CI не запускаются --- только локально.
3. Единственный старт run `50378640944` (content-free, без `gameinfo.txt`)
   завершает процесс скрипт, поэтому код завершения движка нигде не
   фиксируется. Закрыто в коде, не проверено прогоном:
   exit-патч (`launchermain() returned <код> -- ending the process`), `run.txt`
   фиксирует `the process had ended before simctl terminate` либо
   `the process was still running: terminating it`, этап `exit` обоих профилей
   не принимает завершение скриптом.
4. Двухпрогонная схема gate M2-G1/G2 и патчи exit, fatal-маркеров и пропуска
   message box проверены только wiring- и поведенческими тестами
   (`test_simulator_runtime_workflow.py`; `test_simulator_runtime_script.py`
   прогоняет `simulator_runtime.sh` целиком с подменой `xcrun`); в Simulator они
   не запускались.

## 9. План M2

1. Выполнено: Simulator-прогон на `93891c6b…` (run `50378640944`) --- M2-G0
   VERIFIED; зафиксирован следующий дефект: после отказа `PreInit()` процесс
   остаётся живым, а код завершения 0 маскирует неудачный старт.
2. Выполнено в коде (в Simulator NOT TESTED): stub на iOS завершает процесс
   после `launchermain()` (`patch_ios_exit_after_launcher.py`); текст
   fatal-путей попадает в `boot_diag.log`
   (`patch_ios_fatal_error_markers.py`); message box не держит unattended-старт
   (`patch_ios_unattended.py`); lifecycle-скрипт сохраняет код завершения и
   ставит fixture; gate получил профили `content-free` и `lifecycle`.
3. Опубликовать одним overlay, дождаться push-run'ов (renderer, Phase 3, Audit)
   и при пустой группе `ios-macos-build` сделать dispatch с `simulator=true`.
4. По фактам двух стартов: content-free должен пройти с завершением процесса
   сам (`steamApplication.Run() returned -1`, затем `launchermain() returned 0
   -- ending the process`); lifecycle --- цикл «первопричина → фикс → тест» по
   первому дефекту; зафиксировать ожидаемую цепочку стадий освобождения и
   требовать её в gate.
5. Phase 3 gate: упорядоченная цепочка маркеров на каждую из двух сессий.
6. M2-G3/G4 --- после того, как появится способ запустить движок с игровыми
   библиотеками (данные пользователя). До этого пункт фиксируется как BLOCKED, а
   M2 --- как не завершённый; работы, не зависящие от него, продолжаются в M2.5
   и в части M3, доступной без игрового контента.

## 10. Источники

Все ссылки --- pinned upstream `efda7d36…`, если не указано иное:

- `launcher/launcher.cpp`, `launcher_main/main.cpp`,
  `launcher_main/ios/Launchdiag.m`;
- `appframework/AppSystemGroup.cpp`, `appframework/posixapp.cpp`,
  `appframework/sdlmgr.cpp`, `public/appframework/IAppSystemGroup.h`;
- `public/filesystem_init.cpp`, `public/filesystem_init.h`;
- `engine/sys_dll2.cpp`, `engine/sys_dll.cpp`, `engine/sys_engine.cpp`,
  `engine/sys_mainwind.cpp`, `engine/host_state.cpp`, `engine/host_cmd.cpp`,
  `engine/cl_main.cpp`, `engine/common.cpp`, `engine/iengine.h`;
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
`ci/phase3-ios/fixtures/hl2/gameinfo.txt`, `ios/CSSourceIOS/AppDelegate.mm`,
`.github/workflows/ios-phase3-bootstrap.yml`,
`.github/workflows/ios-milestone1b-renderer.yml`, `docs/PHASE_3_RESULTS.md`.
