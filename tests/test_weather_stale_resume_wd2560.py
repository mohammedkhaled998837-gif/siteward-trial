"""Weather stop resumed twice from a stale screen; no-change correction.

Hand calculation first (today pinned 2027-01-11):
- WS-2560 wind measured 52, threshold 45 at_or_above: met.
  Stopped 2027-01-11 10:00, resumed 11:30 -> 90 minutes,
  14 workers -> 1260 worker-minutes.
- The resume form left open in a second window is sent again with
  resumed 12:30. It must be refused naming the recorded 11:30, and
  the stop stays 90 minutes / 1260 worker-minutes with its history
  unchanged. Accepted, it would silently become 150 minutes and
  2100 worker-minutes.
- The correction form resent with the same measured 52, threshold
  45 and resumed 11:30 changes nothing: refused by name, and no
  old == new line enters the correction history.
- A real correction of the resumed time 11:30 -> 12:00 with a
  reason still works: 120 minutes, 1680 worker-minutes, old -> new
  named on the stop page and in the CSV.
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


class WeatherStaleResumeWd2560Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Weather Site2560",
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

    def test_stale_resume_and_no_change_correction_refused(self) -> None:
        self.post_ok(
            "/weather-stops",
            {
                "stop_id": "WS-2560",
                "site_id": "1",
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan2560 section 3",
                "work_stopped": "Tower crane and roof work",
                "stopped_at": "2027-01-11 10:00",
                "resumed_at": "",
                "workers_affected": "14",
                "decided_by": "Mona2560",
                "notes": "",
            },
        )
        pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-2560'")[0][0]
        self.post_ok(
            f"/weather-stops/{pk}",
            {
                "form": "resume",
                "resumed_at": "2027-01-11 11:30",
                "actor": "Mona2560",
            },
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 90", body)
        self.assertIn("worker-minutes: 1260", body)
        note_before = self.sql(
            "SELECT correction_note FROM weather_stops WHERE id=?", (pk,)
        )[0][0]

        # Stale second window resubmits the resume form.
        refused = self.post_ok(
            f"/weather-stops/{pk}",
            {
                "form": "resume",
                "resumed_at": "2027-01-11 12:30",
                "actor": "Omar2560",
            },
        )
        self.assertIn("already resumed", refused)
        self.assertIn("2027-01-11 11:30", refused)
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 90", body)
        self.assertIn("worker-minutes: 1260", body)
        self.assertEqual(
            self.sql(
                "SELECT resumed_at, correction_note FROM weather_stops WHERE id=?",
                (pk,),
            ),
            [("2027-01-11 11:30", note_before)],
        )

        # Correction form resent with the standing values.
        refused = self.post_ok(
            f"/weather-stops/{pk}",
            {
                "form": "correct",
                "measured_value": "52",
                "threshold_value": "45",
                "resumed_at": "2027-01-11 11:30",
                "reason": "Resent form2560",
                "actor": "Mona2560",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("already stands with measured 52", refused)
        self.assertEqual(
            self.sql("SELECT correction_note FROM weather_stops WHERE id=?", (pk,)),
            [(note_before,)],
        )

        # A real correction still works and names old -> new.
        self.post_ok(
            f"/weather-stops/{pk}",
            {
                "form": "correct",
                "measured_value": "52",
                "threshold_value": "45",
                "resumed_at": "2027-01-11 12:00",
                "reason": "Crane log2560",
                "actor": "Mona2560",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 120", body)
        self.assertIn("worker-minutes: 1680", body)
        detail = self.get_ok(f"/weather-stops/{pk}")
        self.assertIn("2027-01-11 11:30 -&gt; 2027-01-11 12:00", detail)
        status, _h, text = self.c.request("GET", "/weather-stops.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["duration_minutes"], "120")
        self.assertEqual(rows[0]["worker_minutes"], "1680")
        self.assertIn(
            "2027-01-11 11:30 -> 2027-01-11 12:00", rows[0]["correction_note"]
        )


if __name__ == "__main__":
    unittest.main()
