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
