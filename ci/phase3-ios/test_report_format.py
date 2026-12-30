#!/usr/bin/env python3
"""Check the public README status vocabulary and documentation links."""

from __future__ import annotations

import fnmatch
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

try:
    import yaml
except ImportError:  # without the parser the workflow cannot be read: a failure, not a skip
    yaml = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

README = ROOT / "README.md"
README_EN = ROOT / "README.en.md"
WORKFLOW = ROOT / ".github/workflows/ios-phase3-unit-tests.yml"
STATUS = "\u0421\u0442\u0430\u0442\u0443\u0441"
TERMS = {"VERIFIED", "LIKELY", "UNKNOWN", "BLOCKED", "NOT TESTED", "PARTIAL", "NOT STARTED"}
PUBLIC_GUIDES = tuple(ROOT / name for name in (
    "docs/README.md", "docs/PLAYER_GUIDE.md", "docs/ARCHITECTURE.md", "docs/LEGAL_AND_LICENSES.md",
))
BOLD = re.compile(r"\*\*([^*]+)\*\*")
# The name of the status column of the tables: "Status" in English, STATUS in Russian.
STATUS_CELL = {"ru": STATUS, "en": "Status"}
NAMED_DOCUMENT = re.compile(r"`((?:docs/)?[A-Za-z0-9_./-]+\.md)`")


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
    def test_public_guides_have_titles(self) -> None:
        for path in PUBLIC_GUIDES:
            with self.subTest(document=path.name):
                self.assertTrue(read_text(path).startswith("# "))

    def test_the_readmes_link_to_the_public_player_guide(self) -> None:
        for path in (README, README_EN):
            self.assertIn("](docs/PLAYER_GUIDE.md)", read_text(path))

    def test_public_guide_links_resolve(self) -> None:
        for path in (*PUBLIC_GUIDES, README, README_EN):
            text = re.sub(r"(?ms)^(`{3,}).*?^\1[ \t]*$", "", read_text(path))
            for link in re.findall(r"\]\(([^)\n]+)\)", text):
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path:
                    continue
                with self.subTest(document=path.name, link=link):
                    self.assertTrue((path.parent / unquote(url.path)).is_file())

    def test_the_readme_tables_use_no_word_of_status_outside_the_vocabulary(self) -> None:
        for path, language in ((README, "ru"), (README_EN, "en")):
            with self.subTest(readme=path.name):
                cells = status_cells(read_text(path), language)
                self.assertGreaterEqual(len(cells), 5)
                for cell in cells:
                    for term in BOLD.findall(cell):
                        self.assertIn(term, TERMS, f"{path.name}: {term!r} is not a term of the vocabulary")

    def test_the_two_readmes_link_to_each_other(self) -> None:
        self.assertIn("](README.en.md)", read_text(README))
        self.assertIn("](README.md)", read_text(README_EN))

    def test_every_document_a_readme_names_exists(self) -> None:
        for path in (README, README_EN):
            names = set(NAMED_DOCUMENT.findall(read_text(path)))
            self.assertEqual(names, {path.relative_to(ROOT).as_posix() for path in PUBLIC_GUIDES})
            for name in sorted(names):
                with self.subTest(readme=path.name, document=name):
                    self.assertTrue((ROOT / name).is_file(), f"{name} does not exist")

    def test_a_push_that_changes_public_docs_runs_the_tests(self) -> None:
        if yaml is None:
            raise AssertionError("PyYAML is not installed (python -m pip install pyyaml==6.0.3): the workflow cannot be read without it")
        document = yaml.safe_load(read_text(WORKFLOW))
        on = document.get(True, document.get("on"))
        paths = on["push"]["paths"]
        for path in (*PUBLIC_GUIDES, README, README_EN):
            with self.subTest(document=path.name):
                self.assertTrue(any(fnmatch.fnmatchcase(path.relative_to(ROOT).as_posix(), pattern) for pattern in paths), f"no push path covers {path}")


if __name__ == "__main__":
    unittest.main()
