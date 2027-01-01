"""PPE correction history named in CSV export.

Hand expectation, written before running. Today 2027-01-11.
PPE-2532 gloves for Ana2532, issued 2026-12-14, entered interval
30 days, so replacement due 2027-01-13, live, not overdue.
Issuer recorded "Danna2532"; the store log says "Dana2532".
Correcting only the spelling with a written reason keeps due
2027-01-13 and the live status, names the old spelling and
reason on the issue page and in the CSV correction_note column.
A second correction (interval 30 -> 45, due 2027-01-28) keeps
the first correction named. No reason is refused by name and
stores nothing.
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


class PpeHistoryWd2532Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2532",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id) "
            "VALUES('W2532-1','Ana2532',1)"
        )
        conn.commit()
        conn.close()
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-2532",
                "employee_id": "W2532-1",
                "item": "Gloves2532",
                "specification": "Cut-resistant, size L",
                "issued_date": "2026-12-14",
                "issued_by": "Danna2532",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def correct(self, **over):
        fields = {
            "form": "correct",
            "replacement_interval_days": "30",
            "issued_by": "Dana2532",
            "reason": "spelling on the store log2532",
            "actor": "Lead2532",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.c.post("/ppe/1", fields)

    def csv_row(self):
        status, _h, body = self.c.request("GET", "/ppe.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_correction_history_named_in_csv(self):
        status, _h, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)

        status, _h, body = self.c.request("GET", "/ppe/1")
        self.assertIn("Danna2532", body)
        self.assertIn("store log2532", body)
        self.assertIn("replacement due 2027-01-13", body)

        row = self.csv_row()
        self.assertEqual(row["issued_by"], "Dana2532")
        self.assertEqual(row["replacement_due"], "2027-01-13")
        self.assertEqual(row["status"], "live")
        self.assertIn("Danna2532", row["correction_note"])
        self.assertIn("store log2532", row["correction_note"])

        # Second correction keeps the first named; due moves by hand:
        # 2026-12-14 + 45 days = 2027-01-28.
        status, _h, _body = self.correct(
            replacement_interval_days="45",
            reason="interval2532 from the glove maker sheet",
        )
        self.assertTrue(status.startswith("303"), status)
        row = self.csv_row()
        self.assertEqual(row["replacement_due"], "2027-01-28")
        self.assertIn("Danna2532", row["correction_note"])
        self.assertIn("interval2532", row["correction_note"])

        # No reason refused by name, nothing stored.
        status, _h, body = self.correct(replacement_interval_days="60", reason="")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("reason", body)
        row = self.csv_row()
        self.assertEqual(row["replacement_due"], "2027-01-28")


if __name__ == "__main__":
    unittest.main()
