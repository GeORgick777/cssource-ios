# Сборка CS:S для iPhone

Текущий профиль: `GAME=cstrike RENDERER=d3d9metal`, iPhoneOS ARM64, минимальная версия iOS 16.0. [Проверенная база 2.59.1](MILESTONE_3_RESULTS.md). CI использует `macos-15` и загружает дерево проекта по `GITHUB_SHA`.

В GitHub Actions запусти **iOS Milestone 1B renderer dependency and engine build** с `game=cstrike`, `d3d9metal=true`, `simulator=false`. Прогон публикует диагностику. В частном репозитории `upload_device_ipa=true` сохраняет IPA только при установленном праве на распространение. В публичном репозитории этот параметр не публикует IPA.

Локально на macOS с Xcode и Rust, из корня проекта:

```sh
git clone --no-checkout https://github.com/IHateNumber3/source-engine-ios-render-build.git ../cstrike-engine
git -C ../cstrike-engine checkout --detach efda7d36c57215bcb0f1e676341e77c448b91a90
git -C ../cstrike-engine submodule update --init --depth 1
git clone --no-checkout https://github.com/kanapitsas/mtld3d.git ../cstrike-mtld3d
git -C ../cstrike-mtld3d checkout --detach 101f37d3d45c760e95e20176f758b9d309c23885
rustup toolchain install stable --profile minimal --target aarch64-apple-ios
mkdir -p build
CSSOURCE_BUILD_VERSION=2.59.2 bash ci/phase3-ios/build_cstrike_device.sh ../cstrike-engine ../cstrike-mtld3d "$PWD/build/device-$(date +%s)"
```

Скрипт применяет патчи к отдельному рабочему дереву, проверяет зависимости, подпись и метаданные и выдаёт IPA и контрольную сумму. Сборка ad-hoc требует подходящих provisioning и подписи для установки на iPhone. Для обновления сохрани Bundle ID `com.v0idx9.sourceengine.cstrike` и идентичность подписи. Игровые данные размещаются отдельно в `Documents`; не переноси туда dylib. Сначала проверь меню, затем локальную карту и отдельно `test_hardware`.

Для тестов Python 3.13 установи PyYAML (`python -m pip install pyyaml==6.0.3`), укажи `CSSOURCE_UPSTREAM` на закреплённое дерево с `thirdparty` и запусти `python ci/phase3-ios/run_unit_tests.py`. ToGL+ANGLE остаётся вариантом упаковки upstream по умолчанию. Разделы ниже записывают ранний путь сборки и проверки Simulator.

## Git commit message encoding

Run `python Scripts/validate_commit_messages.py` to inspect the raw UTF-8
messages in every commit reachable from local refs. The CI checkout is the
source archive of `GITHUB_SHA` without Git history; there the validator reads
the message of that one commit through the Git Database API. It rejects invalid
UTF-8 and runs of three or more `?` replacement characters; ordinary
question-mark punctuation remains valid. Use a UTF-8-aware Git client/terminal
when creating messages, for example
`git -c i18n.commitEncoding=UTF-8 commit -F <UTF-8-file>`; avoid passing
non-ASCII text through a shell pipeline whose active code page is not UTF-8.

The previously published damaged messages and their recovery are recorded in
`docs/COMMIT_MESSAGE_UTF8_RECOVERY.md`.

## История: аудит рендерера Milestone 1B

The exact-pinned source audit can be run without Apple tools:

```bash
python3 ci/phase3-ios/audit_renderer_backend.py \
  research/upstream/source-engine-ios-render-build \
  --output build/renderer-backend-audit.json
```

The Phase 3 macOS workflow runs this as Gate A and uploads the JSON/log with its
other artifacts. It validates source revision and reports dependency/backend
inputs; it does not compile or run graphics code. The compatibility matrix and
the separate backend-build, context/device, Source-integration and first-frame
gates are documented in `docs/MILESTONE_1B_RENDERER_BRINGUP.md`.

Milestone 1B has a separate macOS workflow:
`.github/workflows/ios-milestone1b-renderer.yml`. It verifies pinned ANGLE device
and Simulator archives, builds an SDL static archive matrix, then runs the
pinned upstream device build (`scripts/ios/build-deps.sh` followed by
`scripts/ios/package-ipa.sh`: waf configure/build/install, install-name fixups,
framework embedding, ad-hoc codesign, IPA). The `hl2` link gate passed in run
[50276074837](https://github.com/GeORgick777/cssource-ios/actions/runs/50276074837)
(2207/2207 waf tasks, 47 linked targets) and the `cstrike` link gate in run
[50280717009](https://github.com/GeORgick777/cssource-ios/actions/runs/50280717009)
(2275/2275 waf tasks, the same 47 targets), both on commit `c6da05a3…`. The Apple runner checks release
framework minimum iOS version and deployment target compatibility. Its ToGLES
direct-call inventory is source analysis, not a substitute for compile/link or
Simulator runtime evidence. Overall current gate statuses are in
`docs/MILESTONE_1B_FINAL_RESULTS.md`.

Workflow запускается по `push`, меняющему сам workflow или `ci/phase3-ios/**`,
и вручную; изменения docs этот workflow не триггерят (Phase 3 workflow по-прежнему
запускается изменениями пяти перечисленных в нём docs-файлов). `push` всегда
собирает upstream default `hl2` (baseline для сравнения с run `49007239589`),
target проекта собирается вручную на том же commit:

```bash
gh workflow run ios-milestone1b-renderer.yml --repo GeORgick777/cssource-ios --ref main -f game=cstrike
gh run list --repo GeORgick777/cssource-ios --workflow ios-milestone1b-renderer.yml
gh run view RUN_ID --repo GeORgick777/cssource-ios --log > run-RUN_ID.log
```

На этапе Milestone 1B workflow принимал два input'а: `game` (`hl2` по умолчанию, `cstrike`) и
`simulator` (boolean, по умолчанию `false`). С `simulator=true` после device-сборки
добавляется второй macOS job `simulator-runtime`: движок собирается для Simulator
и запускается дважды — без игрового контента и с `hl2/gameinfo.txt` проекта в
`Documents`; каждый старт судит `ci/phase3-ios/check_simulator_runtime.py`, это
около 40 минут. Evidence job'а (логи, gate-отчёты, Simulator IPA в `ipa/`)
загружается как artifact `ios-milestone1b-simulator-<sha>` (каталог
`build/phase3/sim`):

```bash
gh workflow run ios-milestone1b-renderer.yml --repo GeORgick777/cssource-ios --ref main -f game=hl2 -f simulator=true
```

Renderer и Phase 3 workflows используют общую concurrency group `ios-macos-build`
(выполняемый run не отменяется, ждёт не более одного нового run, новый run заменяет
ожидающий), поэтому пока в группе ждёт run, новый запуск лишний: он заменит
ожидающий. Сборка идёт с
`./waf build --keep` (`ci/phase3-ios/patch_waf_continue_on_error.py`): один run
сообщает все независимые compile/link ошибки и при наличии любой из них
завершается с ошибкой.

Artifact `ios-milestone1b-renderer-<sha>` содержит `build/phase3`: логи
(`logs/source-engine-device.txt` — полный вывод `package-ipa.sh`,
`logs/source-dependencies-device.txt`), SDL/ANGLE binaries и отчёты. Шаг
`Inspect` дополнительно снимает Mach-O metadata собранного bundle:
`reports/engine-bundle.txt` (состав файлов, `codesign -dvvv`,
`codesign --verify --deep --strict`), `reports/engine-binaries.txt` (список
`hl2_launcher`, dylib и framework binaries), `reports/engine-mach-o.txt`
(`lipo -archs`, `vtool -show-build`, `otool -L`, `otool -l`, `nm -u` для каждого
binary из списка), `reports/engine-SHA256SUMS.txt`; engine-only IPA движка без
игрового контента копируется в `ipa/game-SourceEngine-<game>.ipa` (имя задаёт
upstream `package-ipa.sh`: `game-$BUNDLE_NAME-$GAME.ipa`; ручной workflow upstream
`ios-build.yml` с input'ами `game` = `portal`/`portal2` и `bundle_id` упаковывает
движок тем же скриптом в artifact `game-<game>-unsigned-ipa`, тоже без игрового
контента). Шаг `Upload` не менялся.
Runs `50276074837` (`hl2`) и `50280717009` (`cstrike`) выполнялись до этого
расширения: их artifacts (29 163 263 и 29 978 549 байтов) не содержат
engine-dylib и IPA, доказательство их сборки — полный лог соответствующего
run'а.

## GitHub Actions

The supported Phase 1.2 entry point is:

```text
.github/workflows/ios-arm64-build.yml
```

It runs on `macos-15`, captures Xcode and iPhoneOS SDK information, fetches the
pinned primary Source Engine repository, compiles the complete discovered Tier1
source set for `arm64-apple-ios`, creates a static archive and uploads logs plus
verification artifacts.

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

## Phase 1.2 Tier1 build

The scalable driver is `ci/tier1-ios/build_tier1.sh`. It discovers every
`tier1/*.cpp` from the fetched upstream tree, adds upstream
`utils/lzma/C/LzmaDec.c`, compiles each file independently with Apple Clang and
archives only successful objects. It does not create stubs or suppress failed
units.

The central C++ command shape is:

```bash
xcrun --sdk iphoneos clang++ \
  -target arm64-apple-ios \
  -isysroot "$(xcrun --sdk iphoneos --show-sdk-path)" \
  -miphoneos-version-min=15.0 -std=c++17 -Wall -Wextra \
  -DAPPLE=1 -D_APPLE=1 -DIOS=1 -D_IOS=1 \
  -DPOSIX=1 -D_POSIX=1 -DPLATFORM_POSIX=1 -DGNUC \
  -DNO_HOOK_MALLOC -DNO_MEMOVERRIDE_NEW_DELETE -DNO_MALLOC_OVERRIDE \
  -DREMEMBER_ALLOC_SIZE_FOR_VALGRIND=1 \
  -DTIER1_STATIC_LIB=1 -DSTATIC_TIER0=1 -DNDEBUG \
  -I<upstream>/public -I<upstream>/public/tier0 \
  -I<upstream>/public/tier1 -I<upstream>/common \
  -I<upstream>/tier1 -I<upstream>/tier0 \
  -I<upstream>/external/vpc/public -I<upstream>/utils/lzma/C \
  -c <upstream>/tier1/<source>.cpp -o build/ios-tier1/objects/<source>.o
```

The C `LzmaDec.c` unit uses the same target/include paths with `clang -std=c11`.
The resulting archive is `libsource-tier1-ios-arm64.a`; the corresponding
`XCFramework` is `SourceTier1IOSArm64.xcframework`.

## Artifact checks

The first Phase 1 proof checked one compiled unit and its archive
(`libsource-tier1-checksum.a`). The current `.github/workflows/ios-arm64-build.yml`
applies the same checks to `libsource-tier1-ios-arm64.a` and to every compiled
object:

```bash
file checksum_crc.o
xcrun otool -arch arm64 -hv checksum_crc.o
xcrun otool -arch arm64 -l checksum_crc.o
xcrun lipo -info libsource-tier1-checksum.a
xcrun nm -arch arm64 -g libsource-tier1-checksum.a
xcrun nm -arch arm64 -u libsource-tier1-checksum.a
shasum -a 256 libsource-tier1-checksum.a
```

For Phase 1.2 the same checks are applied to every successfully compiled object
and to `libsource-tier1-ios-arm64.a`; `ar -t` records archive membership and
`nm -u` records unresolved symbols at archive scope. The final Tier1 archive
has expected external dependencies on Tier0, C/C++ runtime, POSIX, pthread and
system APIs; this is an input to Engine Core linking, not a failed archive.

Verified full Tier1 run: [48975389712](https://github.com/GeORgick777/cssource-ios/actions/runs/48975389712).

## Phase 2 Tier0 / Engine Core link gate

The reproducible Phase 2 entry point is:

```text
.github/workflows/ios-phase2-link.yml
```

It fetches the same pinned upstream commit, builds the real POSIX/iOS Tier0
subset, builds the real `vstdlib/cvar.cpp`, `KeyValuesSystem.cpp` and `random.cpp`
units, and links a thin probe against the real archives. Tier1 is passed as a
normal archive so the upstream `diff.cpp`/`undiff.cpp` alternative objects remain
available without forcing both duplicate `ApplyDiffs` definitions; Tier0 and
vstdlib are force-loaded to exercise their full selected boundaries.

Verified Phase 2 run: [48978700981](https://github.com/GeORgick777/cssource-ios/actions/runs/48978700981).
The resulting executable is ARM64 Mach-O with `LC_BUILD_VERSION` platform 2,
minimum iOS 15.0 and SDK 18.5. Its `NOUNDEFS` header and `nm -u` output contain
only Apple/C++/POSIX/pthread runtime dependencies. This is a compile/archive/link
gate, not a signed application or device/runtime result.

An object file is not an executable, an application, or a complete Source
Engine. A static archive is not an installable iOS product. These distinctions
are retained in the Phase 1 report.

## Phase 3 Engine Core bootstrap and UIKit app

The reproducible Phase 3 entry point is:

```text
.github/workflows/ios-phase3-bootstrap.yml
```

It fetches the same pinned upstream source, builds the real appframework,
filesystem_stdio, vpklib and tier2 boundary with
`ci/phase3-ios/build_engine_core.sh`, links
`engine-core-bootstrap-probe` with `ci/phase3-ios/link_bootstrap.sh`, and then
builds the unsigned UIKit target in `ios/CSSourceIOS.xcodeproj`.

The Phase 3 probe uses the upstream `CAppSystemGroup` lifecycle and the real
filesystem/CVar interfaces. Run
[48989373764](https://github.com/GeORgick777/cssource-ios/actions/runs/48989373764)
passed the selected source compile/archive/link gates, built unsigned iPhoneOS
and Simulator apps, installed/launched the app on an iPhone 16e running iOS 26.2
Simulator, observed the complete Source lifecycle markers, and repeated a clean
shutdown and launch. Artifact ID: `16622554600`. SHA-256 values and detailed
scope are recorded in `docs/PHASE_3_RESULTS.md`.

Since commit `0f2b9a9c…` both Simulator sessions are judged by
`ci/phase3-ios/check_phase3_sessions.py`: two sessions behind one process each,
with the eleven markers of the lifecycle chain in order in every session.

This verifies the selected AppSystem/filesystem bootstrap and UIKit Simulator
lifecycle only. It does not verify physical-device installation, the full
`engine/` runtime, renderer, audio, CS:S game modules, map loading or gameplay.
The full engine graph is built by `.github/workflows/ios-milestone1b-renderer.yml`
(`docs/MILESTONE_1B_FINAL_RESULTS.md`); the lifecycle of the engine behind
`LauncherMain()` is audited in `docs/MILESTONE_2_ENGINE_LIFECYCLE.md`.
Этот результат Phase 3 относится к Simulator. Текущие аппаратные результаты и блокеры указаны в [состоянии проекта](./PROJECT_STATE.md).

## Signing boundaries

Compilation of an object file, static archive and unsigned framework does not
require an Apple Developer account. Creating and installing a signed iOS app on
an iPhone 14 Pro requires an Apple signing identity, provisioning profile and a
device registration/Developer Mode setup appropriate to the selected workflow.
No device installation or launch is claimed until those operations produce
device logs. Status: BLOCKED — no signing identity or provisioning profile is
available, and the device bundle has never run on a physical device.
