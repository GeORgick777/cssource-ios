# Исследовательские отчёты Milestone 2.1

Дата среза: 2026-12-19 (upstream pin `efda7d36c57215bcb0f1e676341e77c448b91a90`).
Роль: сравнительное исследование графических архитектур для Milestone 2.1.
Выбранный подход и его ограничения зафиксированы в [ADR 0008](../../ADR/0008-device-d3d9metal.md).

Исследование проводилось без изменений исходников, сборки, тестов и запусков.
Статусы — из [словаря отчётов](../../REPORT_FORMAT.md): **VERIFIED** — видно в
исходнике закреплённой ревизии, в истории коммитов или в ответе API (в скобках `путь:строки`
относительно корня названного клона); **LIKELY** — вывод из подтверждённых фактов; **UNKNOWN** —
установить не удалось. Ни один отчёт не заявляет работоспособность чего-либо на iPhone или в
Simulator.

| Файл | Предмет | Прочитанные клоны и ревизии |
|---|---|---|
| `report-A-source-recomp.md` | `kanapitsas/source-recomp`: нативный D3D9 → Metal через `libd3d9metal` на iOS; что из этого переносимо в нативный порт | `kanapitsas-source-recomp` `e1dbf848…`; по сети — `kanapitsas/mtld3d` `101f37d3…` (`feat/native-host`), `athei/mtld3d` |
| `report-B-nillerusr-source-engine.md` | `nillerusr/source-engine`: графическая цепочка, ToGL/ToGLES, шейдеры, D3D9, ARM64/Apple | `nillerusr-source-engine` `9f9a2053…`; закреплённое дерево `efda7d36…` |
| `report-C1-d3d9-to-metal.md` | mtld3d (athei и форк `kanapitsas` `feat/native-host`), tf2mt, cssilicon; сравнение D3D9 → Metal с DXVK-native + MoltenVK | `athei-mtld3d` `19efe9ce…`, `kanapitsas-mtld3d-native` `101f37d3…`, `horrorpills-tf2mt` `0aa127a5…`, `cmer81-cssilicon` `88fd66d4…`, справочно DXVK и MoltenVK |
| `report-C2-vulkan-gl-ios.md` | Слои Vulkan/GL и ограничения платформы iOS (варианты A, C, D) | `khronos-moltenvk` `5189f8de…`, `doitsujin-dxvk` `882df465…`, SDL и другие — таблица в отчёте |
| `report-D-graphics-audit.md` | Независимый аудит графической подсистемы проекта: закреплённое дерево, патчи CI, workflow'ы | репозиторий на `af93129cba…`, закреплённое дерево `efda7d36…`, `nillerusr-source-engine` `9f9a2053…` |

Происхождение: текст отчётов — оригинальный; строки исходников исследованных проектов
приведены в них как короткие цитаты со ссылками `путь:строки`, код в репозиторий не переносится
(`docs/LEGAL_AND_LICENSES.md`, запись 5.1).
