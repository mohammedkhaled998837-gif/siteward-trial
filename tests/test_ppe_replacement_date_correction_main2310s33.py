"""Correcting a replacement PPE issued date moves the pair.

Hand calculation, today pinned 2027-01-11: Mona2310S33 hired
2026-12-01. PPE-2310S33A hard hat issued 2026-12-12, interval
30 days, replacement due 2027-01-11. Replaced by PPE-2310S33B
issued typed 2027-01-10, interval 30, due 2027-02-09; A stands
replaced on 2027-01-10 and B is the one live issue. Correcting
B's issued date to 2027-01-06 moves its due date to 2027-02-05
and A's replaced date to 2027-01-06 with it. Correcting B to
2026-12-11, one day before A was issued, is refused naming A,
and both records stand at 2027-01-06.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeReplacementDateCorrectionMain2310s33Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/ppe")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,hire_date) "
            "VALUES('W2310S33','Mona2310S33','2026-12-01')"
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/ppe",
            {
                "issue_id": "PPE-2310S33A",
                "employee_id": "W2310S33",
                "item": "Hard hat",
                "specification": "size L",
                "issued_date": "2026-12-12",
                "issued_by": "Store2310S33",
                "replacement_interval_days": "30",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.pk_a = int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-2310S33A'")[0][0]
        )
        status, _h, body = self.c.post(
            f"/ppe/{self.pk_a}",
            {
                "form": "replace",
                "new_issue_id": "PPE-2310S33B",
                "specification": "size L",
                "issued_date": "2027-01-10",
                "issued_by": "Store2310S33",
                "replacement_interval_days": "30",
                "reason": "cracked2310S33",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.pk_b = int(
            self.sql("SELECT id FROM ppe_issues WHERE issue_id='PPE-2310S33B'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def pair(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT (SELECT replaced_date FROM ppe_issues "
            f"WHERE id={self.pk_a}), (SELECT issued_date FROM "
            f"ppe_issues WHERE id={self.pk_b})"
        )[0]

    def correct_b(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "item": "Hard hat",
            "specification": "size L",
            "issued_date": "2027-01-06",
            "issued_by": "Store2310S33",
            "replacement_interval_days": "30",
            "reason": "replacement typed four days late",
            "actor": "Store2310S33",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/ppe/{self.pk_b}", fields)
        return status, str(body)

    def test_replacement_date_correction_moves_pair(self) -> None:
        self.assertEqual(self.pair(), ("2027-01-10", "2027-01-10"))

        status, body = self.correct_b()
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.pair(), ("2027-01-06", "2027-01-06"))
        _s, _h, page_b = self.c.request("GET", f"/ppe/{self.pk_b}")
        self.assertIn("2027-02-05", str(page_b))
        _s, _h, page_a = self.c.request("GET", f"/ppe/{self.pk_a}")
        self.assertIn("2027-01-06", str(page_a))
        self.assertNotIn("on 2027-01-10", str(page_a))

        status, body = self.correct_b(issued_date="2026-12-11")
        self.assertIn("PPE-2310S33A", body)
        self.assertIn("2026-12-12", body)
        self.assertEqual(self.pair(), ("2027-01-06", "2027-01-06"))

        status, body = self.correct_b(issued_by="Stores2310S33")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.pair(), ("2027-01-06", "2027-01-06"))


if __name__ == "__main__":
    unittest.main()
