"""README run instructions must work on Windows as well as Unix.

A Windows reader has no ``python3``/``.venv/bin``: the launcher is
``py`` and the venv executables live under ``.venv\\Scripts``. The
"Run it" section names both, in order, beside each other.
"""

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

WINDOWS_BLOCK = (
    "py -3.12 -m venv .venv\n"
    ".venv\\Scripts\\pip install -r requirements.lock\n"
    ".venv\\Scripts\\python -m siteward\n"
)


class ReadmeWindowsTests(unittest.TestCase):
    def test_run_it_names_windows_commands_in_order(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        run_it = readme.split("## Run it", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Windows", run_it)
        self.assertIn(WINDOWS_BLOCK, run_it)

    def test_windows_block_sits_beside_unix_block(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        run_it = readme.split("## Run it", 1)[1].split("\n## ", 1)[0]
        unix_at = run_it.index("python3 -m siteward")
        windows_at = run_it.index("py -3.12 -m venv .venv")
        self.assertLess(abs(windows_at - unix_at), 600)


if __name__ == "__main__":
    unittest.main()
