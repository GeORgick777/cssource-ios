# CS:S iOS — Counter-Strike: Source на iPhone ARM64

[English version](README.en.md) · [Руководство игрока](docs/PLAYER_GUIDE.md)

> Эта ветка сохраняет историческую сборку. Руководство ниже описывает текущий пользовательский профиль; проверенные настройки старой сборки могут отличаться.

Нативный экспериментальный порт Counter-Strike: Source на iPhone. На физическом iPhone запущен локальный матч с ботами. В порте есть настраиваемое сенсорное управление, три режима экрана и мониторинг производительности.

## Установка и первый матч

1. **Требования:** iPhone ARM64, iOS 16.0 или новее, файлы своей установленной копии Counter-Strike: Source. Кандидат 3.0.5 запускался на `iPhone15,2` с iOS 27.2.1; iOS 16.0 — минимум пакета.
2. **Скачать и установить:** публичного IPA пока нет. После публикации готовый `.ipa` и указания по установке появятся в [GitHub Releases](https://github.com/GeORgick777/cssource-ios/releases). Для закрытого теста используй выданную проектом ссылку. Кандидат 3.0.5 требует штатной переподписи и provisioning; подписанный пакет можно установить через [Xcode Device Hub](https://developer.apple.com/documentation/xcode/managing-apps-on-devices#Install-apps-on-devices).
3. **Добавь данные:** после установки один раз открой **SourceEngine**. В **Файлы → На моём iPhone → SourceEngine** скопируй каталог `cstrike` из своей копии игры. Проверь, что `gameinfo.txt` лежит непосредственно в `cstrike`, а все части VPK остались вместе. Игровые материалы в IPA не входят.
4. **Начни матч:** в стартовом диалоге оставь **Display Mode → Auto** и нажми **Start**. В главном меню выбери **Create Server**, карту `cs_office` и запусти локальную игру. В матче кнопка настроек открывает раскладку, чувствительность и режим огня. **PERF** в главном меню управляет оверлеем.

При обновлении сначала скопируй данные приложения в безопасное место, затем установи новую версию поверх прежней. Сохрани Bundle ID `com.v0idx9.sourceengine.cstrike` и прежнюю идентичность подписи. Подробности: [руководство игрока](docs/PLAYER_GUIDE.md).

## Статус

| Возможность | Статус | Подтверждение |
|---|---|---|
| Интерактивное меню и игровой кадр | **VERIFIED** | [Аппаратный прогон 2.59.1](docs/ARCHITECTURE.md#проверки-на-устройстве) |
| Локальный матч с ботами | **VERIFIED** | `cs_office`, 10 ботов, журнал 3.0.3; [сводка прогонов](docs/ARCHITECTURE.md#проверки-на-устройстве) |
| Фиксированная кнопка огня | **VERIFIED** | Принята на 3.0.2; тот же патч входит в 3.0.5 |
| Экран, звук и жизненный цикл | **PARTIAL** | D3D9Metal и повторные загрузки карты подтверждены на одном iPhone. Матрица экранов, Bluetooth и возврат из фона требуют проверки |
| Онлайн и голосовой чат | **NOT TESTED** | Онлайн не подтверждён; модуля `vaudio_opus` в пакете 3.0.5 нет |
| Публичный pre-release | **NOT STARTED** | Пока доступны только закрытые тестовые пакеты |

## Репозиторий и проверки

| Путь | Назначение |
|---|---|
| `ci/phase3-ios/` | 405 regression-тестов; патчи, сценарии сборки и проверки |
| `.github/workflows/` | CI для устройства, исторических сборок Simulator и тестов |
| `ios/CSSourceIOS/` | Исследовательский UIKit-хост ранних этапов |
| `docs/` | Руководство игрока, архитектура и лицензии |

## Документация

- [`docs/PLAYER_GUIDE.md`](docs/PLAYER_GUIDE.md) — установка, экран, управление и PERF.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — как работает порт.
- [`docs/README.md`](docs/README.md) — руководство игрока, архитектура и лицензии.
- [`docs/LEGAL_AND_LICENSES.md`](docs/LEGAL_AND_LICENSES.md) — лицензии и происхождение.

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

Этапы Beta завершены. Следующие шаги: сверка состава и лицензий релиза, затем лаунчер Source 1 и подготовка первого публичного pre-release. Текущий кандидат использует стартовый диалог перед входом в игру.
