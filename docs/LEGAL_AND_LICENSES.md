# Legal and license audit

Audit date: **2026-12-12**. This is an engineering provenance record, not a
legal opinion.

## Rules applied

The project will only ship code whose provenance, license and dependency
notices can be documented. It will not ship Valve game assets. The user must
provide lawfully obtained game data through an application-data import path.
Repositories that disclose use of the TF2 2018 leak are excluded from the
product even if a copied Valve license file is present.

## Findings

### Valve Source SDK 2013 — permitted scope

The audited `LICENSE` is Valve's `SOURCE 1 SDK LICENSE`. It allows free use,
copying and modification of the SDK to develop a modified Valve game on Source
1 and permits distribution only under its stated free-distribution conditions,
including the license, `thirdpartylegalnotices.txt`, copyright notices and
Steam Subscriber Agreement terms. The license is not an SPDX open-source grant
and GitHub reports `NOASSERTION`; the repository's own terms control.

This is a viable source for permitted SDK work and a candidate for a clean iOS
platform port subject to Valve's terms. It is **not** a license to copy CS:S
proprietary game code, Steam binaries, VPKs, maps, models, materials, sounds,
fonts or other assets.

Required compliance record if code is ever used:

- retain Valve `LICENSE` and `thirdpartylegalnotices.txt`;
- preserve copyright and third-party notices;
- record every modified upstream file and exact upstream SHA;
- distribute only under conditions allowed by Valve, unless Valve grants
  written permission for a different use;
- keep all user game data outside the repository and IPA.

### `vrad258/cstrike_sdk2013` — unresolved provenance

The repository contains a Valve license and a large CS:S-specific tree, but its
history records the CS:S addition in commit
`8df3b1a96124e1f80d777ff6930056d620cddb5f` (`Cstrike port start (not
compileable yet)`) and then a merge from `Lambdagon/TFCS_SRC` in commit
`164c3fc80ba47b700d6a4c10843c4cf64546af2a`. The checked README is inherited
from the official SDK and does not establish rights for the added CS:S files.
A license file copied into a fork cannot by itself prove that the fork author
had authority to redistribute those files.

Status: **UNKNOWN / legal review required**. The repository is retained only as
an audit clone and reference. No file from it has been copied into the product.

### TF2 2018 leak-derived repositories — excluded

The following checked READMEs/BUILD documentation explicitly disclose leaked
origin and therefore fail the project's provenance gate:

- `TimofeyLednev/source-engine-legacy-ios`;
- `IHateNumber3/source-engine-ios-render-build`;
- `tf2classic-android/tf2classic-source-engine`.

Their Valve license files do not cure the disclosed origin. Their code,
patches, build scripts and derived modifications must not be incorporated.
The iOS render workflow also fetches Portal 2 source from a separate external
repository; that input is not accepted as a clean source dependency.

### Xash3D FWGS — separate license family and wrong engine

Xash3D FWGS is a GoldSrc compatibility engine. The audited tree has GPL notices
in source/documentation and component-specific license files, but no single
root license file sufficient to assign one SPDX identifier to the entire tree.
Its porting guide discusses GPL obligations around dynamically loaded game
libraries and says that full-static ports raise license-compliance issues.

It may be useful for studying mobile lifecycle, touch, filesystem and CI
engineering. It is not Source 1 or CS:S code, and it cannot satisfy the CS:S
runtime goal. Any future use of an individual Xash component would need a new
component-level audit, notice collection and GPL architecture review.

## Assets and user data

No repository audit establishes a right to bundle CS:S content. The following
must remain external user data:

- `gameinfo.txt`-referenced game directories and VPKs;
- maps/BSP and navigation files;
- models, materials, textures, particles and fonts;
- sound/music/voice data;
- Steam/runtime binaries or SDK-installed proprietary libraries.

The launcher may import a user-selected directory or archive into its sandbox,
validate paths and hashes locally, and report missing files. It must not
download or include Valve content in the IPA.

## Relationship to technical research

The technical audit deliberately continued for repositories whose provenance is
unknown or rejected. Their source trees can document missing modules, build
assumptions and platform seams without becoming product dependencies. A useful
technical pattern is therefore not automatically reusable code.

The three `cstrike_sdk2013` URLs resolve to the same audited revision
`f6f960fcd913c040d11df8168c6a54b2edd1fb29`; they are aliases for this audit,
not three independently cleared sources. The detailed technical comparison is
in [`ENGINE_RESEARCH.md`](../ENGINE_RESEARCH.md).

## Phase 0 legal decision

**VERIFIED:** the official SDK is usable as a restricted engineering base.
**UNKNOWN:** the legal provenance of the community CS:S source additions.
**REJECTED:** all TF2 2018 leak-derived engine forks.
**BLOCKED:** a distributable real CS:S game runtime until CS:S game-code rights
are established or a clean-room implementation is produced.

The next legal action is to obtain written permission/documentation for the
CS:S game-code component, or to approve a clean-room reimplementation plan.
Neither action is silently assumed to have happened.
