# Phase 1.2: полноценная компиляция Tier1 для iOS ARM64

Дата начала: **2026-12-12**
Статус: **IN PROGRESS — 47/48 units VERIFIED, fileio iOS guard fix ожидает remote run**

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
| SDK | iPhoneOS SDK, expected baseline iOS 18.5 |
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
  для iOS build `IOS` задаётся без `OSX`, поэтому результат должен показать,
  требует ли этот старый source дополнительной адаптации.
- Win32 headers находятся в conditional branches у ряда units, но наличие
  `#include <windows.h>` проверяется compile run, а не исключается заранее.

## Текущий статус до remote run

| Результат | Статус |
|---|---|
| Полный inventory `.cpp`/`.h` | **VERIFIED** по pinned upstream tree |
| Dependency graph | **LIKELY**, основан на реальных includes и `tier1/wscript`; окончательная граница symbols — после compile/link logs |
| Масштабируемый driver | **VERIFIED** run `48974210162`; 48 units обработаны автоматически |
| `tier1/checksum_crc.cpp` | **VERIFIED** предыдущим run `48972268983` |
| Первый полный compile | **VERIFIED** run `48974210162`: 21/48 units |
| Первый общий Tier1 archive | **VERIFIED** run `48974210162`: 21 objects |
| Остальные units | **BLOCKED** в первом run; 25 имели общий `g_pMemAlloc` header error, `checksum_md5.cpp` — legacy `register`, `fileio.cpp` — declaration mismatch |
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

## Ожидаемые ограничения

До remote execution нельзя присваивать units статус VERIFIED. Если полный набор
не соберётся, Phase 1.2 завершается доступным archive, а каждая причина
фиксируется как BLOCKED с исходником и compiler diagnostic.

## Первый полный remote run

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

Следующий run проверяет первые две минимальные build-configuration fixes;
`fileio.cpp` остаётся отдельной source-level iOS adaptation gate.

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
