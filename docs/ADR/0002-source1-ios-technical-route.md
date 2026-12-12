# ADR 0002: Source 1 iOS ARM64 technical route

- **Status:** Accepted for Phase 1 investigation
- **Date:** 2026-12-12
- **Decision owners:** CS:S iOS project

## Context

The Phase 0 audit found no repository that combines a complete, rights-cleared
CS:S game layer with a current iOS ARM64 Source 1 build. The official Source
SDK 2013 supplies a permitted Source 1 engine reference but no CS:S game code
and no Apple target. The community CS:S tree measures the missing game-module
delta but has UNKNOWN provenance. Existing mobile Source forks disclose TF2
2018 leak origin and cannot be product dependencies. Xash3D has iOS ARM64 CI,
but is GoldSrc rather than Source 1.

The audit did find a concrete arm64/iOS 12 SDL2 + ANGLE/EGL/GLES target in a
study-only fork, plus SDL UIKit/Metal/touch/audio platform code. This is useful
technical evidence, not product support evidence.

## Decision

1. Use the official Source SDK 2013 only within the Valve license as the
   permitted engine/platform starting point.
2. Require a separately rights-cleared CS:S client/server/shared component or
   an independently reviewed clean-room implementation before CS:S integration.
   The unresolved community tree may be measured and referenced, but not copied
   into the product.
3. Build a new iOS ARM64 platform boundary around lifecycle, drawable sizing,
   logging, filesystem root injection, touch/controller actions and audio
   interruption handling.
4. Evaluate ANGLE/EGL/GLES over Metal as the first compatibility renderer. It
   is selected because it can preserve a GLES-facing Source material/shader
   path while using Apple's Metal implementation underneath. Pin and audit
   ANGLE independently before adding it.
5. Keep native Metal as a later renderer option. Do not start by rewriting the
   complete Source material and shader system unless the compatibility proof
   fails or platform requirements make it necessary.
6. Use SDL only for audited platform services where it reduces duplicated
   UIKit, touch, controller and audio code. SDL does not replace the Source
   renderer, filesystem semantics, game logic or Steam-dependent interfaces.
7. Make Phase 1 a clean macOS CI proof of a minimal permitted iOS application
   and static Source-derived library. It must contain no leak-derived code,
   unresolved CS:S source or CS:S assets.

## Consequences

This route minimizes duplicated engine work while preserving the requested
real CS:S objective. It does not remove the largest blocker: the game-code
component is still **BLOCKED** until provenance/permission or a clean-room
implementation is established. A generic arm64 build, a first frame or a test
scene must not be called a CS:S runtime.

The renderer decision is deliberately staged. ANGLE may reduce the initial
Source renderer delta, but it introduces a framework supply chain, EGL surface
ownership and shader compatibility work. Native Metal may be preferable later,
but its initial implementation cost is higher.

## Evidence

- [`ENGINE_RESEARCH.md`](../../ENGINE_RESEARCH.md)
- [`docs/PHASE_0_RESULTS.md`](../PHASE_0_RESULTS.md)
- [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md)
- [`docs/TOOLCHAIN.md`](../TOOLCHAIN.md)
- [`docs/ADR/0001-phase0-source-boundary.md`](0001-phase0-source-boundary.md)
