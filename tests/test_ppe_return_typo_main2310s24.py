"""Mistyped PPE return date/reason is correctable on its screen.

Hand calculation, today pinned 2027-01-11: PPE-2310S24 hard hat
issued 2026-12-12, interval 30 days as entered, replacement due
2027-01-11. Return typed 2027-01-10 reason "left site2310S24"
recorded by Store2310S24; really returned 2027-01-06, reason
"resigned2310S24". Status returned, live 0 either way. Identical,
blank, future and before-issued corrections are refused with the
return standing; correcting to 2027-01-06 stands with the original
recorder kept and old -> new in the note and CSV.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeReturnTypoMain2310s24Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/ppe")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,hire_date) "
            "VALUES('W2310S24','Mona2310S24','2026-12-01')"
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/ppe",
            {
                "issue_id": "PPE-2310S24",
                "employee_id": "W2310S24",
                "item": "Hard hat",
                "specification": "size L",
                "issued_date": "2026-12-12",
                "issued_by": "Store2310S24",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.pk = int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-2310S24'")[0][0]
        )
        status, _h, body = self.c.post(
            f"/ppe/{self.pk}",
            {
                "form": "return",
                "returned_date": "2027-01-10",
                "reason": "left site2310S24",
                "actor": "Store2310S24",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def standing(self) -> tuple[Any, ...]:
        return self.sql(
            f"SELECT returned_date,return_reason FROM ppe_issues WHERE id={self.pk}"
        )[0]

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_return",
            "returned_date": "2027-01-06",
            "return_reason": "resigned2310S24",
            "reason": "return typed four days late",
            "actor": "Store2310S24",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/ppe/{self.pk}", fields)
        return status, str(body)

    def test_return_typo_corrected(self) -> None:
        typed = ("2027-01-10", "left site2310S24 (recorded by Store2310S24)")
        self.assertEqual(self.standing(), typed)
        _s, _h, page = self.c.request("GET", f"/ppe/{self.pk}")
        self.assertIn("correct_return", str(page))
        self.assertIn("name='returned_date'", str(page))

        _status, body = self.correct(
            returned_date="2027-01-10", return_reason="left site2310S24"
        )
        self.assertIn("nothing would change", body)
        for over in (
            {"returned_date": ""},
            {"return_reason": ""},
            {"returned_date": "2027-01-12"},
            {"returned_date": "2026-12-11"},
            {"reason": ""},
        ):
            _status, body = self.correct(**over)
            self.assertEqual(self.standing(), typed, (over, body))

        status, body = self.correct()
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.standing(),
            ("2027-01-06", "resigned2310S24 (recorded by Store2310S24)"),
        )
        _s, _h, page = self.c.request("GET", f"/ppe/{self.pk}")
        self.assertIn("returned</b> on 2027-01-06", str(page))
        self.assertIn("returned_date 2027-01-10 -&gt; 2027-01-06", str(page))
        self.assertIn("left site2310S24 -&gt; resigned2310S24", str(page))
        _s, _h, listing = self.c.request("GET", "/ppe")
        self.assertIn("Live issues: 0", str(listing))
        _s, _h, raw = self.c.request("GET", "/ppe.csv")
        rows = list(csv.DictReader(io.StringIO(str(raw))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "returned")
        self.assertEqual(rows[0]["replacement_due"], "2027-01-11")
        self.assertIn(
            "returned_date 2027-01-10 -> 2027-01-06", rows[0]["correction_note"]
        )

        # Reason-only: absent returned_date keeps the recorded date.
        fields = {
            "form": "correct_return",
            "return_reason": "left the company2310S24",
            "reason": "reason worded wrong",
            "actor": "Store2310S24",
            "event_date": "2027-01-11",
        }
        status, _h, body = self.c.post(f"/ppe/{self.pk}", fields)
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.standing(),
            ("2027-01-06", "left the company2310S24 (recorded by Store2310S24)"),
        )

    def test_correct_return_on_live_issue_refused(self) -> None:
        status, _h, body = self.c.post(
            "/ppe",
            {
                "issue_id": "PPE-2310S24B",
                "employee_id": "W2310S24",
                "item": "Gloves",
                "specification": "size M",
                "issued_date": "2027-01-05",
                "issued_by": "Store2310S24",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        pk = int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-2310S24B'")[0][0]
        )
        status, _h, body = self.c.post(
            f"/ppe/{pk}",
            {
                "form": "correct_return",
                "returned_date": "2027-01-06",
                "return_reason": "resigned2310S24",
                "reason": "typed on the wrong issue",
                "actor": "Store2310S24",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("live", str(body))
        self.assertEqual(
            self.sql(f"SELECT returned_date FROM ppe_issues WHERE id={pk}"), [("",)]
        )
