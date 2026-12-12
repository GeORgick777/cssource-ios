# Phase 2: Tier0 / platform / Engine Core link gate

Дата начала: **2026-12-12**
Статус: **IN PROGRESS — compile/archive gate VERIFIED, Engine Core link probe повторяется после ABI fix**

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
реальными реализациями в pinned upstream; окончательный статус каждого ряда
подтверждается `build/phase2/tier1-dependency-map.tsv` после remote run.

| Символ или группа | Реализация | Компонент | Статус до Phase 2 run |
|---|---|---|---|
| `_Error`, `_Warning`, `_Msg`, `_DevMsg` | `tier0/dbg.cpp` | Tier0 diagnostics | VERIFIED по source audit |
| `_CommandLine_Tier0` | `tier0/commandline.cpp` | Tier0 command line | VERIFIED по source audit |
| `_Plat_IsInDebugSession`, `_Plat_localtime` | `tier0/platform_posix.cpp` | Tier0/platform | VERIFIED по source audit |
| `_ThreadGetCurrentId`, `_ThreadInMainThread` | `tier0/threadtools.cpp` | Tier0/platform threading | VERIFIED по source audit |
| `_LoggingSystem_LogDirect` | `tier0/logging.cpp` | Tier0 logging | VERIFIED по source audit |
| `_g_pCVar` | `tier1/tier1.cpp` | Tier1 global | VERIFIED в Tier1 archive source set |
| `_KeyValuesSystem` | `vstdlib/KeyValuesSystem.cpp` | vstdlib | VERIFIED по source audit; link pending |
| `V_*`, `Q_*`, `CUtlBuffer`, `CUtlString`, `KeyValues` | `tier1/*.cpp` | Tier1 internal | VERIFIED в Tier1 archive |
| `_LzmaDec_*` | `utils/lzma/C/LzmaDec.c` | Tier1 LZMA | VERIFIED в Tier1 archive |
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
| `commandline.cpp` | `CommandLine_Tier0` | PENDING remote compile |
| `cpu.cpp` | базовая CPU abstraction | PENDING remote compile |
| `cpu_posix.cpp` | POSIX CPU path | PENDING remote compile |
| `dbg.cpp` | `Error`, `Warning`, `Msg`, diagnostics | PENDING remote compile |
| `fasttimer.cpp` | timer support | PENDING remote compile |
| `logging.cpp` | logging system | PENDING remote compile |
| `mem.cpp` | memory error/scratch support | PENDING remote compile |
| `mem_helpers.cpp` | memory helpers | PENDING remote compile |
| `minidump.cpp` | portable minidump user-stream functions used by `mem.cpp` | PENDING remote compile |
| `pme_posix.cpp` | POSIX PME hooks | PENDING remote compile |
| `platform_posix.cpp` | time, command line, POSIX platform | PENDING remote compile |
| `threadtools.cpp` | pthread/thread synchronization | PENDING remote compile |
| `tier0_strtools.cpp` | Tier0 string helpers | PENDING remote compile |
| `vprof.cpp` | profiling symbols required by headers | PENDING remote compile |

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

Run `48978430310` подтвердил `Tier1 48/48`, `Tier0 14/14` и `vstdlib 3/3`
translation units, а также создание трёх реальных ARM64 archives. Его link
probe был **BLOCKED** на duplicate symbol `ApplyDiffs` при `-force_load` всего
Tier1 archive: upstream archive содержит альтернативные реальные
`diff.cpp`/`undiff.cpp` implementations. Текущий probe оставляет Tier1 archive
в штатном extraction mode и принудительно загружает только Tier0/vstdlib;
следующий run должен отдельно подтвердить link outcome.

Этот раздел заполняется после выполнения
[Phase 2 workflow](../.github/workflows/ios-phase2-link.yml) фактическими:

- Run ID и Actions URL;
- counts для Tier1, Tier0 и vstdlib;
- списком archive members;
- link probe result;
- unresolved symbols executable, если они останутся;
- SHA-256 каждого archive и executable;
- точной границей VERIFIED / PARTIAL / BLOCKED.

До этого remote evidence Phase 2 имеет статус **PARTIAL / PENDING**.

## Следующий gate

Если probe завершится успешно, следующий этап — расширить compile/link inventory
реальными `filesystem`, `appframework`, `mathlib`, `tier2` и `tier3` units,
начиная с unresolved symbols probe. Если probe заблокирован, исправляется
первая подтверждённая compile или link причина, а не добавляются заглушки.
