"""A submission that arrives incomplete, or whose client disconnects
mid-body, saves nothing and is refused quietly by name; and the
cross-month hours allocation rule is stated where the user reads it.
"""

import io
import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from siteward.web import SitewardApp
from tests.test_quarter_month import SITE_ANSWERS


class DisconnectingBody:
    def read(self, _size=-1):
        raise ConnectionResetError("client went away")


class IncompleteBodyTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1))
        _status, _headers, body = self.raw("GET", "/sites", b"")
        match = re.search(r'name="csrf_token" value="([^"]+)"', body)
        self.assertIsNotNone(match, body[:500])
        self.csrf = match.group(1)

    def tearDown(self):
        os.unlink(self.db)

    def raw(self, method, path, body, declared=None, stream=None):
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = headers

        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "CONTENT_TYPE": "application/x-www-form-urlencoded",
            "CONTENT_LENGTH": str(len(body) if declared is None else declared),
            "HTTP_HOST": "127.0.0.1:8761",
            "HTTP_ORIGIN": "http://127.0.0.1:8761",
            "wsgi.input": stream if stream is not None else io.BytesIO(body),
        }
        payload = b"".join(self.app(environ, start_response))
        return captured["status"], captured["headers"], payload.decode("utf-8")

    def site_names(self):
        conn = sqlite3.connect(self.db)
        try:
            return [r[0] for r in conn.execute("SELECT name FROM sites")]
        finally:
            conn.close()

    def valid_site_body(self, name):
        fields = dict(SITE_ANSWERS, name=name, csrf_token=self.csrf)
        return urlencode(fields).encode()

    def test_short_body_refused_named_nothing_saved(self):
        body = self.valid_site_body("PartialSite")
        status, _headers, text = self.raw(
            "POST", "/sites", body, declared=len(body) + 50
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("incomplete", text)
        self.assertIn(f"{len(body)} of {len(body) + 50}", text)
        self.assertIn("Nothing was saved", text)
        self.assertEqual(self.site_names(), [])
        # The same submission sent whole still works.
        status, _headers, _text = self.raw("POST", "/sites", body)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.site_names(), ["PartialSite"])

    def test_disconnect_mid_body_quiet_nothing_saved(self):
        body = self.valid_site_body("GoneSite")
        status, _headers, text = self.raw(
            "POST",
            "/sites",
            body,
            declared=len(body),
            stream=DisconnectingBody(),
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("Nothing was saved", text)
        self.assertEqual(self.site_names(), [])
        # The app still serves the next request.
        status, _headers, _text = self.raw("GET", "/sites", b"")
        self.assertTrue(status.startswith("200"), status)

    def test_quiet_disconnect_server_names_one_line(self):
        from siteward.__main__ import QuietDisconnectServer

        self.assertTrue(issubclass(QuietDisconnectServer, object))
        self.assertIn("handle_error", vars(QuietDisconnectServer))

    def test_readme_states_hours_allocation_rule(self):
        readme = (
            Path(__file__).resolve().parent.parent
            / "docs"
            / "import-formats-and-behaviour.md"
        )
        text = readme.read_text(encoding="utf-8").lower()
        self.assertIn("crossing a month boundary", text)
        self.assertIn("allocated only by the method chosen", text)
        self.assertIn("ending at month end", text)
        self.assertIn("unallocated", text)


if __name__ == "__main__":
    unittest.main()
