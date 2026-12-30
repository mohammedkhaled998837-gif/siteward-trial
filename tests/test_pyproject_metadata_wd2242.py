"""Package metadata in pyproject.toml stays honest and buildable.

The SPDX license expression matches the LICENSE file, the readme entry
names a real file with its content type, keywords and classifiers are
present, the Python-version classifiers match the CI matrix exactly,
and no project URL is claimed that the repository does not have.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class PyprojectMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pyproject = (ROOT / "pyproject.toml").read_text("utf-8")

    def test_license_is_spdx_expression_matching_license_file(self):
        self.assertRegex(self.pyproject, r'(?m)^license = "MIT"$')
        self.assertRegex(self.pyproject, r'(?m)^license-files = \["LICENSE"\]$')
        license_text = (ROOT / "LICENSE").read_text("utf-8")
        self.assertTrue(license_text.startswith("MIT License"))

    def test_readme_names_real_file_with_content_type(self):
        self.assertIn(
            'readme = { file = "README.md", content-type = "text/markdown" }',
            self.pyproject,
        )
        self.assertTrue((ROOT / "README.md").is_file())

    def test_keywords_and_classifiers_present(self):
        self.assertRegex(self.pyproject, r"(?m)^keywords = \[")
        self.assertRegex(self.pyproject, r"(?m)^classifiers = \[")
        for keyword in ("construction safety", "OSHA", "recordkeeping"):
            self.assertIn(f'"{keyword}"', self.pyproject)

    def test_python_classifiers_match_ci_matrix(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text("utf-8")
        matrix = re.search(r"python-version: \[([^\]]+)\]", workflow)
        self.assertIsNotNone(matrix)
        ci_versions = re.findall(r'"(3\.\d+)"', matrix.group(1))
        classifiers = re.findall(
            r'"Programming Language :: Python :: (3\.\d+)"', self.pyproject
        )
        self.assertEqual(sorted(ci_versions), sorted(classifiers))

    def test_no_invented_project_urls(self):
        self.assertNotIn("[project.urls]", self.pyproject)


if __name__ == "__main__":
    unittest.main()
