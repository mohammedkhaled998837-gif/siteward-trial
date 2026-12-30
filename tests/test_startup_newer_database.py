"""A database from a newer release is refused by name at startup.

The store already refuses such a file by name when it is opened, but
the program must open it once before it starts serving: otherwise the
server prints its URL, looks healthy, and the first request fails
with a generic error while the named reason sits in a traceback.
If the file is swapped for a newer one while the program runs, the
request itself must show the named refusal instead of raising.
"""

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

NEWER_VERSION = 999001


def make_newer_database(path):
    raw = sqlite3.connect(path)
    raw.execute("CREATE TABLE future_marker (note TEXT)")
    raw.execute("INSERT INTO future_marker VALUES ('keep-me')")
    raw.execute(f"PRAGMA user_version = {NEWER_VERSION}")
    raw.commit()
    raw.close()


class StartupNewerDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="startup-newer-")
        self.db = os.path.join(self.dir, "newer.db")
        make_newer_database(self.db)

    def test_program_refuses_newer_database_before_serving(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = dict(os.environ)
        env["SITEWARD_DB"] = self.db
        env["SITEWARD_PORT"] = "0"
        env["PYTHONPATH"] = root
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "siteward"],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            self.fail(
                "program kept serving with a newer-schema database "
                "instead of refusing it by name at startup"
            )
        output = proc.stdout + proc.stderr
        self.assertNotEqual(proc.returncode, 0, output)
        self.assertIn(str(NEWER_VERSION), output)
        self.assertIn("newer", output)
        self.assertIn("nothing was changed", output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn("Siteward at", output)

    def test_request_shows_named_refusal_not_generic_error(self):
        client = Client(SitewardApp(self.db))
        status, _headers, body = client.request("GET", "/")
        self.assertTrue(status.startswith("503"), status)
        self.assertIn(str(NEWER_VERSION), body)
        self.assertIn("newer", body)
        self.assertIn("nothing was changed", body)


if __name__ == "__main__":
    unittest.main()
