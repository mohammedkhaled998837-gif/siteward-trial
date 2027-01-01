"""Weather stop decider name typo corrected from the stop screen.

Hand calculation first (today 2027-01-11): WS-2484 wind measured
52 km/h, threshold 45 at_or_above from the site plan, so threshold
met. Stopped 2027-01-06 10:00, resumed 11:30 = 90 minutes,
14 workers = 1260 worker-minutes. Decided by written "Monna2484",
correct "Mona2484". Correcting the decider name with a written
reason leaves measured, threshold, times, minutes and
worker-minutes standing; the old name and reason stay named on
the stop page and the CSV reads Mona2484. Blank, same name and
no reason are refused, nothing stored.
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


class WeatherDeciderTypoWd2484Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Weather Site2484",
                "street_address": "9 Gale Way",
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
            "/weather-stops",
            {
                "stop_id": "WS-2484",
                "site_id": "1",
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan2484 section 3",
                "work_stopped": "Tower crane and roof work",
                "stopped_at": "2027-01-06 10:00",
                "resumed_at": "2027-01-06 11:30",
                "workers_affected": "14",
                "decided_by": "Monna2484",
                "notes": "",
            },
        )
        self.pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-2484'")[0][0]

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
            "form": "correct_decider",
            "decided_by": "Mona2484",
            "reason": "Signed stop log2484",
            "actor": "Mona2484",
            "event_date": "2027-01-07",
        }
        fields.update(over)
        return self.post_ok(f"/weather-stops/{self.pk}", fields)

    def decided(self) -> Any:
        return self.sql("SELECT decided_by FROM weather_stops WHERE id=?", (self.pk,))[
            0
        ][0]

    def test_decider_typo_corrected_numbers_stand(self) -> None:
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 90", body)
        self.assertIn("worker-minutes: 1260", body)
        # Blank, same name and no reason are refused, nothing stored.
        self.correct(decided_by="")
        self.assertEqual(self.decided(), "Monna2484")
        self.correct(decided_by="Monna2484")
        self.assertEqual(self.decided(), "Monna2484")
        self.correct(reason="")
        self.assertEqual(self.decided(), "Monna2484")
        # The correction itself.
        self.correct()
        self.assertEqual(self.decided(), "Mona2484")
        detail = self.get_ok(f"/weather-stops/{self.pk}")
        self.assertIn("Decided by Mona2484", detail)
        self.assertIn("Monna2484", detail)
        self.assertIn("Signed stop log2484", detail)
        self.assertIn("90 minutes", detail)
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 90", body)
        self.assertIn("worker-minutes: 1260", body)
        status, _h, text = self.c.request("GET", "/weather-stops.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["decided_by"], "Mona2484")
        self.assertEqual(rows[0]["duration_minutes"], "90")
        self.assertEqual(rows[0]["worker_minutes"], "1260")


if __name__ == "__main__":
    unittest.main()
