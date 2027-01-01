"""Hazard correction resubmitted with recorded values is refused.

Hand first, today 2027-01-11: HZ-2630 hazard reported 2027-01-08,
unconverted, open 3 days on Today. Reporter typed "Monaa2630";
correcting to "Mona2630" with a written reason writes one correction
history line. Resubmitting the same form with the recorded values
must be refused by name, write no second history line, and leave
the report open 3 days with reporter Mona2630.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class HazardSameCorrectionWd2630Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha Yard2630", **SITE})
        self.post_ok(
            "/hazards",
            {
                "report_id": "HZ-2630",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "Monaa2630",
                "location": "Deck edge2630",
                "description": "Unguarded edge2630",
                "immediate_action": "",
            },
        )
        self.pk = int(self.sql("SELECT MAX(id) FROM hazard_reports")[0][0])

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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def edit(self, reporter: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/hazards/{self.pk}/edit",
            {
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": reporter,
                "location": "Deck edge2630",
                "description": "Unguarded edge2630",
                "immediate_action": "",
                "reason": reason,
            },
        )
        return str(status), str(body)

    def corrections(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='hazard_report' "
                f"AND entity_id={self.pk} AND event='corrected'"
            )[0][0]
        )

    def test_same_correction_refused_history_stands(self) -> None:
        today = self.get_ok("/")
        self.assertIn("HZ-2630", today)
        self.assertIn("open 3 days", today)

        status, _body = self.edit("Mona2630", "reporter spelled wrong2630")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.corrections(), 1)

        # Same form again with the recorded values: refused by name,
        # no second history line, nothing stored.
        status, body = self.edit("Mona2630", "reporter spelled wrong2630")
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("already stands", body)
        self.assertEqual(self.corrections(), 1)

        page = self.get_ok(f"/hazards/{self.pk}")
        self.assertIn("Reporter: Mona2630", page)
        self.assertIn("Monaa2630", page)
        today = self.get_ok("/")
        self.assertIn("HZ-2630", today)
        self.assertIn("open 3 days", today)


if __name__ == "__main__":
    unittest.main()
