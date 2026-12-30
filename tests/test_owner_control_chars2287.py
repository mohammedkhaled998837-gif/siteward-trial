"""Owner report control characters refused by name.

Hand calc: issuer NUL + narrative BEL + reason ESC in one issue
refused all at once naming field and U+ code, issued rows 0.
Clean Arabic issuer with tab + two-line narrative issues (303),
rows 1, both narrative lines frozen. Correction reason DEL
refused, rows still 1. Withdraw reason VT refused, withdrawn 0.
Clean two-line withdraw reason withdraws, stored whole.
"""

import json
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class OwnerControlCharTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Owner Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Riverside Tower", opened_date="2027-01-01")
        self.c.post("/sites", fields)
        self.site = self.sql("SELECT id FROM sites")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple = ()) -> list:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def issue(self, **over: str) -> tuple:
        fields = {
            "month": "2027-04",
            "site": str(self.site),
            "issuer": "Layla Mansour",
            "cutoff": "2027-05-03",
            "narrative_choice": "text",
            "narrative": "April narrative.",
            "names_choice": "no",
            "reason": "",
        }
        fields.update(over)
        return self.c.post("/reports/owner/issue", fields)

    def rows(self) -> int:
        return self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='owner'")[0][0]

    def test_poisoned_issue_refused_all_at_once_nothing_frozen(self) -> None:
        _s, _h, body = self.issue(
            issuer="Layla\x00Mansour",
            narrative="April\x07narrative.",
            reason="fix\x1bfigures",
        )
        for text in ("issuer", "U+0000", "narrative", "U+0007", "reason", "U+001B"):
            self.assertIn(text, body)
        self.assertEqual(self.rows(), 0)
        # A newline in the issuer name is not long text: refused.
        _s, _h, body = self.issue(issuer="Layla\nMansour")
        self.assertIn("U+000A", body)
        self.assertEqual(self.rows(), 0)

    def test_clean_issue_correction_and_withdraw_record_whole(self) -> None:
        status, headers, _b = self.issue(
            issuer="ليلى\tمنصور",
            narrative="سطر أول.\nSecond line.",
        )
        self.assertTrue(status.startswith("303"), status)
        rid = int(headers["Location"].rsplit("/", 1)[1])
        payload = self.sql("SELECT payload FROM issued_reports WHERE id=?", (rid,))[0][
            0
        ]
        self.assertEqual(json.loads(payload)["narrative"], "سطر أول.\nSecond line.")
        # Correction reason with DEL refused, still one version.
        _s, _h, body = self.issue(reason="fix\x7ffigures")
        self.assertIn("reason", body)
        self.assertIn("U+007F", body)
        self.assertEqual(self.rows(), 1)
        # Withdraw reason with VT refused, nothing saved.
        _s, _h, body = self.c.post(
            f"/reports/owner/issued/{rid}/withdraw", {"reason": "wrong\x0bmonth"}
        )
        self.assertIn("reason", body)
        self.assertIn("U+000B", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM issued_reports WHERE id=?", (rid,)),
            [(0,)],
        )
        # Clean two-line reason withdraws and is stored whole.
        status, _h, _b = self.c.post(
            f"/reports/owner/issued/{rid}/withdraw",
            {"reason": "Wrong month.\nReissued separately."},
        )
        self.assertTrue(status.startswith("303"), status)
        withdrawn, stored = self.sql(
            "SELECT withdrawn,withdraw_reason FROM issued_reports WHERE id=?",
            (rid,),
        )[0]
        self.assertEqual(withdrawn, 1)
        self.assertEqual(stored, "Wrong month.\nReissued separately.")
