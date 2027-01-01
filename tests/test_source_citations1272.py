import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SourceCitations1272(unittest.TestCase):
    def test_training_and_permit_citations_name_the_duty(self):
        readme = (ROOT / "docs/training-and-hazardous-permits.md").read_text(
            encoding="utf-8"
        )
        training = (ROOT / "siteward/pages/training.py").read_text(encoding="utf-8")
        # parse_permits moved to importing_permits_parse.py in
        # the split (9bf39d32); the attendant duty and its
        # citations live there now.
        permits = (ROOT / "siteward/importing_permits_parse.py").read_text(
            encoding="utf-8"
        )
        for text in (readme, training):
            self.assertIn("1910.178(l) via 1926.602(d)", text)
        self.assertIn("1926.1204(f)", readme)
        self.assertIn("1926.1206(f)", readme)
        self.assertIn("1926.1204(f)", permits)
        self.assertIn("1926.1206(f)", permits)
        self.assertIn("electrical permit is an employer permit", readme)
        self.assertIn("no OSHA validity period is claimed", readme)
        self.assertIn("1926.417", readme)
        self.assertIn("1926.251", readme)


if __name__ == "__main__":
    unittest.main()
