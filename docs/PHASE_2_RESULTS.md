# Phase 2: Tier0 / platform / Engine Core link gate

Дата начала: **2026-12-12**
Статус: **VERIFIED — compile/archive gate и Engine Core link probe успешно выполнены**

## Цель и границы

Phase 2 проверяет переход от подтверждённого Tier1 archive к реальной iOS
ARM64 link boundary. В gate входят:

- pinned upstream `source-engine-ios-render-build`;
- детерминированный iOS patcher из Phase 1.2;
- Tier1 archive, воспроизводимо собранный из тех же 48 units;
- POSIX/iOS subset `tier0`, выбранный по upstream `tier0/wscript`;
- реальные `vstdlib/cvar.cpp`, `vstdlib/KeyValuesSystem.cpp` и
  `vstdlib/random.cpp`;
- executable link probe с реальным Tier1 archive extraction и `-force_load` для
  Tier0/vstdlib platform archives.

Probe проверяет compile/link/platform metadata и symbol resolution. Он не
является runtime, signed application, device launch или CS:S gameplay proof.

## Зафиксированный источник и toolchain

| Поле | Значение |
|---|---|
| Upstream repository | `https://github.com/IHateNumber3/source-engine-ios-render-build.git` |
| Upstream commit | `efda7d36c57215bcb0f1e676341e77c448b91a90` |
| Target | `arm64-apple-ios` |
| Minimum deployment target | iOS 15.0 |
| Runner | `macos-15`, ARM64 |
| Expected toolchain | macOS 15.8.3, Xcode 16.4, iPhoneOS SDK 18.5 |
| Workflow | `.github/workflows/ios-phase2-link.yml` |
| Tier0 driver | `ci/tier0-ios/build_tier0.sh` |
| vstdlib driver | `ci/vstdlib-ios/build_vstdlib.sh` |
| Link probe | `ci/phase2-ios/link_probe.sh` |
| Symbol analyzer | `ci/phase2-ios/analyze_symbols.py` |

## Tier1 dependency map

Источник исходного списка — `nm -arch arm64 -u` финального Phase 1.2 archive.
Apple SDK symbols не считаются engine errors. Engine symbols сопоставлены с
реальными реализациями в pinned upstream; полный raw inventory сохранён в
`build/phase2/tier1-dependency-map.tsv`. Классификатор сохраняет отдельный
`UNKNOWN` статус для C++-mangled имён, которые не удалось автоматически
сопоставить по префиксу; это не linker failure. Итоговый executable link и
его `NOUNDEFS` header являются проверкой фактического resolution.

| Символ или группа | Реализация | Компонент | Phase 2 status |
|---|---|---|---|
| `_Error`, `_Warning`, `_Msg`, `_DevMsg` | `tier0/dbg.cpp` | Tier0 diagnostics | VERIFIED source + link |
| `_CommandLine_Tier0` | `tier0/commandline.cpp` | Tier0 command line | VERIFIED source + link |
| `_Plat_IsInDebugSession`, `_Plat_localtime` | `tier0/platform_posix.cpp` | Tier0/platform | VERIFIED source + link |
| `_ThreadGetCurrentId`, `_ThreadInMainThread` | `tier0/threadtools.cpp` | Tier0/platform threading | VERIFIED source + link |
| `_LoggingSystem_LogDirect` | `tier0/logging.cpp` | Tier0 logging | VERIFIED source + link |
| `_g_pCVar` | `tier1/tier1.cpp` | Tier1 global | VERIFIED archive + link |
| `_KeyValuesSystem` | `vstdlib/KeyValuesSystem.cpp` | vstdlib | VERIFIED source + link |
| `V_*`, `Q_*`, `CUtlBuffer`, `CUtlString`, `KeyValues` | `tier1/*.cpp` | Tier1 internal | VERIFIED archive + link |
| `_LzmaDec_*` | `utils/lzma/C/LzmaDec.c` | Tier1 LZMA | VERIFIED archive + link |
| `malloc`, `free`, `memcpy`, `strlen`, stdio, `iconv`, `clock_gettime` | Apple SDK / libSystem | C/C++/POSIX | SYSTEM dependency |
| `pthread_*` | Apple SDK / libSystem | pthread | SYSTEM dependency |
| `__cxa_*`, `__gxx_*`, `__Unwind_*`, libc++ symbols | Apple SDK / libc++ | C/C++ runtime | SYSTEM dependency |

Прямые зависимости на `IFileSystem` и другие Engine Core interfaces остаются
за пределами выбранного minimal link boundary: они не закрываются dummy
symbols и будут добавлены только вместе с реальной filesystem implementation.

## Выбранный Tier0/platform subset

Набор основан на POSIX branch upstream `tier0/wscript` и фактических Tier1
undefined symbols. Windows-only diagnostics, `.rc`, `stacktools`,
`memdbg`, `memstd` allocator override, `cpu_usage` и VCR playback не включены в
этот gate, поскольку они не являются обязательными реализациями для текущего
compile/link boundary или требуют отдельного platform contract.

| Unit | Роль | Статус |
|---|---|---|
| `commandline.cpp` | `CommandLine_Tier0` | VERIFIED compile + archive + link |
| `cpu.cpp` | базовая CPU abstraction | VERIFIED compile + archive + link |
| `cpu_posix.cpp` | POSIX CPU path | VERIFIED compile + archive + link |
| `dbg.cpp` | `Error`, `Warning`, `Msg`, diagnostics | VERIFIED compile + archive + link |
| `fasttimer.cpp` | timer support | VERIFIED compile + archive + link |
| `logging.cpp` | logging system | VERIFIED compile + archive + link |
| `mem.cpp` | memory error/scratch support | VERIFIED compile + archive + link |
| `mem_helpers.cpp` | memory helpers | VERIFIED compile + archive + link |
| `minidump.cpp` | portable minidump user-stream functions used by `mem.cpp` | VERIFIED compile + archive + link |
| `pme_posix.cpp` | POSIX PME hooks | VERIFIED compile + archive + link |
| `platform_posix.cpp` | time, command line, POSIX platform | VERIFIED compile + archive + link |
| `threadtools.cpp` | pthread/thread synchronization | VERIFIED compile + archive + link |
| `tier0_strtools.cpp` | Tier0 string helpers | VERIFIED compile + archive + link |
| `vprof.cpp` | profiling symbols required by headers | VERIFIED compile + archive + link |

`tier0/wscript` также перечисляет дополнительные POSIX units
`assert_dialog.cpp`, `cpumonitoring.cpp`, `PMELib.cpp`, `progressbar.cpp`,
`security.cpp`, `systeminformation.cpp`, `thread.cpp`, `tslist.cpp` и другие.
Они остаются отдельным follow-up inventory и не объявляются ненужными до
Engine Core compile gate, если следующий link diagnostic предъявит их symbols.

Для standalone static build драйвер передаёт upstream build-contract defines:
`TIER0_DLL_EXPORT` для экспортируемых Tier0 definitions, `STATIC_TIER0` для
Tier1/vstdlib headers и значения `WAF_CFLAGS`/`WAF_LDFLAGS`, которые upstream
обычно генерирует в `tier0/wscript::configure`. Это не изменяет исходники
upstream и необходимо, чтобы direct Apple Clang invocation совпадал с Waf ABI.

## vstdlib boundary

`vstdlib/cvar.cpp` реализует реальный `ICvar` implementation и нужен для
`g_pCVar`-related Engine Core consumers. `vstdlib/KeyValuesSystem.cpp`
реализует `KeyValuesSystem()` и использует реальные Tier1 containers,
`CMemoryStack`, `CUtlMemoryPool` и `CThreadFastMutex`. `random.cpp` проверяет
базовый vstdlib ABI boundary без добавления synthetic source.

## Link probe policy

`ci/phase2-ios/engine_core_link_probe.cpp` вызывает реальные APIs из
`CommandLine`, `CUtlBuffer`, `CUtlString`, `RandomSeed`, `ThreadGetCurrentId`
и `Plat_FloatTime`. `link_probe.sh` подключает реальный Tier1 archive обычным
static extraction, чтобы сохранить upstream alternative objects `diff.cpp` и
`undiff.cpp` без искусственного duplicate-symbol failure; Tier0 и vstdlib
archives подключаются через `-force_load`. Затем сохраняются `file`, `otool`,
`nm -u` и SHA-256.

Успешный executable link означает, что заявленная граница archive-level
символов разрешена Apple linker и указанными source components. Это не
означает, что весь `engine/` или iOS runtime собран.

## Remote result

Run `48978700981` подтвердил `Tier1 48/48`, `Tier0 14/14` и `vstdlib 3/3`
translation units, создание трёх реальных ARM64 archives и успешный Engine
Core link probe. Artifact:
`ios-phase2-arm64-683459a360d4d8f74da7ef06df678262751950d4feb50aadedfaacd2da0f67c4`.
Artifact API: `https://api.github.com/repos/GeORgick777/cssource-ios/actions/artifacts/16618154654/zip`.

| Проверка | VERIFIED result |
|---|---|
| Actions run | [48978700981](https://github.com/GeORgick777/cssource-ios/actions/runs/48978700981) |
| Workflow commit | `683459a360d4d8f74da7ef06df678262751950d4feb50aadedfaacd2da0f67c4` |
| Tier1 compile/archive | 48/48 units, 48 archive objects |
| Tier0 compile/archive | 14/14 units, 14 archive objects |
| vstdlib compile/archive | 3/3 units, 3 archive objects |
| Tier1 archive SHA-256 | `c9d6c83c1236b299768a201a8056afb8f9f9ebfe3a8ff9a24e81b55d9a290679` |
| Tier0 archive SHA-256 | `2e65cf36c5ba07a2087cedad65faa24e5dd6a7333d9d8f8e16d6d6c23779f5f8` |
| vstdlib archive SHA-256 | `65f21831c657b82dc6e777588f6755e91aa5af93d3473f254456fa9a52c5c5d8` |
| Probe binary | `Mach-O 64-bit executable arm64` |
| Probe Mach-O header | `EXECUTE`, `ARM64`, `NOUNDEFS`, `PIE` |
| Probe `LC_BUILD_VERSION` | platform `2` (iOS), min OS `15.0`, SDK `18.5` |
| Probe SHA-256 | `feff69b37b7fffb19958ef41cefc843e1395f658dcbb7fedcc042da5eb3ef4f4` |
| Probe `nm -u` | 139 только Apple/libc++/POSIX/pthread runtime imports; engine symbols отсутствуют |

`diff.cpp` и `undiff.cpp` сохранены в Tier1 archive как upstream real objects;
probe подключает Tier1 обычным archive extraction, а Tier0/vstdlib через
`-force_load`, поэтому alternative `ApplyDiffs` implementations не создают
искусственный duplicate-symbol failure.

Результат этого run — **VERIFIED compile/archive/link boundary**. Он не
подтверждает runtime execution, code signing, device launch, renderer,
filesystem/GameData integration или CS:S gameplay.

Фактические данные из
[Phase 2 workflow](../.github/workflows/ios-phase2-link.yml) сохранены в artifact
и отражены выше:

- Run ID и Actions URL;
- counts для Tier1, Tier0 и vstdlib;
- списком archive members;
- link probe result;
- unresolved symbols executable, если они останутся;
- SHA-256 каждого archive и executable;
- точной границей VERIFIED / PARTIAL / BLOCKED.

Remote evidence Phase 2 имеет статус **VERIFIED для compile/archive/link boundary**.

## Следующий gate

Следующий этап — расширить compile/link inventory реальными `filesystem`,
`appframework`, `mathlib`, `tier2` и `tier3` units, начиная с unresolved
symbols probe. Runtime, renderer, audio, UIKit lifecycle, signing/device launch
и CS:S gameplay остаются последующими gates.
