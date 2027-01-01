"""Weather stop restored outside site life (watchdog0816d5b).

Hand calculation first (today 2027-01-11): Alpha0816D5B opened
2026-12-01, stop WS-A0816D5B wind 52 km/h vs 45 at_or_above,
"Tower crane0816d5b", stopped 2027-01-09 10:00, not yet
resumed (resumed_at empty), 14 workers; live stops at
Alpha0816D5B = 1. Withdrawn (entered twice0816d5b, Dana0816D5B,
2027-01-10), then Alpha0816D5B closes 2027-01-08 (a withdrawn
stop does not block closure); live = 0. Restoring it is refused
naming Alpha0816D5B and 2027-01-08; it stays withdrawn, live
stays 0. Control: Beta0816D5B opened 2026-12-01, WS-B0816D5B
same wind/work/workers stopped 2027-01-07 10:00, not resumed;
withdrawn, Beta0816D5B closes 2027-01-08, restore stands
(inside site life): live stops at Beta0816D5B = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherStopRestoreSiteLifeWatchdog0816d5bTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0816D5B", "Beta0816D5B"):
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

    def stop(self, stop_id: str, site_id: str, day: str) -> int:
        self.post_ok(
            "/weather-stops",
            {
                "stop_id": stop_id,
                "site_id": site_id,
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan0816d5b section 3",
                "work_stopped": "Tower crane0816d5b",
                "stopped_at": day + " 10:00",
                "resumed_at": "",
                "workers_affected": "14",
                "decided_by": "Mona0816D5B",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM weather_stops WHERE stop_id='" + stop_id + "'")[0][
                0
            ]
        )

    def act(self, pk: int, form: str, event_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/weather-stops/{pk}",
            {
                "form": form,
                "reason": "entered twice0816d5b"
                if form == "withdraw"
                else "record confirmed0816d5b",
                "actor": "Dana0816D5B",
                "event_date": event_date,
            },
        )
        return status, str(body)

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0816d5b"},
        )

    def live(self, site_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM weather_stops "
            f"WHERE site_id={site_id} AND withdrawn=0"
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.stop("WS-A0816D5B", "1", "2027-01-09")
        self.assertEqual(self.live(1), [(1,)])
        status, _body = self.act(pk, "withdraw", "2027-01-10")
        self.assertTrue(status.startswith(("200", "303")), status)
        self.close(1)
        status, body = self.act(pk, "restore", "2027-01-11")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0816D5B", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live(1), [(0,)])

        pk = self.stop("WS-B0816D5B", "2", "2027-01-07")
        status, _body = self.act(pk, "withdraw", "2027-01-10")
        self.assertTrue(status.startswith(("200", "303")), status)
        self.close(2)
        status, body = self.act(pk, "restore", "2027-01-11")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.live(2), [(1,)])


if __name__ == "__main__":
    unittest.main()
