"""The compose file publishes Siteward on loopback only.

Inside the container the program binds 0.0.0.0 (Dockerfile), so the
published port is the only door: it must name 127.0.0.1 explicitly,
never a bare ``8761:8761`` that would expose safety records to the
whole network. The README/docs docker run line follows the same rule.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ComposeLoopbackTest(unittest.TestCase):
    def test_compose_publishes_loopback_only(self) -> None:
        compose = ROOT / "docker-compose.yml"
        self.assertTrue(compose.is_file(), "docker-compose.yml is missing")
        text = compose.read_text(encoding="utf-8")
        self.assertIn('"127.0.0.1:8761:8761"', text)
        # No bare published port without the loopback address.
        for line in text.splitlines():
            stripped = line.strip().strip("- ").strip('"').strip("'")
            if re.fullmatch(r"\d+:\d+", stripped):
                self.fail(f"bare published port in compose: {line!r}")

    def test_container_host_and_outside_default(self) -> None:
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("SITEWARD_HOST=0.0.0.0", dockerfile)
        run_it = (ROOT / "docs" / "run-it.md").read_text(encoding="utf-8")
        self.assertIn("-p 127.0.0.1:8761:8761", run_it)
        self.assertNotIn("-p 8761:8761", run_it)


if __name__ == "__main__":
    unittest.main()
