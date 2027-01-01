"""Hazard board: near-miss/hazard reports per site at a date.

Hand calculation first (OSHA 3886 reporting procedure; no deadline
or severity scale built in, so the as-of date and the open-age days
are entered by the manager), as of 2027-02-10, age_days 14 (open
older than 14 days = reported before 2027-01-27):
- Site A3578: NM-A1 near miss 2027-01-05 open, no immediate action,
  age 36 days; HZ-A2 hazard 2027-01-20 converted; HZ-A3 hazard
  2027-02-09 open with immediate action; NM-A4 withdrawn; HZ-A5
  reported 2027-02-20 is after as-of, enters no count. Live 3,
  near 1, hazard 2, open 2, converted 1, converted share 33.33%,
  oldest open NM-A1 (36 days), open older than 14 days 1, open
  without immediate action 1, withdrawn 1.
- Site B3578: NM-B1 near miss 2027-02-01 converted; HZ-B2 hazard
  2027-02-03 open with immediate action, age 7. Live 2, open 1,
  converted 1, share 50.00%, oldest open HZ-B2, older 0.
- Site C3578: no report, live 0, share undefined.
- Site =D3578: one withdrawn only, live 0, withdrawn 1, undefined.
Totals: sites 4, live 5, near misses 2, hazards 3, open 3,
converted 2, converted share 40.00%, open older than 14 days 1,
open without immediate action 1, withdrawn 2, reported after
as-of 1.
CSV: header + 4 rows, asof and age_days in every row, formula site
escaped. Converting NM-A1 on its screen moves the board: open 2,
converted 3, share 60.00%, older 0.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class HazardBoard3578Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3578", "Site B3578", "Site C3578", "=D3578"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.report("NM-A1-3578", "near_miss", "1", "2027-01-05", "")
        self.report("HZ-A2-3578", "hazard", "1", "2027-01-20", "Guarded3578")
        self.report("HZ-A3-3578", "hazard", "1", "2027-02-09", "Cleaned3578")
        self.report("NM-A4-3578", "near_miss", "1", "2027-01-06", "Stopped3578")
        self.report("HZ-A5-3578", "hazard", "1", "2027-02-20", "Later3578")
        self.report("NM-B1-3578", "near_miss", "2", "2027-02-01", "Stopped3578")
        self.report("HZ-B2-3578", "hazard", "2", "2027-02-03", "Fenced3578")
        self.report("HZ-D1-3578", "hazard", "4", "2027-01-05", "Tagged3578")
        for report_id in ("HZ-A2-3578", "NM-B1-3578"):
            self.convert(report_id)
        for report_id in ("NM-A4-3578", "HZ-D1-3578"):
            self.post_ok(
                f"/hazards/{self.pk(report_id)}/withdraw",
                {"reason": "Duplicate3578"},
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def report(
        self, report_id: str, kind: str, site_id: str, reported: str, immediate: str
    ) -> None:
        self.post_ok(
            "/hazards",
            {
                "report_id": report_id,
                "kind": kind,
                "site_id": site_id,
                "reported_date": reported,
                "reporter": "Ana3578",
                "location": "Bay3578",
                "description": "Seen3578",
                "immediate_action": immediate,
            },
        )

    def convert(self, report_id: str) -> None:
        self.post_ok(
            f"/hazards/{self.pk(report_id)}/convert",
            {
                "title": f"Fix3578-{report_id}",
                "owner": "Nadia3578",
                "due_date": "2027-02-17",
            },
        )

    def pk(self, report_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM hazard_reports WHERE report_id=?", (report_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/hazard-board?asof={ASOF}&age_days=14")
        self.assertIn("Hazard board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("live: 5", body)
        self.assertIn("near misses: 2", body)
        self.assertIn("hazards: 3", body)
        self.assertIn("open: 3", body)
        self.assertIn("converted: 2", body)
        self.assertIn("converted share: 40.00%", body)
        self.assertIn("open older than 14 days: 1", body)
        self.assertIn("open without immediate action: 1", body)
        self.assertIn("withdrawn: 2", body)
        self.assertIn("reported after as-of: 1", body)
        self.assertIn("33.33%", body)
        self.assertIn("50.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("NM-A1-3578", body)
        self.assertIn("36 days", body)

        rows = list(
            csv.reader(
                io.StringIO(self.get_ok(f"/hazard-board.csv?asof={ASOF}&age_days=14"))
            )
        )
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row[0] == ASOF and row[1] == "14" for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3578", flat)
        self.assertIn("33.33%", flat)
        self.assertIn("undefined", flat)

        self.convert("NM-A1-3578")
        body = self.get_ok(f"/hazard-board?asof={ASOF}&age_days=14")
        self.assertIn("open: 2", body)
        self.assertIn("converted: 3", body)
        self.assertIn("converted share: 60.00%", body)
        self.assertIn("open older than 14 days: 0", body)

    def test_no_asof_and_bad_inputs(self) -> None:
        body = self.get_ok("/hazard-board")
        self.assertIn("Enter the as-of date", body)
        self.assertNotIn("converted share: 40.00%", body)
        self.assertIn("undefined", body)
        body = self.get_ok("/hazard-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok(f"/hazard-board.csv?asof={ASOF}")
        self.assertIn("age_days is empty", body)
        body = self.get_ok("/hazard-board?asof=not-a-date&age_days=14")
        self.assertIn("not-a-date", body)
        self.assertIn("No counts are shown", body)
        body = self.get_ok(f"/hazard-board?asof={ASOF}&age_days=-1")
        self.assertIn("age_days", body)
        self.assertIn("No counts are shown", body)
