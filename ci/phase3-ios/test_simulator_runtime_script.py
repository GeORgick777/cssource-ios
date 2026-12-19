#!/usr/bin/env python3
"""Runs simulator_runtime.sh end to end against a stand-in for xcrun.

The lifecycle script needs an iOS Simulator, but most of what it does is plain bash:
it reads the data container of the app, puts the gameinfo.txt of the lifecycle start
where the engine opens it, waits for the process and copies what the run wrote into
the evidence directory. A small ``xcrun`` stand-in answers the simctl calls from the
paths the test sets up and plays the process, so the script runs unmodified and what
it left behind can be checked here:

* the fixture of the lifecycle start is in Documents/hl2, byte for byte, before the
  process starts, and run.txt names it with its SHA-256;
* a start without GAMEINFO_FILE removes the gameinfo.txt of an earlier start;
* a GAMEINFO_FILE that does not exist stops the script before the Simulator boots;
* a data container without Documents gets one; no container at all is recorded, and
  the start goes ahead without the fixture;
* the run record holds the lines check_simulator_runtime.py reads.

On Windows the script runs in WSL (``CSSOURCE_WSL_DISTRO``, Ubuntu by default);
without a bash the tests are skipped.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import check_simulator_runtime

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "simulator_runtime.sh"
FIXTURE = HERE / "fixtures" / "hl2" / "gameinfo.txt"
# Where the behavioural tests put their files: the directory CSSOURCE_TEST_TMP names, else
# the session's directory under the temporary directory when it exists, else the temporary
# directory itself. A CI runner and any other checkout have no "opencode" directory, and
# mkdtemp() does not create its parent (the first Linux run of this module failed there).
# Resolved, so that the result compares with the paths mkdtemp() returns: gettempdir() can
# hold a short name. On Windows the files have to be reachable from WSL, where the
# behavioural tests run bash.
def scratch_root(environ: Mapping[str, str], temporary: Path) -> Path:
    named = environ.get("CSSOURCE_TEST_TMP")
    if named:
        return Path(named).resolve()
    session = temporary.resolve() / "opencode"
    return session if session.is_dir() else temporary.resolve()


TEMP_ROOT = scratch_root(os.environ, Path(tempfile.gettempdir()))
BUNDLE_ID = "com.v0idx9.sourceengine.test"
UDID = "00000000-0000-0000-0000-000000000001"
LIFECYCLE_ARGS = "-gl_dump_strings -nomessagebox -nominidumps -profile"
STALE_GAMEINFO = "// gameinfo.txt of an earlier start\n"
STALE_LOGS = ("boot_diag.log", "engine.log", "timestamped.log")

FAKE_XCRUN = r"""#!/usr/bin/env bash
# Stand-in for xcrun: answers the simctl calls of simulator_runtime.sh from the paths
# the test set up and plays the process of the start.
printf '%s\n' "$*" >> "$FAKE_XCRUN_LOG"
case "$*" in
    "simctl list devices -j")
        printf '{"devices":{"com.apple.CoreSimulator.SimRuntime.iOS-26-2":[{"udid":"@UDID@","name":"iPhone 17","isAvailable":true}]}}\n'
        ;;
    "simctl get_app_container @UDID@ @BUNDLE_ID@ data")
        printf '%s\n' "$FAKE_DATA_CONTAINER"
        ;;
    "simctl get_app_container @UDID@ @BUNDLE_ID@ app")
        printf '%s\n' "$FAKE_INSTALLED_APP"
        ;;
    "simctl launch --console @UDID@ @BUNDLE_ID@")
        . "$FAKE_ENGINE"
        exit "${FAKE_LAUNCH_STATUS:-0}"
        ;;
    "-show-build "*|"simctl boot "*|"simctl bootstatus "*|"simctl uninstall "*|"simctl install "* \
        |"simctl io "*|"simctl terminate "*|"simctl shutdown "*|"simctl spawn "*|"simctl launch --console "*)
        exit 0
        ;;
    *)
        echo "fake xcrun: unexpected arguments: $*" >&2
        exit 99
        ;;
esac
"""

FAKE_ENGINE = r"""# Plays the process of the start: reports the gameinfo.txt it found where the engine
# opens it and writes the files the test asked for to its working directory, Documents.
documents="$FAKE_DATA_CONTAINER/Documents"
if [ -f "$documents/hl2/gameinfo.txt" ]; then
    echo "fake engine: hl2/gameinfo.txt sha256=$(shasum -a 256 "$documents/hl2/gameinfo.txt" | cut -d ' ' -f 1)"
else
    echo "fake engine: hl2/gameinfo.txt absent"
fi
for name in $FAKE_ENGINE_WRITES; do
    printf 'fake engine wrote %s\n' "$name" > "$documents/$name"
done
echo "fake engine: console output of the start"
"""

FAKE_SUDO = r"""#!/usr/bin/env bash
# The script asks sudo for a second copy of the host log; the stand-in refuses.
echo "fake sudo: refused: $*" >&2
exit 1
"""

WRAPPER = r"""#!/usr/bin/env bash
# Runs the lifecycle script with the stand-ins ahead in PATH.
chmod +x "@WORK@/bin/xcrun" "@WORK@/bin/sudo" 2>/dev/null || true
export PATH="@WORK@/bin:$PATH"
export FAKE_XCRUN_LOG="@AREA@/xcrun-calls.txt"
export FAKE_DATA_CONTAINER="@DATA_CONTAINER@"
export FAKE_INSTALLED_APP="@INSTALLED_APP@"
export FAKE_ENGINE="@WORK@/engine.sh"
export FAKE_ENGINE_WRITES="@WRITES@"
export HOME="@AREA@/home"
export IDLE_SECONDS=1
@GAMEINFO_EXPORT@@AUTOSTART_EXPORT@exec bash "@SCRIPT@" "@EVIDENCE@" "@APP@" "@BUNDLE_ID@"
"""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


@dataclass
class Start:
    """One start of the script: what was there before it and what it was given."""

    name: str
    gameinfo: str = ""  # "fixture", "missing" (a path that does not exist) or "" for none
    container: bool = True  # the app has a data container ...
    documents: bool = True  # ... with a Documents directory
    stale: bool = True  # logs and a gameinfo.txt of an earlier start in Documents
    autostart: str = ""  # AUTOSTART_ARGS; empty for the default of the script
    writes: str = "boot_diag.log"  # files the played process writes to Documents


STARTS = (
    Start("lifecycle", gameinfo="fixture", autostart=LIFECYCLE_ARGS, writes="boot_diag.log timestamped.log"),
    Start("content-free", writes="boot_diag.log"),
    Start("missing-fixture", gameinfo="missing"),
    Start("no-container", gameinfo="fixture", container=False, stale=False),
    Start("no-documents", gameinfo="fixture", documents=False, stale=False),
)


@dataclass
class Files:
    """What one start was given and where it wrote."""

    area: Path
    app: Path
    container: Path
    evidence: Path
    calls: Path

    @property
    def documents(self) -> Path:
        return self.container / "Documents"

    @property
    def gameinfo(self) -> Path:
        return self.documents / "hl2" / "gameinfo.txt"

    @property
    def installed_app(self) -> Path:
        return self.area / "installed" / "SourceEngine.app"

    def record(self) -> str:
        return (self.evidence / "run.txt").read_text(encoding="utf-8")

    def evidence_text(self, name: str) -> str:
        return (self.evidence / name).read_text(encoding="utf-8")

    def xcrun_calls(self) -> list[str]:
        return self.calls.read_text(encoding="utf-8").splitlines()


class BashRunner:
    """Runs bash scripts where bash is: natively, or in WSL on Windows."""

    def __init__(self, command: list[str], roots: dict[Path, str] | None) -> None:
        # ``roots`` maps a Windows path to its name inside WSL; None for native paths.
        self.command = command
        self.mounted = roots is not None
        self.roots = roots or {}

    @classmethod
    def discover(cls) -> BashRunner | None:
        if os.name != "nt":
            bash = shutil.which("bash")
            return cls([bash], None) if bash else None
        wsl = shutil.which("wsl.exe")
        if not wsl:
            return None
        TEMP_ROOT.mkdir(parents=True, exist_ok=True)
        distro = os.environ.get("CSSOURCE_WSL_DISTRO", "Ubuntu")
        # wslpath translates one path per call.
        roots: dict[Path, str] = {}
        for root in (SCRIPT, FIXTURE, TEMP_ROOT):
            converted = subprocess.run(
                [wsl, "-d", distro, "-e", "wslpath", "-a", "-u", str(root)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if converted.returncode != 0 or not converted.stdout.strip():
                return None
            # wslpath ends its line with \r\n on Windows; a control character in a root
            # would silently join two names.
            root_name = converted.stdout.strip()
            if any(ord(character) < 32 for character in root_name):
                return None
            roots[root] = root_name
        return cls([wsl, "-d", distro, "-e", "bash"], roots)

    def path(self, path: Path) -> str:
        """The name bash knows a path under one of the roots by."""
        if not self.mounted:
            return str(path)
        for root, mounted in self.roots.items():
            if path.is_relative_to(root):
                relative = path.relative_to(root)
                return f"{mounted}/{relative.as_posix()}" if relative.parts else mounted
        raise ValueError(f"{path} is not under a converted root")

    def run(self, wrapper: Path, timeout: int = 180) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [*self.command, self.path(wrapper)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )


class SimulatorRuntimeScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        runner = BashRunner.discover()
        if runner is None:
            raise unittest.SkipTest("bash is not available (on Windows: the WSL distribution)")
        cls.runner = runner
        cls.work = Path(tempfile.mkdtemp(prefix="cssource-lifecycle-", dir=TEMP_ROOT)).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.work, ignore_errors=True)
        write(cls.work / "bin" / "xcrun", FAKE_XCRUN.replace("@UDID@", UDID).replace("@BUNDLE_ID@", BUNDLE_ID))
        write(cls.work / "bin" / "sudo", FAKE_SUDO)
        write(cls.work / "engine.sh", FAKE_ENGINE)
        cls.runs = {start.name: cls.start(start) for start in STARTS}

    @classmethod
    def start(cls, start: Start) -> tuple[subprocess.CompletedProcess[str], Files]:
        """Lay out what the start finds, run the script once, and return what it left."""
        area = cls.work / start.name
        files = Files(area, area / "SourceEngine.app", area / "data-container", area / "evidence", area / "xcrun-calls.txt")
        write(files.app / "hl2_launcher", "")
        write(files.installed_app / "hl2_launcher", "")
        area.joinpath("home").mkdir(parents=True)
        if start.container:
            files.container.mkdir()
            if start.documents:
                files.documents.mkdir()
                if start.stale:
                    write(files.gameinfo, STALE_GAMEINFO)
                    for name in STALE_LOGS:
                        write(files.documents / name, f"stale {name}\n")
        # A path the script is given has to be the one bash knows it by.
        gameinfo = {
            "fixture": cls.runner.path(FIXTURE),
            "missing": cls.runner.path(area / "no-such-gameinfo.txt"),
        }.get(start.gameinfo, "")
        exports = {
            "@GAMEINFO_EXPORT@": f'export GAMEINFO_FILE="{gameinfo}"\n' if gameinfo else "",
            "@AUTOSTART_EXPORT@": f'export AUTOSTART_ARGS="{start.autostart}"\n' if start.autostart else "",
        }
        text = WRAPPER
        for name, value in {
            **exports,
            "@WORK@": cls.runner.path(cls.work),
            "@AREA@": cls.runner.path(area),
            "@DATA_CONTAINER@": cls.runner.path(files.container) if start.container else "",
            "@INSTALLED_APP@": cls.runner.path(files.installed_app),
            "@EVIDENCE@": cls.runner.path(files.evidence),
            "@APP@": cls.runner.path(files.app),
            "@SCRIPT@": cls.runner.path(SCRIPT),
            "@WRITES@": start.writes,
            "@BUNDLE_ID@": BUNDLE_ID,
        }.items():
            text = text.replace(name, value)
        assert "@" not in text.replace("@@", ""), text
        wrapper = area / "run.sh"
        write(wrapper, text)
        return cls.runner.run(wrapper), files

    def fixture_sha256(self) -> str:
        return hashlib.sha256(FIXTURE.read_bytes()).hexdigest()

    def test_lifecycle_start_puts_the_fixture_where_the_engine_opens_it(self) -> None:
        run, files = self.runs["lifecycle"]
        self.assertEqual(run.returncode, 0, run.stderr[-3000:])
        fixture = FIXTURE.read_bytes()
        # The copy is the fixture, byte for byte, and it was there when the process started.
        self.assertEqual(files.gameinfo.read_bytes(), fixture)
        self.assertIn(f"fake engine: hl2/gameinfo.txt sha256={self.fixture_sha256()}\n", files.evidence_text("console.txt"))
        self.assertEqual(
            check_simulator_runtime.run_record_line(files.record(), "gameinfo_fixture"),
            f"gameinfo_fixture installed hl2/gameinfo.txt sha256={self.fixture_sha256()} bytes={len(fixture)}",
        )
        # Read, made and put in place after the install and before the start.
        calls = files.xcrun_calls()
        launch = calls.index(f"simctl launch --console {UDID} {BUNDLE_ID}")
        self.assertLess(calls.index(f"simctl install {UDID} {self.runner.path(files.app)}"), launch)
        self.assertLess(calls.index(f"simctl get_app_container {UDID} {BUNDLE_ID} data"), launch)
        # The container was found before the start, so the script does not ask again.
        self.assertEqual(calls.count(f"simctl get_app_container {UDID} {BUNDLE_ID} data"), 1)

    def test_lifecycle_start_copies_what_the_process_wrote_and_nothing_older(self) -> None:
        run, files = self.runs["lifecycle"]
        self.assertEqual(run.returncode, 0, run.stderr[-3000:])
        boot_diag = "fake engine wrote boot_diag.log\n"
        timestamped = "fake engine wrote timestamped.log\n"
        self.assertEqual(files.evidence_text("boot_diag.log"), boot_diag)
        self.assertEqual(files.evidence_text("timestamped.log"), timestamped)
        self.assertFalse((files.evidence / "engine.log").exists())
        record = files.record()
        for line in (
            f"documents={self.runner.path(files.documents)}",
            f"copied boot_diag.log ({len(boot_diag.encode())} bytes)",
            f"copied timestamped.log ({len(timestamped.encode())} bytes)",
            "engine.log was not written to Documents",
            check_simulator_runtime.ENDED_LINE,
            "console_exit_status=0",
            "launch attempts=1",
        ):
            with self.subTest(line=line):
                self.assertIn(line, record.splitlines())
        self.assertNotIn(check_simulator_runtime.TERMINATED_LINE, record.splitlines())

    def test_run_record_is_what_the_gate_reads(self) -> None:
        for name in ("lifecycle", "content-free"):
            with self.subTest(start=name):
                run, files = self.runs[name]
                self.assertEqual(run.returncode, 0, run.stderr[-3000:])
                record = files.record()
                expected = LIFECYCLE_ARGS if name == "lifecycle" else "-gl_dump_strings"
                self.assertEqual(check_simulator_runtime.run_record_value(record, "autostart_args"), expected)
                self.assertEqual(check_simulator_runtime.run_record_value(record, "console_exit_status"), "0")
                self.assertTrue(
                    check_simulator_runtime.run_record_line(record, "wait ended after ").startswith("wait ended after "),
                )

    def test_gate_reads_the_lifecycle_evidence_without_passing_the_stand_in(self) -> None:
        # The played process proves nothing about the engine: the lifecycle profile must
        # read the record, and must not pass on it.
        run, files = self.runs["lifecycle"]
        self.assertEqual(run.returncode, 0, run.stderr[-3000:])
        text = {name: files.evidence_text(name) for name in ("build-version.txt", "console.txt", "system-log.txt", "crash-reports.txt")}
        report = check_simulator_runtime.evaluate(
            text["build-version.txt"],
            files.evidence_text("boot_diag.log"),
            text["console.txt"],
            text["system-log.txt"],
            "",
            text["crash-reports.txt"],
            run_record=files.record(),
            timestamped_log=files.evidence_text("timestamped.log"),
            profile=check_simulator_runtime.LIFECYCLE,
        )
        self.assertFalse(report["passed"])
        self.assertFalse(report["gameinfo"]["passed"])
        self.assertIsNone(report["gameinfo"]["base_dir"])
        self.assertTrue(report["gameinfo"]["fixture"].startswith("gameinfo_fixture installed hl2/gameinfo.txt sha256="))
        self.assertFalse(report["exit"]["passed"])
        self.assertEqual(report["exit"]["console_exit_status"], 0)
        self.assertTrue(report["exit"]["ended_by_itself"])
        self.assertFalse(report["exit"]["terminated_by_script"])
        self.assertEqual(report["run"]["autostart_args"], LIFECYCLE_ARGS)
        self.assertEqual(report["timestamped_log"], ["fake engine wrote timestamped.log"])

    def test_content_free_start_removes_the_gameinfo_of_an_earlier_start(self) -> None:
        run, files = self.runs["content-free"]
        self.assertEqual(run.returncode, 0, run.stderr[-3000:])
        self.assertFalse(files.gameinfo.exists())
        self.assertIn("fake engine: hl2/gameinfo.txt absent\n", files.evidence_text("console.txt"))
        record = files.record().splitlines()
        self.assertIn("gameinfo_fixture not requested: the start is made without a gameinfo.txt", record)
        # The logs of the earlier start are gone too; only what this process wrote is evidence.
        self.assertEqual(files.evidence_text("boot_diag.log"), "fake engine wrote boot_diag.log\n")
        self.assertFalse((files.documents / "engine.log").exists())
        self.assertFalse((files.documents / "timestamped.log").exists())
        self.assertFalse((files.evidence / "timestamped.log").exists())
        self.assertIn("timestamped.log was not written to Documents", record)

    def test_missing_fixture_stops_the_script_before_the_simulator(self) -> None:
        run, files = self.runs["missing-fixture"]
        self.assertEqual(run.returncode, 1)
        missing = self.runner.path(files.area / "no-such-gameinfo.txt")
        self.assertIn(f"ERROR: GAMEINFO_FILE={missing} not found\n", run.stderr)
        # Nothing was started and no evidence directory was made.
        self.assertFalse(files.calls.exists())
        self.assertFalse(files.evidence.exists())

    def test_start_without_a_data_container_goes_ahead_and_says_so(self) -> None:
        run, files = self.runs["no-container"]
        self.assertEqual(run.returncode, 0, run.stderr[-3000:])
        record = files.record().splitlines()
        self.assertIn("documents directory not present before the first start", record)
        self.assertIn("gameinfo_fixture not installed: no Documents directory before the first start", record)
        self.assertIn(check_simulator_runtime.ENDED_LINE, record)
        self.assertFalse(files.container.exists())
        # iOS can create the container on the first start of the application: the script
        # asks for it again once the run is over.
        lookup = f"simctl get_app_container {UDID} {BUNDLE_ID} data"
        calls = files.xcrun_calls()
        self.assertEqual(calls.count(lookup), 2)
        self.assertLess(calls.index(lookup), calls.index(f"simctl launch --console {UDID} {BUNDLE_ID}"))
        self.assertGreater(calls.index(lookup, calls.index(lookup) + 1), calls.index(f"simctl launch --console {UDID} {BUNDLE_ID}"))

    def test_data_container_without_documents_gets_one_for_the_fixture(self) -> None:
        run, files = self.runs["no-documents"]
        self.assertEqual(run.returncode, 0, run.stderr[-3000:])
        self.assertEqual(files.gameinfo.read_bytes(), FIXTURE.read_bytes())
        created = f"documents={self.runner.path(files.documents)} (created by the script before the first start)"
        self.assertIn(created, files.record().splitlines())
        self.assertIn(f"fake engine: hl2/gameinfo.txt sha256={self.fixture_sha256()}\n", files.evidence_text("console.txt"))

    def test_the_engine_is_started_once_per_run(self) -> None:
        for name, (run, files) in self.runs.items():
            if name == "missing-fixture":
                continue
            with self.subTest(start=name):
                self.assertEqual(run.returncode, 0, run.stderr[-3000:])
                self.assertEqual(files.xcrun_calls().count(f"simctl launch --console {UDID} {BUNDLE_ID}"), 1)
                self.assertEqual(files.evidence_text("console.txt").count("fake engine: console output of the start"), 1)
                self.assertEqual(files.xcrun_calls().count(f"simctl shutdown {UDID}"), 1)


class ScratchRootTest(unittest.TestCase):
    """Where the files of the behavioural tests go, on every platform bash runs them."""

    def test_a_named_directory_wins(self) -> None:
        with tempfile.TemporaryDirectory() as area:
            named = Path(area) / "named"
            self.assertEqual(scratch_root({"CSSOURCE_TEST_TMP": str(named)}, Path(area) / "no-temporary"), named.resolve())

    def test_the_session_directory_is_used_when_it_exists(self) -> None:
        with tempfile.TemporaryDirectory() as area:
            temporary = Path(area) / "temporary"
            session = temporary / "opencode"
            session.mkdir(parents=True)
            self.assertEqual(scratch_root({}, temporary), session.resolve())

    def test_without_the_session_directory_it_is_the_temporary_directory(self) -> None:
        # A CI runner: mkdtemp() would fail in an "opencode" directory that does not exist.
        with tempfile.TemporaryDirectory() as area:
            temporary = Path(area) / "temporary"
            temporary.mkdir()
            self.assertEqual(scratch_root({}, temporary), temporary.resolve())
            self.assertFalse((temporary / "opencode").exists())

    def test_the_scratch_root_of_this_run_exists(self) -> None:
        self.assertTrue(TEMP_ROOT.is_dir())
        self.assertEqual(TEMP_ROOT, scratch_root(os.environ, Path(tempfile.gettempdir())))


if __name__ == "__main__":
    unittest.main()
