# Восстановление UTF-8 commit messages

Дата: **2026-12-12**
Статус: **VERIFIED** по GitHub Git Database API и повторному чтению commit objects.

## Причина

Локальные Git objects в SHA-1 checkout содержали корректные ASCII messages.
Опубликованные SHA-256 GitHub objects для 12 commits подряд вместо кириллицы
содержали буквальные байты `?` (hex `3f`); это подтверждено полем `message` Git
Database API. Причина — PowerShell pipeline в native process stdin при
API-публикации: воспроизводимая проверка `"Привет" | node` на этой машине
передаёт байты `3f3f3f3f3f3f` (`??????`) вместо UTF-8. Unicode терялся до
создания remote objects. Настройки Git не переписывали сообщения в локальной
истории. UTF-8 decode документов искажения файлов не выявил; Markdown остаётся
валидным UTF-8.

## Граница восстановления и сохранность

- Переписаны только 12 последовательных собственных commits с повреждёнными
  сообщениями: от `dbc2858…` (сообщение уже корректно, граница родителя) до
  старого `a03b1d74…` включительно.
- Создан удалённый backup ref
  `refs/heads/archive/pre-utf8-commit-message-recovery-20261212T154019Z`, который
  сохраняет старую вершину `a03b1d74757f38676e047278a3b3e10398fedb0e7df82b827b137680b2b89bb3`.
- На каждом replacement commit сохранены исходные tree SHA, author/committer
  name, email и timestamps. Изменены только message bytes и parent SHA, который
  связывает переписанную последовательность. Upstream/чужие commits не менялись.
- `main` был передвинут GitHub API только после проверки, что его прежняя
  вершина всё ещё равна `a03b1d74…`; backup ref создан до создания replacement
  history.

## SHA mapping

| Старый SHA | Новый SHA | Неизменённый tree SHA |
|---|---|---|
| `a03b1d74757f38676e047278a3b3e10398fedb0e7df82b827b137680b2b89bb3` | `0d4723c99c62dc06a76f83adb3709284b0fd17d4065fb3b6b7c43d2e2e6d149a` | `2886c376768a4ab1fd29075dd927d95331d9d73fac8127b2a42b1266465fb2aa` |
| `e7588ba371f3c5e6ead893d5927c0b710179774438effb3ce3bc20e000492f9c` | `f5486bb7ffffff38deb221f20fe603d561f0ad2e039286e9387570a66267403d` | `8e152b73c69ae3e0e7246c7fe83b2a25658fec6c73007fc17a3ba8eb3af3e259` |
| `fbdd287ef25e9cd1e4cb2acd5c56d52040987fdacb0ab062c42a23b4d56f244d` | `a9d70fb9d0d992faef32c4b316bb15134f80b9537b0dbb6772dab33684bb11db` | `0496a4d7109665dfec02213e26c76969f217c538730cd24e40ee20dbd44863d9` |
| `0d9486511976e2f6f47598f5a3d474a4505e1e5d250a9046ea8fa4f239e56b77` | `e8a5d2f2b1be2779f6b352f369fe2a9c947490ba913a41500faf12ae8a491af7` | `bac6e95e29a817e356a8a17786bf669760e32ea53f14644920005509ec876823` |
| `5fc4c938e657838d9b2f219dfbd3fcf3c401412c4b4bd8951ab2962fa88c0fd5` | `88dba38352e1c41a266aab7676b4d4c8d61d52ebb179c897be28ac1bd66255b2` | `8e35c18825913e8224c0bb6773eb24cbf1549c0eb0b97ae25940953edad93968` |
| `b9bff8d6b4ee92a41abc7ad0a6aa4db60814832cf15144b1a2146e8db2dcdb4e` | `9886de85bbca458283b816a0e0d66c9456d77e329e7e2f8561e75d711cf037e5` | `e6d87abafbf29fa3981336a3a97b583b886727fa175918b28cffc83edc8dbdb6` |
| `7d42a351e95e211341e93681807ced889a9f169bc83f6ea33b6702f212410bec` | `80960ed1064f7b06c3a3e60d67f97272a996fb00dbcd352ac467c24814df51d3` | `7327fb4df871e65d6a331225ee3154ee22ba0129543dab41e63b223625236381` |
| `37f0ca6109223204452c673451c61644dea135229e4be372c30c4e6f774c6203` | `d6d61587e58fef578f80215647036ca0094b997aefe40e4b374b04bc6bea27a1` | `0a4d6cf16a4f4ac2ea3f20ce58899c2a06350c2cada36402b49a1ef71e682ab5` |
| `7a30a6200020f5ac84b0e1dabd03eb01be0fa7302afc6c6eac22f3f9077d1600` | `e0aa2b064f6606c930fd3b715bec3809f6f3a2fc8eba0d0a758d2b07af7bbdfb` | `af7c2f95cda0c67d88ca09ab9cfb69358bf4deea72112505b5432ddc56314cdf` |
| `403cf235e4819d42451708bab4bf41ca7d430ae4880489c843c3e5bd00c75a50` | `dcf840d95b1c971ebe5f4edd301447bf585b72359226c9112aaedc200d162723` | `50e1616d54756240b30ce1a8014bac2bb01aa3a8be9deba315842f83df5f2dc4` |
| `e5b7415bd771bab69941fa27e4a2560fb2ff3777289a8200f9af5114d6c3aee9` | `fc626d0659f75f359b2e2ef4b71f9ef4ead25fee080e82856d11a6bc1534fb57` | `2c501a5a6b7f101a667979805c1ac5d5e129ab6bd64a1591d762b98c0cee3f0a` |
| `d33ed302a85e1902be70eaddac11de25f81f983edff4761183ec32738c211390` | `997bd24b741b9ee84c72f63b79b1a9ea4b9a2752d7fc8df4f767992e250160b8` | `92cc3c4a0c8871759ec1706f7d6fbef0a0929dbdfd2363e295084c3f9b378ade` |

Новые subjects описывают соответствующие изменения на английском языке; исходная
кириллица в повреждённых objects восстановить побайтно невозможно, поэтому
заменённые subjects не заявляются как дословные копии прежнего намерения.
Обычная пунктуация `?` разрешена. CI проверяет raw message bytes всех локально
достижимых refs; workflow использует полный checkout (`fetch-depth: 0`).
