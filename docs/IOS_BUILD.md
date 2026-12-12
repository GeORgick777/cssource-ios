# iOS build instructions

## GitHub Actions

The supported Phase 1 entry point is:

```text
.github/workflows/ios-arm64-build.yml
```

It runs on `macos-15`, captures Xcode and iPhoneOS SDK information, fetches the
pinned primary Source Engine repository, compiles `tier1/checksum_crc.cpp` for
`arm64-apple-ios`, creates a static archive and uploads logs plus verification
artifacts.

The project repository uses SHA-256 object format. Hosted `actions/checkout`
could not fetch that commit in run `48971655467`, so the workflow downloads the
authenticated GitHub source archive using `GITHUB_SHA`. This preserves the exact
project tree while avoiding Git object-format negotiation.

Run it from GitHub CLI after pushing the commit:

```bash
gh workflow run ios-arm64-build.yml --repo GeORgick777/cssource-ios --ref main
gh run list --repo GeORgick777/cssource-ios --workflow ios-arm64-build.yml
gh run watch RUN_ID --repo GeORgick777/cssource-ios --exit-status
gh run download RUN_ID --repo GeORgick777/cssource-ios --dir artifacts/ios-arm64
```

The workflow must be considered successful only when the run conclusion is
`success` and the artifact contains the compiler, archive and verification
logs. A local documentation check cannot substitute for that result.

## Artifact checks

The workflow runs:

```bash
file checksum_crc.o
xcrun otool -arch arm64 -hv checksum_crc.o
xcrun otool -arch arm64 -l checksum_crc.o
xcrun lipo -info libsource-tier1-checksum.a
xcrun nm -arch arm64 -g libsource-tier1-checksum.a
xcrun nm -arch arm64 -u libsource-tier1-checksum.a
shasum -a 256 libsource-tier1-checksum.a
```

An object file is not an executable, an application, or a complete Source
Engine. A static archive is not an installable iOS product. These distinctions
are retained in the Phase 1 report.

## Signing boundaries

Compilation of an object file, static archive and unsigned framework does not
require an Apple Developer account. Creating and installing a signed iOS app on
an iPhone 14 Pro requires an Apple signing identity, provisioning profile and a
device registration/Developer Mode setup appropriate to the selected workflow.
No device installation or launch is claimed until those operations produce
device logs.
