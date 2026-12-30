"""Deployment hygiene that a reader can actually use.

The health endpoint answers without record data, the container and
environment examples match what the program reads, and the lockfiles
are named where a reader looks first.
"""

import os
import pathlib
import re
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROOT = pathlib.Path(__file__).resolve().parents[1]


class HealthEndpointTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="hygiene1231-")
        self.db = os.path.join(self.dir, "siteward.db")
        self.client = Client(SitewardApp(self.db))

    def test_healthz_answers_ok_without_record_data(self):
        status, headers, body = self.client.request("GET", "/healthz")
        self.assertTrue(status.startswith("200"), status)
        self.assertEqual(body.strip(), "ok")
        self.assertEqual(headers.get("Content-Type"), "text/plain; charset=utf-8")

    def test_healthz_still_refuses_a_foreign_host(self):
        status, _headers, _body = self.client.request(
            "GET", "/healthz", host="example.invalid"
        )
        self.assertTrue(status.startswith("403"), status)

    def test_healthz_post_without_token_is_refused(self):
        status, _headers, _body = self.client.request("POST", "/healthz")
        self.assertTrue(status.startswith("403"), status)


class DeploymentFileTests(unittest.TestCase):
    def test_env_example_lists_every_variable_the_program_reads(self):
        read = set()
        for path in (ROOT / "siteward").rglob("*.py"):
            read.update(re.findall(r"SITEWARD_[A-Z_]+", path.read_text("utf-8")))
        example = (ROOT / ".env.example").read_text("utf-8")
        listed = set(re.findall(r"^(SITEWARD_[A-Z_]+)=", example, re.M))
        self.assertEqual(listed, read)

    def test_dockerfile_runs_non_root_with_healthcheck(self):
        dockerfile = (ROOT / "Dockerfile").read_text("utf-8")
        self.assertIn("USER ", dockerfile)
        self.assertNotIn("USER root", dockerfile)
        self.assertIn("/healthz", dockerfile)
        self.assertIn("SITEWARD_DB=/data/siteward.db", dockerfile)
        self.assertIn('CMD ["python", "-m", "siteward"]', dockerfile)

    def test_dependabot_covers_actions_and_pip(self):
        config = (ROOT / ".github" / "dependabot.yml").read_text("utf-8")
        self.assertIn('package-ecosystem: "github-actions"', config)
        self.assertIn('package-ecosystem: "pip"', config)

    def test_readme_names_both_lockfiles_and_health_endpoint(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        self.assertIn("requirements.lock", readme)
        self.assertIn("requirements-dev.lock", readme)
        self.assertIn("/healthz", readme)
        self.assertIn(".env.example", readme)
        self.assertIn("Dockerfile", readme)


if __name__ == "__main__":
    unittest.main()
