# ADR 0004: Incremental real Source Engine compilation for iOS ARM64

- **Status:** Accepted and VERIFIED for the first real Source component gate
- **Date:** 2026-12-12
- **Decision owners:** CS:S iOS project

## Context

The previous workflow compiled an artificial `engine_proof.cpp`. That verified
the Apple toolchain shape only and did not satisfy the Phase 1 requirement for a
real Source Engine component. The selected primary repository already contains
Waf/iOS configuration, Source tier libraries, SDL integration and ANGLE
packaging, but the full engine has not yet been proven on the project runner.

## Decision

1. Fetch the exact primary revision
   `efda7d36c57215bcb0f1e676341e77c448b91a90` during GitHub Actions.
2. Start with the independently compilable real translation unit
   `tier1/checksum_crc.cpp` and its existing public Source headers.
3. Compile it with Apple Clang for `arm64-apple-ios`, archive the resulting
   object into `libsource-tier1-checksum.a`, and verify Mach-O metadata.
4. Keep the build incremental: tier0, remaining tier1, filesystem, renderer,
   engine core, client and CStrike are separate subsequent gates.
5. Do not replace the real Source file with a local stub and do not call the
   archive an engine runtime.
6. Keep SDL/ANGLE/framework packaging separate from the first source-level
   compile so the first failure identifies a concrete Source or toolchain issue.

## Consequences

- The first Phase 1 artifact is meaningful Source code, while still being small
  enough to diagnose on a hosted macOS runner.
- Direct compilation bypasses Waf only for this diagnostic translation unit;
  upstream Waf remains the integration path for the complete engine.
- A successful archive proves one real tier component, not the complete engine,
  iOS app, map load or device launch.
- The workflow has no Apple Developer signing requirement at this stage.
- Run `48972268983` verified the first gate: real Source input, Apple Clang,
  iOS SDK 18.5, Mach-O arm64 object, static archive and `ios-arm64`
  `XCFramework`.

## Exit criteria for the next gate

- Completed workflow with compiler logs and artifact;
- `file`, `otool`, `lipo`, `nm` and SHA-256 evidence;
- documented first compiler failure and fix, if applicable;
- then add a real tier0 dependency/build target rather than expanding directly
  to the complete game.

## Дополнение 2026-12-18: game target и диагностика полной линковки

Renderer Link Gate (M1B-B) собирает полный upstream граф через
`scripts/ios/package-ipa.sh` (`./waf configure --ios --togles --angle
--build-games=$GAME`). Факты, установленные по pinned tree и логам:

- Upstream `.github/workflows/ios-build.yml` предлагает только `portal` и
  `portal2`; `hl2` (в run `50276074837` собран полностью) и
  `cstrike` в iOS конфигурации upstream не собираются. VScript (`g_pScriptVM`,
  `CBaseEntity::GetScriptDesc()`) — Portal back-port в shared server-коде, его
  исходники в дереве отсутствуют.
- Run `49007239589`: 1834 translation units, 30 целей слинкованы (включая
  `libengine.dylib`, `libtogl.dylib`, `libclient.dylib`), `libserver.dylib` —
  2 undefined VScript symbols, 342 задачи из 2207 не выполнялись.
- Run `50276074837` (push, `hl2`, commit `c6da05a3…`): 2207/2207 задач, 47 целей
  слинкованы с `-Wl,-undefined,error`, 26 файлов установлены в bundle, ad-hoc
  подпись проверена, упакован `game-SourceEngine-hl2.ipa`.
- Run `50280717009` (`workflow_dispatch`, `cstrike`, тот же commit): 2275/2275
  задач, те же 47 целей, 0 ошибок, 26 файлов, `game-SourceEngine-cstrike.ipa`.
  Gate пройден: линкуются оба target'а (2026-12-18).

Решение:

1. Non-Portal target строятся без VScript VM: Portal-специфичный код
   компилируется только под `PORTAL2` (`ci/phase3-ios/patch_non_portal_vscript.py`,
   `patch_vscript_guard.py`, `patch_point_template_portal_apis.py`). Фиктивные
   определения `g_pScriptVM`/`GetScriptDesc` и NULL-подмена VM не допускаются.
2. `push` собирает `hl2` — upstream default и сравнимый baseline;
   `workflow_dispatch` с `game: cstrike` собирает target проекта на том же
   commit. Gate считается пройденным, когда линкуются оба target.
3. `./waf build --keep` (`patch_waf_continue_on_error.py`): waf выполняет все
   задачи, не зависящие от упавших, печатает все ошибки и остаётся с non-zero
   exit, поэтому один macOS run заменяет несколько итераций «по одной ошибке».
4. Общая `concurrency` group `ios-macos-build` в renderer и Phase 3 workflows
   сериализует тяжёлые macOS jobs: один push триггерит оба, при `697028a5` они
   выполнялись одновременно. Docs-изменения не триггерят renderer-сборку.

Последствия: успешная линковка отдельных библиотек (включая `libclient.dylib`)
не считается доказательством готовности движка или игры; критерием остаются
полная линковка `hl2` и `cstrike` без unresolved symbols, затем — runtime gates
M1B-C/D/E. Следующий шаг после link gate — runtime: Simulator-сборка движка
(`--ios --simulator` в `scripts/waifulib/xcompile.py`), unattended-запуск без
`IOS_LaunchDialog()` и проверка реальной загрузки dylib, install names и ANGLE
frameworks по `boot_diag.log`; собранный IPA сам по себе остаётся только build
artifact.
