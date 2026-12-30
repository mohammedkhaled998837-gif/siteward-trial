"""Company end/reopen reason control characters refused by name.

Hand calc: one clean subcontractor records (companies 1, open).
End reasons with NUL and with internal VT are each refused naming
End reason and the U+ code; the company stays open and no audit
row is added. A clean Arabic two-line end reason with a tab ends
the engagement and is stored whole. A reopen reason with BEL is
refused naming Reopen reason U+0007; the company stays ended with
its first reason. A clean two-line reopen reason reopens it.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyEndReopenControlCharTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        status, _h, _body = self.c.post(
            "/companies",
            {
                "name": "SteelFix2312",
                "kind": "subcontractor",
                "contact": "Sam",
                "scope": "steel erection",
            },
        )
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def state(self) -> tuple[str, str, int]:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT ended_date, ended_reason FROM companies WHERE id=1"
        ).fetchone()
        audits = conn.execute(
            "SELECT COUNT(*) FROM audit_log WHERE entity='company'"
        ).fetchone()[0]
        conn.close()
        return str(row[0]), str(row[1]), int(audits)

    def test_end_reason_control_characters_refused(self) -> None:
        before = self.state()
        self.assertEqual(before[:2], ("", ""))
        for reason, code in (
            ("scope\x00complete", "U+0000"),
            ("scope\x0bcomplete", "U+000B"),
        ):
            status, _h, body = self.c.post(
                "/companies/1/end",
                {"ended_date": "2027-03-01", "reason": reason},
            )
            self.assertTrue(status.startswith("200"), status)
            self.assertIn("End reason", body)
            self.assertIn(code, body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.state(), before)

    def test_clean_end_and_reopen_guard_holds(self) -> None:
        reason = "اكتمل النطاق\tبالكامل\nsecond line"
        status, _h, _body = self.c.post(
            "/companies/1/end",
            {"ended_date": "2027-03-01", "reason": reason},
        )
        self.assertTrue(status.startswith("303"), status)
        ended_date, ended_reason, audits = self.state()
        self.assertEqual(ended_date, "2027-03-01")
        self.assertEqual(ended_reason, reason)

        status, _h, body = self.c.post(
            "/companies/1/reopen", {"reason": "back\x07again"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Reopen reason", body)
        self.assertIn("U+0007", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.state(), (ended_date, ended_reason, audits))

        status, _h, _body = self.c.post(
            "/companies/1/reopen", {"reason": "new scope\nsecond line"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.state()[:2], ("", ""))


if __name__ == "__main__":
    unittest.main()
