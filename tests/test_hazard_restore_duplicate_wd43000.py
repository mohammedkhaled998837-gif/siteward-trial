"""Restoring a hazard report identical to a live one is refused.

Hand calculation first: today 2027-01-11, site opened 2026-01-01.
HZ-43000 hazard reported 2027-01-08 by Mona43000 at Bay 43000,
"Guard rail missing43000", immediate action "Area taped43000":
live 1, open 1. Withdraw it: live 0, withdrawn 1. Re-record the
identical content as HZ-43000C (a withdrawn report does not
block): live 1. Restoring HZ-43000 must be refused naming
HZ-43000C, live stays 1 and withdrawn stays 1. A different report
HZ-43000E stands: live 2; correcting it into the identical
content is refused naming HZ-43000C. Withdraw HZ-43000C and
restoring HZ-43000 stands: live 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FIELDS = {
    "kind": "hazard",
    "site_id": "1",
    "reported_date": "2027-01-08",
    "reporter": "Mona43000",
    "location": "Bay 43000",
    "description": "Guard rail missing43000",
    "immediate_action": "Area taped43000",
}


class HazardRestoreDuplicateWd43000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name, opened_date) VALUES('North Yard', '2026-01-01')"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def create(self, report_id: str, **overrides: str) -> tuple[str, object, str]:
        return self.c.post("/hazards", {"report_id": report_id, **FIELDS, **overrides})

    def pk(self, report_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM hazard_reports WHERE report_id='{report_id}'")[0][
                0
            ]
        )

    def counts(self) -> tuple[int, int]:
        live = self.sql("SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=0")[0][0]
        withdrawn = self.sql("SELECT COUNT(*) FROM hazard_reports WHERE withdrawn=1")[
            0
        ][0]
        return int(live), int(withdrawn)

    def test_restore_identical_live_report_refused_counts_stand(self) -> None:
        status, _h, body = self.create("HZ-43000")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 0))

        status, _h, _b = self.c.post(
            f"/hazards/{self.pk('HZ-43000')}/withdraw",
            {"reason": "entered twice43000"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (0, 1))

        status, _h, body = self.create("HZ-43000C")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 1))

        status, _h, body = self.c.post(f"/hazards/{self.pk('HZ-43000')}/restore", {})
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("HZ-43000C", body)
        self.assertEqual(self.counts(), (1, 1))

        status, _h, body = self.create(
            "HZ-43000E", description="Guard rail missing at stair43000"
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (2, 1))

        status, _h, body = self.c.post(
            f"/hazards/{self.pk('HZ-43000E')}/edit",
            {**FIELDS, "reason": "same words43000"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("HZ-43000C", body)
        self.assertEqual(self.counts(), (2, 1))

        status, _h, _b = self.c.post(
            f"/hazards/{self.pk('HZ-43000C')}/withdraw",
            {"reason": "duplicate copy43000"},
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.c.post(f"/hazards/{self.pk('HZ-43000')}/restore", {})
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (2, 1))
