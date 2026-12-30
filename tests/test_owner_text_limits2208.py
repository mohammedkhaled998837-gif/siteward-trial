"""Owner report issue/withdraw text limits.

Hand calc: issuer 301 + narrative 10001 + reason 10001 refused all
at once naming lengths/limits, issued rows 0. Issuer 300 +
narrative 10000 issues (303), stored lengths 300/10000. Correction
reason 10001 refused, rows still 1; reason 10000 makes version 2.
Withdraw reason 10001 refused, withdrawn still 0; reason 10000
withdraws with stored length 10000.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class OwnerTextLimitTests(unittest.TestCase):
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

    def test_over_limit_issue_refused_all_at_once_nothing_frozen(self) -> None:
        _s, _h, body = self.issue(
            issuer="I" * 301, narrative="N" * 10001, reason="R" * 10001
        )
        for text in ("issuer", "301", "300", "narrative", "10001", "10000", "reason"):
            self.assertIn(text, body.lower())
        self.assertEqual(self.rows(), 0)

    def test_at_limit_issue_correction_and_withdraw_record_whole(self) -> None:
        status, headers, _b = self.issue(issuer="I" * 300, narrative="N" * 10000)
        self.assertTrue(status.startswith("303"), status)
        rid = int(headers["Location"].rsplit("/", 1)[1])
        issued_by, payload = self.sql(
            "SELECT issued_by,payload FROM issued_reports WHERE id=?", (rid,)
        )[0]
        self.assertEqual(len(issued_by), 300)
        self.assertIn("N" * 10000, payload)
        # Correction reason over the limit refused, still one version.
        _s, _h, body = self.issue(reason="R" * 10001)
        self.assertIn("10001", body)
        self.assertEqual(self.rows(), 1)
        # At the limit it makes version 2 with the reason whole.
        status, headers, _b = self.issue(reason="R" * 10000)
        self.assertTrue(status.startswith("303"), status)
        rid2 = int(headers["Location"].rsplit("/", 1)[1])
        version, reason = self.sql(
            "SELECT version,reason FROM issued_reports WHERE id=?", (rid2,)
        )[0]
        self.assertEqual((version, len(reason)), (2, 10000))
        # Withdraw reason over the limit refused, nothing saved.
        _s, _h, body = self.c.post(
            f"/reports/owner/issued/{rid2}/withdraw", {"reason": "W" * 10001}
        )
        self.assertIn("10001", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM issued_reports WHERE id=?", (rid2,)),
            [(0,)],
        )
        # At the limit it withdraws with the reason whole.
        self.c.post(f"/reports/owner/issued/{rid2}/withdraw", {"reason": "W" * 10000})
        withdrawn, stored = self.sql(
            "SELECT withdrawn,withdraw_reason FROM issued_reports WHERE id=?",
            (rid2,),
        )[0]
        self.assertEqual((withdrawn, len(stored)), (1, 10000))
