#!/usr/bin/env python3
"""The reports of the repository follow docs/REPORT_FORMAT.md.

The format is what lets a reader tell a verified fact from a guess in a project
whose reports are written by a new agent session after every iteration: every
report names the date of its snapshot in its first lines, its status line starts
with a term of the vocabulary, and the status tables of the README use no other
word of status. The unit-test workflow runs these tests on every push that
changes a report, so a report that breaks the format fails the push.
"""

from __future__ import annotations

import fnmatch
import re
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:  # without the parser the workflow cannot be read: a failure, not a skip
    yaml = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

FORMAT = ROOT / "docs/REPORT_FORMAT.md"
README = ROOT / "README.md"
README_EN = ROOT / "README.en.md"
WORKFLOW = ROOT / ".github/workflows/ios-phase3-unit-tests.yml"
# The Russian words of the status labels, written with \u escapes: the sources of the tests
# are ASCII. STATUS is "Status" at the start of a line, STATUS_LOWER the same word behind a
# qualifier: current, overall, final.
STATUS = "\u0421\u0442\u0430\u0442\u0443\u0441"
STATUS_LOWER = "\u0441\u0442\u0430\u0442\u0443\u0441"
CURRENT = "\u0422\u0435\u043a\u0443\u0449\u0438\u0439"
OVERALL = "\u041e\u0431\u0449\u0438\u0439"
FINAL = "\u0418\u0442\u043e\u0433\u043e\u0432\u044b\u0439"
# Every report with the label of its status line.
REPORTS = {
    ROOT / "docs/PHASE_0_RESULTS.md": "Status:",
    ROOT / "docs/PHASE_1_RESULTS.md": "Status:",
    ROOT / "docs/PHASE_1_2_RESULTS.md": f"{STATUS}:",
    ROOT / "docs/PHASE_2_RESULTS.md": f"{STATUS}:",
    ROOT / "docs/PHASE_3_RESULTS.md": f"{CURRENT} {STATUS_LOWER}:",
    ROOT / "docs/MILESTONE_1_RESULTS.md": f"{STATUS}:",
    ROOT / "docs/MILESTONE_1B_RENDERER_BRINGUP.md": f"{OVERALL} {STATUS_LOWER}:",
    ROOT / "docs/MILESTONE_1B_FINAL_RESULTS.md": f"{FINAL} {STATUS_LOWER}:",
    ROOT / "docs/MILESTONE_2_ENGINE_LIFECYCLE.md": f"{STATUS} M2:",
    ROOT / "docs/DEPENDENCY_STATUS.md": "Status:",
}
# A row of the vocabulary table of the format document: the Russian words for "fact",
# "criterion" and "fact, criterion" as \u escapes.
TERM_ROW = re.compile(r"(?m)^\| \*\*([A-Z]+(?: [A-Z]+)?)\*\* \| (?:\u0444\u0430\u043a\u0442|\u043a\u0440\u0438\u0442\u0435\u0440\u0438\u0439|\u0444\u0430\u043a\u0442, \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u0439) \|")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
BOLD = re.compile(r"\*\*([^*]+)\*\*")
# The name of the status column of the tables: "Status" in English, STATUS in Russian.
STATUS_CELL = {"ru": STATUS, "en": "Status"}
NAMED_DOCUMENT = re.compile(r"`((?:docs/)?[A-Za-z0-9_./-]+\.md)`")


def vocabulary() -> set[str]:
    terms = set(TERM_ROW.findall(FORMAT.read_text(encoding="utf-8")))
    if not terms:
        raise AssertionError(f"no row of the vocabulary table found in {FORMAT}")
    return terms


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def status_cells(text: str, language: str) -> list[str]:
    """The status column of the table whose header names it: every cell, in order."""
    lines = text.split("\n")
    header = None
    for index, line in enumerate(lines):
        if line.startswith("|") and STATUS_CELL[language] in [cell.strip() for cell in line.split("|")[1:-1]]:
            header = index
            break
    if header is None:
        raise AssertionError(f"no table with a status column: header {STATUS_CELL[language]!r}")
    column = [cell.strip() for cell in lines[header].split("|")[1:-1]].index(STATUS_CELL[language])
    cells = []
    for line in lines[header + 2 :]:  # behind the header and its separator
        if not line.startswith("|"):
            break
        cells.append(line.split("|")[1:-1][column].strip())
    return cells


class ReportFormatTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.terms = vocabulary()

    def test_the_vocabulary_has_the_seven_terms_of_the_format(self) -> None:
        self.assertEqual(self.terms, {"VERIFIED", "LIKELY", "UNKNOWN", "BLOCKED", "NOT TESTED", "PARTIAL", "NOT STARTED"})

    def test_every_report_names_the_date_of_its_snapshot_in_its_first_lines(self) -> None:
        for path in REPORTS:
            with self.subTest(report=path.name):
                head = read_text(path).split("\n")[:8]
                self.assertTrue(any(DATE.search(line) for line in head), f"no date in the first lines of {path.name}")

    def test_the_status_line_of_every_report_starts_with_a_term_of_the_vocabulary(self) -> None:
        for path, label in REPORTS.items():
            with self.subTest(report=path.name):
                leading = re.search(rf"(?m)^{re.escape(label)} \*\*([A-Z]+(?: [A-Z]+)?)\b", read_text(path))
                self.assertIsNotNone(leading, f"no status line {label!r} that opens with a bold term")
                self.assertIn(leading.group(1), self.terms, f"{path.name}: {leading.group(1)!r} is not a term of the vocabulary")

    def test_the_readme_tables_use_no_word_of_status_outside_the_vocabulary(self) -> None:
        for path, language in ((README, "ru"), (README_EN, "en")):
            with self.subTest(readme=path.name):
                cells = status_cells(read_text(path), language)
                self.assertGreaterEqual(len(cells), 5)
                for cell in cells:
                    for term in BOLD.findall(cell):
                        self.assertIn(term, self.terms, f"{path.name}: {term!r} is not a term of the vocabulary")

    def test_the_two_readmes_link_to_each_other(self) -> None:
        self.assertIn("](README.en.md)", read_text(README))
        self.assertIn("](README.md)", read_text(README_EN))

    def test_every_document_a_readme_names_exists(self) -> None:
        for path in (README, README_EN):
            names = set(NAMED_DOCUMENT.findall(read_text(path)))
            self.assertGreaterEqual(len(names), 10)
            for name in sorted(names):
                with self.subTest(readme=path.name, document=name):
                    self.assertTrue((ROOT / name).is_file(), f"{name} does not exist")

    def test_a_push_that_changes_a_report_runs_the_tests(self) -> None:
        if yaml is None:
            raise AssertionError("PyYAML is not installed (python -m pip install pyyaml==6.0.3): the workflow cannot be read without it")
        document = yaml.safe_load(read_text(WORKFLOW))
        on = document.get(True, document.get("on"))
        paths = on["push"]["paths"]
        for path in (*REPORTS, FORMAT, README, README_EN):
            with self.subTest(document=path.name):
                self.assertTrue(any(fnmatch.fnmatchcase(path.relative_to(ROOT).as_posix(), pattern) for pattern in paths), f"no push path covers {path}")


if __name__ == "__main__":
    unittest.main()
