"""Withdrawn scaffold inspection restored before erected date: refused.

Hand calculation first (today 2027-01-11): Alpha2310S22 opened
2026-12-01; SC-2310S22 erected typed 2027-01-04, interval 7 days;
pass inspection 2027-01-06 -> standing 1, withdrawn 0, next due
2027-01-13. Withdraw it -> standing 0, withdrawn 1, due falls back
to erected + 7 = 2027-01-11. Correct erected 2027-01-04 ->
2027-01-08 stands (no standing inspection blocks), due
2027-01-15. Restoring the 2027-01-06 inspection must be refused
naming both dates; counts stay (0, 1), due stays 2027-01-15.
Control: correct erected back to 2027-01-04, restore stands:
counts (1, 0), next due 2027-01-13.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldInspectionRestoreBeforeErectedMain2310s22Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S22",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-2310S22",
                "site_id": "1",
                "location": "North deck2310S22",
                "description": "Tube and coupler2310S22",
                "erected_date": "2027-01-04",
                "competent_person": "Mona2310S22",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM scaffolds")[0][0])
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-06",
                "competent_person": "Mona2310S22",
                "result": "pass",
                "findings": "Complete2310S22",
            },
        )
        self.insp = int(self.sql("SELECT id FROM scaffold_inspections")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def counts(self) -> tuple[int, int]:
        standing = int(
            self.sql("SELECT COUNT(*) FROM scaffold_inspections WHERE withdrawn=0")[0][
                0
            ]
        )
        gone = int(
            self.sql("SELECT COUNT(*) FROM scaffold_inspections WHERE withdrawn=1")[0][
                0
            ]
        )
        return standing, gone

    def detail(self) -> str:
        status, _h, body = self.c.request("GET", f"/scaffolds/{self.pk}")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        return str(body)

    def correct_erected(self, value: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/scaffolds/{self.pk}",
            {
                "form": "correct_erected",
                "erected_date": value,
                "reason": "erected date on the tag card2310S22",
                "actor": "Lead2310S22",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def restore(self) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/scaffolds/{self.pk}",
            {
                "form": "restore_inspection",
                "inspection_id": str(self.insp),
                "reason": "sheet confirmed2310S22",
                "actor": "Omar2310S22",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def test_restore_before_corrected_erected_refused(self) -> None:
        self.assertEqual(self.counts(), (1, 0))
        self.assertIn("next inspection due 2027-01-13", self.detail())
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(self.insp),
                "reason": "duplicate sheet2310S22",
                "actor": "Mona2310S22",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.counts(), (0, 1))
        self.assertIn("next inspection due 2027-01-11", self.detail())

        status, body = self.correct_erected("2027-01-08")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertIn("next inspection due 2027-01-15", self.detail())

        status, body = self.restore()
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("2027-01-06", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(), (0, 1))
        self.assertIn("next inspection due 2027-01-15", self.detail())

        status, body = self.correct_erected("2027-01-04")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.restore()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 0))
        self.assertIn("next inspection due 2027-01-13", self.detail())


if __name__ == "__main__":
    unittest.main()
