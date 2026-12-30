# Политика использования open-source источников и реестр внешних компонентов

Дата: 2026-12-19. Относится к каждому стороннему компоненту, который исследуется,
интегрируется или собирается в составе CSSource-iOS. Срез: локальная история после
`af93129cba` (published — `b10aa71e0b0d…`), upstream pin `efda7d36…`, submodule
`thirdparty` — `c5b901ec…`. Проверяется тестом `ci/phase3-ios/test_legal_licenses.py`,
который выполняется в CI вместе с остальными unit-тестами.

Дополнение Milestone 2.1 (2026-12-19): профиль D3D9METAL — запись 5.2.6 (`libd3d9metal.a`
профиля) и `patch_d3d9metal_profile.py` в перечне скриптов раздела 5.2; см. [архитектуру порта](ARCHITECTURE.md).

Раздел 1 содержит дословную политику использования открытых источников. Остальные разделы описывают лицензию оригинального кода, сторонние компоненты и условия распространения.

Это инженерный учёт происхождения.

## 1. Политика использования open-source источников (владелец проекта, 2026-12-19)

Текст ниже — дословная копия политики владельца проекта.
Тест `ci/phase3-ios/test_legal_licenses.py` сверяет её с контрольной суммой.
Политику меняет только владелец проекта. Реестр внешних компонентов ведётся
по разделу 8 политики (раздел 4 этого документа).

<!-- policy:open-source-usage:begin -->
ПОЛИТИКА ИСПОЛЬЗОВАНИЯ OPEN-SOURCE ИСТОЧНИКОВ CSSOURCE-IOS

1. Основной принцип

Проект CSSource-iOS разрабатывается с использованием открытых технических источников и сторонних компонентов.

Цель — максимально использовать существующие инженерные решения, алгоритмы, архитектуры, реализации и доступный исходный код, если это допускается применимыми правами и условиями соответствующих лицензий.

Не вводи искусственных ограничений на исследование сторонних проектов.

Не отказывайся от технически подходящего решения только потому, что его источник использует GPL, LGPL, Apache, MIT, Zlib или другую признанную лицензию открытого программного обеспечения.

Не рассматривай GPL как запрет на использование кода. Это лицензия, разрешающая использование, изменение и распространение при соблюдении её условий.

2. Лицензия собственного кода проекта

Предпочтительная лицензия для оригинальных компонентов CSSource-iOS — Apache License 2.0.

Она применяется к тем частям проекта, авторские права на которые принадлежат разработчикам CSSource-iOS и которые не содержат компонентов с несовместимыми условиями лицензирования.

Apache-2.0 выбрана как разрешительная лицензия с явным патентным грантом и возможностью широкого использования, модификации и распространения собственного кода.

Не распространяй эту лицензию автоматически на сторонние компоненты и производные работы, для которых действуют другие условия лицензирования.

Если архитектура проекта или выбранные сторонние компоненты требуют иной общей лицензии, подготовь сравнительный анализ и ADR. Не изменяй лицензию всего проекта без обоснования.

3. Максимально широкое исследование источников

Разрешается и поощряется:

* глубокое изучение открытых репозиториев;
* анализ исходного кода;
* исследование архитектуры;
* анализ алгоритмов и структур данных;
* изучение графических backend;
* исследование исправлений и коммитов;
* сравнение реализаций;
* изучение зависимостей;
* запуск доступных тестов и сборок;
* анализ поведения компонентов;
* извлечение технических решений;
* самостоятельная реализация подходящих механизмов;
* интеграция компонентов, использование которых допускается их лицензиями.

Не ограничивай исследование только README и документацией. Изучай реальные исходники.

4. Интеграция стороннего кода

Для каждого стороннего компонента устанавливай фактические условия использования.

Если лицензия разрешает интеграцию, не запрещай её искусственно.

Для каждого интегрируемого компонента необходимо:

1. Установить источник и точную версию.
2. Определить применимую лицензию.
3. Сохранить авторские права и лицензионные уведомления.
4. Выполнить необходимые требования по NOTICE и указанию изменений.
5. Проверить совместимость с лицензиями других включённых компонентов.
6. Зафиксировать происхождение интегрированного кода.
7. Добавить компонент в реестр сторонних зависимостей.
8. Проверить условия распространения исходников и бинарных сборок.

Не требуется отказываться от GPL-компонента только ради сохранения Apache-2.0 для собственного кода. Если GPL-компонент технически необходим, исследуй варианты его корректной интеграции, лицензирования и распространения.

Если объединённое приложение должно распространяться по условиям GPL, оцени возможность и последствия такого решения, а не исключай компонент автоматически.

5. Источники с неустановленной лицензией

Отсутствие распознанной лицензии не означает автоматического запрета на исследование.

Такие источники можно изучать в полном объёме:

* архитектуру;
* алгоритмы;
* структуру;
* поведение;
* интерфейсы;
* исправления;
* технические подходы;
* результаты тестирования.

Однако не считай публичную доступность исходников разрешением на копирование и распространение конкретных фрагментов.

Перед прямым переносом кода установи права на соответствующие файлы и их происхождение.

Если правовое основание не подтверждено, рассматривай самостоятельную реализацию технической идеи как отдельный вариант.

6. Особое правило для nillerusr/source-engine

Учитывай заявленное происхождение проекта от утечки TF2 2018 года.

Не делай вывод о наличии прав на распространение исходников Valve только на основании публичного размещения форка.

Проведи отдельный анализ происхождения кода, авторских прав и применимых разрешений.

При этом не ограничивай техническое исследование архитектуры и поведения проекта.

Не переноси код из такого источника в распространяемую часть CSSource-iOS без подтверждённого правового основания.

7. Разделение компонентов

Если разные компоненты имеют разные лицензии, сохраняй их самостоятельное лицензирование там, где это допускает архитектура.

Исследуй возможность разделения:

* отдельных библиотек;
* самостоятельных backend;
* независимых модулей;
* динамических и статических компонентов;
* отдельных процессов;
* адаптеров и интерфейсов.

Не используй искусственное разделение только для обхода требований лицензии. Реальная архитектура и характер взаимодействия компонентов имеют значение.

8. Реестр и документация

Веди docs/LEGAL_AND_LICENSES.md.

Для каждого источника фиксируй:

* название;
* URL;
* автора;
* commit или release;
* лицензию;
* используемые компоненты;
* фактически перенесённые файлы;
* изменения;
* зависимости;
* обязательные уведомления;
* условия распространения.

В обеих версиях README добавляй благодарности авторам и ссылки на исходные проекты.

Благодарности не заменяют обязательные лицензионные уведомления.

9. Главное правило для разработки

Не отказывайся от технически подходящего решения только из-за того, что его источник использует другую открытую лицензию.

Сначала исследуй источник, оцени техническую ценность и установи применимые условия.

После этого выбери наиболее эффективный законный способ использования:

* прямую интеграцию;
* адаптацию;
* отдельный компонент;
* самостоятельную реализацию;
* либо отказ с конкретным обоснованием.

Приоритет — получение реально работающего CSSource-iOS с максимально широким использованием доступных открытых инженерных наработок и корректным соблюдением прав авторов.
<!-- policy:open-source-usage:end -->

SHA-256 текста политики (UTF-8, LF): `1f12fefa37068c20c72c8fddfe43620d3034c11133891874f83ca01a1936f689`.

## 3. Лицензия собственного кода

| Вопрос | Решение |
|---|---|
| Лицензия оригинальных компонентов | Apache License 2.0 — файл `LICENSE` в корне репозитория |
| Происхождение текста | скачан 2026-12-19 с `https://www.apache.org/licenses/LICENSE-2.0.txt`: 11358 байт, SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`; последовательность слов совпадает с копией SPDX (`spdx/license-list-data`, `text/Apache-2.0.txt`) |
| Область действия | оригинальные компоненты (раздел 5.1): `ci/`, `Scripts/`, `.github/`, `ios/`, `docs/`, `README.md`, `README.en.md`; уведомление — файл `NOTICE` |
| Не входит в область | код upstream и сторонних библиотек (их исходников в репозитории нет), игровые данные |
| Сторонние компоненты | Apache-2.0 автоматически на них не распространяется; каждый сохраняет свою лицензию (политика, раздел 2) |
| Смена общей лицензии | только через сравнительный анализ и ADR (политика, раздел 2) |
| Заголовки в файлах | исходники, скрипты и workflow'ы заголовков лицензии не содержат: поиск `Copyright`, `SPDX`, `Licensed under`, `All rights reserved` по отслеживаемым файлам на `af93129cba` находит эти слова только в `*.md` (**VERIFIED**: `git grep` по отслеживаемым файлам); `NOTICE` — уведомление о происхождении |

## 4. Реестр внешних компонентов: правила ведения

1. Каждая запись реестра содержит одиннадцать полей политики (раздел 8): название, URL,
   автор, commit или release, лицензия, используемые компоненты, фактически перенесённые
   файлы, изменения, зависимости, обязательные уведомления, условия распространения.
2. Пустых полей нет. Где ничего нет — «0» или «—»; где не установлено — **UNKNOWN** с
   причиной. Других статусов клетка не подменяет.
3. Компонент вносится в реестр тем же изменением, которое его добавляет или начинает
   использовать.
4. «Перенесённые файлы» — число файлов, скопированных в репозиторий. Исходники движка и
   библиотек в репозиторий не копируются: CI клонирует их на раннере, а изменения вносит
   скриптами при сборке. Исключение одно — контракт хоста `libd3d9metal.a` (запись 5.2.6): один
   файл zlib-лицензии, скопированный без изменений.
5. Категории: 5.1 — оригинальный код; 5.2 — входы сборки приложения; 5.3 — инструменты CI;
   5.4 — источники только для исследования (код не используется).
6. Формат записи: карточка «Поле — Значение» (5.1, 5.2) или строка широкой таблицы с теми
   же одиннадцатью столбцами (5.3). Тест `ci/phase3-ios/test_legal_licenses.py`
   проверяет обе формы.

## 5. Реестр

### 5.1 Оригинальный код

#### 5.1 CSSource-iOS — оригинальные компоненты

| Поле | Значение |
|---|---|
| Название | CSSource-iOS — оригинальные компоненты |
| URL | https://github.com/GeORgick777/cssource-ios |
| Автор | владелец проекта и участники CSSource-iOS |
| Commit / release | ветка `main`; срез — `git ls-files` на `af93129cba` |
| Лицензия | Apache-2.0 (`LICENSE` в корне; политика, раздел 2); область действия — раздел 3 этого документа |
| Используемые компоненты | `ci/` (53 файлов), `Scripts/` (2), `.github/` (6), `ios/` (6), `docs/` (26), корневые `.gitignore`, `README.md`, `README.en.md` — 99 файлов на `af93129cba`; вместе с политикой добавлены `LICENSE`, `NOTICE` и `ci/phase3-ios/test_legal_licenses.py`; профиль D3D9METAL (Milestone 2.1) добавляет `ci/phase3-ios/patch_d3d9metal_profile.py`, `ci/phase3-ios/check_d3d9metal_profile.py`, `ci/phase3-ios/test_d3d9metal_profile.py`, `ci/phase3-ios/build_d3d9metal.sh`, 12 оригинальных файлов модуля `ci/phase3-ios/d3d9metal/` (13-й файл каталога — перенесённый, запись 5.2.6), проверки `ci/phase3-ios/check_d3d9metal_composition.py` и `ci/phase3-ios/mutation_check_d3d9metal.py` |
| Перенесённые файлы | — (это и есть оригинальный код) |
| Изменения | — |
| Зависимости | внешние компоненты — разделы 5.2 и 5.3 |
| Обязательные уведомления | `LICENSE` и `NOTICE` при распространении; изменённые файлы — с заметкой об изменении (раздел 4(b) Apache-2.0) |
| Условия распространения | Apache-2.0: использование, изменение и распространение при сохранении лицензии и уведомлений; условия для сторонних компонентов — в их записях |

### 5.2 Входы сборки приложения

#### 5.2.1 `IHateNumber3/source-engine-ios-render-build` — закреплённый upstream сборки

| Поле | Значение |
|---|---|
| Название | `IHateNumber3/source-engine-ios-render-build` — дерево Source Engine 1, закреплённый upstream сборки |
| URL | https://github.com/IHateNumber3/source-engine-ios-render-build |
| Автор | IHateNumber3 (форк); исходный код — Valve Corporation; дерево произведено от `nillerusr/source-engine` (заявленное происхождение — утечка TF2 2018) |
| Commit / release | `efda7d36c57215bcb0f1e676341e77c448b91a90` |
| Лицензия | файл `LICENSE` в корне дерева — «SOURCE 1 SDK LICENSE» (Valve; начинается словами «THIS DOCUMENT DESCRIBES A CONTRACT BETWEEN YOU AND VALVE»; SHA-256 текста blob `HEAD:LICENSE` с LF — `224f468d7358f94a09d42f6d783e146b498468322c2ac2ff3b9180eb3ba3ce6f`); `togles/linuxwin/dxabstract.cpp:1-23` — «TOGL CODE LICENSE» (Valve, 2011–2014, разрешение в стиле MIT); в корне есть `thirdpartylegalnotices.txt`; GitHub API — NOASSERTION. Правовое основание распространять это дерево у проекта не подтверждено — **UNKNOWN** (политика, раздел 6) |
| Используемые компоненты | вся сборка движка: 47 целей waf через `scripts/ios/package-ipa.sh` (`--ios --togles --angle`); submodule `thirdparty`; скрипты `scripts/ios/`; файл `waf` |
| Перенесённые файлы | 0 — исходники в репозиторий не копируются; CI клонирует закреплённый commit на раннере |
| Изменения | изменения вносит при сборке `scripts/ios/build-deps.sh` (запись 5.2.2), 12 скриптов `ci/phase3-ios/patch_*.py` шага патчей workflow, `ci/phase3-ios/generate_spawn_helper_header.py` и `ci/tier1-ios/apply_ios_patches.py`; профиль D3D9METAL (Milestone 2.1) — 13-й скрипт `ci/phase3-ios/patch_d3d9metal_profile.py`: 49 точечных правок в 20 файлах дерева, 11 сайтов в `materialsystem/shaderapidx9/shaderapidx8.cpp` и каталог `materialsystem/shaderapidx9/d3d9metal` (13 файлов; записи 5.1 и 5.2.6); полный перечень скриптов — конец раздела 5.2. Скрипты содержат короткие строки upstream как anchor'ы для поиска (пример — `ci/phase3-ios/patch_ios_exit_after_launcher.py:44-50`); суммарный объём фрагментов не измерялся — **UNKNOWN** |
| Зависимости | submodule `thirdparty` (`c5b901ecef515ea068fa8b8a19ca5cd5353905cb`), ANGLE, waf 2.0.26, Apple SDK, Python |
| Обязательные уведомления | при распространении — `LICENSE`, `thirdpartylegalnotices.txt`, уведомления об авторских правах, перечень изменённых файлов |
| Условия распространения | **UNKNOWN**: подтверждённого правового основания распространять это дерево у проекта нет; исследование и сборки политикой не ограничиваются; публичные артефакты CI — раздел 6 |

#### 5.2.2 `nillerusr/source-thirdparty` — submodule `thirdparty` (исходные тексты сторонних библиотек)

| Поле | Значение |
|---|---|
| Название | `nillerusr/source-thirdparty` — submodule `thirdparty` закреплённого upstream |
| URL | https://github.com/nillerusr/source-thirdparty |
| Автор | nillerusr и авторы входящих библиотек |
| Commit / release | `c5b901ecef515ea068fa8b8a19ca5cd5353905cb` (gitlink в закреплённом дереве) |
| Лицензия | у каждой библиотеки своя — таблица ниже; файла лицензии в корне submodule нет |
| Используемые компоненты | `scripts/ios/build-deps.sh` собирает zlib, libpng, libjpeg, freetype, curl и SDL2 (`SDL2.framework`); `wscript:555-560` добавляет include-пути curl, fontconfig и freetype для Android и iOS; остальные — таблица ниже |
| Перенесённые файлы | 0 — submodule инициализируется на раннере |
| Изменения | своим кодом — нет; скрипт upstream `scripts/ios/build-deps.sh` при сборке правит `zlib/zutil.c` (`scripts/ios/build-deps.sh:74-80`), `libpng/pngpriv.h` (`scripts/ios/build-deps.sh:111-115`), `SDL-src/CMakeLists.txt` (`scripts/ios/build-deps.sh:188-191`) |
| Зависимости | CMake, `scripts/ios/ios.toolchain.cmake`, iOS SDK |
| Обязательные уведомления | тексты лицензий и уведомления об авторских правах каждой библиотеки, входящей в сборку (перечень — после инвентаризации состава); для изменённых файлов — отметка об изменении по требованиям их лицензий |
| Условия распространения | по лицензии каждой библиотеки; openal-soft — LGPL-2.0: если входит в приложение, выполняются условия LGPL; итог для приложения — **UNKNOWN** (Milestone 2.2) |

Библиотеки submodule. Версии, тексты лицензий и строки читаются в закреплённом дереве (**VERIFIED**); использование — по `wscript`-файлам закреплённого дерева и `scripts/ios/build-deps.sh` (**VERIFIED**), кроме отмеченного:

| Каталог | Версия | Лицензия и файл | Кто использует в сборке |
|---|---|---|---|
| `SDL-src` | 2.0.17 (`SDL-src/include/SDL_version.h:60-62`) | zlib-лицензия SDL (`SDL-src/LICENSE.txt`) | `scripts/ios/build-deps.sh:176-265`: CMake → `libSDL2.a` → `SDL2.framework`; при сборке `scripts/ios/build-deps.sh:188-191` удаляет из `SDL-src/CMakeLists.txt` строки с `-Wdeclaration-after-statement` |
| `SDL` | заголовки 2.0.17 (`SDL/SDL_version.h:60-62`) | zlib-лицензия SDL (`SDL/SDL_copying.h`) | каталог заголовков; include-пути — только вне iOS: `wscript:566` (ветка Android, `wscript:561-567`) и `wscript:589` (ветка win32, `wscript:584-589`) |
| `libpng` | 1.6.38.git (`libpng/png.h:281`) | PNG Reference Library License version 2 (`libpng/LICENSE`) | `scripts/ios/build-deps.sh:117`: CMake → `libpng.a`; при сборке `scripts/ios/build-deps.sh:111-115` правит `libpng/pngpriv.h`: убирает `TARGET_OS_MAC` из условия |
| `libjpeg` | 9a 19-Jan-2014 (`libjpeg/jversion.h:12`) | лицензия IJG (`libjpeg/README:118-139`; файла LICENSE в каталоге нет) | `scripts/ios/build-deps.sh:132`: CMake → `libjpeg.a` |
| `freetype` | 2.11.0 (`freetype/include/freetype/freetype.h:4731-4733`) | FreeType License (FTL) или GPLv2 — на выбор использующего (`freetype/LICENSE.TXT:13-26`) | `scripts/ios/build-deps.sh:143`: CMake → `libfreetype2.a`; include-путь `wscript:559` (Android и iOS, `wscript:555-560`) |
| `curl` | 7.79.0-DEV (`curl/include/curl/curlver.h:33`) | лицензия curl, разрешение в стиле MIT (`curl/COPYING:8-10`) | `scripts/ios/build-deps.sh:158`: CMake → `libcurl.a`; include-путь `wscript:557` (Android и iOS, `wscript:555-560`) |
| `zlib` | 1.2.11 (`zlib/zlib.h:40`) | zlib-лицензия, текст в заголовке (`zlib/zlib.h:4-20`; файла LICENSE в каталоге нет) | `scripts/ios/build-deps.sh:82`: CMake → `libz.a`; при сборке `scripts/ios/build-deps.sh:74-80` добавляет `#include <stdio.h>` в `zlib/zutil.c` с комментарием об изменении |
| `openal-soft` | 1.21 (`openal-soft/CMakeLists.txt:150-151`) | LGPL-2.0 (`openal-soft/COPYING:1-3`) | include-путь `wscript:564` — только в ветке Android (`wscript:561-567`); `scripts/ios/build-deps.sh` библиотеку не собирает; что попадает в приложение — **UNKNOWN** до инвентаризации состава (Milestone 2.2) |
| `fontconfig` | **UNKNOWN** (версия не установлена) | лицензия fontconfig, разрешение в стиле MIT (`fontconfig/COPYING:12-20`); файл COPYING перечисляет также MIT-уведомления `fontconfig/src/fcatomic.h` и `fontconfig/src/fcfoundry.h` и public domain `fontconfig/src/fcmd5.h` | include-путь `wscript:558` (Android и iOS, `wscript:555-560`); `scripts/ios/build-deps.sh` библиотеку не собирает; что попадает в приложение — **UNKNOWN** до инвентаризации состава (Milestone 2.2) |
| `minimp3` | **UNKNOWN** (номер версии в заголовке не указан) | CC0 1.0 Universal (`minimp3/LICENSE:1`; `minimp3/minimp3.h:5-7`) | `wscript:55` (подпроект `engine/voice_codecs/minimp3`), `engine/voice_codecs/minimp3/wscript:27` |
| `stb` | у каждого файла своя версия в первой строке (`stb/stb_image.h:1` — v2.19, `stb/stb_truetype.h:1` — v1.19) | public domain (слова «public domain» в первой строке заголовков `stb/*.h`) | `bitmap/wscript:44`; какие заголовки включает код движка — **UNKNOWN** |
| `protobuf-2.6.1` | 2.6.1 (имя каталога) | BSD (`protobuf-2.6.1/LICENSE:1-8`) | ссылок на каталог в `wscript`-файлах закреплённого дерева вне `thirdparty` нет (**VERIFIED**: поиск по всем 61 файлам); используется ли — **UNKNOWN** |
| `libedit-3.1` | 3.1 (имя каталога) | BSD (`libedit-3.1/COPYING:1-8`) | проверка `pkg-config` `wscript:427` — для dedicated-сервера и не для iOS (`wscript:422`); в iOS-сборке **LIKELY** не используется |
| `android` | — (три заголовка `android/jpeglib`) | **UNKNOWN** (тексты лицензий заголовков не исследованы) | ссылок в `wscript`-файлах закреплённого дерева нет (**VERIFIED**: поиск); относится к Android — **LIKELY**; в iOS-сборке не используется — **LIKELY** |

#### 5.2.3 ANGLE — собранные для iOS `libEGL.framework` и `libGLESv2.framework` (GLES → Metal)

| Поле | Значение |
|---|---|
| Название | ANGLE — предварительно собранные `libEGL.framework` и `libGLESv2.framework` для iPhoneOS и Simulator |
| URL | https://github.com/kivy/angle-builder/releases/tag/chromium-7151_rev1 (исходный проект — https://github.com/google/angle) |
| Автор | Google и участники ANGLE; сборки — CI проекта kivy/angle-builder |
| Commit / release | release `chromium-7151_rev1` (`scripts/ios/fetch-angle.sh:16`): `angle-iphoneos-arm64.tar.gz` (SHA-256 `d2f50d8a0e1678a121bd76dcef42de1b7c2dd7c91cf18736345790d28ce13564`), `angle-iphonesimulator-arm64.tar.gz` (SHA-256 `dc9ea8ca2d2db99d374085bc30895f421553f75dbfe98cb0eb518b562320d29b`) |
| Лицензия | файл «ANGLE LICENSE» в архиве release: наличие — **VERIFIED** (список файлов закреплённого архива ANGLE), текст BSD-style — **LIKELY** (`ci/phase3-ios/verify_angle_assets.py:46`); GitHub API для `google/angle` — NOASSERTION |
| Используемые компоненты | фреймворки libEGL и libGLESv2, заголовки EGL, GLES2, GLES3, KHR (`scripts/ios/fetch-angle.sh`; include-путь `wscript:267`) |
| Перенесённые файлы | 0 — скачиваются при сборке; контроль — `ci/phase3-ios/verify_angle_assets.py` |
| Изменения | нет |
| Зависимости | Metal (iOS SDK) |
| Обязательные уведомления | файл LICENSE из архива — при распространении бинарных сборок |
| Условия распространения | BSD-style по тексту LICENSE в архиве; SHA-256 файла лицензии — в отчёте `ci/phase3-ios/verify_angle_assets.py` |

#### 5.2.4 Фреймворки Apple SDK

| Поле | Значение |
|---|---|
| Название | Фреймворки Apple SDK (UIKit, Foundation, OpenGLES, Metal и другие) |
| URL | https://developer.apple.com/support/terms/ |
| Автор | Apple Inc. |
| Commit / release | Xcode 16.4, iPhoneOS SDK 18.5 образа `macos-15`; состав образа меняет GitHub |
| Лицензия | лицензия Apple SDK (проприетарная, входит в Xcode) |
| Используемые компоненты | линковка приложения и библиотек движка |
| Перенесённые файлы | 0 |
| Изменения | — |
| Зависимости | Xcode |
| Обязательные уведомления | условия Apple Developer Program License Agreement |
| Условия распространения | по условиям соглашения Apple |

#### 5.2.5 waf — система сборки дерева upstream

| Поле | Значение |
|---|---|
| Название | waf 2.0.26 (файл `waf` в корне закреплённого дерева) |
| URL | https://waf.io/ |
| Автор | Thomas Nagy, 2005–2018 |
| Commit / release | файл `waf` закреплённого дерева `efda7d36c57215bcb0f1e676341e77c448b91a90`; SHA-256 `18b3666c19e1a1f04c58a6308eed8e4f24c3969264c83715ec040931a0b9b02b` |
| Лицензия | BSD-style (`waf:3-30`) |
| Используемые компоненты | `./waf configure`, `./waf build` при сборке движка |
| Перенесённые файлы | 0 |
| Изменения | `ci/phase3-ios/patch_waf_continue_on_error.py`, `ci/phase3-ios/patch_waf_missing_vscript.py` меняют поведение сборки |
| Зависимости | Python |
| Обязательные уведомления | уведомление об авторских правах при распространении исходников waf |
| Условия распространения | в состав приложения не входит |

#### 5.2.6 `kanapitsas/mtld3d` — `libd3d9metal.a`, Direct3D 9 на Metal профиля D3D9METAL

| Поле | Значение |
|---|---|
| Название | `kanapitsas/mtld3d` — `libd3d9metal.a`, реализация Direct3D 9 на Metal для нативного хоста (профиль D3D9METAL движка) |
| URL | https://github.com/kanapitsas/mtld3d (форк https://github.com/athei/mtld3d) |
| Автор | Alexander Theissen (athei) — код и файл `LICENSE`; форк — kanapitsas (ветка `feat/native-host`) |
| Commit / release | `101f37d3d45c760e95e20176f758b9d309c23885`; пакет `d3d9metal` версии 0.15.1 (`native/Cargo.toml`) |
| Лицензия | Zlib: файл `LICENSE` в корне («Copyright (c) 2026 Alexander Theissen», три условия); `license = "Zlib"` в `native/Cargo.toml`; GitHub API: Zlib |
| Используемые компоненты | профиль D3D9METAL (Milestone 2.1; сборка по умолчанию — ToGL, профиль выбирается `RENDERER=d3d9metal` скрипта `scripts/ios/package-ipa.sh`): статическая библиотека `libd3d9metal.a` — цель `native-ios` Makefile (`cargo build --profile release --target aarch64-apple-ios` в каталоге `native/`), её собирает `ci/phase3-ios/build_d3d9metal.sh` и кладёт в `lib/darwin/aarch64/` дерева движка; линкует её только цель waf `materialsystem/shaderapidx9` вместе с фреймворками Metal, QuartzCore, Foundation, MetalFX, CoreVideo, CoreFoundation; контракт хоста — заголовок из поля «Перенесённые файлы». Сборка на macOS и запуск на устройстве — **VERIFIED**, job `cstrike-d3d9metal`, #50775182883 и [проверки на устройстве](ARCHITECTURE.md#проверки-на-устройстве) |
| Перенесённые файлы | 1 — `native/include/d3d9metal.h` → `ci/phase3-ios/d3d9metal/d3d9metal.h` (5381 байт, SHA-256 `c45f02357dc4d36a218e3b88fdca67c43ccc6bba1e6f306123a0dc1360d19a89`, blob `f1936c77fd6489a81d4ce716e5def2958dcaf7f4`), побайтно без изменений; при сборке устанавливается как `materialsystem/shaderapidx9/d3d9metal/d3d9metal.h`. Подлинность файла при каждом применении проверяет `ci/phase3-ios/patch_d3d9metal_profile.py` (хэш содержимого и blob id против commit) |
| Изменения | перенесённый файл не меняется. Остальные 12 файлов `ci/phase3-ios/d3d9metal/` — оригинальный код проекта (запись 5.1): ни один не совпадает побайтно ни с одним файлом HEAD клона mtld3d, закреплённого дерева или `thirdparty` (**VERIFIED**: сравнение blob id) |
| Зависимости | стабильный Rust (edition 2024, `rust-version = "1.99"`), target `aarch64-apple-ios`, Xcode с iPhoneOS SDK; crate'ы по `native/Cargo.lock` (полный перечень здесь не приводится); iOS 16.0 — `IPHONEOS_DEPLOYMENT_TARGET` в `native/.cargo/config.toml`, поэтому профиль собирается и упаковывается с минимумом 16.0 |
| Обязательные уведомления | при распространении бинарной сборки с библиотекой — уведомление об авторском праве, перечень условий и отказ от гарантий файла `LICENSE` в документации и/или материалах к сборке; из распространения исходников уведомление не удаляется (условие 3 zlib). Автор назван в `NOTICE`, обе README благодарят проект |
| Условия распространения | zlib-лицензия: использование, изменение и распространение (включая коммерческое) разрешены; нельзя выдавать происхождение за своё и изменённую версию — за оригинальную. Библиотека в репозиторий не включается — собирается из закреплённого commit при сборке; проверенная сборка 2.59.1 передана адресно; права на публичное распространение всего IPA не установлены |

Скрипты, изменяющие дерево upstream при сборке (код upstream в репозиторий не копируется):
`patch_d3d9metal_profile.py` (профиль D3D9METAL — запись 5.2.6; применяется отдельно от шага
патчей workflow, до или после него — с его скриптами он даёт одно и то же дерево),
`patch_ios_default_game.py` (M2.2: private device build only; adds bundle metadata, a launcher default, argument validation and an opt-in VPK probe without importing third-party files),
`patch_ios_mobile_input.py` and `patch_ios_performance.py` (device-only integration; install original code from `ci/phase3-ios/mobile/` into the disposable Source tree),
`patch_mtld3d_ios_texture_trace.py` (частная сборка iPhoneOS: трассировка создания текстур и финальных render passes в `unix/unix/src/encoder.rs` и `unix/unix/src/metal/texture.rs`; проверка поддержки BC в `unix/shared/src/mtl.rs`, `unix/unix/src/metal/{device,texture}.rs` и `windows/d3d9/src/{direct3d9,device}.rs` в одноразовом снимке mtld3d из записи 5.2.6; pin, лицензия и ABI хоста сохраняются; файлы в репозиторий не переносятся),
`patch_devshot_local_player.py`, `patch_ios_angle_bundle_load.py`, `patch_ios_exit_after_launcher.py`, `patch_ios_fatal_error_markers.py`, `patch_ios_simulator.py`, `patch_ios_skip_reexec.py`, `patch_ios_unattended.py`, `patch_non_portal_vscript.py`, `patch_point_template_portal_apis.py`, `patch_vscript_guard.py`, `patch_waf_continue_on_error.py`, `patch_waf_missing_vscript.py`, `ci/phase3-ios/apply_phase3_patches.py`, `ci/phase3-ios/generate_spawn_helper_header.py`
и `ci/tier1-ios/apply_ios_patches.py` (`ci/tier1-ios/patches/` отслеживаемых файлов не содержит).

### 5.3 Инструменты CI

| Название | URL | Автор | Commit / release | Лицензия | Используемые компоненты | Перенесённые файлы | Изменения | Зависимости | Обязательные уведомления | Условия распространения |
|---|---|---|---|---|---|---|---|---|---|---|
| Python | https://www.python.org/ | Python Software Foundation | 3.13 в CI (`actions/setup-python`) | Python Software Foundation License Version 2. — файл `LICENSE` репозитория `python/cpython` (ветка `main` на 2026-12-19; GitHub API: NOASSERTION, ключ «other») | unit-тесты и скрипты `ci/`, `Scripts/` | 0 | — | — | — | в состав приложения не входит |
| PyYAML | https://github.com/yaml/pyyaml | Kirill Simonov и участники | 6.0.3 (ставится в workflow unit-тестов) | `MIT` (по данным GitHub API) | разбор workflow в unit-тестах | 0 | — | Python | — | в состав приложения не входит |
| `actions/setup-python` | https://github.com/actions/setup-python | GitHub | `a26af69be951a213d495a4c3e4e4022e16d87065` (v5) | `MIT` (по данным GitHub API) | workflow'ы GitHub Actions | 0 | — | GitHub Actions | — | в состав приложения не входит |
| `actions/upload-artifact` | https://github.com/actions/upload-artifact | GitHub | `ea165f8d65b6e75b540449e92b4886f43607fa02` (v4.6.2) | `MIT` (по данным GitHub API) | публикация артефактов сборки (раздел 6) | 0 | — | GitHub Actions | — | в состав приложения не входит |
| Образы раннеров GitHub Actions | https://github.com/actions/runner-images | GitHub | `ubuntu-latest`, `macos-15`; состав образа меняет GitHub | `MIT` (по данным GitHub API); входящее ПО (Xcode, iOS SDK) — по своим лицензиям | среда выполнения CI | 0 | — | — | — | в состав приложения не входит |

## 6. Условия распространения: фактическое состояние

Срез Milestone 4: публичные workflow выгружают логи, отчёты и контрольные суммы. Архивы готовых сборок доступны только в частной конфигурации; для IPA также необходимо установить право на его распространение. Таблица ниже сохраняет состояние на 2026-12-19 и не описывает действующие правила CI.

| Факт | Статус | Доказательство |
|---|---|---|
| Релизов нет: GitHub API `repos/GeORgick777/cssource-ios/releases` возвращает пустой список | **VERIFIED** | ответ API на 2026-12-19: `[]` |
| Исходники движка и сторонних библиотек в репозитории не хранятся | **VERIFIED** | 99 отслеживаемых файлов на `af93129cba` — все оригинальные (раздел 5.1); движок и `thirdparty` клонируются при сборке |
| CI собирает движок из закреплённого upstream и делает артефакты публичного репозитория доступными на время их хранения | **VERIFIED** | таблица ниже — шаги `upload-artifact` в `.github/workflows/*.yml` |
| Артефакт публичного репозитория может скачать любой вошедший в GitHub пользователь | **LIKELY** | правило GitHub Actions для публичных репозиториев; в этом проекте не проверялось |
| Правовое основание распространять код закреплённого upstream | **UNKNOWN** | политика, раздел 6: подтверждённого основания у проекта нет |

Артефакты workflow'ов (из файлов workflow на 2026-12-19):

| Workflow | Когда запускается | Артефакты (пути; хранение) | Код из закреплённого upstream |
|---|---|---|---|
| `audit-validation.yml` | любой push (также `pull_request`) | — | нет |
| `ios-arm64-build.yml` | push, меняющий `.github/workflows/ios-arm64-build.yml`, `ci/ios-arm64-proof/**`, `ci/tier1-ios/**` | `ios-tier1-arm64-${{ github.sha }}` (`build/ios-tier1`; 14 дней) | да — tier1 из исходников upstream |
| `ios-milestone1b-renderer.yml` | push, меняющий `.github/workflows/ios-milestone1b-renderer.yml`, `ci/phase3-ios/**` | `ios-milestone1b-renderer-${{ github.sha }}` (`build/phase3`; 30 дней); `ios-milestone1b-simulator-${{ github.sha }}` (`build/phase3/sim`; 30 дней) | да — `ipa/game-*.ipa`: приложение с движком из закреплённого upstream |
| `ios-phase2-link.yml` | push, меняющий `.github/workflows/ios-phase2-link.yml`, `ci/tier1-ios/**`, `ci/tier0-ios/**`, `ci/vstdlib-ios/**`, `ci/phase2-ios/**` | `ios-phase2-arm64-${{ github.sha }}` (`build/ios-tier1`, `build/ios-tier0`, `build/ios-vstdlib`, `build/ios-link-probe`, `build/phase2`; 14 дней) | да — tier1, tier0, vstdlib из исходников upstream |
| `ios-phase3-bootstrap.yml` | push, меняющий `.github/workflows/ios-phase3-bootstrap.yml`, `ci/phase3-ios/**`, `ios/**`, `ios/CSSourceIOS.xcodeproj/**`, `ci/phase3-ios/audit_renderer_backend.py` | `ios-phase3-bootstrap-${{ github.sha }}` (`build/ios-tier1`, `build/ios-tier0`, `build/ios-vstdlib`, `build/ios-phase3`, `build/phase3`, `build/xcode-derived/Build/Products/Release-iphoneos/CSSourceIOS.app`, `build/xcode-derived-simulator/Build/Products/Release-iphonesimulator/CSSourceIOS.app`; 14 дней) | да — библиотеки tier1, tier0, vstdlib из исходников upstream; `CSSourceIOS.app` — оригинальный хост |
| `ios-phase3-unit-tests.yml` | push, меняющий `.github/workflows/ios-phase3-unit-tests.yml`, `.github/workflows/audit-validation.yml`, `.github/workflows/ios-milestone1b-renderer.yml`, `.github/workflows/ios-phase3-bootstrap.yml`, `ci/phase3-ios/**`, `ci/tier1-ios/apply_ios_patches.py`, `ios/CSSourceIOS/**`, `docs/**`, `README.md`, `README.en.md`, `LICENSE`, `NOTICE` | — | нет |

Профиль D3D9METAL (Milestone 2.1) в CI не собирается. Оба job workflow renderer'а вызывают
скрипты патчей по именам, без glob'а (device job — `.github/workflows/ios-milestone1b-renderer.yml:93-121`,
job Simulator — `.github/workflows/ios-milestone1b-renderer.yml:311-336`); `ci/phase3-ios/patch_d3d9metal_profile.py`
в этом списке нет, шага сборки `libd3d9metal.a` нет ни в одном workflow, поэтому артефакты CI —
это ToGL-сборка (запись 5.2.3), без библиотеки mtld3d — **VERIFIED** (чтение файлов
`.github/workflows/*.yml` на 2026-12-19).

Открытые вопросы владельцу проекта (решение не блокирует инженерную работу; до решения
состав артефактов не меняется):

1. **Публичные CI-артефакты с бинарным кодом upstream.** Каждый push, меняющий
   `ci/phase3-ios/**`, запускает renderer и Phase 3 workflow: появляются новые артефакты с
   движком, собранным из закреплённого upstream. Считать ли это распространением, для
   которого раздел 6 политики требует правового основания? Варианты: оставить как есть;
   публиковать только логи и контрольные суммы, не публикуя IPA и библиотеки; ограничить
   доступ к репозиторию.
2. **Игровой код CS:S.** Компонент, из которого берётся игровой код, не выбран; права на
   добавленный код `vrad258/cstrike_sdk2013` — **UNKNOWN** (раздел 7, «unresolved
   provenance»).
3. **Состав IPA и условия LGPL.** Что из `thirdparty` попадает в приложение и выполняются
   ли при этом условия openal-soft (LGPL-2.0), устанавливается инвентаризацией состава —
   Milestone 2.2; сейчас **UNKNOWN**.

## 8. Сопровождение

1. Политика меняется только владельцем проекта в разделе 1;
  контрольная сумма обновляется в том же изменении.
2. Новый сторонний компонент — новая запись реестра с одиннадцатью полями в том же
   изменении; выбор способа использования (ADOPT, ADAPT, REIMPLEMENT, REJECT) описывается
   в ADR и отмечается в записи.
3. Изменение pin'а upstream или `thirdparty` меняет разделы 5.2 и 6 в том же изменении.
4. Устаревшая запись не удаляется: в неё добавляется дата и новое состояние.
5. Что проверяет тест `ci/phase3-ios/test_legal_licenses.py`: контрольную сумму
   политики; заполненность одиннадцати полей; соответствие
   записанных pin'ов и контрольных сумм ANGLE константам сборки
   (`ci/phase3-ios/audit_renderer_backend.py`); наличие каждого скрипта правок в реестре;
   файлы лицензий и версии библиотек, названные в реестре, — в закреплённом дереве;
   неизменность исторической записи; текст `LICENSE`; благодарности в обеих README.
