"""Issued-report reasons refuse control characters by name.

Re-issuing a frozen period report or withdrawing an issued
version with a reason containing a control character (NUL, BEL,
ESC, DEL, VT, ...) is refused naming the field and the U+ code,
with nothing saved: no new version is frozen and the issued
version stays unwithdrawn. Tab is whitespace and allowed, CR/LF
stay allowed in the reason, and clean Arabic records whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IssuedReportControlCharTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2036, 6, 1)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2326",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mona2326",
                "safety_manager_since": "2036-01-01",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def issue_jan(self, reason=""):
        return self.c.post(
            "/reports/issue",
            {"start": "2036-01-01", "end": "2036-01-31", "reason": reason},
        )

    def versions(self):
        return self.sql("SELECT COUNT(*) FROM issued_reports")[0][0]

    def test_reissue_and_withdraw_reasons_refuse_control_chars(self):
        status, _h, _b = self.issue_jan()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.versions(), 1)

        # NUL inside the reissue reason: refused by name, no v2.
        status, _h, body = self.issue_jan("fix\x00figures")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("Reason", body)
        self.assertIn("U+0000", body)
        self.assertEqual(self.versions(), 1)

        # Trailing VT must not be stripped away before the guard.
        status, _h, body = self.issue_jan("fix figures\x0b")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("U+000B", body)
        self.assertEqual(self.versions(), 1)

        # Clean Arabic two-line reason with a tab records whole.
        reason = "تصحيح الأرقام\tبعد المراجعة\nالسطر الثاني"
        status, _h, _b = self.issue_jan(reason)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.versions(), 2)
        self.assertEqual(
            self.sql("SELECT reason FROM issued_reports WHERE version=2"),
            [(reason,)],
        )
        v2 = self.sql("SELECT id FROM issued_reports WHERE version=2")[0][0]

        # BEL inside the withdraw reason: refused, still issued.
        status, _h, body = self.c.post(
            f"/reports/issued/{v2}/withdraw", {"reason": "wrong\x07figures"}
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("Withdraw reason", body)
        self.assertIn("U+0007", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM issued_reports WHERE id=?", (v2,)),
            [(0,)],
        )

        # Trailing FF likewise.
        status, _h, body = self.c.post(
            f"/reports/issued/{v2}/withdraw", {"reason": "wrong figures\x0c"}
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("U+000C", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM issued_reports WHERE id=?", (v2,)),
            [(0,)],
        )

        # Clean two-line withdraw reason records whole.
        withdraw_reason = "أرقام خاطئة\nتُستبدل بنسخة جديدة"
        status, _h, _b = self.c.post(
            f"/reports/issued/{v2}/withdraw", {"reason": withdraw_reason}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn, withdraw_reason FROM issued_reports WHERE id=?",
                (v2,),
            ),
            [(1, withdraw_reason)],
        )


if __name__ == "__main__":
    unittest.main()
