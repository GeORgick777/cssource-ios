# CS:S iOS — дорожная карта проекта

Срез 2026-12-21: [Milestone 1–3 завершены в объёме проверенного порта](docs/PROJECT_STATE.md). Проверенная база — 2.59.1 на физическом ARM64 iPhone. [Milestone 4 завершён](docs/MILESTONE_4_RESULTS.md): срез опубликован в `main`, CI проверен, временные ветки очищены. Далее — **Beta-1 → Beta-2 → Release Candidate**. Beta-1 ещё не начата.

Разделы ниже сохраняют технические требования исходного плана. Его внутренние `Phase` и `MVP milestone` — исторические контрольные точки, не новая нумерация основной дорожной карты. Текущие результаты и ограничения находятся в `docs/PROJECT_STATE.md`.

# 0. Миссия проекта

Создать нативное iOS-приложение с собственным лаунчером, которое
запускает реальный Source Engine / Counter-Strike: Source на ARM64
iPhone.

Проект должен быть максимально AI-driven: OpenCode и ChatGPT анализируют
репозитории, планируют изменения, пишут код, собирают проект, читают
логи, исправляют ошибки и документируют решения. Человек задаёт цель,
предоставляет доступ к устройству/сборочной среде и подтверждает
действия, которые требуют его участия.

**Не делай вид, что задача решена.** Каждое утверждение о сборке,
запуске, производительности, совместимости или проверке файлов должно
подтверждаться реальным результатом, логом, тестом или ссылкой на
исходный код.

## 0.1 Главные цели

1.  Выбрать юридически и технически пригодную базу Source 1.
2.  Получить воспроизводимую сборку движка для `arm64-apple-ios`.
3.  Запустить приложение на реальном iPhone.
4.  Инициализировать движок и вывести первый кадр.
5.  Загрузить пользовательские игровые данные CS:S из внешнего каталога
    приложения.
6.  Загрузить карту.
7.  Реализовать управление камерой и персонажем.
8.  Запустить локальный матч с ботами.
9.  Создать лаунчер с импортом/проверкой игровых данных и профилями
    настроек.
10. Подготовить воспроизводимые инструкции сборки и тестирования.

## 0.2 Не-цели первого MVP

Не тратить время до первого локального матча на: - онлайн-матчмейкинг,
серверный браузер и античит; - Steamworks-интеграцию, если она не нужна
для локального запуска; - косметические эффекты и сложную анимацию
лаунчера; - полноценный редактор всех параметров Source; - переписывание
рендерера на Metal без доказанной необходимости; - поддержку всех
моделей iPhone/iPad; - обход App Store, DRM, лицензий, подписи или
системных ограничений iOS.

------------------------------------------------------------------------

# 1. Важные технические и юридические ограничения

## 1.1 Source SDK 2013 --- не полный исходный код CS:S

Не путать: - Source SDK 2013 --- опубликованная Valve кодовая база и
инструменты для определённых игр/модов; - игровой код конкретной версии
CS:S; - закрытые/неопубликованные компоненты и платформенные
бинарники; - игровые ресурсы: VPK, BSP, модели, материалы, звуки и
конфигурации.

Наличие публичного SDK не означает, что весь Counter-Strike: Source
можно просто собрать из него. Для каждого кандидата нужно установить,
откуда взяты игровые модули, какие версии они поддерживают и на каких
условиях распространяются.

## 1.2 Происхождение кода и лицензии --- блокирующий критерий

Некоторые найденные форки Source Engine прямо указывают, что основаны на
утечке исходников TF2 2018 года и запрещают коммерческое использование.
Такие репозитории допустимы только для ограниченного анализа в рамках
применимых правил; **не включать их код в распространяемый продукт и не
строить на них коммерческий план**.

До копирования любого кода: 1. Прочитать `LICENSE`, `COPYING`, `NOTICE`,
README и историю происхождения. 2. Проверить лицензии всех
vendored/third-party зависимостей. 3. Зафиксировать точный commit SHA и
URL. 4. Отделить наблюдения/идеи от копирования исходного кода. 5. Если
лицензия отсутствует или происхождение сомнительно --- считать код
непригодным для включения до юридической проверки.

Для Valve Source SDK использовать только в пределах действующей лицензии
Valve. Не включать в IPA чужие игровые ресурсы. Пользователь должен
импортировать собственные законно полученные данные либо получать их из
разрешённого источника.

## 1.3 Ограничения iOS

-   iOS-приложение должно быть нативно скомпоновано и подписано для
    устройства.
-   Нельзя рассчитывать на запуск произвольного desktop executable или
    динамическую подгрузку произвольных исполняемых модулей как способ
    обхода правил платформы.
-   Игровые данные (контент) отделять от исполняемого кода приложения.
-   Использовать документированные API: UIKit/SwiftUI, File Provider
    document picker, Metal/OpenGL ES только если доступность и поддержка
    подтверждены для выбранного deployment target.
-   Не полагаться на JIT, self-modifying code, сторонние бинарные
    плагины или загрузку исполняемого кода из сети.
-   Проверять актуальные Apple App Review Guidelines и требования
    выбранного способа установки.
-   Для локального тестирования можно использовать Xcode + Developer
    signing; для распространения требуется корректная подпись/профиль.
    Не обещать, что IPA можно установить «любым способом».

------------------------------------------------------------------------

# 2. Репозитории и источники для исследования

Все репозитории сначала изучить, а не форкать вслепую. Зафиксировать
дату проверки, commit SHA, лицензию, ветку и результаты сборки.

## 2.1 Кандидаты

### A. Valve Source SDK 2013

-   Репозиторий: https://github.com/ValveSoftware/source-sdk-2013
-   Назначение: официальная отправная точка для понимания опубликованной
    кодовой базы Source SDK 2013.
-   Важно: это не готовый CS:S iOS-порт и не гарантированно полный
    исходный код CS:S.
-   Задачи: изучить build scripts, платформенные абстракции, интерфейсы
    движка и лицензию.

### B. CS:S SDK 2013 community projects

-   https://github.com/vrad258/cstrike_sdk2013
-   https://github.com/ConnorBP/cstrike_sdk2013
-   https://github.com/blackletum/cstrike_sdk2013
-   Назначение: проверить, какие проекты заявляют CS:S Base Edition на
    SDK 2013.
-   Важно: README может содержать стандартные инструкции Valve и не
    подтверждать полноту/работоспособность игрового кода. Проверить
    реальное дерево исходников, историю коммитов, лицензии, зависимости
    и сборку.
-   Не предполагать, что эти репозитории содержат все ресурсы CS:S или
    готовую мобильную игру.

### C. Source Engine Legacy iOS

-   https://github.com/TimofeyLednev/source-engine-legacy-ios
-   Назначение: изучить iOS-платформенную интеграцию и исторический
    эксперимент с Source.
-   Важно: проект заявлен для Legacy iOS (iOS 5--6); README указывает
    происхождение от утечки TF2 2018 года и предупреждает против
    коммерческого использования. Не использовать как основу
    распространяемого/коммерческого продукта. Не считать его готовым
    современным iOS ARM64-портом без проверки исходников и build
    targets.

### D. iOS Render Build fork

-   https://github.com/IHateNumber3/source-engine-ios-render-build
-   Назначение: исследовать изменения рендеринга и платформенные патчи.
-   Важно: название репозитория не доказывает полноценную поддержку iOS.
    README указывает происхождение от утечки TF2 2018 года. Проверить
    реальный target, SDK, CI, графический backend и лицензионный статус.
    Не включать сомнительный код в продукт.
-   Статус (2026-12-19): выбранный upstream, pin
    `efda7d36c57215bcb0f1e676341e77c448b91a90`; сборка движка для iOS ARM64 из
    него VERIFIED (runs `50276074837`, `50280717009`).

### E. TF2Classic Android Source Engine

-   https://github.com/tf2classic-android/tf2classic-source-engine
-   Launcher:
    https://github.com/tf2classic-android/tf2classic-android-launcher
-   Dependencies:
    https://github.com/tf2classic-android/source-engine-libs
-   Third-party: https://github.com/tf2classic-android/source-thirdparty
-   Назначение: изучить ARM/64-bit, CMake, Android platform layer, touch
    input и сборочную структуру.
-   Важно: Android ARM64 не равен iOS ARM64. README указывает
    происхождение от утечки TF2 2018 года и запрет коммерческого
    использования. Не переносить код в распространяемый продукт без
    разрешения и правовой проверки. Можно использовать как ориентир
    архитектуры, если это допустимо.

### F. Xash3D FWGS

-   Engine: https://github.com/FWGS/xash3d-fwgs
-   Portable HLSDK: https://github.com/FWGS/hlsdk-portable
-   Назначение: GoldSrc, а не Source. Не использовать как движок CS:S.
-   Полезно изучить мобильную интеграцию, файловую систему,
    touch/gamepad input и сборочные решения. Соблюдать лицензию каждого
    компонента.

### G. SDL

-   https://github.com/libsdl-org/SDL
-   Документация: https://wiki.libsdl.org/SDL3/
-   Назначение: потенциальный слой ввода/окна/аудио, если конкретная
    интеграция Source и iOS подтверждена.
-   Не предполагать, что SDL автоматически портирует рендерер Source или
    устраняет platform-specific зависимости.
-   Статус (2026-12-19): в сборке движка используется SDL 2.0.17 из pinned
    `thirdparty` (`c5b901ecef515ea068fa8b8a19ca5cd5353905cb`); SDL-окно и EGL
    context созданы в реальном процессе Simulator (run `50378640944`).

### H. CMake

-   https://cmake.org/
-   https://cmake.org/cmake/help/latest/
-   Использовать только если выбранный движок/адаптация поддерживает
    CMake. Не переписывать Waf-проект в CMake до понимания существующей
    сборки.

### I. Apple Developer

-   Xcode: https://developer.apple.com/xcode/
-   Metal: https://developer.apple.com/metal/
-   App Review Guidelines:
    https://developer.apple.com/app-store/review/guidelines/
-   FileImporter:
    https://developer.apple.com/documentation/swiftui/fileimporter
-   Документация --- источник истины по iOS API и распространению.

## 2.2 Исследовательская матрица

Для каждого репозитория заполнить:

  -----------------------------------------------------------------------
  Поле                                Что установить
  ----------------------------------- -----------------------------------
  Repository / URL                    Полное имя и ссылка

  Commit SHA                          Точный проверенный commit

  Last commit                         Дата последнего изменения

  License                             SPDX/текст лицензии или
                                      `NOASSERTION`

  Code provenance                     Официальный SDK / оригинальный код
                                      / утечка / неизвестно

  Target platforms                    Windows/Linux/Android/iOS/macOS

  CPU architectures                   x86, x86_64, ARMv7, ARM64

  iOS deployment target               Конкретная версия или отсутствует

  Graphics API                        D3D/OpenGL/OpenGL
                                      ES/Metal/Vulkan/другое

  Build system                        Waf/CMake/Make/Xcode/Gradle

  CI evidence                         Реальные успешные workflow и
                                      артефакты

  Game code                           CS:S / HL2 / TF2 / TF2C / GoldSrc /
                                      неизвестно

  Assets                              Какие данные требуются, откуда они
                                      берутся

  Reusability                         Можно ли легально включить код в
                                      наш продукт

  Verdict                             Use / Study only / Reject
  -----------------------------------------------------------------------

**Нельзя отмечать ARM64 или iOS как поддерживаемые только на основании
названия репозитория, README-бейджа или чужого комментария. Нужен
проверяемый build target или успешная сборка.**

------------------------------------------------------------------------

# 3. Рабочая среда и инструментарий

У пользователя нет собственного Mac на старте, поэтому сборку нужно
организовать так, чтобы основная разработка велась на доступном ПК, а
iOS-сборка --- на удалённом macOS runner или арендованном Mac.

## 3.1 Локальный компьютер разработчика

Установить: - Git: https://git-scm.com/ - OpenCode:
https://opencode.ai/ - VS Code (необязательно):
https://code.visualstudio.com/ - Python 3: https://www.python.org/ -
CMake: https://cmake.org/ - Ninja: https://ninja-build.org/ -
LLVM/Clang: https://llvm.org/ - Android NDK --- только если исследуется
Android-порт: https://developer.android.com/ndk - 7-Zip:
https://www.7-zip.org/ - `ripgrep` (`rg`) для поиска по кодовой базе. -
`jq` для обработки JSON. - Git LFS только если конкретный репозиторий
его использует.

На Windows предпочтительно использовать PowerShell и/или WSL2 Ubuntu для
скриптов и анализа. Не считать WSL полноценной заменой macOS/Xcode для
финальной iOS-сборки.

## 3.2 Удалённая macOS-сборка

Варианты: 1. GitHub Actions macOS runner:
https://docs.github.com/actions/using-github-hosted-runners/about-github-hosted-runners
2. Собственный/арендованный Mac с Xcode. 3. Другой macOS CI-провайдер,
если его условия подходят.

На macOS runner: - Xcode и Command Line Tools; - `xcodebuild`; - Apple
SDKs; - CMake/Ninja при необходимости; - Python/Waf, если нужен Waf; -
`clang`, `clang++`, `ar`, `ranlib`, `lipo`; - `codesign`, `plutil`,
`xcrun`; - `git`.

Не хранить сертификаты и provisioning profiles в репозитории. Секреты CI
добавлять только через GitHub Actions Secrets и только при реальной
необходимости. Не выводить секреты в логи.

## 3.3 Проверка среды

Сначала собрать отчёт:

``` bash
git --version
python3 --version
cmake --version
ninja --version
clang --version
```

На macOS:

``` bash
xcodebuild -version
xcodebuild -showsdks
xcrun --sdk iphoneos --show-sdk-version
xcrun --sdk iphoneos --show-sdk-path
```

Для реальной сборки проверить доступность target triple и deployment
target выбранного Xcode. Не хардкодить устаревшие версии SDK.

## 3.4 Инструменты анализа исходников

Рекомендуемые: - `rg` --- поиск функций, макросов, платформенных
условий. - `git log`, `git blame`, `git diff` --- история изменений. -
`cmake --trace-expand` --- диагностика CMake, если используется. -
`ninja -v` --- подробные команды сборки. - `nm`, `otool`, `lipo` ---
анализ Mach-O на macOS. - `file` --- определение типа бинарников. -
`dwarfdump` --- debug symbols на macOS. - Address Sanitizer / Undefined
Behavior Sanitizer --- где поддерживаются. - Xcode Instruments ---
профилирование на устройстве. - LLDB --- отладка. - `clang-tidy` ---
точечный статический анализ, не запускать бездумно на всей старой
кодовой базе.

Для каждого нового инструмента объяснить, зачем он нужен, и добавить
проверяемую команду установки/версии в `docs/TOOLCHAIN.md`.

------------------------------------------------------------------------

# 4. Архитектура приложения

Разделить приложение на два главных компонента:

1.  **Launcher** --- нативный iOS-интерфейс и менеджер игровых данных.
2.  **Engine Runtime** --- статически скомпонованный/встроенный в
    приложение C/C++ runtime, адаптированный для iOS.

SwiftUI не должен содержать игровую логику. C++-движок не должен знать о
деталях экранов SwiftUI.

## 4.1 Предлагаемая структура репозитория

``` text
cssource-ios/
├── README.md
├── AGENTS.md
├── PROJECT_PLAN.md
├── ENGINE_RESEARCH.md
├── SECURITY.md
├── LICENSES.md
├── .gitignore
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── ios-build.yml
├── docs/
│   ├── TOOLCHAIN.md
│   ├── ARCHITECTURE.md
│   ├── BUILD_IOS.md
│   ├── GAME_DATA.md
│   ├── INPUT_SYSTEM.md
│   ├── GRAPHICS.md
│   ├── DEBUGGING.md
│   ├── LEGAL_AND_LICENSES.md
│   └── ADR/
├── Launcher/
│   ├── App/
│   ├── UI/
│   ├── GameManager/
│   ├── Import/
│   ├── Validation/
│   ├── Settings/
│   ├── InputEditor/
│   └── Persistence/
├── Engine/
│   ├── Upstream/
│   ├── Platform/
│   ├── Renderer/
│   ├── Audio/
│   ├── Input/
│   └── Runtime/
├── Bridge/
│   ├── EngineBridge.h
│   ├── EngineBridge.mm
│   └── EngineCallbacks.h
├── Config/
│   ├── graphics-presets.json
│   └── default-controls.json
├── GameData/
│   └── manifest.schema.json
├── Scripts/
│   ├── audit_repositories.py
│   ├── validate_manifest.py
│   └── collect_build_info.sh
└── Tests/
    ├── LauncherTests/
    ├── EngineTests/
    └── IntegrationTests/
```

`Engine/Upstream` не должен содержать случайно скопированные
репозитории. Для upstream-кода использовать git submodule/subtree или
зафиксированный fork только после проверки лицензии и происхождения.

**Фактическая структура (2026-12-19)** отличается от этой схемы и описана в
`README.md` (раздел «Структура репозитория»): исходники upstream в репозиторий не
входят --- CI клонирует закреплённый commit, локально они находятся в исключённом
из git `research/upstream/`; iOS-патчи upstream, их regression-тесты и gate
Simulator --- в `ci/phase3-ios/`; UIKit-хост Phase 3 с проектом Xcode --- в
`ios/CSSourceIOS/`. Каталоги `Launcher/`, `Bridge/`, `Config/`, `GameData/` и
`Tests/` не созданы: launcher MVP --- NOT STARTED.

## 4.2 Связь Swift ↔ C++

Предпочтительно узкий Objective-C++ bridge: - Swift вызывает публичные
функции `EngineBridge`. - Objective-C++ переводит вызовы в C API/C++
runtime. - C++ не импортирует SwiftUI/UIKit, кроме специально
изолированного platform adapter. - Не передавать C++ exceptions через
границу Swift. - Использовать явное управление временем жизни и
потоками. - Все callbacks в Swift должны возвращаться на правильный
queue/main thread.

Начальный интерфейс (пример, адаптировать к реальной архитектуре):

``` objc
typedef NS_ENUM(NSInteger, EngineState) {
    EngineStateStopped,
    EngineStateStarting,
    EngineStateRunning,
    EngineStateFailed
};

@interface EngineBridge : NSObject
- (BOOL)startWithGameDataPath:(NSString *)path
                       error:(NSError **)error;
- (void)stop;
- (void)sendTouchEvent:(NSDictionary *)event;
- (void)applyConfigurationJSON:(NSString *)json;
@end
```

Не считать этот интерфейс готовым API движка: сначала выяснить, как
конкретная кодовая база инициализируется и выполняет frame loop.

Выяснено (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, разделы 2, 3 и 5): upstream
запускает движок циклом `LauncherMain()`; `Bridge/EngineBridge.h/.mm` в
репозитории нет; повторный вызов `LauncherMain()` в том же процессе (как работал
бы `startWithGameDataPath:` после `stop`) --- UNKNOWN, и `EngineBridge` не должен
предлагать его, пока он не проверен прогоном.

------------------------------------------------------------------------

# 5. Game Data Manager

Игровые ресурсы должны храниться отдельно от IPA в sandbox приложения.
Пользователь может импортировать их через системный Document Picker или
загрузить из источника, на который у него есть право.

## 5.1 Предлагаемая структура данных

``` text
Application Support/
└── GameData/
    └── CounterStrikeSource/
        ├── gameinfo.txt
        ├── cstrike/
        │   ├── pak01_dir.vpk
        │   ├── maps/
        │   ├── materials/
        │   ├── models/
        │   └── sound/
        └── manifest.local.json
```

Реальная структура зависит от версии CS:S и требований выбранного
движка. Не предполагать, что все ресурсы находятся именно в
перечисленных папках.

Фактически движок открывает `hl2/gameinfo.txt` относительным `fopen()` из
рабочего каталога процесса, а на iOS это `Documents` (каталог меняет
`IOS_LaunchDialog()`), не `Application Support`; мод по умолчанию --- `hl2`
(`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 7.1; VERIFIED в Simulator run
`50409997806`).

## 5.2 Импорт

1.  Пользователь выбирает папку/архив через документный picker.
2.  Приложение получает security-scoped URL, если это требуется API.
3.  Копирует данные в собственный Application Support.
4.  Показывает прогресс и возможность отмены.
5.  Не удаляет исходные файлы пользователя.
6.  Проверяет размер, типы и структуру.
7.  Создаёт локальный manifest.

Не использовать приватные API для доступа к файлам других приложений.

## 5.3 Проверка целостности

Manifest хранит: - относительный путь; - размер в байтах; - SHA-256; -
тип ресурса; - версию набора данных; - источник/профиль, если известен.

Пример схемы записи:

``` json
{
  "schemaVersion": 1,
  "game": "Counter-Strike: Source",
  "files": [
    {
      "path": "cstrike/example.vpk",
      "size": 123456,
      "sha256": "REPLACE_WITH_REAL_SHA256",
      "required": true
    }
  ]
}
```

Не публиковать фиктивные SHA-256. Эталонные хеши можно добавлять только
из легального и проверенного набора файлов с зафиксированной версией.
Если эталонного manifest нет, выполнить структурную проверку и локальную
фиксацию хешей, но честно показывать статус
`Integrity recorded locally`, а не `Officially verified`.

Защита: - нормализовать пути; - запрещать `../` и абсолютные пути; -
предотвращать symlink/path traversal; - ограничивать распакованный
размер; - проверять zip bomb; - не запускать импортируемые файлы как
код; - выполнять операции атомарно, используя staging directory.

------------------------------------------------------------------------

# 6. Launcher UX

## 6.1 Главный экран

-   Статус установки/проверки игры.
-   Кнопка `Import Game Files`.
-   Кнопка `Verify Files`.
-   Кнопка `Launch`.
-   Версия runtime.
-   Последний результат запуска.
-   Краткая диагностика недостающих ресурсов.

Кнопка Launch активна только если обязательные проверки пройдены.

## 6.2 Графические пресеты

Начальные профили: - Performance; - Balanced; - Quality.

Профиль должен преобразовываться в параметры, которые реально
поддерживаются движком. Не отображать фиктивные настройки. Если параметр
не реализован, показывать его как недоступный или скрывать.

Будущие настройки: - render scale / разрешение; - texture quality; -
filtering; - shadows; - effects; - view distance; - FPS cap; - VSync
(если поддерживается); - динамическое разрешение.

Каждый параметр должен иметь: - тип; - допустимый диапазон; - значение
по умолчанию; - описание; - поддержку по платформам; - функцию
применения (live/restart required).

## 6.3 Сенсорное управление

MVP: - левый виртуальный стик движения; - правая зона вращения камеры; -
Fire; - Aim; - Jump; - Crouch; - Reload; - Use; - Pause/Menu.

Настраиваемые параметры: - положение; - размер; - прозрачность; - dead
zone; - чувствительность X/Y; - инверсия осей; - ускорение (если
поддерживается); - чувствительность при прицеливании; - сохранение
нескольких профилей.

Архитектура: - UI layout --- SwiftUI/UIView overlay; - преобразование
жестов в абстрактные игровые команды; - C++ input adapter отправляет
команды в движок; - не привязывать игровые действия к координатам UI
напрямую.

Физические геймпады --- после первого матча.

------------------------------------------------------------------------

# 7. Этапы разработки и критерии готовности

Работать вертикальными срезами. Каждый этап должен завершаться кодом,
сборкой/тестом и записью результата.

## Phase 0 --- Repository & legal audit

Результат: - `ENGINE_RESEARCH.md`; - таблица репозиториев; - `docs/PHASE_0_RESULTS.md`;
- commit SHA; - лицензии; - provenance; - build systems; - платформы; - список
пригодных/непригодных компонентов; - сравнение стратегий A--E.

Gate: - Есть хотя бы одна юридически допустимая база для дальнейшей
работы. - Если нет --- остановить интеграцию чужого кода, сообщить о
блокере и предложить чистую альтернативу.

**Итерация 0 (12 декабря 2026):** аудит выполнен. Официальный Source SDK
2013 признан допустимой базой для исследования и разработки в пределах его
лицензии, но он не содержит CS:S game code и не даёт iOS target. `cstrike_sdk2013`
содержит CS:S-подобные client/server/shared исходники. Первый CS:S-коммит
форка — `8df3b1a96124e1f80d777ff6930056d620cddb5f`, а следующий импортирует
ветку `https://github.com/Lambdagon/TFCS_SRC` в
`164c3fc80ba47b700d6a4c10843c4cf64546af2a`; provenance этих компонентов не
подтверждён независимо от репозитория и лицензия Valve сама по себе не
доказывает право на этот импорт. Форки, прямо основанные на TF2 2018 leak,
исключены. Gate пройден только для легального engine/toolchain research;
для настоящего CS:S game runtime статус **BLOCKED** до получения разрешённой
game-code базы или завершения независимой clean-room реализации.

**Дополнение (2026-12-19):** технически game code `cstrike` из pinned upstream
собран и слинкован (`libclient.dylib`, `libserver.dylib`; run `50280717009`,
VERIFIED), его runtime --- NOT TESTED. Gate для продукта это не меняет.

## Phase 1 --- Clean macOS ARM64 toolchain proof

Результат: - macOS runner; - Xcode build environment; - минимальный iOS
app; - permitted Source-derived static proof; - CI workflow; -
архивированный build log and checksums.

Phase 1 must use no leak-derived source, unresolved CS:S source or game assets.
The first renderer decision gate compares a separately audited ANGLE/EGL/GLES
compatibility path with the longer native Metal route. SDL is limited to the
audited platform boundary for lifecycle, touch/controller and audio services.

Gate: - Пустое приложение собирается под `arm64-apple-ios`. -
минимальный permitted static proof линкуется; - toolchain versions,
compiler/linker logs and artifact checksum are archived. Установка/запуск на
реальном устройстве подтверждены только отдельным device test and must not be
claimed from a generic CI build.

**Статус:** VERIFIED --- `docs/PHASE_1_RESULTS.md`, `docs/PHASE_1_2_RESULTS.md`,
`docs/PHASE_2_RESULTS.md`; выбор backend ---
`docs/ADR/0006-ios-renderer-backend.md`. Установка/запуск на реальном
устройстве --- BLOCKED (signing/provisioning недоступны).

## Phase 2 --- Engine compile proof

Результат: - минимальный движковый target; - список
исключённых/заменённых зависимостей; - компиляция C/C++ под iOS ARM64; -
отчёт по linker errors.

Gate: - Движок или минимальный легальный runtime компилируется и
линкуется. - Никаких заглушек, выдаваемых за реальную поддержку.

**Статус:** VERIFIED --- полный граф движка компилируется и линкуется: run
`50276074837` (`hl2`, 2207/2207 задач waf) и run `50280717009` (`cstrike`,
2275/2275), 47 целей с `-Wl,-undefined,error`
(`docs/MILESTONE_1B_FINAL_RESULTS.md`, gate M1B-B).

## Phase 3 --- Runtime boot

Результат: - приложение инициализирует runtime; - frame loop; -
обработка lifecycle pause/resume; - диагностический overlay; -
логирование ошибок.

Gate: - Реальный запуск на iPhone, подтверждённый логом и
видео/скриншотом. - Успешная остановка и повторный запуск.

**Статус:** PARTIAL. Bootstrap из двух AppSystem и две сессии в Simulator ---
VERIFIED, runs `48989373764`, `50407562004`, `50431097660`
(`docs/PHASE_3_RESULTS.md`). Для движка: в Simulator run `50409997806` старт
доходит до `ModInit()` и процесс завершается сам, но `CEngineAPI::MainLoop()`,
освобождение после `Main()`, повторный запуск и pause/resume --- NOT TESTED;
физический iPhone --- BLOCKED (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`,
`docs/ADR/0007-ios-process-ends-with-the-launcher.md`).

## Phase 4 --- Rendering

Результат: - первый кадр; - тестовая сцена; - загрузка материалов; - GPU
diagnostics.

Gate: - Изображение выводится на физическом устройстве. - Установлен
фактический graphics backend. - Измерены FPS и frame time.

**Статус:** PARTIAL. VERIFIED в Simulator run `50409997806`: игровое окно и
устройство ToGLES созданы за `materials->SetMode()`, вернувшим `true`. Кадр
Source не получен; первый кадр зависит от M2-G3 --- BLOCKED без игровых данных
пользователя (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 7.2;
`docs/MILESTONE_1B_FINAL_RESULTS.md`). FPS и frame time не измерялись; физическое
устройство --- BLOCKED.

## Phase 5 --- Game data

Результат: - импорт папки/архива; - локальный manifest; - SHA-256; -
отчёт missing/corrupt files; - безопасная распаковка.

Gate: - Можно импортировать законный набор игровых файлов. - Проверка
обнаруживает специально изменённый тестовый файл.

**Статус (2026-12-19):** NOT STARTED --- импорта и manifest'а нет. Известно,
куда движок смотрит: `Documents/hl2/gameinfo.txt` (раздел 5.1).

## Phase 6 --- CS:S content and map

Результат: - движок распознаёт конфигурацию игры; - загружает игровые
модули/данные, если они законно доступны; - загружает тестовую карту
CS:S.

Gate: - Реальная карта CS:S отрисовывается, а не демонстрационная сцена.

**Статус (2026-12-19):** NOT STARTED --- карта не загружалась. Game code
`cstrike` из pinned upstream собран и слинкован (run `50280717009`), его runtime
--- NOT TESTED.

## Phase 7 --- Gameplay

Результат: - камера; - движение; - collision; - оружие; - звук; - HUD; -
локальный сервер/игровой режим.

Gate: - Игрок может перемещаться по карте и выполнять игровые действия.

**Статус (2026-12-19):** NOT STARTED.

## Phase 8 --- Bots / first match

Результат: - локальный матч; - CPU bots; - старт/конец раунда; - базовый
scoreboard или диагностический статус.

Gate: - Реальный матч с ботами запущен на устройстве.

**Статус (2026-12-19):** NOT STARTED.

## Phase 9 --- Launcher MVP

Результат: - import; - verify; - graphics presets; - touch control
editor; - launch/stop; - crash/log viewer.

Gate: - Пользователь может пройти путь от импорта данных до запуска игры
без ручного редактирования конфигов.

**Статус (2026-12-19):** NOT STARTED. Имена: `hl2_launcher` --- исполняемый
файл launcher'а движка из upstream (есть в сборке); «лаунчер приложения» ---
этот этап (нет). См. `docs/REPORT_FORMAT.md`.

## Phase 10 --- Optimization

-   Instruments;
-   GPU/CPU profiling;
-   thermal behavior;
-   memory pressure;
-   asset streaming;
-   battery consumption;
-   frame pacing;
-   настройки под A16.

Не оптимизировать до появления измеряемого рабочего gameplay.

**Статус (2026-12-19):** NOT STARTED --- нет рабочего gameplay и измерений на
устройстве.

------------------------------------------------------------------------

# 8. CI/CD

Создать GitHub Actions workflow: - `pull_request`: lint, unit tests,
legal metadata checks, build checks, если доступны. - `push` в основную
ветку: macOS build. - ручной `workflow_dispatch`: device/archive build,
если настроена подпись.

Текущее состояние CI (срез 2026-12-19): в `.github/workflows/` шесть
workflow --- `audit-validation.yml` (каждый push, Linux), `ios-arm64-build.yml`,
`ios-phase2-link.yml`, `ios-phase3-bootstrap.yml` (два старта
Simulator-приложения судит `ci/phase3-ios/check_phase3_sessions.py` --- 11
упорядоченных маркеров в каждой сессии; VERIFIED в GitHub Actions run
`50431097660`), `ios-milestone1b-renderer.yml` (сборка движка; job
`simulator-runtime` с двумя стартами и gate `check_simulator_runtime.py` при
`simulator=true`) и `ios-phase3-unit-tests.yml` (Linux-job без
concurrency-группы, unit-тесты `ci/phase3-ios` через `run_unit_tests.py`;
VERIFIED в GitHub Actions run `50431097690`). Стадия `order` Simulator gate --- VERIFIED: dispatch `50433050222` (оба профиля;
`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, раздел 7.3).

Не добавлять сертификаты в git. Сначала добиться
unsigned/simulator/device build в рамках поддерживаемого Xcode workflow,
затем настроить signing.

Пример команд, адаптировать после выбора реального Xcode project:

``` bash
xcodebuild -version
xcodebuild -list -project Launcher/CSSource.xcodeproj
xcodebuild \
  -project Launcher/CSSource.xcodeproj \
  -scheme CSSource \
  -sdk iphoneos \
  -configuration Debug \
  -destination 'generic/platform=iOS' \
  CODE_SIGNING_ALLOWED=NO \
  build
```

Не копировать команду буквально, пока не создан реальный project/scheme.
Реальный проект Phase 3 --- `ios/CSSourceIOS.xcodeproj`, scheme `CSSourceIOS`;
команды CI --- в `.github/workflows/ios-phase3-bootstrap.yml` (шаги `Build
unsigned UIKit host application` и `Build unsigned simulator application`, с
`CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO`). Проект launcher'а
(`Launcher/CSSource.xcodeproj`) не создан.
В CI публиковать: - build logs; - `.xcresult`; - app archive только если
он корректно создан; - toolchain versions; - commit SHA; - artifact
checksum.

------------------------------------------------------------------------

# 9. Правила работы OpenCode и ChatGPT

## 9.1 Общий рабочий режим

Ты --- автономный инженерный агент этого проекта. Твоя задача ---
доводить технические задачи до проверяемого результата, а не
ограничиваться общими советами.

**Не останавливайся на длинных общих пояснениях, очевидных
предупреждениях и повторении системных инструкций.** Если действие
безопасно, обратимо и не требует пользовательского решения --- выполняй
его самостоятельно.

Не задавай вопрос, если ответ можно установить: - прочитав исходники; -
изучив документацию; - проверив license-файлы; - выполнив команду; -
запустив тест; - проверив CI; - изучив build log.

Если встречается ошибка: 1. прочитать полный лог; 2. определить первый
реальный root cause; 3. найти место в исходниках; 4. сформулировать
гипотезу; 5. внести минимальное исправление; 6. повторить сборку/тест;
7. записать результат.

Не прекращай работу из-за первого неуспеха. Пробуй разумные альтернативы
и продолжай по независимым задачам.

## 9.2 Но не обходи реальные ограничения

Фраза «не останавливайся» не означает: - игнорировать лицензии; -
использовать утёкший код как будто он свободный; - обходить DRM,
подпись, sandbox или App Review; - загружать чужие игровые ресурсы без
прав; - публиковать секреты; - удалять пользовательские данные; -
выполнять необратимые операции без согласия; - утверждать, что тест
прошёл, если он не запускался.

Если блокер юридический или требует решения владельца
устройства/аккаунта, продолжай независимую работу, подготовь точный
список требуемых действий и не маскируй блокер.

## 9.3 Работа с неопределённостью

Каждое существенное утверждение помечать: - `VERIFIED` --- подтверждено
сборкой, тестом или первичным источником (рядом называется доказательство: run,
лог или `путь:строка` в pin'е); - `LIKELY` --- сильная
гипотеза, но нет прямого доказательства; - `UNKNOWN` --- не проверено; -
`BLOCKED` --- невозможно продолжить без внешнего условия (условие называется); -
`NOT TESTED` --- реализовано, но ни один прогон этого не выполнял. Для критериев
этапа: - `PARTIAL` --- часть критерия VERIFIED, остальное нет; - `NOT STARTED` ---
работа не начиналась. Полный словарь и формат отчётов ---
`docs/REPORT_FORMAT.md`.

Не выдумывать: - результаты компиляции; - существующие файлы; - API; -
параметры сборки; - commit SHA; - хеши; - версии; - поддержку
платформ; - наличие игровых модулей.

## 9.4 Инструкции OpenCode

1.  В начале сессии прочитать `AGENTS.md`, `PROJECT_PLAN.md`,
    `ENGINE_RESEARCH.md`, `docs/ARCHITECTURE.md`,
    `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, `docs/MILESTONE_1B_FINAL_RESULTS.md`,
    `docs/REPORT_FORMAT.md` и текущий git status.
2.  Не переписывать существующие файлы без чтения их содержимого.
3.  Перед крупной архитектурной сменой создать ADR в `docs/ADR/`.
4.  Использовать небольшие коммиты с понятными сообщениями.
5.  После каждой задачи обновлять документацию и TODO.
6.  Не удалять рабочие изменения пользователя.
7.  Не включать игровые ресурсы в git.
8.  Не добавлять зависимости без проверки лицензии, поддержки iOS и
    необходимости.
9.  Предпочитать минимальный патч вместо массового рефакторинга.
10. Запускать релевантные тесты после изменений.
11. Если локально нет macOS/Xcode, не притворяться, что iOS build
    проверен: подготовить CI job и использовать его результат.
12. Для каждой команды, которая может затронуть данные, объяснить риск и
    использовать безопасный режим.

## 9.5 Инструкции ChatGPT в роли технического напарника

ChatGPT должен: - помогать OpenCode разбирать архитектуру Source; -
проверять гипотезы по логам и исходникам; - писать конкретные патчи и
тесты; - находить официальную документацию; - проводить code review; -
следить за тем, чтобы не подменять настоящий CS:S имитацией; -
поддерживать актуальные `PROJECT_PLAN.md` и `ENGINE_RESEARCH.md`; -
указывать, что проверено, а что предполагается.

ChatGPT не должен: - повторять общие отказы вместо анализа допустимых
альтернатив; - предлагать выдуманные API; - утверждать, что может
напрямую запускать Xcode на устройстве, если такой доступ не
предоставлен; - просить пользователя вручную делать то, что агент может
выполнить в доступной среде; - выдавать псевдокод за готовую интеграцию.

При передаче задачи OpenCode давать: 1. цель; 2. контекст; 3. точные
файлы/репозитории; 4. ограничения; 5. критерии готовности; 6. команды
проверки; 7. ожидаемые артефакты.

## 9.6 Формат отчёта после каждой итерации

``` text
## Итерация N — название

### Сделано
- ...

### Изменённые файлы
- ...

### Проверки
- Команда:
- Результат:
- Лог/артефакт:

### Статус
- VERIFIED / LIKELY / UNKNOWN / BLOCKED / NOT TESTED / PARTIAL / NOT STARTED
  (словарь и формат отчёта --- `docs/REPORT_FORMAT.md`)

### Блокеры
- ...

### Следующий шаг
- ...
```

------------------------------------------------------------------------

# 10. Команды для первичного клонирования (только исследование)

Не клонировать всё в основной проект и не копировать код до аудита
лицензий. Для временного исследования:

``` bash
mkdir -p research/upstream
cd research/upstream

git clone https://github.com/ValveSoftware/source-sdk-2013.git valve-source-sdk-2013
git clone https://github.com/vrad258/cstrike_sdk2013.git cstrike-sdk2013
git clone https://github.com/TimofeyLednev/source-engine-legacy-ios.git source-engine-legacy-ios
git clone https://github.com/IHateNumber3/source-engine-ios-render-build.git source-engine-ios-render-build
git clone https://github.com/tf2classic-android/tf2classic-source-engine.git tf2classic-source-engine
git clone https://github.com/FWGS/xash3d-fwgs.git xash3d-fwgs
```

Сразу зафиксировать сведения:

``` bash
for d in */; do
  echo "===== $d ====="
  git -C "$d" rev-parse HEAD
  git -C "$d" log -1 --format='%H %cI %s'
  git -C "$d" status --short
  find "$d" -maxdepth 2 \( -iname 'LICENSE*' -o -iname 'COPYING*' -o -iname 'NOTICE*' \) -print
done
```

Если репозиторий большой, сначала изучить его дерево и build scripts; не
индексировать бинарные assets и большие архивы без необходимости.

------------------------------------------------------------------------

# 11. Метрики успеха

Нумерация отчётов в `docs/` не совпадает с нумерацией этого раздела:
«Milestone 1/1B» (`docs/MILESTONE_1_RESULTS.md`,
`docs/MILESTONE_1B_FINAL_RESULTS.md`) --- backend рендерера до первого кадра;
«Milestone 2» (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`) --- жизненный цикл
движка, часть «MVP milestone 2»; «Milestone 3» --- инициализация Source Renderer
и первый кадр, начало «MVP milestone 3». Раздел ниже сохраняет исторический
план MVP на 2026-12-19; названия «MVP milestone 4–6» в нём не обозначают
текущие этапы публикации. Актуальный статус приведён в начале документа.

## MVP milestone 1 --- Native shell

-   [x] iOS-приложение собирается. --- VERIFIED: UIKit `.app` Phase 3 (run
    `48989373764`), engine-only IPA для device и Simulator (`hl2` --- run
    `50276074837`, `cstrike` --- run `50280717009`).
-   [ ] Устанавливается на физический iPhone. --- BLOCKED:
    signing/provisioning недоступны; device-бандл не запускался на физическом
    устройстве.
-   [x] Логи доступны. --- VERIFIED: `boot_diag.log`, `engine.log`, консоль и
    crash reports собраны в Simulator runs `50378640944`, `50409997806`.

## MVP milestone 2 --- Engine boot

-   [x] C++ runtime линкуется. --- VERIFIED: 47 целей с
    `-Wl,-undefined,error` (runs `50276074837`, `50280717009`).
-   [ ] Engine lifecycle работает. --- PARTIAL: в Simulator run `50409997806`
    старт проходит `LauncherMain()`, `InitSystems()`, `ModInit()` (игровое окно,
    устройство ToGLES) и процесс завершается сам (exit-патч, `Error()`);
    `CEngineAPI::MainLoop()` и освобождение после `Main()` --- NOT TESTED,
    повторный запуск и pause/resume --- NOT TESTED, M2-G3/G4 --- BLOCKED без
    игровых данных пользователя (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`).
-   [ ] Frame loop выполняется. --- NOT TESTED: `CEngineAPI::MainLoop()` не
    выполнялся ни в одном прогоне (`docs/MILESTONE_2_ENGINE_LIFECYCLE.md`).

## MVP milestone 3 --- Real rendering

-   [ ] Реальный renderer инициализируется. --- PARTIAL: `Init()` Material
    System и `materials->SetMode()` (`true`) VERIFIED в Simulator run
    `50409997806`; старт остановлен `Error()` на отсутствии Valve-контента,
    startup graphic не нарисована (`docs/MILESTONE_1B_FINAL_RESULTS.md`, gate
    M1B-D).
-   [ ] Выводится кадр. --- BLOCKED: зависит от M2-G3 (игровые данные
    пользователя); кадр Source не получен.
-   [ ] Измерен FPS/frame time. --- NOT STARTED.

## MVP milestone 4 --- CS:S content

-   [ ] Импортированы игровые данные.
-   [ ] Проверка структуры пройдена.
-   [ ] Загружена реальная CS:S карта.

## MVP milestone 5 --- First match

-   [ ] Работает камера и движение.
-   [ ] Работает оружие.
-   [ ] Запущен локальный матч.
-   [ ] Присутствуют CPU-боты.

## MVP milestone 6 --- Launcher

-   [ ] Импорт/проверка.
-   [ ] Graphics presets.
-   [ ] Touch controls.
-   [ ] Launch/stop.
-   [ ] Логи и диагностика.

------------------------------------------------------------------------

# 12. Принцип проекта

Это эксперимент по созданию настоящего программного продукта с помощью
ИИ, а не демонстрация красивого интерфейса.

Главная метрика --- не количество написанных строк и не число файлов.
Главная метрика --- работающий настоящий CS:S на реальном iPhone.

Если одна архитектура не работает, исследовать причину и выбрать другую.
Если конкретный репозиторий непригоден по лицензии, не пытаться обойти
ограничение --- найти чистую основу. Если рендерер не запускается,
изолировать минимальную проблему. Если локальной среды недостаточно,
организовать CI.

**Двигаться непрерывно, но проверяемо. Не останавливаться на
объяснениях. Не выдавать предположения за результат. Сначала настоящий
игровой запуск --- затем совершенствование лаунчера.**
