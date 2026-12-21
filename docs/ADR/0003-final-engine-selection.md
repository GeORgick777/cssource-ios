# ADR 0003: Технический выбор Source 1 базы для iOS ARM64

- **Статус:** Accepted for Phase 1 prototype; product game-code gate remains BLOCKED
- **Дата:** 2026-12-12
- **Владельцы решения:** CS:S iOS project
- **Дополнено 2026-12-19:** пункт 5 читается вместе с политикой использования open-source
  источников владельца проекта (`docs/LEGAL_AND_LICENSES.md`, раздел 1): лицензия — условие
  использования, а не запрет; для деревьев от `nillerusr/source-engine` действует особое
  правило раздела 6 политики (не переносить код в распространяемую часть без
  подтверждённого правового основания); способ использования каждого источника фиксируется
  в реестре того же документа.

## Контекст

Дополнительный аудит сравнил `source-engine-ios-render-build`,
`tf2classic-source-engine` и `nillerusr/source-engine` на проверенных SHA.
Во всех трёх деревьях присутствуют CStrike client/server/shared каталоги.
Их наличие не означает успешную сборку, совместимость с конкретной версией
CS:S или наличие GameData.

`source-engine-ios-render-build` содержит наиболее полный Apple-specific путь:
`aarch64-apple-ios`, `arm64`, iOS 12, SDL2, ANGLE/EGL/GLES-over-Metal,
dependency build и IPA packaging. Его последний проверенный iOS workflow
завершился failure, поэтому это доказательство устройства сборки, а не
доказательство рабочего runtime.

`tf2classic-source-engine` содержит CMake, Android `arm64-v8a`, Linux AArch64,
`IS_ARM64`, ToGLES и оформленные CI-конфигурации. Apple/iOS target в проверенном
дереве отсутствует.

`nillerusr/source-engine` является наиболее свежей общей базой из сравниваемых
деревьев и содержит CStrike tree, Waf, Android/ARM support и заявленный rewrite
`materialsystem` для OpenGL. Apple target отсутствует; его Android script
проверяет `armeabi-v7a`, а не iOS ARM64.

## Решение

1. **Technical primary для Phase 1 iOS proof:**
   `source-engine-ios-render-build` (`efda7d36c57215bcb0f1e676341e77c448b91a90`).
   Использовать его только как исследовательский baseline для Apple lifecycle,
   drawable sizing, ANGLE/EGL/GLES, SDL, packaging и CStrike build wiring.
2. **Engine fallback:** `nillerusr/source-engine`
   (`9f9a2053b7a449ec8389c3eeaad693aa113396ec`). Он предпочтительнее для
   дальнейшей актуализации Source/materialsystem и общего runtime, если
   Apple layer из primary не проходит сборку или runtime smoke test.
3. **Portability fallback:** `tf2classic-source-engine`
   (`607da603949476b3070041994b12fc58f131672c`) используется для сравнения
   CMake, ARM64 ABI, ToGLES, input/audio/filesystem и Android dependency
   layout. Он не считается iOS implementation.
4. **Кратчайший путь к настоящей CS:S карте:** сначала проверить primary с
   CStrike target и минимальным map-load smoke test, затем перенести только
   необходимые Apple fixes в разрешённую engine base. Полный bot match
   считается достигнутым только после согласования client/server/shared ABI,
   physics, navigation и внешнего GameData.
5. Для продукта ни один исследуемый leak-derived tree не становится зависимостью
   автоматически. До интеграции требуется документированный разрешённый
   CS:S game-code component либо независимо проверенная clean-room реализация.
   Это отдельный **BLOCKED** gate, не причина прекращать техническое исследование.
6. Первый renderer gate: воспроизводимый ANGLE/EGL/GLES-over-Metal build.
   Второй gate: native Metal proof только если ANGLE не проходит compile/link/
   runtime или создаёт неприемлемые compatibility constraints.

## Обоснование

| Критерий | Primary: iOS render | Fallback: nillerusr | TF2Classic reference |
|---|---|---|---|
| CS:S tree | 116/96/86 client/server/shared | 116/96/86 | 116/96/86 |
| Apple ARM64 target | **VERIFIED**, workflow failure | UNKNOWN | отсутствует |
| Android/Linux ARM64 | частично | Android/ARM claims | **VERIFIED** CMake/CI definitions |
| Renderer | ANGLE/EGL/GLES-over-Metal | OpenGL/materialsystem rewrite | ToGLES/GLES |
| Build system | Waf + iOS scripts | Waf | CMake |
| Реальный CS:S map/bot run | BLOCKED | BLOCKED | BLOCKED |

### Ответы на десять обязательных технических вопросов

| Вопрос | `source-engine-ios-render-build` | `nillerusr/source-engine` | `tf2classic-source-engine` |
|---|---|---|---|
| 1. Есть ли CS:S client code? | **VERIFIED**, 116 файлов | **VERIFIED**, 116 файлов | **VERIFIED**, 116 файлов |
| 2. Есть ли CS:S server code? | **VERIFIED**, 96 файлов | **VERIFIED**, 96 файлов | **VERIFIED**, 96 файлов |
| 3. Есть ли CS:S shared code? | **VERIFIED**, 86 файлов | **VERIFIED**, 86 файлов | **VERIFIED**, 86 файлов |
| 4. Есть ли Apple ARM64 target? | **VERIFIED** target text; build failure | **UNKNOWN**, target не найден | **UNKNOWN**, target не найден |
| 5. Какой renderer/backend? | ANGLE/EGL/GLES-over-Metal | OpenGL/materialsystem rewrite; Apple path absent | ToGLES/GLES; iOS path absent |
| 6. Какой build system? | Waf + iOS scripts | Waf | CMake |
| 7. Подтверждён ли ARM64 вне Apple? | Частично; Apple target description | Android/ARM claims | **VERIFIED** Android `arm64-v8a` и Linux AArch64 definitions |
| 8. Есть ли touch/input/audio/filesystem patterns? | SDL2 iOS touch/audio, Source paths | SDL/ToGLES, Source filesystem | SDL2 touch/audio, VPK/filesystem patterns |
| 9. Есть ли CI evidence? | iOS workflow `46980152001` failure | GitHub build/test workflows; iOS отсутствует | GitLab Android/Linux definitions |
| 10. Есть ли CS:S map/bot launch? | **BLOCKED** | **BLOCKED** | **BLOCKED** |

Primary выбран по расстоянию до iOS ARM64, а не по provenance. Provenance,
лицензии и права на game code записываются отдельно и сохраняют product gate.

## Последствия

- Phase 1 workflow проверяет generic `arm64-apple-ios` compile/link и не выдаёт
  ложное утверждение о готовом движке.
- Нужно поддерживать узкий Apple platform seam вместо переноса Android ABI
  напрямую на iOS.
- ANGLE framework supply chain, SDL version и dynamic loading assumptions должны
  пройти независимый audit.
- Старый ADR 0002 superseded этим ADR в части выбора технической базы; его
  ограничения по GameData и отсутствию runtime evidence сохраняются.

## Evidence

- [`ENGINE_RESEARCH.md`](../../ENGINE_RESEARCH.md)
- [`docs/REPOSITORY_COMPARISON.md`](../REPOSITORY_COMPARISON.md)
- [`docs/TOOLCHAIN.md`](../TOOLCHAIN.md)
- [`docs/PHASE_0_RESULTS.md`](../PHASE_0_RESULTS.md)
