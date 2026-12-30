"""Same form pressed in two windows at once: the second press is
refused by name (409 Already submitted), never a crash.

The first press holds its transaction open with the submit token
recorded but uncommitted, exactly as dispatch does while the route
runs. The second press cannot see that token yet; when the first
commits, the second must get the named refusal, not an uncaught
UNIQUE constraint error out of the WSGI app.
"""

import os
import sqlite3
import tempfile
import threading
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

TOKEN = "a" * 32


class SubmitTokenRaceTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.client = Client(SitewardApp(self.db))
        # First request creates the schema and CSRF secret.
        self.client.request("GET", "/settings")

    def tearDown(self):
        os.unlink(self.db)

    def test_second_press_refused_by_name_not_crash(self):
        holder = sqlite3.connect(self.db)
        holder.execute("PRAGMA busy_timeout = 60000")
        holder.execute(
            "INSERT INTO used_submissions(token, submitted_date) VALUES(?,?)",
            (TOKEN, "2026-12-30"),
        )
        # Holder keeps its transaction open, then commits while the
        # second press is waiting on the write lock.
        result = {}

        def second_press():
            try:
                result["value"] = self.client.post(
                    "/settings",
                    {"company_name": "Second Press Co", "submit_token": TOKEN},
                )
            except BaseException as exc:  # noqa: BLE001
                result["error"] = exc

        press = threading.Thread(target=second_press)
        press.start()
        press.join(2)
        holder.commit()
        holder.close()
        press.join(60)
        self.assertFalse(press.is_alive(), "second press never finished")
        if "error" in result:
            raise result["error"]
        status, _headers, body = result["value"]
        self.assertTrue(status.startswith("409"), status)
        self.assertIn("Already submitted", body)
        conn = sqlite3.connect(self.db)
        try:
            rows = conn.execute(
                "SELECT COUNT(*) FROM used_submissions WHERE token=?",
                (TOKEN,),
            ).fetchone()[0]
            company = conn.execute(
                "SELECT value FROM settings WHERE key='company_name'"
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(rows, 1)
        self.assertTrue(company is None or company[0] != "Second Press Co")


if __name__ == "__main__":
    unittest.main()
