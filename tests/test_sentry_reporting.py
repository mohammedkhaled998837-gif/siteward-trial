"""Sentry reporting is off by default and, when the owner sets
SENTRY_DSN, sends only the sanitized error text: no locals, no
form data, and never an injured person's name."""

import os
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest import mock

from siteward import error_reporting, store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FakeSentry(types.ModuleType):
    def __init__(self):
        super().__init__("sentry_sdk")
        self.init_kwargs = None
        self.captured = []

    def init(self, **kwargs):
        self.init_kwargs = kwargs

    def capture_message(self, text, level=None):
        self.captured.append((text, level))


class SentryReportingTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.log = self.db + ".error.log"
        store.connect(self.db).close()
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('QuaySentry')")
        site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO incidents(case_number,employee_name,site_id,"
            "incident_date,description,case_type,decided,recordable,"
            "outcome) VALUES('2027-02','Injured PersonSentry',?,"
            "'2027-01-10','case','injury',1,1,'J')",
            (site,),
        )
        conn.commit()
        conn.close()
        self.fake = FakeSentry()
        error_reporting._initialized = False

    def tearDown(self):
        error_reporting._initialized = False
        os.unlink(self.db)
        if os.path.exists(self.log):
            os.unlink(self.log)

    def _boom(self):
        app = SitewardApp(self.db)

        def boom(conn, method, path, q, f, files):
            raise RuntimeError("failed saving Injured PersonSentry record")

        app.route = boom
        status, _h, _body = Client(app).request("GET", "/reports?start=2027-01-01")
        self.assertIn("500", status)

    def test_off_without_dsn_sends_nothing(self):
        with (
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch.dict(sys.modules, {"sentry_sdk": self.fake}),
        ):
            self._boom()
        self.assertIsNone(self.fake.init_kwargs)
        self.assertEqual(self.fake.captured, [])

    def test_injured_name_never_leaves(self):
        env = {"SENTRY_DSN": "https://public@example.invalid/1"}
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.dict(sys.modules, {"sentry_sdk": self.fake}),
        ):
            self._boom()
        kwargs = self.fake.init_kwargs
        self.assertIsNotNone(kwargs)
        self.assertFalse(kwargs["send_default_pii"])
        self.assertFalse(kwargs["include_local_variables"])
        self.assertEqual(kwargs["max_request_body_size"], "never")
        self.assertEqual(len(self.fake.captured), 1)
        text, level = self.fake.captured[0]
        self.assertEqual(level, "error")
        self.assertIn("RuntimeError", text)
        self.assertIn("[name redacted]", text)
        self.assertNotIn("Injured PersonSentry", text)
        self.assertNotIn("start=2027-01-01", text)
        # before_send strips anything beyond the sanitized message.
        event = {
            "event_id": "abc",
            "timestamp": 1,
            "level": "error",
            "message": {"formatted": text},
            "request": {"data": {"note": "SecretNote"}},
            "extra": {"locals": {"name": "Injured PersonSentry"}},
            "user": {"name": "Injured PersonSentry"},
        }
        sent = kwargs["before_send"](event, {})
        self.assertNotIn("Injured PersonSentry", repr(sent))
        self.assertNotIn("SecretNote", repr(sent))
        self.assertNotIn("request", sent)
        self.assertNotIn("extra", sent)


if __name__ == "__main__":
    unittest.main()
