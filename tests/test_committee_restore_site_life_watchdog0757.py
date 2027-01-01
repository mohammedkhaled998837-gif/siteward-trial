"""Committee meeting restored outside site life (watchdog0757).

Hand calculation first (today 2027-01-11): Alpha0757 opened
2026-12-01, meeting SC-0757A held 2027-01-09, chair Dina0757,
cadence 30 days, next due 2027-02-08; Sara0757 present and
Omar0757 absent, so present 1 and absent 1. The meeting is
withdrawn, then Alpha0757 closes 2027-01-08 (a withdrawn meeting
does not block closure). Restoring it is refused naming Alpha0757
and 2027-01-08; it stays withdrawn, live meetings at Alpha0757
stay 0 and its CSV status stays withdrawn. Control: Beta0757
opened 2026-12-01, meeting SC-0757B held 2027-01-07, cadence 30,
next due 2027-02-06, present 1 and absent 1; withdrawn, Beta0757
closes 2027-01-08, restore stands (inside site life): live
meetings at Beta0757 = 1 and the CSV reads held, present 1,
absent 1, next_meeting_due 2027-02-06.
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


class CommitteeRestoreSiteLifeWatchdog0757Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0757", "Beta0757"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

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

    def meeting(self, meeting_id: str, site_id: str, meeting_date: str) -> None:
        self.post_ok(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": site_id,
                "meeting_date": meeting_date,
                "chair": "Dina0757",
                "cadence_days": "30",
                "notes": "January committee0757",
            },
        )
        row_id = self.sql(
            f"SELECT id FROM committee_meetings WHERE meeting_id='{meeting_id}'"
        )[0][0]
        for name, present in (("Sara0757", "present"), ("Omar0757", "absent")):
            self.post_ok(
                f"/committee/{row_id}",
                {"form": "attendee", "name": name, "role": "rep", "present": present},
            )

    def withdraw_close_restore(self, row_id: int, site_id: int) -> tuple[str, str]:
        self.post_ok(
            f"/committee/{row_id}",
            {
                "form": "withdraw",
                "reason": "entered twice0757",
                "actor": "Dana0757",
                "event_date": "2027-01-10",
            },
        )
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0757"},
        )
        status, _h, body = self.c.post(
            f"/committee/{row_id}",
            {
                "form": "restore",
                "reason": "it was the only meeting0757",
                "actor": "Dana0757",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def csv_row(self, row_id: int) -> dict[str, str]:
        status, _h, body = self.c.request("GET", f"/committee/{row_id}.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1, body)
        return rows[0]

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        self.meeting("SC-0757A", "1", "2027-01-09")
        status, body = self.withdraw_close_restore(1, 1)
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0757", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM committee_meetings "
                "WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )
        self.assertEqual(self.csv_row(1)["status"], "withdrawn")

        self.meeting("SC-0757B", "2", "2027-01-07")
        status, body = self.withdraw_close_restore(2, 2)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM committee_meetings "
                "WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )
        row = self.csv_row(2)
        self.assertEqual(row["status"], "held")
        self.assertEqual(row["present"], "1")
        self.assertEqual(row["absent"], "1")
        self.assertEqual(row["next_meeting_due"], "2027-02-06")


if __name__ == "__main__":
    unittest.main()
