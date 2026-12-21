# CS:S iOS — Counter-Strike: Source на iPhone ARM64

[English version](README.en.md)

Экспериментальный нативный порт Counter-Strike: Source (Source Engine 1). Проверенная конфигурация: физический iPhone ARM64, сборка с минимумом iOS 16.0, `GAME=cstrike RENDERER=d3d9metal`. Результаты ниже относятся к проверенному устройству, а не ко всем моделям iPhone или версиям iOS.

## Статус

| Этап | Статус | Подтверждение |
|---|---|---|
| Milestone 1 | **VERIFIED** | Сборка, линковка и запуск нативного хоста; [отчёт](docs/MILESTONE_1_RESULTS.md) |
| Milestone 2 | **VERIFIED** | Загрузка игровых модулей, инициализация Source и переход в интерактивное меню на iPhone; [состояние](docs/PROJECT_STATE.md) |
| Milestone 3 | **VERIFIED** | Видимый игровой мир, локальный матч и движение, завершение встроенного бенчмарка; [отчёт](docs/MILESTONE_3_RESULTS.md) |
| Milestone 4 | **PARTIAL** | Фиксация рабочего состояния, подготовка публикации и проверка инфраструктуры; [критерии](docs/MILESTONE_4_RESULTS.md) |
| Beta-1 / Beta-2 / Release Candidate | **NOT STARTED** | Следующие самостоятельные этапы |

На сборке **2.59.1** подтверждены устранение розово-чёрных заглушек сенсорных кнопок и восстановление отображения воды в проверенной сцене. Встроенный `test_hardware` показал **59,55 FPS** в одном прогоне; это результат конкретного устройства и настроек. Сборка: [GitHub Actions #50775182883](https://github.com/GeORgick777/cssource-ios/actions/runs/50775182883).

## Сборка и установка

- Следуй [инструкции](docs/IOS_BUILD.md) для iPhoneOS на `macos-15`: выбери `game=cstrike`, `d3d9metal=true`, `simulator=false`. Упаковка upstream по умолчанию сохраняет ToGL+ANGLE; устройство проверялось с D3D9Metal.
- Публичная CI-сборка предоставляет диагностику. Этот репозиторий не распространяет готовые IPA. Для установки собственной сборки нужны подходящие подпись и provisioning; при обновлении сохраняй `com.v0idx9.sourceengine.cstrike` и идентичность подписи.
- Собственные игровые данные размещаются в `Documents` приложения; игровые библиотеки входят в подписанный `.app`. Данные игры, секреты и необработанные журналы устройства в репозиторий не входят.

Рендерер: `shaderapidx9` → `libd3d9metal.a` → Metal, с `CAMetalLayer` от SDL2. CI получает закреплённые исходники и применяет патчи проекта. Исторические проверки Simulator сохранены в документации.

## Ограничения

Подтверждён локальный матч. Матч с ботами, сетевой режим, отдельная положительная и отрицательная проба VPK, повторный холодный запуск после штатного выхода и переходы foreground/background требуют отдельных аппаратных проверок. Сейчас сенсорные кнопки используют текстовый fallback при отсутствии иконок; полноценный импорт данных и настройка управления не входят в проверенный срез. Права на распространение собранного движка рассматриваются отдельно от доступности исходных патчей.

## Репозиторий и проверки

| Путь | Назначение |
|---|---|
| `ci/phase3-ios/` | 407 regression-тестов; патчи, сценарии сборки и проверки |
| `.github/workflows/` | CI для устройства, исторических сборок Simulator и тестов |
| `ios/CSSourceIOS/` | Исследовательский UIKit-хост ранних этапов |
| `docs/` | Проверки устройства, история и архитектурные решения |

Тесты: `python ci/phase3-ios/run_unit_tests.py` (Python 3.13, закреплённое дерево upstream с `thirdparty`, PyYAML). Подготовка окружения описана в инструкции по сборке.

## Документация

- `docs/IOS_BUILD.md`, `docs/TOOLCHAIN.md`
- `docs/ARCHITECTURE.md`, `docs/DEPENDENCY_STATUS.md`, `docs/ADR/0008-device-d3d9metal.md`
- `docs/MILESTONE_1_RESULTS.md`, `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`, `docs/MILESTONE_3_RESULTS.md`, `docs/MILESTONE_4_RESULTS.md`
- `docs/PROJECT_STATE.md`, `docs/LEGAL_AND_LICENSES.md`, `PROJECT_PLAN.md`

## Лицензия и благодарности

Оригинальные компоненты проекта — `ci/`, `Scripts/`, workflow'ы GitHub Actions, `ios/`,
документация и оба README — распространяются по лицензии Apache License 2.0 (файл `LICENSE`;
область действия — в `NOTICE`). Сторонние компоненты сохраняют свои лицензии. Правила работы
с открытыми источниками — политика владельца проекта от 19 декабря 2026 г.: её дословный текст,
реестр внешних компонентов с происхождением, версиями, лицензиями и условиями использования —
`docs/LEGAL_AND_LICENSES.md`.

Благодарности авторам и исходным проектам, на которых основана эта работа:

- Valve Software — [Source Engine](https://github.com/ValveSoftware/source-sdk-2013) и
  Counter-Strike: Source;
- [nillerusr/source-engine](https://github.com/nillerusr/source-engine) и
  [IHateNumber3/source-engine-ios-render-build](https://github.com/IHateNumber3/source-engine-ios-render-build) —
  дерево движка и iOS-сборка рендера, из которых собирается приложение;
- [libsdl-org/SDL](https://github.com/libsdl-org/SDL) — SDL2;
- [google/angle](https://github.com/google/angle) и [kivy/angle-builder](https://github.com/kivy/angle-builder) —
  ANGLE и собранные для iOS фреймворки;
- [athei/mtld3d](https://github.com/athei/mtld3d), [kanapitsas/mtld3d](https://github.com/kanapitsas/mtld3d) и
  [kanapitsas/source-recomp](https://github.com/kanapitsas/source-recomp) — Direct3D 9 на Metal и
  порт Source на iPhone;
- [HorrorPills/tf2mt](https://github.com/HorrorPills/tf2mt) и [cmer81/cssilicon](https://github.com/cmer81/cssilicon) —
  запуск игр Source на Apple Silicon;
- [KhronosGroup/MoltenVK](https://github.com/KhronosGroup/MoltenVK) и [doitsujin/dxvk](https://github.com/doitsujin/dxvk) —
  слои Vulkan и Direct3D 9;
- [TimofeyLednev/source-engine-legacy-ios](https://github.com/TimofeyLednev/source-engine-legacy-ios),
  [tf2classic-android/tf2classic-source-engine](https://github.com/tf2classic-android/tf2classic-source-engine),
  [vrad258/cstrike_sdk2013](https://github.com/vrad258/cstrike_sdk2013),
  [FWGS/xash3d-fwgs](https://github.com/FWGS/xash3d-fwgs) — исследованные порты и деревья;
- [Python](https://www.python.org/), [PyYAML](https://github.com/yaml/pyyaml) и [waf](https://waf.io/).

Благодарности не заменяют лицензионные уведомления: обязательные уведомления названы в реестре
`docs/LEGAL_AND_LICENSES.md`.

## Дорожная карта

После завершения Milestone 4: **Beta-1 → Beta-2 → Release Candidate**. Beta-1 и Beta-2 — отдельные этапы разработки; RC — заключительная подготовка к релизу.
