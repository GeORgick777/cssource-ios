# Архитектура после Phase 0 и ADR 0003

## Decision

Использовать двухслойную архитектуру и сохранять gate для разрешённого
исходного кода перед интеграцией game modules. Технический primary Phase 1 —
`source-engine-ios-render-build` для Apple ARM64 platform proof; fallback —
`nillerusr/source-engine`; `tf2classic-source-engine` остаётся ARM64/CMake
reference. Ни один из них пока не является подтверждённым CS:S runtime.

```text
┌─────────────────────────────────────────────────────────────┐
│ iOS Launcher (Swift/Objective-C)                            │
│ import/verify GameData, settings, lifecycle, diagnostics     │
└──────────────────────────────┬──────────────────────────────┘
                               │ narrow Objective-C++ bridge
┌──────────────────────────────▼──────────────────────────────┐
│ Engine Runtime (C/C++)                                      │
│ platform adapter · filesystem · renderer · audio · input    │
│ frame loop · engine interfaces                              │
└──────────────────────────────┬──────────────────────────────┘
                               │ user-selected data only
┌──────────────────────────────▼──────────────────────────────┐
│ Application sandbox / Application Support / GameData        │
│ lawfully obtained user content; never part of IPA or Git    │
└─────────────────────────────────────────────────────────────┘
```

Это целевая архитектура, а не заявление о готовой поддержке runtime. Текущее
состояние проекта — в `docs/MILESTONE_2_ENGINE_LIFECYCLE.md` (жизненный цикл
движка) и `docs/MILESTONE_1B_FINAL_RESULTS.md` (статусы gates M1B); словарь
статусов — в `docs/REPORT_FORMAT.md`.

## Legal source boundary

С 2026-12-19 действует политика использования open-source источников владельца проекта
(`AGENTS.md`; `docs/LEGAL_AND_LICENSES.md`, раздел 1): исследование источников не
ограничивается, лицензия — условие использования, а не запрет; код деревьев, произведённых
от `nillerusr/source-engine`, не переносится в распространяемую часть без подтверждённого
правового основания (раздел 6 политики). Формулировки «rejected; no code or patches may be
copied» (раздел «Alternatives recorded») и «must not be incorporated» аудита Phase 0 заменены
этой политикой; реестр внешних компонентов и фактические условия распространения — разделы
4–6 `docs/LEGAL_AND_LICENSES.md`.

`Engine/Upstream` может содержать только проверенный разрешённый upstream,
управляемый pinned submodule/fork. Исследованные leak-derived forks не входят
в продукт автоматически. `source-engine-ios-render-build` используется как
технический baseline исследования; `nillerusr` — как fallback для сравнения
engine/materialsystem. CS:S game code остаётся вне продукта до документированного
разрешения или независимо проверенной clean-room реализации. Official SDK не
считается содержащим CS:S.

The first build target must therefore be a platform/engine proof that does not
pretend to implement CS:S. A real CS:S game target can be added only after one
of these conditions is met:

1. Valve or another rights holder grants documented permission for the required
   game code; or
2. an independently reviewed clean-room implementation supplies equivalent
   game interfaces and behavior without copying restricted code.

## Launcher responsibilities

- use the system document picker to import a user-selected folder/archive;
- copy into `Application Support/GameData/CounterStrikeSource` via a staging
  directory;
- normalize paths and reject absolute paths, `..`, symlinks and executable
  payloads;
- enforce an unpacked-size limit and safe archive handling;
- record local SHA-256 values and required/missing file status;
- enable Launch only after the runtime's actual required data checks pass;
- expose runtime logs and last failure without importing executable code.

The launcher must not download Steam content, include VPKs in the app, or use
private APIs to access another application's files.

## Engine bridge

Keep Swift/UIKit out of engine libraries. Use a small Objective-C++ bridge with
explicit ownership and error propagation:

```objc
typedef NS_ENUM(NSInteger, EngineState) {
    EngineStateStopped,
    EngineStateStarting,
    EngineStateRunning,
    EngineStateFailed
};

@interface EngineBridge : NSObject
- (BOOL)startWithGameDataPath:(NSString *)path error:(NSError **)error;
- (void)stop;
- (void)sendTouchEvent:(NSDictionary *)event;
@end
```

This is an interface boundary proposal, not evidence that a selected Source
runtime already implements these calls. C++ exceptions must not cross the
bridge. Callbacks to Swift must return on the documented main queue.

## Runtime subsystems

### Tier1 build layer

Phase 1.2 introduces a reproducible source-level build gate between the upstream
tree and Engine Runtime. `ci/tier1-ios/build_tier1.sh` discovers the pinned
upstream `tier1` sources, compiles them independently for `arm64-apple-ios` and
creates `libsource-tier1-ios-arm64.a` only from successful objects. The archive
is an engine library component; it is not an executable, signed app or complete
runtime. Failed source units remain visible in `compile-summary.tsv` and are
not replaced by stubs.

The next dependency edge is:

```text
Tier1 archive -> tier0/platform -> tier2/tier3/vstdlib/mathlib
               -> appframework/filesystem -> Engine Core -> client/game modules
```

Phase 3 adds the first real static AppSystem bootstrap boundary. The UIKit host
calls a narrow Objective-C++ bridge, which owns an upstream `CAppSystemGroup`;
the group creates the CVar and `IFileSystem` systems, connects and initializes
them in Source order, then shuts them down in reverse order. This is recorded
separately from the full `engine/` integration in `docs/PHASE_3_RESULTS.md` and
ADR `docs/ADR/0005-phase3-appsystem-bootstrap.md`.

The selected boundary has passed ARM64 compile/archive/link and unsigned iOS app
builds, plus a two-session iOS Simulator lifecycle smoke test with successful
Source AppSystem startup and controlled shutdown (run `48989373764`). This is
runtime evidence for the bootstrap boundary, not for the full engine, renderer,
CS:S game modules or gameplay; physical-device execution is BLOCKED (no signing
identity or provisioning profile is available).

Phase 2 verified the first selected edge with real artifacts: 48 Tier1 objects,
14 POSIX/iOS Tier0 objects and 3 vstdlib objects link into an ARM64 iOS Mach-O
probe. The probe is intentionally narrower than the full runtime: `engine/`,
tier2/tier3, filesystem, renderer, audio, UIKit lifecycle and GameData remain
separate gates. The verified boundary is documented in
`docs/PHASE_2_RESULTS.md` and run `48978700981`.

Since then the full engine graph of the pinned upstream — `engine/`,
tier2/tier3, filesystem, the graphics AppSystems and the `hl2`/`cstrike` client
and server libraries — is compiled and linked for iOS ARM64 with
`-Wl,-undefined,error`: VERIFIED (runs `50276074837`, `50280717009`;
`docs/MILESTONE_1B_FINAL_RESULTS.md`). Audio runtime, the UIKit lifecycle of the
engine application and GameData remain separate gates.

The Phase 1.2 driver intentionally remains direct Apple Clang orchestration. The
selected upstream build system is Waf, and the immediate goal is an exact,
diagnosable source boundary. A CMake migration is not justified until the Waf
configuration and iOS platform dependencies are proven across more than this
library.

### Platform and lifecycle

An iOS adapter owns the application lifecycle, drawable size/orientation,
pause/resume, main-thread restrictions and logging. The engine frame loop must
be driven by a controlled display callback and must stop cleanly when the app
is suspended.

### Graphics

ADR `docs/ADR/0006-ios-renderer-backend.md` selects the pinned upstream
`shaderapidx9` + `DX_TO_GL_ABSTRACTION` → ToGLES path for investigation. Its
D3D9-shaped device methods remain active. The full graphics graph is compiled
and linked for iOS ARM64 — VERIFIED (runs `50276074837`, `50280717009`). In the
Simulator — VERIFIED: SDL window, EGL context and ANGLE frameworks loaded from
the bundle (run `50378640944`); the game window and the ToGLES device created
behind `materials->SetMode()` (run `50409997806`). That start is then stopped by
`Error()` in `SetupStartupGraphic()` on missing Valve content; no Source frame
has been rendered. On a physical device the path is BLOCKED (no
signing/provisioning), and ANGLE is not accepted as the deployable backend. The
source audit checkout has the exact pinned `thirdparty` submodule. Source
evidence, dependency provenance and separate M1B gates are in
`docs/MILESTONE_1B_RENDERER_BRINGUP.md`. A renderer flag or source `#ifdef IOS`
is not a support claim.

### Audio

Route decoded game audio through a documented iOS audio implementation and
handle interruptions, route changes and suspension. SDL may be an adapter, but
the actual linked backend and license must be recorded. No desktop ALSA,
DirectSound or arbitrary dynamic audio plugin can be assumed on iOS.

### Input

Keep an abstract action layer between UIKit/SwiftUI controls and engine input:
virtual stick, look zone, fire, aim, jump, crouch, reload, use and pause. The
input adapter should also permit GameController later, but initial touch input
must not hard-code UI coordinates into game logic.

### Filesystem

Implement a read-only game-data root abstraction over the sandbox import
directory. Preserve Source-style search-path and VPK semantics only when the
selected legal runtime actually requires them. Do not load executable code from
the imported data root. Dynamic library loading is a separate platform/legal
decision and is not a substitute for a statically linked runtime.

## Build and distribution shape

The intended iOS target is a native Xcode target with C/C++ compiled into the
application or an explicitly audited embedded framework. All executable code
must be present at build/sign time. Game content remains external user data.

Before adding CS:S code, the project needs:

- a macOS CI build of a minimal permitted runtime for `arm64` — done, VERIFIED:
  47 targets with `-Wl,-undefined,error` (runs `50276074837`, `50280717009`);
- a verified unsigned/device build artifact — the engine-only IPA is built in the
  same runs and uploaded by later ones as `ipa/game-SourceEngine-<game>.ipa`; it
  has never been installed on a device;
- actual device install/launch evidence from a supplied signing environment —
  BLOCKED;
- a written decision for the missing CS:S game-code component — open, it is a
  decision of the project owner.

Technical note: the `cstrike` game code of the pinned upstream is compiled and
linked in CI (run `50280717009`) as a build experiment; this does not change the
product boundary above.

The three public `cstrike_sdk2013` URLs are currently an audit reference only:
they resolve to one revision and their added game-code provenance is UNKNOWN.
The launcher/runtime boundary must not load executable modules from imported
GameData; all executable code must be built into the signed application.

## Выбор engine и границы fallback

- `source-engine-ios-render-build`: primary по близости к iOS ARM64 — содержит
  `aarch64-apple-ios`, ANGLE/EGL/GLES-over-Metal, SDL и IPA scripts;
  собственный audited iOS workflow upstream завершился failure (run
  `46980152001`), но тот же pin
  `efda7d36c57215bcb0f1e676341e77c448b91a90` собирается workflow проекта
  `.github/workflows/ios-milestone1b-renderer.yml` — VERIFIED (runs
  `50276074837`, `50280717009`).
- `nillerusr/source-engine`: fallback по актуальности общей Source 1 базы и
  OpenGL/materialsystem work; Apple target не найден.
- `tf2classic-source-engine`: reference по CMake, Android `arm64-v8a`, Linux
  AArch64 и ToGLES; iOS target не найден.

## Alternatives recorded

- **Leak-derived Source forks:** rejected; no code or patches may be copied.
- **Xash3D FWGS:** useful mobile architecture reference, but GoldSrc/GPL and
  does not implement Source 1 or CS:S.
- **Official SDK plus clean port:** technically and legally preferred current
  direction, but it cannot reach CS:S gameplay until the game-code gap is
  resolved.
