"""Weather stop correction resubmitted with the same values.

Hand calculation first (today 2027-01-11): WS-2552 wind measured
52 km/h against the entered threshold 45 at_or_above, so threshold
met. Stopped 2027-01-06 10:00, resumed 11:30 = 90 minutes,
14 workers = 1260 worker-minutes. The anemometer log says the
measured value was 54, not 52: correcting measured 52 -> 54 with
threshold and resumed standing keeps 90 minutes and 1260
worker-minutes and writes one correction. Sending the same
correction form again (measured 54, threshold 45, resumed
2027-01-06 11:30) changes nothing, so it is refused by name and
the correction history still holds exactly one correction;
submitting the recorded values before any correction is refused
the same way. Blank reason is refused, nothing stored.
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


class WeatherSameCorrectionWd2552Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Weather Site2552",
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
                "stop_id": "WS-2552",
                "site_id": "1",
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan2552 section 3",
                "work_stopped": "Tower crane and roof work",
                "stopped_at": "2027-01-06 10:00",
                "resumed_at": "2027-01-06 11:30",
                "workers_affected": "14",
                "decided_by": "Mona2552",
                "notes": "",
            },
        )
        self.pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-2552'")[0][0]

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
            "measured_value": "54",
            "threshold_value": "45",
            "resumed_at": "2027-01-06 11:30",
            "reason": "Anemometer log2552",
            "actor": "Mona2552",
            "event_date": "2027-01-07",
        }
        fields.update(over)
        return self.post_ok(f"/weather-stops/{self.pk}", fields)

    def row(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT measured_value, threshold_value, resumed_at, "
            "correction_note FROM weather_stops WHERE id=?",
            (self.pk,),
        )[0]

    def test_same_correction_refused_history_once(self) -> None:
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 90", body)
        self.assertIn("worker-minutes: 1260", body)
        # The recorded values sent back unchanged: refused, no note.
        refused = self.correct(measured_value="52")
        self.assertIn("already stands", refused)
        self.assertEqual(self.row()[:3], ("52", "45", "2027-01-06 11:30"))
        self.assertFalse(self.row()[3])
        # Blank reason refused, nothing stored.
        self.correct(reason="")
        self.assertEqual(self.row()[0], "52")
        self.assertFalse(self.row()[3])
        # The real correction: measured 52 -> 54, numbers stand.
        self.correct()
        self.assertEqual(self.row()[:3], ("54", "45", "2027-01-06 11:30"))
        note = str(self.row()[3])
        self.assertEqual(note.count("Corrected"), 1)
        self.assertIn("52 -> 54", note)
        # The same form sent again: refused by name, history once.
        refused = self.correct()
        self.assertIn("already stands", refused)
        self.assertEqual(str(self.row()[3]).count("Corrected"), 1)
        self.assertEqual(self.row()[:3], ("54", "45", "2027-01-06 11:30"))
        detail = self.get_ok(f"/weather-stops/{self.pk}")
        self.assertIn("90 minutes", detail)
        self.assertEqual(detail.count("Anemometer log2552"), 1)
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 90", body)
        self.assertIn("worker-minutes: 1260", body)
        status, _h, text = self.c.request("GET", "/weather-stops.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["measured_value"], "54")
        self.assertEqual(rows[0]["duration_minutes"], "90")
        self.assertEqual(rows[0]["worker_minutes"], "1260")
        self.assertEqual(rows[0]["correction_note"].count("Corrected"), 1)


if __name__ == "__main__":
    unittest.main()
