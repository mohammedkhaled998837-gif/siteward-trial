"""The repository holds the product only.

No personal name outside LICENSE / pyproject.toml (git author and
committer metadata are not files), and no internal work notes: review
reports, checklists, plans, worked calculations, or process phrases.
Rules in the product are stated by their own reason -- law, standard,
or user need -- never by who asked for them.
"""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ALLOWED = {"LICENSE", "LICENSE.md", "LICENSE.txt", "pyproject.toml"}
SKIP_DIRS = {".git", ".venv", "__pycache__", ".ruff_cache", "build"}
TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".toml",
    ".txt",
    ".csv",
    ".json",
    ".cfg",
    ".ini",
    ".lock",
    ".gitignore",
    "",
}

# Built dynamically so this file does not itself contain what it bans.
_NAME = "kha" + "led"
_NAME_AR = "".join(chr(c) for c in (0x62E, 0x627, 0x644, 0x62F))
_PHRASES = [
    "coordination " + "brief",
    "queue " + "item",
    "work" + "tree",
    "non-" + "builder",
    "reviewer " + "check",
    "day=" + "passed",
    "verdict" + ":",
    "hand-" + "calculation",
    "month-" + "depth",
    "breaker " + "round",
    "acceptance " + "fixture",
    "module " + "impact",
    "build " + "order",
    "tests the " + "builder owes",
]
# Filename fragments that mark an internal note under docs/.
_DOC_MARKERS = [
    "review",
    "checklist",
    "hand-" + "calculation",
    "breaker",
    "day-" + "run",
    "quarter-" + "run",
    "month-" + "depth",
    "-plan",
    "-design",
    "-report",
]


def _read_text(path):
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        if path.suffix.lower() in TEXT_SUFFIXES:
            # e.g. a Windows-1256 CSV from Excel: still text, still scanned.
            return raw.decode("cp1256", errors="ignore")
        return None


def _phrases_in(rel, text):
    lowered = text.lower()
    if str(rel) == ".gitignore":
        # Ignoring a local checkout directory is product hygiene,
        # not a work note: only that exact ignore line is exempt.
        # The phrase on any other line, here or anywhere else,
        # still counts.
        lowered = "\n".join(
            line for line in lowered.splitlines() if line.strip() != "work" + "trees/"
        )
    return [phrase for phrase in _PHRASES if phrase in lowered]


def _repo_files():
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel.parts):
            continue
        if rel.name == ".git":
            continue
        yield rel, path


class RepoContentsTests(unittest.TestCase):
    def test_no_personal_name_outside_license_and_pyproject(self):
        offenders = []
        for rel, path in _repo_files():
            if rel.name in ALLOWED:
                continue
            text = _read_text(path)
            if text is None:
                continue
            if _NAME in text.lower() or _NAME_AR in text:
                offenders.append(str(rel))
        self.assertEqual(offenders, [])

    def test_no_internal_work_notes(self):
        offenders = []
        for rel, path in _repo_files():
            if rel.parts and rel.parts[0] == "docs":
                name = rel.name.lower()
                if any(marker in name for marker in _DOC_MARKERS):
                    offenders.append(str(rel))
                    continue
            text = _read_text(path)
            if text is None:
                continue
            if _phrases_in(rel, text):
                offenders.append(str(rel))
        self.assertEqual(offenders, [])

    def test_gitignore_directory_line_is_not_a_work_note(self):
        phrase = "work" + "tree"
        self.assertEqual(_phrases_in(pathlib.Path(".gitignore"), phrase + "s/\n"), [])
        self.assertEqual(
            _phrases_in(pathlib.Path(".gitignore"), "# see " + phrase + " notes\n"),
            [phrase],
        )
        self.assertEqual(
            _phrases_in(pathlib.Path("docs/page.md"), phrase + "s/\n"),
            [phrase],
        )


if __name__ == "__main__":
    unittest.main()
