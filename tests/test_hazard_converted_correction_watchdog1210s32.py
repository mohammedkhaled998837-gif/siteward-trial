"""A converted hazard report correction carries to its action.

Hand expectation first (today 2027-01-11, site opened 2026-12-01):
HZ-1210S32A hazard reported 2027-01-06, description "Guard rail
missing south1210S32", converted to an action due 2027-01-20 whose
description is the conversion copy "From hazard report
HZ-1210S32A: Guard rail missing south1210S32" (actions 1, open 1).
Correcting the description to north carries into that action
description; correcting the kind to near_miss carries into its
prefix. A deliberately rewritten action description (report B)
is untouched by a later report correction, and an unconverted
report (C) corrects alone. Actions stay 2 in total.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FORM_A = {
    "report_id": "HZ-1210S32A",
    "kind": "hazard",
    "site_id": "1",
    "reported_date": "2027-01-06",
    "reporter": "Mona1210S32",
    "location": "South stair 1210S32",
    "description": "Guard rail missing south1210S32",
    "immediate_action": "Area cordoned 1210S32",
}
FORM_B = dict(
    FORM_A,
    report_id="HZ-1210S32B",
    location="Walkway 1210S32",
    description="Cable across walkway1210S32",
)
FORM_C = dict(
    FORM_A,
    report_id="HZ-1210S32C",
    reported_date="2027-01-07",
    location="Bund 1210S32",
    description="Oil sheen1210S32",
)


class HazardConvertedCorrectionWatchdog1210S32Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 11)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1210S32",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        for form in (FORM_A, FORM_B, FORM_C):
            status, _h, body = self.c.post("/hazards", form)
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/hazards/1/convert",
            {
                "title": "Fit guard rail 1210S32",
                "owner": "Omar1210S32",
                "due_date": "2027-01-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/hazards/2/convert",
            {
                "title": "Reroute cable 1210S32",
                "owner": "Sara1210S32",
                "due_date": "2027-01-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        # Deliberately rewrite action B's description on its screen.
        status, _h, body = self.c.post(
            "/actions/2/edit",
            {
                "title": "Reroute cable 1210S32",
                "description": "Crew briefed1210S32; reroute at gate",
                "site_id": "1",
                "owner": "Sara1210S32",
                "due_date": "2027-01-20",
                "reason": "crew briefed",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_correction_carries_to_converted_action(self) -> None:
        self.assertEqual(
            self.sql(
                "SELECT title, description, owner, due_date, status "
                "FROM actions ORDER BY id"
            ),
            [
                (
                    "Fit guard rail 1210S32",
                    "From hazard report HZ-1210S32A: Guard rail missing south1210S32",
                    "Omar1210S32",
                    "2027-01-20",
                    "open",
                ),
                (
                    "Reroute cable 1210S32",
                    "Crew briefed1210S32; reroute at gate",
                    "Sara1210S32",
                    "2027-01-20",
                    "open",
                ),
            ],
        )
        status, _h, body = self.c.post(
            "/hazards/1/edit",
            dict(
                FORM_A,
                description="Guard rail missing north1210S32",
                reason="wrong stair",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT description FROM hazard_reports WHERE id=1"),
            [("Guard rail missing north1210S32",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT title, description, owner, due_date FROM actions WHERE id=1"
            ),
            [
                (
                    "Fit guard rail 1210S32",
                    "From hazard report HZ-1210S32A: Guard rail missing north1210S32",
                    "Omar1210S32",
                    "2027-01-20",
                )
            ],
        )
        history = self.sql("SELECT event, detail FROM action_history WHERE action_id=1")
        self.assertTrue(
            any("north1210S32" in str(detail) for _event, detail in history),
            history,
        )

        status, _h, body = self.c.post(
            "/hazards/1/edit",
            dict(
                FORM_A,
                kind="near_miss",
                description="Guard rail missing north1210S32",
                reason="it was a near miss",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT description FROM actions WHERE id=1"),
            [("From near miss report HZ-1210S32A: Guard rail missing north1210S32",)],
        )

        status, _h, body = self.c.post(
            "/hazards/2/edit",
            dict(
                FORM_B,
                description="Cable across doorway1210S32",
                reason="doorway not walkway",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT description FROM hazard_reports WHERE id=2"),
            [("Cable across doorway1210S32",)],
        )
        self.assertEqual(
            self.sql("SELECT description FROM actions WHERE id=2"),
            [("Crew briefed1210S32; reroute at gate",)],
        )

        status, _h, body = self.c.post(
            "/hazards/3/edit",
            dict(
                FORM_C,
                description="Oil sheen at bund1210S32",
                reason="place named",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT description FROM hazard_reports WHERE id=3"),
            [("Oil sheen at bund1210S32",)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(2,)])


if __name__ == "__main__":
    unittest.main()
