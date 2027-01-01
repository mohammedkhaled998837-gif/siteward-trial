"""Heat-plan correction history named in the CSV export.

Hand calculation first (today 2027-01-11): HP-2580 checked
2027-01-10, day shift, checked by Danna2580, water not_ready and
shade/rest/emergency ready, so status is gaps: water and the
corrective action is named. Correcting the checker spelling to
Dana2580 with a written reason, then water to ready with its own
reason, leaves status all-ready; both old -> new corrections with
their reasons stand on the detail page and in heat-plan.csv, so
the export does not read as if Dana2580 and ready water were the
first record. A blank checker and a correction with no reason
are refused by name and store nothing.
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


class HeatPlanCsvHistoryWd2580Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Plan Site2580",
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
            "/heat-plan",
            {
                "check_id": "HP-2580",
                "site_id": "1",
                "check_date": "2027-01-10",
                "shift": "day2580",
                "checked_by": "Danna2580",
                "water_status": "not_ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "Refill bowser2580",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM heat_plan_checks WHERE check_id='HP-2580'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "check_date": "2027-01-10",
            "shift": "day2580",
            "checked_by": "Danna2580",
            "water_status": "not_ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "Refill bowser2580",
            "notes": "",
            "reason": "roster spelling2580",
            "actor": "Lead2580",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok(f"/heat-plan/{self.pk}", fields)

    def test_correction_history_named_in_csv(self) -> None:
        body = self.get_ok(f"/heat-plan/{self.pk}")
        self.assertIn("Status: gaps: water", body)
        self.correct(checked_by="Dana2580")
        self.correct(
            checked_by="Dana2580",
            water_status="ready",
            corrective_action="",
            reason="bowser refilled2580",
        )
        body = self.get_ok(f"/heat-plan/{self.pk}")
        self.assertIn("Status: all-ready", body)
        self.assertIn("checked_by Danna2580 -&gt; Dana2580", body)
        self.assertIn("water_status not_ready -&gt; ready", body)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/heat-plan.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["checked_by"], "Dana2580")
        self.assertEqual(row["status"], "all-ready")
        self.assertIn("checked_by Danna2580 -> Dana2580", row["correction_note"])
        self.assertIn("roster spelling2580", row["correction_note"])
        self.assertIn("water_status not_ready -> ready", row["correction_note"])
        self.assertIn("bowser refilled2580", row["correction_note"])
        # Blank checker and no reason are refused; nothing stored.
        body = self.correct(checked_by="  ", water_status="ready", corrective_action="")
        self.assertIn("checked_by is empty", body)
        body = self.correct(
            checked_by="Dana2580",
            water_status="ready",
            corrective_action="",
            reason="",
        )
        self.assertIn("reason", body.lower())
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/heat-plan.csv"))))
        self.assertEqual(rows[0]["checked_by"], "Dana2580")
        self.assertNotIn("checked_by Dana2580 ->", rows[0]["correction_note"])


if __name__ == "__main__":
    unittest.main()
