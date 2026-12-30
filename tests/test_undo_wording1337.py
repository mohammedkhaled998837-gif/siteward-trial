import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class UndoWording1337(unittest.TestCase):
    def test_undo_section_names_exceptions_and_all_paths(self):
        readme = (ROOT / "docs/undo-and-correct-from-the-screen.md").read_text(
            encoding="utf-8"
        )
        section = readme.split("## Undo and correct, from the screen", 1)[1]
        flat = " ".join(section.split())
        # Exceptions named beside the opening claim, not left implied:
        # photo deletion has no restore route, and a closed permit is
        # corrected by a new permit referencing it, never reopened.
        self.assertIn("a deleted photo cannot be restored", flat)
        self.assertIn("a closed permit is never reopened", flat)
        self.assertIn("issue a new one referencing it", flat)
        # Correction paths that exist on screen are named in the list:
        # plan occurrences, training records, and permits.
        self.assertIn(
            "plan occurrence cancelled, restored, marked missed, or moved",
            flat,
        )
        self.assertIn("training record withdrawn with a written reason", flat)
        self.assertIn("withdrawing a renewal restores the record it superseded", flat)
        self.assertIn("open permit cancelled", flat)


if __name__ == "__main__":
    unittest.main()
