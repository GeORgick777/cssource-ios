# Phase 1.2: полноценная компиляция Tier1 для iOS ARM64

Дата начала: **2026-12-12**
Статус: **VERIFIED — полный upstream Tier1 source set собран для iOS ARM64**

## Цель и границы

Phase 1.2 расширяет подтверждённый `tier1/checksum_crc.cpp` до реального
upstream набора `tier1`. Сборка выполняется отдельными Apple Clang
translation units, после чего только успешно скомпилированные objects входят в
`libsource-tier1-ios-arm64.a`.

Этот этап не заявляет готовность Engine Core, iOS application, IPA, signing,
device launch или CS:S gameplay.

## Зафиксированный источник

| Поле | Значение |
|---|---|
| Repository | `https://github.com/IHateNumber3/source-engine-ios-render-build.git` |
| Upstream commit | `efda7d36c57215bcb0f1e676341e77c448b91a90` |
| Build configuration | upstream `tier1/wscript`, расширенная direct Apple Clang orchestration |
| Target | `arm64-apple-ios` |
| Minimum deployment target | iOS 15.0 |
| Runner | `macos-15`, ARM64 |
| SDK | iPhoneOS SDK 18.5 |
| Workflow | `.github/workflows/ios-arm64-build.yml` |
| Build driver | `ci/tier1-ios/build_tier1.sh` |

## Полный inventory

В upstream `tier1` обнаружено **47 `.cpp`**, **3 внутренних header-файла** и
**86 публичных `public/tier1` headers**. Upstream `tier1/wscript` также добавляет
`utils/lzma/C/LzmaDec.c`, поэтому Phase 1.2 учитывает **48 translation units**.

### Translation units из `tier1`

```text
KeyValues.cpp
NetAdr.cpp
bitbuf.cpp
byteswap.cpp
characterset.cpp
checksum_crc.cpp
checksum_md5.cpp
checksum_sha1.cpp
commandbuffer.cpp
convar.cpp
datamanager.cpp
diff.cpp
fileio.cpp
generichash.cpp
ilocalize.cpp
interface.cpp
keyvaluesjson.cpp
kvpacker.cpp
lzmaDecoder.cpp
lzss.cpp
mempool.cpp
memstack.cpp
newbitbuf.cpp
pathmatch.cpp
processor_detect.cpp
processor_detect_linux.cpp
qsort_s.cpp
rangecheckedvar.cpp
reliabletimer.cpp
snappy-sinksource.cpp
snappy-stubs-internal.cpp
snappy.cpp
sparsematrix.cpp
splitstring.cpp
stringpool.cpp
strtools.cpp
strtools_unicode.cpp
tier1.cpp
tier1_logging.cpp
tokenreader.cpp
undiff.cpp
uniqueid.cpp
utlbinaryblock.cpp
utlbuffer.cpp
utlbufferutil.cpp
utlstring.cpp
utlsymbol.cpp
```

Дополнительный upstream unit:

```text
utils/lzma/C/LzmaDec.c
```

Внутренние headers:

```text
tier1/pathmatch_casefolding.h
tier1/snappy-internal.h
tier1/snappy-stubs-internal.h
```

## Dependency graph и порядок

```text
Apple SDK / libc / libm / libiconv headers
                │
                ▼
tier0 public headers + common headers + mathlib headers
                │
                ├── checksum_crc/md5/sha1, byteswap, qsort_s
                ├── snappy* and LzmaDec.c
                ├── characterset, strtools_unicode, strtools
                ├── utlbuffer, utlbinaryblock, utlstring, splitstring
                ├── generichash, stringpool, utlsymbol
                ├── bitbuf/newbitbuf, commandbuffer, sparsematrix
                ├── convar, datamanager, keyvaluesjson, kvpacker, KeyValues
                ├── fileio, interface, ilocalize, NetAdr, uniqueid
                └── tier1.cpp, tier1_logging, diff/undiff, lzss/lzmaDecoder
                                │
                                ▼
                  libsource-tier1-ios-arm64.a
                                │
                                ▼
                 Engine Core dependency gate
```

Компиляция unit-by-unit не требует искусственного порядка линковки: C++
внешние symbols разрешаются на следующем этапе link Engine Core. Это позволяет
отдельно измерить compile portability и не маскировать source errors
заглушками. Archive содержит только VERIFIED objects.

### Категории

| Категория | Реальные компоненты |
|---|---|
| Стандартная библиотека/portable algorithm | `checksum_*`, `byteswap`, `qsort_s`, `snappy*`, `rangecheckedvar`, `sparsematrix`, `utlbinaryblock`, `utlbuffer`, `utlstring` |
| Tier1 utility chain | `characterset`, `strtools*`, `generichash`, `stringpool`, `utlsymbol`, `splitstring`, `tokenreader` |
| Tier1 state/data | `convar`, `datamanager`, `keyvaluesjson`, `kvpacker`, `KeyValues`, `mempool`, `memstack` |
| Tier0/platform dependent | `interface`, `fileio`, `NetAdr`, `ilocalize`, `uniqueid`, `reliabletimer`, `processor_detect_linux` |
| Mathlib/engine-adjacent | `bitbuf`, `newbitbuf`, `diff`, `undiff`, `lzss`, `lzmaDecoder`, `tier1` |
| Explicit platform/architecture risk | `processor_detect.cpp`, `pathmatch.cpp`, Win32 include branches in `KeyValues.cpp`, `interface.cpp`, `NetAdr.cpp`, `memstack.cpp`, `uniqueid.cpp` |

## Условная компиляция и platform review

- `APPLE`, `IOS`, `POSIX`, `PLATFORM_POSIX` выставляются как в upstream
  Darwin/iOS branch.
- `NO_HOOK_MALLOC`, `NO_MEMOVERRIDE_NEW_DELETE`, `NO_MALLOC_OVERRIDE` не
  подменяют runtime memory logic; они исключают desktop allocator override,
  который не является частью этого compile boundary.
- `processor_detect_linux.cpp` имеет отдельную `__aarch64__` ветку без x86
  `cpuid` inline assembly и поэтому включён в измерение ARM64.
- `processor_detect.cpp` сохранён в inventory, но upstream `wscript` для
  non-Windows выбирает `processor_detect_linux.cpp`; он должен получить
  отдельный фактический результат.
- `pathmatch.cpp` upstream оставляет закомментированным в non-Windows
  `wscript`; он также проверяется отдельно, чтобы не скрыть iOS portability
  problem.
- `fileio.cpp` использует POSIX file APIs и `CoreServices` только при `OSX`;
  для iOS build `IOS` задаётся без `OSX`. Финальный run подтвердил source-level
  adaptation через deterministic patcher и успешную компиляцию unit.
- Win32 headers находятся в conditional branches у ряда units, но наличие
  `#include <windows.h>` проверяется compile run, а не исключается заранее.

## Итоговый статус

| Результат | Статус |
|---|---|
| Полный inventory `.cpp`/`.h` | **VERIFIED** по pinned upstream tree |
| Dependency graph | **VERIFIED** по upstream `tier1/wscript`, includes и compile summary; link edges остаются Engine Core gate |
| Масштабируемый driver | **VERIFIED** run `48975389712`; 48 units обработаны автоматически |
| `tier1/checksum_crc.cpp` | **VERIFIED** предыдущим run `48972268983` и финальным Tier1 run |
| Финальный полный compile | **VERIFIED** run `48975389712`: 48/48 units |
| Общий Tier1 archive | **VERIFIED** run `48975389712`: 48 objects |
| Остаточные compile blockers | **NONE** в финальном run |
| Engine Core dependency handoff | **LIKELY**, подготовлен ниже; link proof ещё не выполнялся |

## Build and verification policy

Для каждого unit сохраняются отдельные `logs/<stem>.txt` и строка в
`compile-summary.tsv` со статусом `VERIFIED` или `BLOCKED`. Workflow также
сохраняет `compile-all.txt`, `counts.txt`, manifest, archive log, `file`,
`ar -t`, `otool`, `lipo`, `nm`, undefined-symbol и SHA-256 outputs.

`nm -u` на archive будет интерпретироваться как unresolved symbols текущего
archive, а не как доказательство полной Engine Core linkability.

## Переход к Engine Core

Upstream `engine/wscript` указывает, что Engine Core использует `tier0`,
`tier1`, `tier2`, `tier3`, `vstdlib`, `mathlib`, `appframework`, `datamodel`,
`vtf`, `SDL2`, `JPEG`, `ZLIB`, `CURL` и другие библиотеки. Следующий gate после
Phase 1.2 — не полная игра, а compile/link inventory непосредственных engine
units с уже созданным Tier1 archive и отдельным tier0/platform target.

## Границы подтверждённого результата

Все 48 units получили статус VERIFIED в финальном run. Это compile/archive
результат; unresolved symbols archive являются ожидаемыми границами зависимостей
Tier0/Engine Core и не означают ошибки создания static library.

## Финальный полный remote run

Run: [48975389712](https://github.com/GeORgick777/cssource-ios/actions/runs/48975389712)

Artifact: `ios-tier1-arm64-c298df0eeae44ea49cc3dbd8e7dbd7a1c35fd79910ab7170dd9a3f94af14404e`

Download: [GitHub Actions artifact](https://api.github.com/repos/GeORgick777/cssource-ios/actions/artifacts/16617326984/zip)

| Проверка | VERIFIED result |
|---|---|
| Workflow commit | `c298df0eeae44ea49cc3dbd8e7dbd7a1c35fd79910ab7170dd9a3f94af14404e` |
| Discovered translation units | 48 |
| Successfully compiled | 48 |
| Blocked | 0 |
| Archive members | 48 objects, confirmed by `ar -t` |
| Objects | 48 `Mach-O 64-bit object arm64` |
| Object platform metadata | 48 objects: iOS platform, minimum OS 15.0, SDK 18.5 |
| Static archive | `libsource-tier1-ios-arm64.a`, `current ar archive`, architecture `arm64` |
| XCFramework | `SourceTier1IOSArm64.xcframework`, `ios-arm64` |
| Archive SHA-256 | `1f7a29e818c50831624bd73878aa97f77307d6abc89507684ab4aeea457648bb` |
| Archive undefined symbols | `nm -u` сохраняет внешние Tier0/CRT/C++/POSIX dependencies; это ожидаемо до Engine Core link |
| Object-level zero-undefined cases | 7 objects с `nundefsym 0`; остальные имеют реальные межбиблиотечные или system dependencies |

Финальный toolchain: macOS 15.8.3 build `24H241`, Xcode 16.4 build `16F6`,
iPhoneOS SDK 18.5. Финальный manifest подтверждает применение
`ci/tier1-ios/apply_ios_patches.py` к fetched upstream checkout.

## История диагностики и исправлений

Run: [48974210162](https://github.com/GeORgick777/cssource-ios/actions/runs/48974210162)

| Результат | Значение |
|---|---|
| Discovered translation units | 48 |
| Successfully compiled | 21 |
| Blocked | 27 |
| Archive members | 21 objects |
| Archive | `libsource-tier1-ios-arm64.a` |
| Archive SHA-256 | `e1381b825b67edf14924c427770931c69e3450427a2793aa0e844dd24a7e4cea` |
| XCFramework | `SourceTier1IOSArm64.xcframework` |

Причины первого run:

- 25 units получили `public/tier1/utlmemory.h:337: use of undeclared identifier 'g_pMemAlloc'` из-за несовпадения iOS `NO_MALLOC_OVERRIDE` configuration с upstream `_LINUX`-only `REMEMBER_ALLOC_SIZE_FOR_VALGRIND` path.
- `checksum_md5.cpp` использует legacy `register`, который Apple Clang
  диагностирует как ошибку в C++17.
- `fileio.cpp` после общего memory error также содержит
  `CDirWatcher::AddFileToChangeList` declaration mismatch: implementation
  unconditional, declaration guarded by `OSX`/`LINUX`/`WIN32`.

Следующий run проверил первые две минимальные build-configuration fixes.

## Второй полный remote run

Run: [48974543843](https://github.com/GeORgick777/cssource-ios/actions/runs/48974543843)

После добавления `REMEMBER_ALLOC_SIZE_FOR_VALGRIND=1` и unit-specific
`-Wno-register` результат улучшился до **47/48 VERIFIED**, **1 BLOCKED**.
Archive содержит 47 реальных objects. Единственный оставшийся compiler error:

```text
tier1/fileio.cpp:448:19: error: out-of-line definition of
'AddFileToChangeList' does not match any declaration in 'CDirWatcher'
```

Причина подтверждена в upstream headers: declaration находится под `OSX`,
`LINUX` или `WIN32`, а definition не имеет guard. Patch
`ci/tier1-ios/apply_ios_patches.py` добавляет `IOS` к declaration и
ограничивает definition теми же platform families. Patch применяется к
зафиксированному upstream checkout в workflow; upstream repository не
подменяется и не копируется в project tree.
