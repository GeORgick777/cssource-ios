# ADR 0007: процесс iOS завершается вместе с launcher'ом

## Статус

Принято 2026-12-19. Реализовано (`ci/phase3-ios/patch_ios_exit_after_launcher.py`,
`ci/phase3-ios/patch_ios_fatal_error_markers.py`, `ci/phase3-ios/patch_ios_unattended.py`)
и покрыто regression-тестами локально: `test_ios_exit_after_launcher.py` — 19 тестов,
`test_ios_fatal_error_markers.py` — 20, `test_ios_unattended.py` — 38 (пропуск
message box и привязка маркеров gate к pinned-исходникам); wiring и поведение
проверяют `test_simulator_runtime_workflow.py` (17) и
`test_simulator_runtime_script.py` (13).
В Simulator --- **VERIFIED** run `50409997806` (dispatch на `b502f752…`, этап
`exit` gate M2-G1/G2, `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`): content-free-старт
завершился через `exit()` кода `launchermain()` (`0` после `steamApplication.Run()
returned -1`); lifecycle-старт --- `Error()` обработчика launcher'а с маркером
`Error() ends the process: Can't find background image …`, message box старт не
держит. NOT TESTED: маркеры `Sys_Error: ` и `Sys_Exit: ` (обработчик движка в
этих стартах не достигнут), код завершения самого процесса. На физическом
устройстве --- BLOCKED (signing/provisioning недоступны).

## Контекст и доказательства

Run `50378640944` (dispatch на `93891c6b…`, iOS Simulator, без `gameinfo.txt`) ---
первый прогон, дошедший до `LauncherMain()`:

- Старт остановлен на `PreInit()` внутренней группы: `Setup file 'gameinfo.txt'
  doesn't exist in subdirectory 'hl2'.`, затем `[cssource] AppSystem
  stage=SHUTDOWN` --- и процесс остался живым: `wait ended after 160s: console output
  stopped growing for 60 seconds`, `the process was still running: terminating it`,
  `console_exit_status=0` (статус `simctl` после terminate, не код движка).
- По коду pin'а и vendored SDL 2.0.17 (thirdparty `c5b901ef…`): `main()` stub'а ---
  это `SDL_main`; `SDLUIKitDelegate` вызывает его из `postFinishLaunch` на главном
  потоке (`SDL_uikitappdelegate.m:341–361`), а `exit( exit_status )` после него
  закомментирован (`:360`), чтобы приложение продолжало работать в Cocoa run loop.
  После возврата `SDL_main` в процессе остаются загруженные библиотеки движка без
  окна и без способа запустить движок снова.
- `LauncherMain()` завершается безусловным `return 0;`
  (`launcher/launcher.cpp:1655`). Неудачный старт не всегда даёт ненулевой код:
  `CAppSystemGroup::Run()` возвращает результат неудачной стадии без
  `OnShutdown()` (`appframework/AppSystemGroup.cpp:374–376`), а
  `CEngineAPI::RunListenServer()` при неудачном `ModInit()` оставляет `RUN_OK`
  (`engine/sys_dll2.cpp:1808–1834`). Код завершения 0 не отличает «движок
  отработал и вышел» от «старт не состоялся».
- Штатный выход самого порта --- тот же вызов `exit()`: кнопка «Exit» в
  `IOS_LaunchDialog()` (`launcher_main/ios/Launchdiag.m:210–214`, `exit(0)`).
- Fatal-пути в stub не возвращаются: `Sys_Error()` и `Sys_Exit()` завершают процесс
  через `_exit()`, `Error()` launcher'а --- `_exit(1)` после message box. Текст
  ошибки в `boot_diag.log` они не пишут: `Sys_Printf()` пишет в stderr только с
  `-dev`, minidump-ветка --- в перенаправленный stdout перед `SIGTRAP`.
- Message box на пути `Error()` держит главный поток во вложенном run loop до
  нажатия кнопки (`SDL_uikitmessagebox.m:39–53`), которого в unattended Simulator нет.

## Решение

1. Stub на iOS завершает процесс после launcher'а. В `launcher_main/main.cpp`
   оператор desktop-сборки `return launchermain( argc, argv );` сохранён под
   `#ifndef IOS`; ветка `#else` вызывает `launchermain()`, пишет в `boot_diag.log`
   строку `launchermain() returned <код> -- ending the process` и вызывает
   `exit( <код> )`. Патч применяется в обеих цепочках renderer workflow (device и
   Simulator): поведение на устройстве то же, различаются только свидетельства.
2. Fatal-пути оставляют текст до `_exit()`. В `engine/sys_dll.cpp` под
   `#if defined( IOS )` добавлен `IOS_BootDiagFatal( const char *kind, const char
   *text )`; `Sys_Error_Internal()` вызывает его сразу после reentry-защиты
   (`bReentry = true;`): маркер `Sys_Error: <текст>` или `Sys_Exit: <текст>`. В
   `launcher/launcher.cpp` ветка `SPEW_ERROR` функции `LauncherDefaultSpewFunc()`
   пишет `Error() ends the process: <текст>` перед message box; `BOOTDIAG2()`
   вне iOS-сборки раскрывается в пустоту. Message box, minidump и `_exit()` обоих
   путей остаются на месте, порядок вызовов не меняется.
3. Unattended-старт не держит message box. При заданном `IOS_AUTOSTART_ARGS`
   `UIKit_ShowMessageBox()` vendored SDL возвращает ошибку вместо alert'а;
   lifecycle-старт дополнительно передаёт `-nomessagebox` для ветки
   `Sys_Error_Internal()`. Без переменной диалоговый путь устройства не меняется.
4. Gate судит по маркерам, а не по коду завершения (`check_simulator_runtime.py`,
   этап `exit`). В обоих профилях процесс должен завершиться сам (`run.txt`:
   `the process had ended before simctl terminate`). `content-free`:
   `steamApplication.Run() returned -1`, код `launchermain()` записан, fatal-маркеров
   нет. `lifecycle`: fatal-маркер либо `launchermain() != 0`; возврат 0 без
   fatal-маркера --- FAIL, потому что без игрового контента движок не мог отработать
   и выйти штатно.

## Рассмотренные альтернативы

- Вернуть `exit()` в `SDLUIKitDelegate` после `SDL_main`. Правит vendored SDL,
   которая приходит из pinned thirdparty, ради одного launcher'а, и меняет
   поведение каждого приложения на этой ветке. Проект патчит собственно stub ---
  тот же приём, что `patch_ios_skip_reexec.py`.
- Завершать процесс скриптом (`simctl terminate`), как в run `50378640944`.
  Скрывает, как движок завершился сам, не даёт кода завершения и делает повторный
  запуск нечестным. Остаётся в `simulator_runtime.sh` только как запасное
  завершение, которое gate засчитывает как отказ этапа `exit`.
- `_exit()` вместо `exit()`. Пропускает atexit-обработчики и деструкторы
  статических объектов --- то есть штатное завершение libc, которое на desktop
  выполняется после `main()`. Не выбрано: освобождение движка к этому моменту либо
  уже сделано `LauncherMain()`, либо не начиналось; `exit()` --- путь, которым
  процесс завершает кнопка «Exit». Не зависнет ли `exit()` в деструкторах
  загруженных dylib --- UNKNOWN до первого lifecycle-прогона; gate ловит это как
  «процесс не завершился сам». По факту run `50409997806`: в content-free-старте
  `exit()` выполнен без зависания (процесс завершился сам); в lifecycle-старте
  `exit()` не вызывался --- процесс завершает `_exit(1)` обработчика launcher'а.
- Держать процесс живым как «остановленный движок» и перезапускать движок в том же
  процессе. В upstream нет пути повторного входа в `LauncherMain()` после его
  возврата: повторный старт внутри процесса существует только как `State_Restart()`
  (`_restart`) до выхода из цикла. Отклонено: без собственного launcher UI это
  состояние недостижимо для пользователя.

## Последствия

- Проверяемые признаки: маркер `launchermain() returned <код> -- ending the
  process` в `boot_diag.log`; в `run.txt` --- `the process had ended before simctl
  terminate`; crash report отсутствует.
- Код 0 после неудачного `ModInit()` --- дефект upstream; gate не принимает его без
  fatal-маркера. Исправление возврата `RunListenServer()` вносится только по факту
  первого lifecycle-прогона, а не заранее. Первый lifecycle-прогон (`50409997806`)
  не дошёл до возврата `ModInit()`: старт завершил `Error()` внутри него, так что
  код этого возврата по-прежнему не наблюдён.
- Повторный запуск на уровне процесса становится честным: вторая сессия начинается
  новым `simctl launch`, а не живым процессом после возврата launcher'а.
- Внутренняя группа после отказа `PreInit()` освобождается без `OnShutdown()`;
  маркер `SHUTDOWN` печатает внешняя группа (VERIFIED run `50409997806`: в
  `engine.log` content-free-старта один `SHUTDOWN`, в lifecycle-старте ни одного).
  Ожидаемая цепочка стадий освобождения после `Main()` фиксируется и требуется в
  gate, когда появится прогон с игровыми библиотеками.
- Возврат из `exit()` не происходит, поэтому код `simctl launch --console` при
  самостоятельном `exit()` и задержка перед ним фиксируются по факту прогона.
  По факту run `50409997806`: `console_exit_status=0` в обоих стартах --- статус
  `simctl`, а не код процесса (в lifecycle-старте обработчик launcher'а делает
  `_exit(1)`); код завершения процесса --- UNKNOWN.

## Источники

- Pinned upstream `efda7d36c57215bcb0f1e676341e77c448b91a90`: `launcher_main/main.cpp`,
  `launcher/launcher.cpp`, `launcher_main/ios/Launchdiag.m`,
  `appframework/AppSystemGroup.cpp`, `appframework/posixapp.cpp`,
  `engine/sys_dll.cpp`, `engine/sys_dll2.cpp`, `tier0/dbg.cpp`;
- vendored SDL 2.0.17 (thirdparty `c5b901ef…`):
  `thirdparty/SDL-src/src/video/uikit/SDL_uikitappdelegate.m`,
  `thirdparty/SDL-src/src/video/uikit/SDL_uikitmessagebox.m`;
- репозиторий: `ci/phase3-ios/patch_ios_exit_after_launcher.py`,
  `ci/phase3-ios/patch_ios_fatal_error_markers.py`, `ci/phase3-ios/patch_ios_unattended.py`,
  `ci/phase3-ios/check_simulator_runtime.py`, `ci/phase3-ios/simulator_runtime.sh`,
  `.github/workflows/ios-milestone1b-renderer.yml`,
  `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`.
