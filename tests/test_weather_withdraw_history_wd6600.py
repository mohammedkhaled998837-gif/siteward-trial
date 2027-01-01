"""Weather stop withdraw/restore history is kept, not erased.

Hand calculation first (today 2027-01-11): WS-6600 wind measured
52 km/h against the entered threshold 45 at_or_above, so threshold
met. Stopped 2027-01-06 10:00, resumed 11:30 = 90 minutes,
14 workers = 1260 worker-minutes. Withdrawing it (reason
"entered twice6600", Mona6600, 2027-01-11) takes it out of the
totals; restoring it (reason "reading confirmed6600", Omar6600)
brings back 90 minutes and 1260 worker-minutes once. Both events
stay named with reason and actor on the detail screen and in the
CSV correction_note; a restored stop does not read as if it was
never withdrawn.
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


class WeatherWithdrawHistoryWd6600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Weather Site6600",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/weather-stops",
            {
                "stop_id": "WS-6600",
                "site_id": "1",
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan6600 section 3",
                "work_stopped": "Tower crane and roof work",
                "stopped_at": "2027-01-06 10:00",
                "resumed_at": "2027-01-06 11:30",
                "workers_affected": "14",
                "decided_by": "Mona6600",
                "notes": "",
            },
        )
        self.pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-6600'")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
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

    def transition(self, form: str, reason: str, actor: str) -> str:
        return self.post_ok(
            f"/weather-stops/{self.pk}",
            {
                "form": form,
                "reason": reason,
                "actor": actor,
                "event_date": "2027-01-11",
            },
        )

    def test_withdraw_restore_history_kept(self) -> None:
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 90", body)
        self.assertIn("worker-minutes: 1260", body)

        self.transition("withdraw", "entered twice6600", "Mona6600")
        body = self.get_ok("/weather-stops")
        self.assertNotIn("worker-minutes: 1260", body)
        detail = self.get_ok(f"/weather-stops/{self.pk}")
        self.assertIn("entered twice6600", detail)
        self.assertIn("Mona6600", detail)

        self.transition("restore", "reading confirmed6600", "Omar6600")
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 90", body)
        self.assertIn("worker-minutes: 1260", body)
        detail = self.get_ok(f"/weather-stops/{self.pk}")
        self.assertIn("entered twice6600", detail)
        self.assertIn("Mona6600", detail)
        self.assertIn("reading confirmed6600", detail)
        self.assertIn("Omar6600", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/weather-stops.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["duration_minutes"], "90")
        self.assertEqual(rows[0]["worker_minutes"], "1260")
        self.assertIn("entered twice6600", rows[0]["correction_note"])
        self.assertIn("Mona6600", rows[0]["correction_note"])
        self.assertIn("reading confirmed6600", rows[0]["correction_note"])
        self.assertIn("Omar6600", rows[0]["correction_note"])


if __name__ == "__main__":
    unittest.main()
