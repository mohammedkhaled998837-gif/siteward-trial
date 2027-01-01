"""A mistyped PPE issued date is correctable on its screen.

Hand calculation first (today 2027-01-11):
- PPE-2021S4 hard hat issued typed 2027-01-09 (really
  2027-01-04), interval 7 days as entered -> due 2027-01-16,
  live 1, overdue 0.
- Correct issued_date 2027-01-09 -> 2027-01-04, interval still
  7 -> due 2027-01-11, due today, not overdue; old -> new
  named on the detail page; live still 1.
- Blank, future (2027-01-12), invalid (2027-02-30) and an
  identical correction are refused by name, nothing stored.
- Absent issued_date keeps the recorded date: interval 7 -> 14
  alone stands -> due 2027-01-18.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeIssuedDateCorrectionMain2021Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/ppe")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name) VALUES(?,?)",
            ("W2021S4", "Ana2021S4"),
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "issued_date": "2027-01-04",
            "replacement_interval_days": "7",
            "reason": "Store log shows the real issue day",
            "actor": "Store2021S4",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/ppe/{self.pk}", fields)
        return status, str(body)

    def test_mistyped_issued_date_correctable(self) -> None:
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-2021S4",
                "employee_id": "W2021S4",
                "item": "Hard hat",
                "specification": "Type I, size M",
                "issued_date": "2027-01-09",
                "issued_by": "Store2021S4",
                "replacement_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-2021S4'")[0][0]
        )
        body = self.get_ok("/ppe")
        self.assertIn("Live issues: 1", body)
        self.assertIn("overdue replacements: 0", body)
        self.assertIn("2027-01-16", body)

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        detail = self.get_ok(f"/ppe/{self.pk}")
        self.assertIn("Issued: 2027-01-04", detail)
        self.assertIn("replacement due 2027-01-11", detail)
        self.assertNotIn("overdue by", detail)
        self.assertIn("2027-01-09 -&gt; 2027-01-04", detail)
        self.assertIn("Live issues: 1", self.get_ok("/ppe"))

        for over, needle in (
            ({"issued_date": ""}, "issued_date is empty"),
            ({"issued_date": "2027-01-12"}, "2027-01-12"),
            ({"issued_date": "2027-02-30"}, "not a valid"),
            ({}, "nothing"),
        ):
            _status, resp = self.correct(**over)
            self.assertIn(needle, resp, over)
            self.assertEqual(
                self.sql("SELECT issued_date FROM ppe_issues WHERE id=?", (self.pk,)),
                [("2027-01-04",)],
            )

        # Absent issued_date keeps the recorded date.
        status, _h, _body = self.c.post(
            f"/ppe/{self.pk}",
            {
                "form": "correct",
                "replacement_interval_days": "14",
                "reason": "Maker guidance for this model",
                "actor": "Store2021S4",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        detail = self.get_ok(f"/ppe/{self.pk}")
        self.assertIn("Issued: 2027-01-04", detail)
        self.assertIn("replacement due 2027-01-18", detail)
        self.assertIn("7 -&gt; 14", detail)


if __name__ == "__main__":
    unittest.main()
