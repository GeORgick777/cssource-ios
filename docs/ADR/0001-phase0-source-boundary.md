# ADR 0001: Phase 0 source boundary

- **Status:** Accepted
- **Date:** 2026-12-12
- **Amended:** 2026-12-19 — the open-source usage policy of the owner of the project
  (`docs/LEGAL_AND_LICENSES.md`, section 1) supersedes decision 3: research of any source
  is not limited, a license is a condition of use and not a ban, and the code of the trees
  derived from `nillerusr/source-engine` is not moved into the distributable part of the
  product without a confirmed legal basis (policy, section 6). Decisions 4, 6 and 7 are
  read together with the policy.
- **Decision owners:** CS:S iOS project

## Context

The audit found that the official Valve Source SDK 2013 is a documented SDK
source, but it does not contain the CS:S client/server/shared game modules or
an iOS target. The community `cstrike_sdk2013` fork contains CS:S-specific
files, but its added-code provenance is not established. Three other Source
forks explicitly disclose TF2 2018 leak origins and are excluded. Xash3D has a
verified mobile pipeline, but it is a GoldSrc engine with a separate license
family and does not implement Source 1 or CS:S.

## Decision

1. Keep all six upstream checkouts under `research/upstream/` for audit only;
   that directory is ignored and is not a product dependency.
2. Permit future Source SDK-derived work only within Valve's license and after
   preserving the required notices and dependency records.
3. Do not copy or vendor code from the leak-derived forks.
4. Do not copy or vendor CS:S code from `cstrike_sdk2013` until its provenance
   and redistribution rights are independently documented.
5. Keep CS:S game data outside the repository and application bundle; the
   eventual launcher may import lawfully obtained user data into its sandbox.
6. Treat the real CS:S runtime as **BLOCKED** until the game-code gap is
   resolved by documented permission or an independently reviewed clean-room
   implementation.
7. For technical planning, use the community CS:S tree as a measured module
   inventory only. The three named repositories are aliases of one revision;
   none is cleared for copying by this ADR.
8. Use the official SDK plus a new iOS ARM64 platform boundary as the product
   direction. Evaluate ANGLE/EGL/GLES over Metal first, with SDL limited to an
   audited platform adapter; native Metal remains a later renderer decision.

## Consequences

The project can proceed with legal/toolchain/platform research and a minimal
native iOS proof without claiming CS:S gameplay. It cannot yet produce a real
CS:S runtime or claim iOS ARM64 support. Any future source import must update
the provenance record, license inventory, pinned revision and validation
result before it is used by a product target.

## Evidence

- [`ENGINE_RESEARCH.md`](../../ENGINE_RESEARCH.md)
- [`docs/LEGAL_AND_LICENSES.md`](../LEGAL_AND_LICENSES.md)
- [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md)
- [`docs/PHASE_0_RESULTS.md`](../PHASE_0_RESULTS.md)
- `python Scripts/validate_audit.py`
