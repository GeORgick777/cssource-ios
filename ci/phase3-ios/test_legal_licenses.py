#!/usr/bin/env python3
"""The policy of the owner, its registry, the license and the notices agree.

``docs/LEGAL_AND_LICENSES.md`` holds three things that must not drift apart: the
open-source usage policy of the owner of the project (word for word, the same text
as in ``AGENTS.md``), the registry of the external components with their eleven
fields, and the historical record of the license audit of Phase 0. The original
components are licensed under Apache-2.0 (``LICENSE``) with the notice of origin
(``NOTICE``), and both README files thank the authors.

The tests fail a push that changes one of these without the others, that leaves a
field of the registry empty, that adds a patch script or a directory of the
submodule the registry does not list, or that cites a file, a line or a version
that the pinned commit does not have. The pinned trees are read from their commits
(``git cat-file``) and not from the working copies of the clones, which a local
run of the patch scripts may have changed.

These tests pass instead of skipping only when the workflow provides what they
read: the checkout of the pinned upstream with its ``thirdparty`` submodule and
PyYAML. Without the checkout that is an error under ``run_unit_tests.py`` and a
skip under ``python -m unittest``; without PyYAML it is an error in both.
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import unittest
from fnmatch import fnmatchcase
from pathlib import Path

import audit_renderer_backend

try:
    import yaml
except ImportError:  # without the parser the workflow cannot be read: a failure, not a skip
    yaml = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
AGENTS = ROOT / "AGENTS.md"
REGISTRY = ROOT / "docs/LEGAL_AND_LICENSES.md"
LICENSE = ROOT / "LICENSE"
NOTICE = ROOT / "NOTICE"
README = ROOT / "README.md"
README_EN = ROOT / "README.en.md"
WORKFLOW = ROOT / ".github/workflows/ios-phase3-unit-tests.yml"
# Where the tests look for the upstream clone on a developer's machine. It is not a
# file of the repository: the CI job passes its own place in CSSOURCE_UPSTREAM.
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
THIRDPARTY = UPSTREAM / "thirdparty"
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

BEGIN = "<!-- policy:open-source-usage:begin -->"
END = "<!-- policy:open-source-usage:end -->"
# SHA-256 with LF line endings: of the policy, of the historical record without its
# final newline, of the file LICENSE, and of LICENSE and waf in the pinned commit.
POLICY_SHA256 = "1f12fefa37068c20c72c8fddfe43620d3034c11133891874f83ca01a1936f689"
POLICY_LINES = 152
HISTORY_SHA256 = "6b021db845496b263a77ba5b3a9927901bedce578db60240231eed796d2ae91d"
HISTORY_BLOB = "51b3df6bfb7669271025ccad5214cce341fa953f"
LICENSE_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
LICENSE_LENGTH = 11358
UPSTREAM_LICENSE_SHA256 = "224f468d7358f94a09d42f6d783e146b498468322c2ac2ff3b9180eb3ba3ce6f"
WAF_SHA256 = "18b3666c19e1a1f04c58a6308eed8e4f24c3969264c83715ec040931a0b9b02b"
# The Russian words of the registry, written with \u escapes: the sources of the tests
# are ASCII. The eleven fields of an entry, the header of a card, the header of the
# table of the libraries of the submodule.
NAME = "\u041d\u0430\u0437\u0432\u0430\u043d\u0438\u0435"
AUTHOR = "\u0410\u0432\u0442\u043e\u0440"
LICENSE_FIELD = "\u041b\u0438\u0446\u0435\u043d\u0437\u0438\u044f"
USED = "\u0418\u0441\u043f\u043e\u043b\u044c\u0437\u0443\u0435\u043c\u044b\u0435 \u043a\u043e\u043c\u043f\u043e\u043d\u0435\u043d\u0442\u044b"
TAKEN = "\u041f\u0435\u0440\u0435\u043d\u0435\u0441\u0451\u043d\u043d\u044b\u0435 \u0444\u0430\u0439\u043b\u044b"
CHANGES = "\u0418\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u044f"
DEPENDS = "\u0417\u0430\u0432\u0438\u0441\u0438\u043c\u043e\u0441\u0442\u0438"
NOTICES = "\u041e\u0431\u044f\u0437\u0430\u0442\u0435\u043b\u044c\u043d\u044b\u0435 \u0443\u0432\u0435\u0434\u043e\u043c\u043b\u0435\u043d\u0438\u044f"
TERMS = "\u0423\u0441\u043b\u043e\u0432\u0438\u044f \u0440\u0430\u0441\u043f\u0440\u043e\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f"
FIELDS = [NAME, "URL", AUTHOR, "Commit / release", LICENSE_FIELD, USED, TAKEN, CHANGES, DEPENDS, NOTICES, TERMS]
CARD_HEADER = ["\u041f\u043e\u043b\u0435", "\u0417\u043d\u0430\u0447\u0435\u043d\u0438\u0435"]  # field, value
LIBRARY_HEADER = [
    "\u041a\u0430\u0442\u0430\u043b\u043e\u0433",  # directory
    "\u0412\u0435\u0440\u0441\u0438\u044f",  # version
    "\u041b\u0438\u0446\u0435\u043d\u0437\u0438\u044f \u0438 \u0444\u0430\u0439\u043b",  # license and file
    "\u041a\u0442\u043e \u0438\u0441\u043f\u043e\u043b\u044c\u0437\u0443\u0435\u0442 \u0432 \u0441\u0431\u043e\u0440\u043a\u0435",  # who uses it in the build
]
HEADINGS = "\u0417\u0430\u0433\u043e\u043b\u043e\u0432\u043a\u0438 \u0432 \u0444\u0430\u0439\u043b\u0430\u0445"  # "Headers in files", the row of the license table
# The section of a README: (file, its heading, the heading of the road map behind
# it, a word of its thanks, the row of the layout table that counts the tests).
LICENSE_THANKS = "\u041b\u0438\u0446\u0435\u043d\u0437\u0438\u044f \u0438 \u0431\u043b\u0430\u0433\u043e\u0434\u0430\u0440\u043d\u043e\u0441\u0442\u0438"
ROADMAP = "\u0414\u043e\u0440\u043e\u0436\u043d\u0430\u044f \u043a\u0430\u0440\u0442\u0430"
THANKS = "\u0411\u043b\u0430\u0433\u043e\u0434\u0430\u0440\u043d\u043e\u0441\u0442\u0438"
READMES = (
    (README, LICENSE_THANKS, ROADMAP, THANKS, r"\| `ci/phase3-ios/` \|[^\n]*? (\d+) regression-\u0442\u0435\u0441\u0442\u043e\u0432"),
    (README_EN, "License and acknowledgements", "Road map", "Acknowledgements", r"\| `ci/phase3-ios/` \|[^\n]*? (\d+) regression tests"),
)
# The scripts of the repository that change the tree of the upstream at build time
# and are not called patch_*.py: the registry names them with their path.
OTHER_SCRIPTS = ("ci/phase3-ios/apply_phase3_patches.py", "ci/phase3-ios/generate_spawn_helper_header.py", "ci/tier1-ios/apply_ios_patches.py")
# A citation: a path of the repository, of the submodule or of the pinned tree, and its lines.
CITATION = re.compile(r"`((?:[A-Za-z0-9_.\-]+/)*[A-Za-z0-9_.\-]+):(\d+)(?:-(\d+))?`")
CODE = re.compile(r"`([^`]+)`")
LINES = re.compile(r":\d+(?:-\d+)?$")
# The version a cell states in front of its citation: "2.0.17 (`...:60-62`)",
# "9a 19-Jan-2014 (`...:12`)", in Russian also behind the word for "headers".
STATED = re.compile(r"^(?:\u0437\u0430\u0433\u043e\u043b\u043e\u0432\u043a\u0438 )?(\d\S*(?: \d{2}-[A-Za-z]{3}-\d{4})?) \(")
# The version a cell gives to one file: "`stb/stb_image.h:1` -- v2.19".
OWN_VERSION = re.compile(r"`([^`:]+:\d+)` \u2014 (v\d+[a-z]?[\w.]*)")
LINK = re.compile(r"\]\((https://github\.com/[^)]+)\)")


def read(path: Path) -> str:
    # Universal line endings: AGENTS.md has CRLF in a working tree on Windows.
    return path.read_text(encoding="utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.split("|")[1:-1]]


def tables(text: str, header: list[str]) -> list[list[list[str]]]:
    """The rows of every table of the text whose header is exactly ``header``."""
    found: list[list[list[str]]] = []
    lines = text.split("\n")
    index = 0
    while index < len(lines):
        if lines[index].startswith("|") and cells(lines[index]) == header:
            if not re.fullmatch(r"\|(?:-+\|)+", lines[index + 1]):
                raise AssertionError(f"no separator behind the header {header!r}: {lines[index + 1]!r}")
            index += 2
            body: list[list[str]] = []
            while index < len(lines) and lines[index].startswith("|"):
                body.append(cells(lines[index]))
                index += 1
            found.append(body)
        else:
            index += 1
    return found


def section(text: str, level: int, number: str) -> str:
    """The body of the section ``number`` (for example 5.2): up to the next heading of its
    level or above, where a line inside a code fence is never a heading."""
    opening = "#" * level + " " + number + " "
    following = re.compile(r"#{1,%d} " % level)
    lines = text.split("\n")
    starts = [index for index, line in enumerate(lines) if line.startswith(opening)]
    if len(starts) != 1:
        raise AssertionError(f"{len(starts)} sections {number!r} of level {level}")
    body: list[str] = []
    fence: str | None = None
    for line in lines[starts[0] + 1 :]:
        marker = re.match(r"`{3,}", line)
        if marker:
            fence = None if line.startswith(fence or "\0") else marker.group(0)
        elif fence is None and following.match(line):
            break
        body.append(line)
    return "\n".join(body)


def heading(text: str, level: int, number: str) -> str:
    opening = "#" * level + " " + number + " "
    found = [line for line in text.split("\n") if line.startswith(opening)]
    if len(found) != 1:
        raise AssertionError(f"{len(found)} headings {number!r} of level {level}")
    return found[0]


def history(text: str) -> str:
    """The fenced text of the historical record: section 7, between its four-backtick fences."""
    body = section(text, 2, "7.")
    if body.count("\n````markdown\n") != 1 or body.count("\n````\n") != 1:
        raise AssertionError("the historical record is not one block of four-backtick fences")
    start = body.index("\n````markdown\n") + len("\n````markdown\n")
    return body[start : body.index("\n````\n", start)]


def policy_of(text: str) -> str:
    """The policy between its two markers, with the newline it ends with."""
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise AssertionError(f"{text.count(BEGIN)} opening and {text.count(END)} closing markers")
    return text.split(BEGIN + "\n")[1].split("\n" + END)[0] + "\n"


def git(where: Path, *arguments: str, data: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(where), *arguments],
        check=True,
        input=data,
        capture_output=True,
    ).stdout


def blobs(root: Path, paths: list[str]) -> dict[str, bytes | None]:
    """The contents of ``paths`` at HEAD of the clone ``root``; None where the tree has no such file."""
    wanted = sorted(set(paths))
    output = git(root, "cat-file", "--batch", data="".join(f"HEAD:{path}\n" for path in wanted).encode("ascii"))
    result: dict[str, bytes | None] = {}
    position = 0
    for path in wanted:
        end = output.index(b"\n", position)
        fields = output[position:end].split()
        position = end + 1
        if fields[-1] == b"missing":
            result[path] = None
            continue
        result[path] = output[position : position + int(fields[2])]
        position += int(fields[2]) + 1
    return result


def names(root: Path, directories: bool = False, under: str | None = None) -> list[str]:
    """The names the root of the clone holds at HEAD; its directories only, or those below ``under``."""
    arguments = ["ls-tree", "--name-only", *(["-d"] if directories else []), "HEAD", *(["--", under] if under else [])]
    return git(root, *arguments).decode("utf-8").splitlines()


def suite_size() -> int:
    return unittest.defaultTestLoader.discover(str(HERE), pattern="test_*.py").countTestCases()


class PolicyAndLicenseTest(unittest.TestCase):
    """The policy, its checksum, the historical record, the license, the notices, the README files."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.agents = read(AGENTS)
        cls.registry = read(REGISTRY)

    def test_the_policy_is_the_same_text_in_both_files_and_matches_its_checksum(self) -> None:
        in_agents = policy_of(self.agents)
        self.assertEqual(in_agents, policy_of(self.registry))
        self.assertEqual(sha256(in_agents.encode("utf-8")), POLICY_SHA256)
        # The nine sections and the eight steps of the fourth are all there.
        self.assertEqual(len(re.findall(r"(?m)^[1-9]\. ", in_agents)), 17)
        self.assertEqual(in_agents.count("\n"), POLICY_LINES)
        self.assertNotIn("\r", in_agents)
        self.assertNotIn("\ufffd", in_agents)

    def test_the_registry_opens_with_the_policy_and_both_files_name_the_test(self) -> None:
        self.assertIn(BEGIN, section(self.registry, 2, "1."))
        self.assertIn(POLICY_SHA256, self.registry)
        for name in ("ci/phase3-ios/test_legal_licenses.py", "docs/LEGAL_AND_LICENSES.md"):
            self.assertIn(name, self.agents)
        # The policy stands in AGENTS.md once, before the engineering rules.
        self.assertLess(self.agents.index(END), self.agents.index("\n## Engineering\n"))

    def test_the_historical_record_is_unchanged_and_dated(self) -> None:
        record = history(self.registry)
        self.assertEqual(sha256(record.encode("utf-8")), HISTORY_SHA256)
        self.assertIn("2026-12-12", heading(self.registry, 2, "7."))
        opening = section(self.registry, 2, "7.").split("\n````markdown\n")[0]
        self.assertIn(HISTORY_SHA256, opening)
        self.assertIn(HISTORY_BLOB, opening)
        self.assertIn("2026-12-19", opening)
        self.assertTrue(record.startswith("# Legal and license audit\n"))
        self.assertIn("Audit date: **2026-12-12**", record)
        self.assertIn("TF2 2018 leak", record)

    def test_the_license_is_the_text_of_the_apache_license(self) -> None:
        raw = LICENSE.read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertEqual(len(raw), LICENSE_LENGTH)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), LICENSE_SHA256)
        text = raw.decode("utf-8")
        stripped = [line.strip() for line in text.split("\n")]
        for line in (
            "Apache License",
            "Version 2.0, January 2004",
            "http://www.apache.org/licenses/",
            "APPENDIX: How to apply the Apache License to your work.",
            "END OF TERMS AND CONDITIONS",
        ):
            self.assertIn(line, stripped)
        self.assertEqual(self.registry.count(LICENSE_SHA256), 1)

    def test_the_notice_points_to_the_license_and_to_the_registry(self) -> None:
        text = read(NOTICE)
        for needle in ("Apache License", "Version 2.0", "LICENSE", "docs/LEGAL_AND_LICENSES.md", "https://github.com/GeORgick777/cssource-ios"):
            self.assertIn(needle, text)
        self.assertNotIn("\r", text)

    def test_both_readmes_thank_the_authors_and_name_the_registry(self) -> None:
        links: list[set[str]] = []
        for path, title, roadmap, thanks, _ in READMES:
            with self.subTest(readme=path.name):
                self.assertEqual(read(path).count("\n## " + title + "\n"), 1, "the section stands once")
                text = read(path)
                self.assertLess(text.index("\n## " + title + "\n"), text.index("\n## " + roadmap + "\n"), "the section stands behind the road map")
                body = text.split("\n## " + title + "\n")[1].split("\n## ")[0]
                for needle in ("docs/LEGAL_AND_LICENSES.md", "`LICENSE`", "`NOTICE`", "Apache", thanks, "2026"):
                    self.assertIn(needle, body, f"{needle!r} is not in the section")
                links.append(set(LINK.findall(body)))
                self.assertGreaterEqual(len(links[-1]), 15, f"{path.name} thanks {len(links[-1])} projects")
        # The same projects are thanked in both languages.
        self.assertEqual(links[0], links[1])

    def test_the_readme_rows_count_the_tests_that_run(self) -> None:
        running = suite_size()
        for path, _, _, _, counted in READMES:
            with self.subTest(readme=path.name):
                found = re.findall(counted, read(path))
                self.assertEqual(len(found), 1)
                self.assertEqual(int(found[0]), running, f"{path.name} counts {found[0]} tests, the suite has {running}")

    def test_a_push_that_changes_the_policy_files_runs_the_tests(self) -> None:
        if yaml is None:
            raise AssertionError("PyYAML is not installed (python -m pip install pyyaml==6.0.3): the workflow cannot be read without it")
        document = yaml.safe_load(read(WORKFLOW))
        on = document.get(True, document.get("on"))
        paths = on["push"]["paths"]
        for path in ("AGENTS.md", "LICENSE", "NOTICE", "README.md", "README.en.md", "docs/**", "ci/phase3-ios/**"):
            with self.subTest(path=path):
                self.assertIn(path, paths)


class RegistryShapeTest(unittest.TestCase):
    """The form of the registry: eleven fields everywhere, the pinned inputs, every patch script."""

    @classmethod
    def setUpClass(cls) -> None:
        text = read(REGISTRY)
        # The registry without its historical record: the record keeps the wording of its date.
        cls.live = text.replace(section(text, 2, "7."), "")
        cls.cards = [row for number in ("5.1", "5.2") for table in tables(section(text, 3, number), CARD_HEADER) for row in table]
        # "#### 5.1 ..." and "#### 5.2.1 ...": one heading for every card.
        cls.card_headings = sum(len(re.findall(r"(?m)^#### 5\.[12](?:\.\d+)? ", section(text, 3, number))) for number in ("5.1", "5.2"))

    def test_every_card_of_the_registry_has_the_eleven_fields(self) -> None:
        # One card for the original code and five for the inputs of the build, each behind its heading.
        self.assertGreaterEqual(len(self.cards), 66)
        self.assertEqual(len(self.cards), self.card_headings * len(FIELDS))
        for start in range(0, len(self.cards), len(FIELDS)):
            card = self.cards[start : start + len(FIELDS)]
            self.assertEqual([cell[0] for cell in card], FIELDS, f"card {start // len(FIELDS) + 1}: {card}")
            for field, value in card:
                self.assertTrue(value.strip(), f"the field {field!r} of card {start // len(FIELDS) + 1} is empty")

    def test_every_wide_table_of_the_registry_has_the_eleven_fields(self) -> None:
        wide = [table for number in ("5.3", "5.4") for table in tables(section(self.live, 3, number), FIELDS)]
        self.assertEqual(len(wide), 2)
        self.assertGreaterEqual(len(wide[1]), 10)
        for table in wide:
            self.assertTrue(table)
            for row in table:
                self.assertEqual(len(row), len(FIELDS), row)
                for field, value in zip(FIELDS, row):
                    self.assertTrue(value.strip(), f"the field {field!r} of {row[0]} is empty")

    def test_the_registry_names_the_pinned_inputs_and_their_fingerprints(self) -> None:
        for needle in (
            audit_renderer_backend.PINNED_UPSTREAM,
            audit_renderer_backend.PINNED_THIRDPARTY,
            audit_renderer_backend.ANGLE_DEVICE_ASSET_SHA256,
            audit_renderer_backend.ANGLE_SIMULATOR_ASSET_SHA256,
            UPSTREAM_LICENSE_SHA256,
            WAF_SHA256,
            HEADINGS,
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.live)

    def test_every_script_that_changes_the_upstream_is_listed_in_the_registry(self) -> None:
        patches = sorted(path.name for path in HERE.glob("patch_*.py"))
        self.assertGreaterEqual(len(patches), 12)
        for name in (*patches, *OTHER_SCRIPTS):
            with self.subTest(script=name):
                self.assertIn(f"`{name}`", self.live)


class RegistryTreeTest(unittest.TestCase):
    """What the registry says about the pinned trees holds in their commits."""

    @classmethod
    def setUpClass(cls) -> None:
        if not (UPSTREAM / ".git").exists():
            if REQUIRE_UPSTREAM:
                raise RuntimeError(f"pinned upstream checkout is required: {UPSTREAM}")
            raise unittest.SkipTest(f"pinned upstream checkout is not available: {UPSTREAM}")
        head = git(UPSTREAM, "rev-parse", "HEAD").decode().strip()
        if head != audit_renderer_backend.PINNED_UPSTREAM:
            raise RuntimeError(f"upstream checkout is at {head}, expected {audit_renderer_backend.PINNED_UPSTREAM}")
        head = git(THIRDPARTY, "rev-parse", "HEAD").decode().strip()
        if head != audit_renderer_backend.PINNED_THIRDPARTY:
            raise RuntimeError(f"the thirdparty submodule is at {head}, expected {audit_renderer_backend.PINNED_THIRDPARTY}")
        text = read(REGISTRY)
        cls.live = text.replace(section(text, 2, "7."), "")
        cls.citations = CITATION.findall(cls.live)
        paths = sorted({path for path, _, _ in cls.citations})
        cls.submodule = blobs(THIRDPARTY, paths)
        cls.upstream = blobs(UPSTREAM, paths)
        cls.lines = {path: cls.held(path).decode("utf-8", "replace").split("\n") for path in paths}

    @classmethod
    def held(cls, path: str) -> bytes:
        """The content of ``path`` where exactly one tree holds it: the working copy of the
        repository for its own files, the commit for the submodule and the pinned tree."""
        found = [
            content
            for holds, content in (
                ((ROOT / path).is_file(), lambda: (ROOT / path).read_bytes()),
                (cls.submodule.get(path) is not None, lambda: cls.submodule[path]),
                (cls.upstream.get(path) is not None, lambda: cls.upstream[path]),
            )
            if holds
        ]
        if len(found) != 1:
            raise AssertionError(f"{path} is a file of {len(found)} trees; expected exactly one of the repository, thirdparty and the pinned tree")
        return found[0]()

    def test_every_citation_names_a_file_and_lines_that_exist(self) -> None:
        self.assertGreaterEqual(len(self.citations), 50)
        for path, first, last in self.citations:
            with self.subTest(citation=f"{path}:{first}-{last}"):
                self.assertTrue(1 <= int(first) <= int(last or first) <= len(self.lines[path]), f"{path} has {len(self.lines[path])} lines")

    def test_the_upstream_license_and_waf_match_the_fingerprints_of_the_registry(self) -> None:
        held = blobs(UPSTREAM, ["LICENSE", "waf"])
        self.assertEqual(sha256(held["LICENSE"]), UPSTREAM_LICENSE_SHA256)
        self.assertEqual(sha256(held["waf"]), WAF_SHA256)
        self.assertIn(b"THIS DOCUMENT DESCRIBES A CONTRACT BETWEEN YOU AND VALVE", held["LICENSE"])

    def test_the_library_table_lists_the_directories_of_the_submodule(self) -> None:
        rows = tables(section(self.live, 3, "5.2"), LIBRARY_HEADER)
        self.assertEqual(len(rows), 1)
        self.assertEqual(sorted(cell[0].strip("`") for cell in rows[0]), sorted(names(THIRDPARTY, directories=True)))

    def test_every_library_row_names_real_files_versions_and_lines(self) -> None:
        files: set[str] = set()
        stated_rows = 0
        for directory, version, license_cell, _ in tables(section(self.live, 3, "5.2"), LIBRARY_HEADER)[0]:
            with self.subTest(library=directory):
                # The license: every file it names is in the submodule at its pinned commit.
                for token in CODE.findall(license_cell):
                    path = LINES.sub("", token)
                    if "*" in path:
                        folder, pattern = path.split("/", 1)
                        self.assertTrue(any(fnmatchcase(name, pattern) for name in names(THIRDPARTY, under=folder + "/")), f"{path} matches no file of the submodule")
                    else:
                        files.add(path)
                # The version: every part of it stands in the lines the cell cites.
                cited = CITATION.search(version)
                if cited is None:
                    continue  # a version the tree does not state as one text, or one not established
                lines = "\n".join(self.lines[cited.group(1)][int(cited.group(2)) - 1 : int(cited.group(3) or cited.group(2))])
                match = STATED.match(version)
                own = OWN_VERSION.findall(version)
                if match:
                    stated_rows += 1
                    for part in re.split(r"[.\-\s]+", match.group(1)):
                        self.assertIsNotNone(re.search(rf"(?<![0-9A-Za-z]){re.escape(part)}(?![0-9A-Za-z])", lines), f"{directory}: {part!r} is not in {cited.group(0)}")
                for citation, number in own:
                    self.assertIn(number, self.lines[citation.split(":")[0]][int(citation.split(":")[1]) - 1], f"{directory}: {number} is not in line {citation}")
                if match is None and not own:
                    self.fail(f"{directory}: the version cites {cited.group(0)} but states no version: {version}")
        held = blobs(THIRDPARTY, sorted(files))
        self.assertTrue(files)
        for path, content in held.items():
            with self.subTest(file=path):
                self.assertIsNotNone(content, f"{path} is not a file of the submodule at its pinned commit")
        # SDL twice, libpng, libjpeg, freetype, curl, zlib and openal-soft state their version in the tree.
        self.assertGreaterEqual(stated_rows, 8)


if __name__ == "__main__":
    unittest.main()
