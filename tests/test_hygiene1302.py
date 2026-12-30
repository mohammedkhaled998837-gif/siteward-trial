"""The uv.lock is real, generated, and checked — not decoration.

The lock names this package and the exact runtime dependency pinned in
pyproject.toml and requirements.lock, the README names it beside the
other lockfiles, dependabot keeps it current, and CI verifies the lock
still matches pyproject.toml instead of letting it drift.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class UvLockTests(unittest.TestCase):
    def test_uv_lock_names_package_and_pinned_runtime_dependency(self):
        lock = (ROOT / "uv.lock").read_text("utf-8")
        self.assertIn('name = "siteward"', lock)
        self.assertIn('name = "structlog"', lock)
        self.assertIn('version = "26.1.0"', lock)
        # A generated lock carries artifact hashes; a hand-written stub
        # naming the packages would not.
        self.assertIn("sha256:", lock)
        self.assertIn("files.pythonhosted.org", lock)

    def test_uv_lock_agrees_with_pyproject_and_requirements_lock(self):
        pyproject = (ROOT / "pyproject.toml").read_text("utf-8")
        requirements = (ROOT / "requirements.lock").read_text("utf-8")
        lock = (ROOT / "uv.lock").read_text("utf-8")
        pin = re.search(r'"(structlog)==([0-9.]+)"', pyproject)
        self.assertIsNotNone(pin)
        name, version = pin.groups()
        self.assertIn(f"{name}=={version}", requirements)
        self.assertIn(f'name = "{name}"', lock)
        self.assertIn(f'version = "{version}"', lock)

    def test_readme_names_uv_lock_beside_the_other_lockfiles(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        self.assertIn("uv.lock", readme)
        self.assertIn("requirements.lock", readme)
        self.assertIn("requirements-dev.lock", readme)

    def test_dependabot_covers_uv_and_does_not_claim_no_runtime_deps(self):
        config = (ROOT / ".github" / "dependabot.yml").read_text("utf-8")
        self.assertIn('package-ecosystem: "uv"', config)
        self.assertNotIn("runtime dependencies are none", config)

    def test_ci_checks_the_lock_with_pinned_uv(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text("utf-8")
        self.assertIn("uv lock --check", workflow)
        dev_lock = (ROOT / "requirements-dev.lock").read_text("utf-8")
        self.assertRegex(dev_lock, r"(?m)^uv==[0-9.]+$")


if __name__ == "__main__":
    unittest.main()
