# Phase 0 results и обновлённый маршрут

Date: **2026-12-12**
Status: **VERIFIED research; BLOCKED real CS:S runtime; LIKELY primary selected**

## Acceptance result

| Acceptance item | Result | Evidence |
|---|---|---|
| Direct repository/source inspection | **VERIFIED** | `ENGINE_RESEARCH.md` records source paths, build scripts, history and CI observations for the official SDK, all three CS:S URLs, two iOS forks, `nillerusr/source-engine`, TF2Classic components, Xash3D/HLSDK and SDL |
| Exact revisions and dates | **VERIFIED** | Repository matrix and `Scripts/validate_audit.py` |
| Separate technical and provenance fields | **VERIFIED** | Matrix records license, provenance, game code, build target, platform subsystems and verdict independently |
| Official SDK comparison | **VERIFIED** | Official tree has no `src/game/client/cstrike`, `server/cstrike` or `shared/cstrike`; no iOS target |
| Three CS:S fork comparison | **VERIFIED** | All three resolve to `f6f960f...`; the three mobile/Source candidates each contain 116 client, 96 server and 86 shared CStrike files |
| Modern iOS ARM64 evidence | **VERIFIED as reference evidence only** | Render fork has `aarch64-apple-ios`/arm64/iOS 12 target text; Xash has successful iOS arm64 workflow; neither proves CS:S |
| Real CS:S map/bot launch | **BLOCKED** | No complete rights-cleared game-code component, iOS build or device run was available |
| Game data boundary | **VERIFIED policy** | User data remains outside Git and IPA; launcher imports into sandbox |

## Findings that change the plan

1. The missing CS:S layer is the main Source 1 product risk. It includes client,
   server and shared code, not just scripts or a launcher. A first-match path
   also needs CS-specific entities, weapons, HUD, rules, navigation/NextBot,
   physics integration and matching external content.
2. The three CS:S URLs do not provide three independent alternatives. They are
   aliases of the same revision and history. Their technical value is a source
   inventory, while their product eligibility is **UNKNOWN** until provenance
   and redistribution rights are documented.
3. `source-engine-ios-render-build`, `tf2classic-source-engine` and
   `nillerusr/source-engine` contain the same full CStrike directory shape at
   the audited revisions. This is **VERIFIED** tree evidence, but none of the
   three has a verified CS:S map or bot run.
4. Existing iOS work proves that Source-like code can be wired to SDL and a
   GLES-facing renderer, but the evidence is split across leak-derived trees.
   It can inform a clean implementation plan without becoming a product
   dependency.
5. ANGLE/EGL/GLES over Metal is the most plausible first compatibility renderer
   for a Source material system. It is a candidate, not a support claim; its
   source/binary supply chain and actual build must be audited independently.
6. Xash3D is useful evidence for iOS lifecycle, touch, filesystem, Xcode and CI
   packaging, but adapting GoldSrc to CS:S would replace rather than port the
   Source 1 engine and is not a credible route.

## Recommended route

Proceed with **ADR 0003** and the following technical order:

- `source-engine-ios-render-build` as the **technical primary** for the first
  iOS ARM64 platform proof: Apple target, SDL lifecycle, drawable sizing and
  ANGLE/EGL/GLES packaging;
- `nillerusr/source-engine` as the **engine fallback** for a newer common Source
  base and its OpenGL/materialsystem work;
- `tf2classic-source-engine` as the **ARM64/CMake portability reference**;
- a separately rights-cleared CS:S game-code source, or an independently
  reviewed clean-room implementation;
- a narrow SDL/UIKit input/audio boundary and external user-imported GameData.

All three Source candidates remain research references until product eligibility
and build/runtime evidence are established. The Phase 1 workflow in
`.github/workflows/ios-arm64-build.yml` only proves a generic static
`arm64-apple-ios` compile/link and contains no CS:S source or assets.

## Phase 1 work package

### P1.1 Clean Apple shell

- Run the pinned macOS workflow for a generic device `arm64` static proof.
- Keep this proof separate from a future native application target and do not
  call it an IPA or runtime.
- Record runner image, Xcode, SDK, commit SHA, compiler commands, linker output,
  `.xcresult` and SHA-256 checksums.

### P1.2 Permitted Source-derived static proof

- Select a small, permitted SDK/tier target that has no CS:S source or assets.
- Compile it for `arm64-apple-ios` and resolve the first portability issues:
  64-bit types, Clang diagnostics, pthread/lifecycle assumptions, filesystem
  root injection and static-link boundaries.
- Do not add leak-derived code or opaque prebuilt mobile binaries.

### P1.3 Platform seam

Define and test interfaces for:

- lifecycle and frame scheduling;
- drawable creation and resize;
- logging and crash diagnostics;
- read-only GameData root/search paths;
- abstract touch actions and later GameController input;
- audio device start/stop, interruption and route changes.

### P1.4 Renderer decision gate

Compare a cleanly auditable ANGLE build with a minimal native Metal proof. Select
the first path using actual compile/link/runtime evidence, not the presence of
`IOS`, `ANGLE` or `ARM64` tokens in source.

### P1.5 Game-code gate

Before integrating CS:S modules, record one of:

- written permission and complete provenance for the required game code; or
- an independently reviewed clean-room implementation plan and source record.

Until then, Phase 1 remains an engine/platform proof and cannot claim the MVP.

## Explicit non-results

- No local iOS ARM64 build was run.
- No IPA, installation, device launch, map load or bot match was achieved.
- No CS:S game asset was imported, bundled or committed.
- No unresolved CS:S community source was copied.

These are **BLOCKED** results, not inferred successes.
