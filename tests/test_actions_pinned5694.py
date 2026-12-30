"""Every ci.yml action is pinned to a 40-char hash with its version."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USES = re.compile(r"uses:\s*(\S+)@(\S+)(?:\s+#\s*(v\S+))?")


class ActionsPinnedTests(unittest.TestCase):
    def test_every_action_pinned_to_hash_with_version(self) -> None:
        text = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
        found = USES.findall(text)
        self.assertTrue(found, "no uses: lines found in ci.yml")
        for action, ref, version in found:
            self.assertRegex(
                ref,
                r"^[0-9a-f]{40}$",
                f"{action}@{ref} is not a 40-char commit hash",
            )
            self.assertTrue(
                version.startswith("v"),
                f"{action}@{ref} has no version comment beside the hash",
            )


if __name__ == "__main__":
    unittest.main()
