"""PPE withdraw and restore stay in correction history (wd8100).

Hand expectation, written before running. Today 2027-01-11.
PPE-8100 gloves for Ana8100, issued 2026-12-14, interval 30
days, replacement due 2027-01-13, live, not overdue. Withdrawn
with reason "entered twice8100" by Lead8100 on 2027-01-11,
then restored with reason "only copy8100". After restore the
status is live and due 2027-01-13 stands, and the issue page
and CSV correction_note name both the withdrawal and the
restore, so it never reads as never withdrawn.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeWithdrawHistoryWd8100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha8100",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W8100-1','Ana8100',1)"
        )
        conn.commit()
        conn.close()
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-8100",
                "employee_id": "W8100-1",
                "item": "Gloves8100",
                "specification": "Cut-resistant, size L",
                "issued_date": "2026-12-14",
                "issued_by": "Dana8100",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def event(self, form: str, reason: str) -> None:
        self.post_ok(
            "/ppe/1",
            {
                "form": form,
                "reason": reason,
                "actor": "Lead8100",
                "event_date": "2027-01-11",
            },
        )

    def csv_row(self) -> dict[str, str]:
        status, _h, body = self.c.request("GET", "/ppe.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(str(body))))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_withdraw_restore_history_kept(self) -> None:
        self.event("withdraw", "entered twice8100")
        row = self.csv_row()
        self.assertEqual(row["status"], "withdrawn")
        self.assertEqual(row["replacement_due"], "2027-01-13")

        self.event("restore", "only copy8100")
        status, _h, body = self.c.request("GET", "/ppe/1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("entered twice8100", str(body))
        self.assertIn("only copy8100", str(body))
        self.assertIn("replacement due 2027-01-13", str(body))

        row = self.csv_row()
        self.assertEqual(row["status"], "live")
        self.assertEqual(row["replacement_due"], "2027-01-13")
        self.assertIn("entered twice8100", row["correction_note"])
        self.assertIn("only copy8100", row["correction_note"])
        self.assertIn("Lead8100", row["correction_note"])


if __name__ == "__main__":
    unittest.main()
