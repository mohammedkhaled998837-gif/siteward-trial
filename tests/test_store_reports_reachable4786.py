"""Every exported report-store helper is reached from product code.

``store_reports`` is re-exported through ``store``; a name in its
``__all__`` with no caller anywhere else in the package is dead code
that no command or page can reach, so it must not stay exported.
"""

import ast
import unittest
from pathlib import Path

from siteward import store_reports

PACKAGE = Path(store_reports.__file__).parent


def _used_names() -> set[str]:
    used: set[str] = set()
    for path in PACKAGE.rglob("*.py"):
        if path.name == "store_reports.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                used.add(node.attr)
            elif isinstance(node, ast.Name):
                used.add(node.id)
    return used


class StoreReportsReachable4786Tests(unittest.TestCase):
    def test_every_exported_helper_has_a_caller(self) -> None:
        used = _used_names()
        unreachable = [name for name in store_reports.__all__ if name not in used]
        self.assertEqual(unreachable, [])


if __name__ == "__main__":
    unittest.main()
