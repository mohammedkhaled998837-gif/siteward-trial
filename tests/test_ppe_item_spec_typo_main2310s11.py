"""Mistyped PPE item/specification is correctable on its screen.

Hand calculation, today pinned 2027-01-11: Mona2311 hired
2027-01-05. PPE-2311A "Hard hta" spec "size S" issued 2027-01-06
interval 30, due 2027-02-05. PPE-2311B "Gloves" issued 2027-01-06
interval 30, due 2027-02-05. Live 2, overdue 0. Correcting the
first item to "Gloves" is refused naming PPE-2311B; blank item
refused; correcting to "Hard hat"/"size L" stands with due and
counts unchanged and old -> new in the note and CSV; repeating
the same values is refused as nothing would change.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeItemSpecTypoMain2310s11Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/ppe")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,hire_date) "
            "VALUES('W2311','Mona2311','2027-01-05')"
        )
        conn.commit()
        conn.close()
        for issue_id, item, spec in (
            ("PPE-2311A", "Hard hta", "size S"),
            ("PPE-2311B", "Gloves", "size M"),
        ):
            status, _h, body = self.c.post(
                "/ppe",
                {
                    "issue_id": issue_id,
                    "employee_id": "W2311",
                    "item": item,
                    "specification": spec,
                    "issued_date": "2027-01-06",
                    "issued_by": "Store2311",
                    "replacement_interval_days": "30",
                    "notes": "",
                },
            )
            self.assertTrue(status.startswith("303"), (status, body))
        self.pk = self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-2311A'")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "item": "Hard hat",
            "specification": "size L",
            "issued_date": "2027-01-06",
            "replacement_interval_days": "30",
            "issued_by": "Store2311",
            "reason": "item and size typed wrong",
            "actor": "Store2311",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/ppe/{self.pk}", fields)
        return status, str(body)

    def test_item_and_spec_typo_corrected(self) -> None:
        _s, _h, page = self.c.request("GET", f"/ppe/{self.pk}")
        self.assertIn("name='item'", str(page))
        self.assertIn("name='specification'", str(page))

        _status, body = self.correct(item="Gloves")
        self.assertIn("PPE-2311B", body)
        self.assertEqual(
            self.sql(f"SELECT item,specification FROM ppe_issues WHERE id={self.pk}"),
            [("Hard hta", "size S")],
        )

        _status, body = self.correct(item="")
        self.assertIn("item is empty", body)
        self.assertEqual(
            self.sql(f"SELECT item FROM ppe_issues WHERE id={self.pk}"),
            [("Hard hta",)],
        )

        status, body = self.correct()
        self.assertTrue(status.startswith("303"), (status, body))
        rows = self.sql(
            "SELECT item,specification,correction_note FROM ppe_issues "
            f"WHERE id={self.pk}"
        )
        self.assertEqual(rows[0][0], "Hard hat")
        self.assertEqual(rows[0][1], "size L")
        self.assertIn("Hard hta -> Hard hat", rows[0][2])
        self.assertIn("size S -> size L", rows[0][2])

        _s, _h, page = self.c.request("GET", "/ppe")
        self.assertIn("Live issues: 2", str(page))
        self.assertIn("overdue replacements: 0", str(page))
        self.assertIn("2027-02-05", str(page))

        _status, body = self.correct()
        self.assertIn("nothing would change", body)

        _s, _h, csv_body = self.c.request("GET", "/ppe.csv")
        self.assertIn("Hard hat", str(csv_body))
        self.assertIn("size L", str(csv_body))
        self.assertIn("Hard hta -> Hard hat", str(csv_body))


if __name__ == "__main__":
    unittest.main()
