# Политика использования open-source источников и реестр внешних компонентов

Дата: 2026-12-19. Относится к каждому стороннему компоненту, который исследуется,
интегрируется или собирается в составе CSSource-iOS. Срез: локальная история после
`af93129cba` (published — `b10aa71e0b0d…`), upstream pin `efda7d36…`, submodule
`thirdparty` — `c5b901ec…`. Проверяется тестом `ci/phase3-ios/test_legal_licenses.py`,
который выполняется в CI вместе с остальными unit-тестами.

Дополнение Milestone 2.1 (2026-12-19): профиль D3D9METAL — запись 5.2.6 (`libd3d9metal.a`
профиля) и `patch_d3d9metal_profile.py` в перечне скриптов раздела 5.2; состояние профиля —
`docs/M2_1_HANDOFF.md`.

Документ состоит из трёх частей. Раздел 1 — **политика владельца проекта**: нормативный
текст, дословно; агенты его не редактируют. Разделы 3–6 — лицензия собственного кода,
**реестр внешних компонентов** и фактические условия распространения. Раздел 7 —
**историческая запись** аудита лицензий Phase 0 (2026-12-12): сохранена дословно, с датой
и её соотношением с политикой.

Это инженерный учёт происхождения, а не юридическое заключение. Статусы фактов — по
`docs/REPORT_FORMAT.md`.

## 1. Политика использования open-source источников (владелец проекта, 2026-12-19)

Текст ниже — дословная копия политики владельца проекта. Та же копия находится в
`AGENTS.md`; тест `ci/phase3-ios/test_legal_licenses.py` сверяет обе копии между собой и
с контрольной суммой. Политику меняет только владелец проекта — одновременно в обоих
файлах. Реестр внешних компонентов ведётся по разделу 8 политики (раздел 4 этого
документа).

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

## 2. Что политика меняет в правилах проекта

| Вопрос | Аудит Phase 0 (2026-12-12) и ранние документы | Действующее правило (с 2026-12-19) |
|---|---|---|
| Исследование источников | «Their code, patches, build scripts and derived modifications must not be incorporated» (раздел 7); «Do not copy or vendor code from the leak-derived forks» (ADR 0001, решение 3) | Исследование не ограничивается: исходники, архитектура, алгоритмы, исправления, сборки и тесты (политика, разделы 3 и 6). Код деревьев, произведённых от `nillerusr/source-engine`, не переносится в распространяемую часть без подтверждённого правового основания (политика, раздел 6) |
| Лицензии открытых проектов | единых правил не было; по Xash3D — «a new component-level audit» | GPL, LGPL, Apache, MIT, Zlib и другие признанные лицензии — условия использования, а не запрет (политика, разделы 1 и 4); совместимость лицензий проверяется (раздел 4, пункт 5) |
| Лицензия собственного кода | не была определена (файла `LICENSE` не было) | Apache-2.0 для оригинальных компонентов (политика, раздел 2; раздел 3 этого документа) |
| Учёт зависимостей | аудит как отчёт Phase 0 | реестр обязателен: 11 полей на каждый интегрируемый компонент, запись вносится в том же изменении (политика, разделы 4 и 8; раздел 4 этого документа) |
| Игровой код CS:S (`vrad258/cstrike_sdk2013`) | права на добавленный код **UNKNOWN**; «BLOCKED … until CS:S game-code rights are established or a clean-room implementation is produced» | факт без изменений: права **UNKNOWN**. Исследование и использование как инвентаря модулей не ограничены; прямой перенос — после установления прав (политика, раздел 5). Способ использования выбирается из интеграции, адаптации, отдельного компонента или самостоятельной реализации (политика, раздел 9); clean-room не является решением по умолчанию (`AGENTS.md`). Решение остаётся за владельцем проекта |
| Игровые данные Valve | вне репозитория и IPA; импорт данных пользователя | без изменений (политика этого не меняет) |

В ADR 0001, ADR 0003, `docs/ARCHITECTURE.md` и `docs/REPOSITORY_COMPARISON.md` стоит
примечание 2026-12-19 с отсылкой к политике; прежние формулировки сохранены как
историческая запись и действуют в той части, где не противоречат политике.

## 3. Лицензия собственного кода

| Вопрос | Решение |
|---|---|
| Лицензия оригинальных компонентов | Apache License 2.0 — файл `LICENSE` в корне репозитория |
| Происхождение текста | скачан 2026-12-19 с `https://www.apache.org/licenses/LICENSE-2.0.txt`: 11358 байт, SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`; последовательность слов совпадает с копией SPDX (`spdx/license-list-data`, `text/Apache-2.0.txt`) |
| Область действия | оригинальные компоненты (раздел 5.1): `ci/`, `Scripts/`, `.github/`, `ios/`, `docs/`, `README.md`, `README.en.md`, `AGENTS.md`, `PROJECT_PLAN.md`, `ENGINE_RESEARCH.md`; уведомление — файл `NOTICE` |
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
   же одиннадцатью столбцами (5.3, 5.4). Тест `ci/phase3-ios/test_legal_licenses.py`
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
| Используемые компоненты | `ci/` (53 файлов), `Scripts/` (2), `.github/` (6), `ios/` (6), `docs/` (26), корневые `.gitignore`, `AGENTS.md`, `PROJECT_PLAN.md`, `ENGINE_RESEARCH.md`, `README.md`, `README.en.md` — 99 файлов на `af93129cba`; вместе с политикой добавлены `LICENSE`, `NOTICE` и `ci/phase3-ios/test_legal_licenses.py`; профиль D3D9METAL (Milestone 2.1) добавляет `ci/phase3-ios/patch_d3d9metal_profile.py`, `ci/phase3-ios/check_d3d9metal_profile.py`, `ci/phase3-ios/test_d3d9metal_profile.py`, `ci/phase3-ios/build_d3d9metal.sh`, 12 оригинальных файлов модуля `ci/phase3-ios/d3d9metal/` (13-й файл каталога — перенесённый, запись 5.2.6), проверки `ci/phase3-ios/check_d3d9metal_composition.py` и `ci/phase3-ios/mutation_check_d3d9metal.py`, документ передачи `docs/M2_1_HANDOFF.md` и исследовательские отчёты `docs/research/m2_1/` (6 файлов) |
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
| Используемые компоненты | вся сборка движка: 47 целей waf (`docs/ARCHITECTURE.md`, раздел «Build and distribution shape») через `scripts/ios/package-ipa.sh` (`--ios --togles --angle`); submodule `thirdparty`; скрипты `scripts/ios/`; файл `waf` |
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
| Лицензия | файл «ANGLE LICENSE» в архиве release: наличие — **VERIFIED** (`docs/MILESTONE_1B_RENDERER_BRINGUP.md:90-94`), текст BSD-style — **LIKELY** (`ci/phase3-ios/verify_angle_assets.py:46`); GitHub API для `google/angle` — NOASSERTION |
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
| Commit / release | Xcode 16.4, iPhoneOS SDK 18.5 образа `macos-15` (`docs/DEPENDENCY_STATUS.md:19`); состав образа меняет GitHub |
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
| Используемые компоненты | профиль D3D9METAL (Milestone 2.1; сборка по умолчанию — ToGL, профиль выбирается `RENDERER=d3d9metal` скрипта `scripts/ios/package-ipa.sh`): статическая библиотека `libd3d9metal.a` — цель `native-ios` Makefile (`cargo build --profile release --target aarch64-apple-ios` в каталоге `native/`), её собирает `ci/phase3-ios/build_d3d9metal.sh` и кладёт в `lib/darwin/aarch64/` дерева движка; линкует её только цель waf `materialsystem/shaderapidx9` вместе с фреймворками Metal, QuartzCore, Foundation, MetalFX, CoreVideo, CoreFoundation; контракт хоста — заголовок из поля «Перенесённые файлы». Сборка на macOS и запуск на устройстве — **VERIFIED**, job `cstrike-d3d9metal`, #50775182883 и [аппаратный отчёт](MILESTONE_3_RESULTS.md) |
| Перенесённые файлы | 1 — `native/include/d3d9metal.h` → `ci/phase3-ios/d3d9metal/d3d9metal.h` (5381 байт, SHA-256 `c45f02357dc4d36a218e3b88fdca67c43ccc6bba1e6f306123a0dc1360d19a89`, blob `f1936c77fd6489a81d4ce716e5def2958dcaf7f4`), побайтно без изменений; при сборке устанавливается как `materialsystem/shaderapidx9/d3d9metal/d3d9metal.h`. Подлинность файла при каждом применении проверяет `ci/phase3-ios/patch_d3d9metal_profile.py` (хэш содержимого и blob id против commit) |
| Изменения | перенесённый файл не меняется. Остальные 12 файлов `ci/phase3-ios/d3d9metal/` — оригинальный код проекта (запись 5.1): ни один не совпадает побайтно ни с одним файлом HEAD клона mtld3d, закреплённого дерева или `thirdparty` (**VERIFIED**: сравнение blob id) |
| Зависимости | стабильный Rust (edition 2024, `rust-version = "1.99"`), target `aarch64-apple-ios`, Xcode с iPhoneOS SDK; crate'ы по `native/Cargo.lock` (полный перечень здесь не приводится); iOS 16.0 — `IPHONEOS_DEPLOYMENT_TARGET` в `native/.cargo/config.toml`, поэтому профиль собирается и упаковывается с минимумом 16.0 |
| Обязательные уведомления | при распространении бинарной сборки с библиотекой — уведомление об авторском праве, перечень условий и отказ от гарантий файла `LICENSE` в документации и/или материалах к сборке; из распространения исходников уведомление не удаляется (условие 3 zlib). Автор назван в `NOTICE`, обе README благодарят проект |
| Условия распространения | zlib-лицензия: использование, изменение и распространение (включая коммерческое) разрешены; нельзя выдавать происхождение за своё и изменённую версию — за оригинальную. Библиотека в репозиторий не включается — собирается из закреплённого commit при сборке; проверенная сборка 2.59.1 передана адресно; права на публичное распространение всего IPA не установлены |

Скрипты, изменяющие дерево upstream при сборке (код upstream в репозиторий не копируется):
`patch_d3d9metal_profile.py` (профиль D3D9METAL — запись 5.2.6; применяется отдельно от шага
патчей workflow, до или после него — с его скриптами он даёт одно и то же дерево),
`patch_ios_default_game.py` (M2.2: private device build only; adds bundle metadata, a launcher default, argument validation and an opt-in VPK probe without importing third-party files),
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

### 5.4 Источники только для исследования

Клоны лежат в `research/upstream/` (каталог исключён из git) и читаются агентами без
записи. Лицензия — по данным GitHub API и по файлу лицензии в корне дерева HEAD клона на
2026-12-19. Две строки — исключения из названия раздела: закреплённые commit'ы клонов
`source-engine-ios-render-build` и `kanapitsas-mtld3d-native` — входы сборки (записи 5.2.1 и
5.2.6); сами клоны от этого не меняются и только читаются.

| Название | URL | Автор | Commit / release | Лицензия | Используемые компоненты | Перенесённые файлы | Изменения | Зависимости | Обязательные уведомления | Условия распространения |
|---|---|---|---|---|---|---|---|---|---|---|
| `athei-mtld3d` (athei/mtld3d) | https://github.com/athei/mtld3d | athei | `19efe9cec6632602e7e5a94e6f2ac409082988fa` | файл `LICENSE` в корне: «Copyright (c) 2026 Alexander Theissen»; GitHub API: Zlib | Direct3D 8/9 → Metal; исходный проект форка записи 5.2.6 — код и файл `LICENSE` (автор уведомления); сам клон — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `blackletum-cstrike-sdk2013` (blackletum/cstrike_sdk2013) | https://github.com/blackletum/cstrike_sdk2013 | blackletum | `f6f960fcd913c040d11df8168c6a54b2edd1fb29` | файл `LICENSE` в корне: «SOURCE 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | инвентарь модулей CS:S; алиас ревизии `cstrike-sdk2013` — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `cmer81-cssilicon` (cmer81/cssilicon) | https://github.com/cmer81/cssilicon | cmer81 | `88fd66d4ab66c62f929af8093acbf00fc62a8ab5` | файл `LICENSE` в корне: «MIT License»; GitHub API: NOASSERTION — вердикт API не сделан | CSSilicon: запуск Windows-игр на Apple Silicon со своим Direct3D 9 → Metal renderer'ом — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `connorbp-cstrike-sdk2013` (ConnorBP/cstrike_sdk2013) | https://github.com/ConnorBP/cstrike_sdk2013 | ConnorBP | `f6f960fcd913c040d11df8168c6a54b2edd1fb29` | файл `LICENSE` в корне: «SOURCE 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | инвентарь модулей CS:S; алиас ревизии `cstrike-sdk2013` — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `cstrike-sdk2013` (vrad258/cstrike_sdk2013) | https://github.com/vrad258/cstrike_sdk2013 | vrad258 | `f6f960fcd913c040d11df8168c6a54b2edd1fb29` | файл `LICENSE` в корне: «SOURCE 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | инвентарь модулей CS:S (дерево игрового кода) — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `doitsujin-dxvk` (doitsujin/dxvk) | https://github.com/doitsujin/dxvk | doitsujin | `882df4655e72c71a1a3da22405c86104b0357878` | файл `LICENSE` в корне: «Copyright (c) 2017 Philip Rebohle»; GitHub API: Zlib | Direct3D 8/9/10/11 → Vulkan (слой трансляции для Wine) — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `fwgs-hlsdk-portable` (FWGS/hlsdk-portable) | https://github.com/FWGS/hlsdk-portable | FWGS | `b562490665c48d273f352d62228577cd003c4d92` | файл `LICENSE` в корне: «Half Life 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | Half-Life SDK для GoldSource/Xash3D — справка по сборке SDK; вне области Source 1 — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `horrorpills-tf2mt` (HorrorPills/tf2mt) | https://github.com/HorrorPills/tf2mt | HorrorPills | `0aa127a56f307bc22487f857991310ddbd10d28d` | файл `LICENSE` в корне: «MIT License»; GitHub API: NOASSERTION — вердикт API не сделан | TF2 на Apple Silicon: launcher со своим Direct3D 9 → Metal renderer'ом и исправления Wine — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `kanapitsas-mtld3d-native` (kanapitsas/mtld3d) | https://github.com/kanapitsas/mtld3d | kanapitsas | `101f37d3d45c760e95e20176f758b9d309c23885` | файл `LICENSE` в корне: «Copyright (c) 2026 Alexander Theissen»; GitHub API: Zlib | форк mtld3d, ветка `feat/native-host`: вход сборки профиля D3D9METAL — запись 5.2.6 (`libd3d9metal.a`, один перенесённый файл); клон только читается — только чтение | 1 — запись 5.2.6 | — (скриптом сборки не меняется) | — | уведомление zlib-лицензии — запись 5.2.6 | zlib — запись 5.2.6 |
| `kanapitsas-source-recomp` (kanapitsas/source-recomp) | https://github.com/kanapitsas/source-recomp | kanapitsas | `e1dbf8487297705bcfdea71daff78804707c5610` | файл `LICENSE` в корне: «GNU GENERAL PUBLIC LICENSE»; GitHub API: GPL-3.0 | Source на iPhone: мост Direct3D 9 → Metal, аудит gl4es, организация приложения — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `khronos-moltenvk` (KhronosGroup/MoltenVK) | https://github.com/KhronosGroup/MoltenVK | KhronosGroup | `5189f8de86ec365860f63bf1da736815cfaea5cd` | файл `LICENSE` в корне: «Apache License»; GitHub API: Apache-2.0 | Vulkan → Metal — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `nillerusr-source-engine` (nillerusr/source-engine) | https://github.com/nillerusr/source-engine | nillerusr | `9f9a2053b7a449ec8389c3eeaad693aa113396ec` | файл `LICENSE` в корне: «SOURCE 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | исходное дерево движка, от которого произведён закреплённый upstream; сравнение engine/materialsystem — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `sdl` (libsdl-org/SDL) | https://github.com/libsdl-org/SDL | libsdl-org | `b08d543fe2fc7995e51dceb481cbc71fc7ad609c` | файл `LICENSE.txt` в корне: «Copyright (C) 1997-2026 Sam Lantinga <slouken@libsdl.org>»; GitHub API: Zlib | SDL upstream: видеоподсистема и жизненный цикл на iOS — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `source-engine-ios-render-build` (IHateNumber3/source-engine-ios-render-build) | https://github.com/IHateNumber3/source-engine-ios-render-build | IHateNumber3 | `efda7d36c57215bcb0f1e676341e77c448b91a90` | файл `LICENSE` в корне: «SOURCE 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | закреплённый upstream сборки — запись 5.2.1; клон только читается — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `source-engine-legacy-ios` (TimofeyLednev/source-engine-legacy-ios) | https://github.com/TimofeyLednev/source-engine-legacy-ios | TimofeyLednev | `80ebe804296352230bb57560138ab9a6c5bca1d5` | файл `LICENSE` в корне: «SOURCE 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | порт Source/TF2 на iOS (armv7): сравнение платформенного пути — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `tf2classic-android-launcher` (tf2classic-android/tf2classic-android-launcher) | https://github.com/tf2classic-android/tf2classic-android-launcher | tf2classic-android | `9578088bbcfa50f6307c098403485b1e73ca195d` | **UNKNOWN** (файла лицензии в корне нет; GitHub API: нет данных) | лаунчер Android-порта TF2Classic (Java) — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `tf2classic-source-engine` (tf2classic-android/tf2classic-source-engine) | https://github.com/tf2classic-android/tf2classic-source-engine | tf2classic-android | `607da603949476b3070041994b12fc58f131672c` | файл `LICENSE` в корне: «SOURCE 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | ARM64/CMake-сборка движка (Android): сравнение ToGLES, input, filesystem — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `tf2classic-source-engine-libs` (tf2classic-android/source-engine-libs) | https://github.com/tf2classic-android/source-engine-libs | tf2classic-android | `4689a41299e5008e04b57d54a48f8fcc680a6e5f` | **UNKNOWN** (файла лицензии в корне нет; GitHub API: нет данных) | предсобранные библиотеки Android-сборки — не используются — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `tf2classic-source-thirdparty` (tf2classic-android/source-thirdparty) | https://github.com/tf2classic-android/source-thirdparty | tf2classic-android | `1ebfbd6e15b894d00ea1bd6ef518a406dd4851ae` | **UNKNOWN** (файла лицензии в корне нет; GitHub API: нет данных) | исходники сторонних библиотек Android-сборки — не используются — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `valve-source-sdk-2013` (ValveSoftware/source-sdk-2013) | https://github.com/ValveSoftware/source-sdk-2013 | ValveSoftware | `80092f45d567dd680e798f1f9245e719f5fe2155` | файл `LICENSE` в корне: «SOURCE 1 SDK LICENSE»; GitHub API: NOASSERTION — вердикт API не сделан | официальный Source SDK 2013 — сравнение интерфейсов и кода SDK — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |
| `xash3d-fwgs` (FWGS/xash3d-fwgs) | https://github.com/FWGS/xash3d-fwgs | FWGS | `f31b8c3b0cb6290c666222348d8ff2b1ba2f6e26` | **UNKNOWN** (файла лицензии в корне нет; GitHub API: нет данных; по аудиту Phase 0 — GPL-уведомления в исходниках без единого корневого файла лицензии) | жизненный цикл, touch-управление и файловая система мобильного движка (GoldSrc) — только чтение | 0 | — | — | — (код не используется) | — (код не используется) |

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
| `ios-phase2-link.yml` | push, меняющий `.github/workflows/ios-phase2-link.yml`, `ci/tier1-ios/**`, `ci/tier0-ios/**`, `ci/vstdlib-ios/**`, `ci/phase2-ios/**`, `docs/PHASE_2_RESULTS.md` | `ios-phase2-arm64-${{ github.sha }}` (`build/ios-tier1`, `build/ios-tier0`, `build/ios-vstdlib`, `build/ios-link-probe`, `build/phase2`; 14 дней) | да — tier1, tier0, vstdlib из исходников upstream |
| `ios-phase3-bootstrap.yml` | push, меняющий `.github/workflows/ios-phase3-bootstrap.yml`, `ci/phase3-ios/**`, `ios/**`, `ios/CSSourceIOS.xcodeproj/**`, `docs/PHASE_3_RESULTS.md`, `docs/DEPENDENCY_STATUS.md`, `docs/MILESTONE_1_RESULTS.md`, `docs/MILESTONE_1B_RENDERER_BRINGUP.md`, `docs/ADR/0006-ios-renderer-backend.md`, `ci/phase3-ios/audit_renderer_backend.py` | `ios-phase3-bootstrap-${{ github.sha }}` (`build/ios-tier1`, `build/ios-tier0`, `build/ios-vstdlib`, `build/ios-phase3`, `build/phase3`, `build/xcode-derived/Build/Products/Release-iphoneos/CSSourceIOS.app`, `build/xcode-derived-simulator/Build/Products/Release-iphonesimulator/CSSourceIOS.app`; 14 дней) | да — библиотеки tier1, tier0, vstdlib из исходников upstream; `CSSourceIOS.app` — оригинальный хост |
| `ios-phase3-unit-tests.yml` | push, меняющий `.github/workflows/ios-phase3-unit-tests.yml`, `.github/workflows/audit-validation.yml`, `.github/workflows/ios-milestone1b-renderer.yml`, `.github/workflows/ios-phase3-bootstrap.yml`, `ci/phase3-ios/**`, `ci/tier1-ios/apply_ios_patches.py`, `ios/CSSourceIOS/**`, `docs/**`, `README.md`, `README.en.md`, `AGENTS.md`, `LICENSE`, `NOTICE` | — | нет |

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

## 7. Историческая запись: аудит лицензий Phase 0 (2026-12-12)

Ниже — текст `docs/LEGAL_AND_LICENSES.md` на commit `af93129cba` (blob `51b3df6bfb7669271025ccad5214cce341fa953f`)
дословно, SHA-256 `6b021db845496b263a77ba5b3a9927901bedce578db60240231eed796d2ae91d`; его проверяет `ci/phase3-ios/test_legal_licenses.py`.
Запись не редактируется: исторические утверждения верны для своей даты.

Соотношение утверждений записи с политикой на 2026-12-19:

| Утверждение записи | Соотношение с политикой | Что действует |
|---|---|---|
| `SOURCE 1 SDK LICENSE` официального SDK — «permitted scope»; игровые данные Valve — внешние данные пользователя | действует | без изменений (раздел 2) |
| `vrad258/cstrike_sdk2013` — «unresolved provenance», **UNKNOWN** | действует | без изменений; решение — за владельцем проекта (раздел 6) |
| TF2 2018 leak-derived repositories — «excluded», «must not be incorporated» | заменено | политика, разделы 1, 3, 4 и 6: исследование не ограничивается; код не переносится в распространяемую часть без подтверждённого правового основания (раздел 2) |
| Xash3D FWGS — «a new component-level audit» перед любым использованием | заменено | общие правила политики, разделы 4 и 5, и реестр |
| «Phase 0 legal decision»: REJECTED для всех leak-derived fork'ов; BLOCKED до получения прав на игровой код CS:S или clean-room | заменено в части REJECTED; BLOCKED по игровому коду — открытый вопрос | раздел 2 и раздел 6 этого документа |
| «The next legal action is to obtain written permission …, or to approve a clean-room reimplementation plan» | заменено | политика, раздел 9: интеграция, адаптация, отдельный компонент, самостоятельная реализация или отказ с обоснованием |

````markdown
# Legal and license audit

Audit date: **2026-12-12**. This is an engineering provenance record, not a
legal opinion.

## Rules applied

The project will only ship code whose provenance, license and dependency
notices can be documented. It will not ship Valve game assets. The user must
provide lawfully obtained game data through an application-data import path.
Repositories that disclose use of the TF2 2018 leak are excluded from the
product even if a copied Valve license file is present.

## Findings

### Valve Source SDK 2013 — permitted scope

The audited `LICENSE` is Valve's `SOURCE 1 SDK LICENSE`. It allows free use,
copying and modification of the SDK to develop a modified Valve game on Source
1 and permits distribution only under its stated free-distribution conditions,
including the license, `thirdpartylegalnotices.txt`, copyright notices and
Steam Subscriber Agreement terms. The license is not an SPDX open-source grant
and GitHub reports `NOASSERTION`; the repository's own terms control.

This is a viable source for permitted SDK work and a candidate for a clean iOS
platform port subject to Valve's terms. It is **not** a license to copy CS:S
proprietary game code, Steam binaries, VPKs, maps, models, materials, sounds,
fonts or other assets.

Required compliance record if code is ever used:

- retain Valve `LICENSE` and `thirdpartylegalnotices.txt`;
- preserve copyright and third-party notices;
- record every modified upstream file and exact upstream SHA;
- distribute only under conditions allowed by Valve, unless Valve grants
  written permission for a different use;
- keep all user game data outside the repository and IPA.

### `vrad258/cstrike_sdk2013` — unresolved provenance

The repository contains a Valve license and a large CS:S-specific tree, but its
history records the CS:S addition in commit
`8df3b1a96124e1f80d777ff6930056d620cddb5f` (`Cstrike port start (not
compileable yet)`) and then a merge from `Lambdagon/TFCS_SRC` in commit
`164c3fc80ba47b700d6a4c10843c4cf64546af2a`. The checked README is inherited
from the official SDK and does not establish rights for the added CS:S files.
A license file copied into a fork cannot by itself prove that the fork author
had authority to redistribute those files.

Status: **UNKNOWN / legal review required**. The repository is retained only as
an audit clone and reference. No file from it has been copied into the product.

### TF2 2018 leak-derived repositories — excluded

The following checked READMEs/BUILD documentation explicitly disclose leaked
origin and therefore fail the project's provenance gate:

- `TimofeyLednev/source-engine-legacy-ios`;
- `IHateNumber3/source-engine-ios-render-build`;
- `tf2classic-android/tf2classic-source-engine`.

Their Valve license files do not cure the disclosed origin. Their code,
patches, build scripts and derived modifications must not be incorporated.
The iOS render workflow also fetches Portal 2 source from a separate external
repository; that input is not accepted as a clean source dependency.

### Xash3D FWGS — separate license family and wrong engine

Xash3D FWGS is a GoldSrc compatibility engine. The audited tree has GPL notices
in source/documentation and component-specific license files, but no single
root license file sufficient to assign one SPDX identifier to the entire tree.
Its porting guide discusses GPL obligations around dynamically loaded game
libraries and says that full-static ports raise license-compliance issues.

It may be useful for studying mobile lifecycle, touch, filesystem and CI
engineering. It is not Source 1 or CS:S code, and it cannot satisfy the CS:S
runtime goal. Any future use of an individual Xash component would need a new
component-level audit, notice collection and GPL architecture review.

## Assets and user data

No repository audit establishes a right to bundle CS:S content. The following
must remain external user data:

- `gameinfo.txt`-referenced game directories and VPKs;
- maps/BSP and navigation files;
- models, materials, textures, particles and fonts;
- sound/music/voice data;
- Steam/runtime binaries or SDK-installed proprietary libraries.

The launcher may import a user-selected directory or archive into its sandbox,
validate paths and hashes locally, and report missing files. It must not
download or include Valve content in the IPA.

## Relationship to technical research

The technical audit deliberately continued for repositories whose provenance is
unknown or rejected. Their source trees can document missing modules, build
assumptions and platform seams without becoming product dependencies. A useful
technical pattern is therefore not automatically reusable code.

The three `cstrike_sdk2013` URLs resolve to the same audited revision
`f6f960fcd913c040d11df8168c6a54b2edd1fb29`; they are aliases for this audit,
not three independently cleared sources. The detailed technical comparison is
in [`ENGINE_RESEARCH.md`](../ENGINE_RESEARCH.md).

## Phase 0 legal decision

**VERIFIED:** the official SDK is usable as a restricted engineering base.
**UNKNOWN:** the legal provenance of the community CS:S source additions.
**REJECTED:** all TF2 2018 leak-derived engine forks.
**BLOCKED:** a distributable real CS:S game runtime until CS:S game-code rights
are established or a clean-room implementation is produced.

The next legal action is to obtain written permission/documentation for the
CS:S game-code component, or to approve a clean-room reimplementation plan.
Neither action is silently assumed to have happened.
````

## 8. Сопровождение

1. Политика меняется только владельцем проекта, одновременно в `AGENTS.md` и в разделе 1;
  контрольная сумма обновляется в том же изменении.
2. Новый сторонний компонент — новая запись реестра с одиннадцатью полями в том же
   изменении; выбор способа использования (ADOPT, ADAPT, REIMPLEMENT, REJECT) описывается
   в ADR и отмечается в записи.
3. Изменение pin'а upstream или `thirdparty` меняет разделы 5.2 и 6 в том же изменении.
4. Устаревшая запись не удаляется: в неё добавляется дата и новое состояние.
5. Что проверяет тест `ci/phase3-ios/test_legal_licenses.py`: идентичность двух копий
   политики и их контрольную сумму; заполненность одиннадцати полей; соответствие
   записанных pin'ов и контрольных сумм ANGLE константам сборки
   (`ci/phase3-ios/audit_renderer_backend.py`); наличие каждого скрипта правок в реестре;
   файлы лицензий и версии библиотек, названные в реестре, — в закреплённом дереве;
   неизменность исторической записи; текст `LICENSE`; благодарности в обеих README.
