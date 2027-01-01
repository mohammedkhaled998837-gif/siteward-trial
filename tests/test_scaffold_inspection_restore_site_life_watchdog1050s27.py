"""Withdrawn scaffold inspection restored after site closure: refused.

Hand calculation first (today 2027-01-11): Alpha1050S27 opened
2026-12-01; scaffold SC-1050S27 erected 2027-01-04, interval 7
days; pass inspection 2027-01-09 by Mona1050S27 -> standing 1,
withdrawn 0, next due 2027-01-16. Withdraw it -> standing 0,
withdrawn 1, due falls back to erected + 7 = 2027-01-11. Close
Alpha1050S27 on 2027-01-08 stands (erected inside site life,
inspection withdrawn). Restoring the inspection must be refused
naming Alpha1050S27 and 2027-01-08; standing stays 0, withdrawn
stays 1. Control: reopen the site with a reason, restore stands:
standing 1, withdrawn 0, next due 2027-01-16.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldInspectionRestoreSiteLifeWatchdog1050s27Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S27",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-1050S27",
                "site_id": "1",
                "location": "North deck1050S27",
                "description": "Tube and coupler1050S27",
                "erected_date": "2027-01-04",
                "competent_person": "Mona1050S27",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM scaffolds WHERE tag_id='SC-1050S27'")[0][0]
        )
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-09",
                "competent_person": "Mona1050S27",
                "result": "pass",
                "findings": "Complete1050S27",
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

    def restore(self) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/scaffolds/{self.pk}",
            {
                "form": "restore_inspection",
                "inspection_id": str(self.insp),
                "reason": "sheet confirmed1050S27",
                "actor": "Omar1050S27",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_restore_after_site_closed_before_inspected_refused(self) -> None:
        self.assertEqual(self.counts(), (1, 0))
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(self.insp),
                "reason": "duplicate sheet1050S27",
                "actor": "Mona1050S27",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.counts(), (0, 1))
        self.post_ok(
            "/sites/1/close",
            {
                "closed_date": "2027-01-08",
                "closure_reason": "work finished1050S27",
            },
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1")[0][0],
            "2027-01-08",
        )
        status, body = self.restore()
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1050S27", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(), (0, 1))

        self.post_ok("/sites/1/reopen", {"reason": "closure date wrong1050S27"})
        status, body = self.restore()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 0))
        status, _h, detail = self.c.request("GET", f"/scaffolds/{self.pk}")
        self.assertTrue(status.startswith("200"), (status, detail[-400:]))
        self.assertIn("next inspection due 2027-01-16", detail)


if __name__ == "__main__":
    unittest.main()
