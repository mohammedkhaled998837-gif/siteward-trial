"""Reporter board counts a respelled reporter once.

Hand calculation first, as of 2027-02-10:
- "Mona 108000": NM-108000 near miss at Site A 2027-01-20,
  converted.
- "mona  108000" (the same reporter respelled): HZ-108000
  hazard at Site B 2027-02-01, open, oldest open 9 days.
- blank reporter: NM-108001 near miss at Site B 2027-01-25,
  converted; not named, never merged into a person.
- Omar108000: HZ-108001 hazard at Site A 2027-02-08, open.
Expected: reporters 3 (not 4), live 4, near misses 2,
hazards 2, converted 2, open 2, converted share 50.00%.
Mona row: live 2, converted 1, open 1, 50.00%, sites 2,
oldest open HZ-108000, 9 days. CSV header + 3 rows, live
sum 4, "Mona 108000" once. Converting Omar108000's report
on the hazard screen: converted 3, open 1, share 75.00%,
reporters still 3.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class ReporterBoardRespelledWd108000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 20)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A108000", "Site B108000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Reporter Co108000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        nm = self.report("NM-108000", "near_miss", 1, "2027-01-20", "Mona 108000")
        self.today = date(2027, 1, 21)
        self.convert(nm)
        self.today = date(2027, 1, 25)
        anon = self.report("NM-108001", "near_miss", 2, "2027-01-25", "")
        self.today = date(2027, 1, 26)
        self.convert(anon)
        self.today = date(2027, 2, 1)
        self.report("HZ-108000", "hazard", 2, "2027-02-01", "mona  108000")
        self.today = date(2027, 2, 8)
        self.omar = self.report("HZ-108001", "hazard", 1, "2027-02-08", "Omar108000")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        # A save redirects; 200 is the refusal page, not success.
        self.assertTrue(status.startswith("303"), (path, status, body[-300:]))
        return headers

    def report(self, report_id, kind, site_id, when, reporter) -> int:
        headers = self.post_ok(
            "/hazards",
            {
                "report_id": report_id,
                "kind": kind,
                "site_id": str(site_id),
                "reported_date": when,
                "reporter": reporter,
                "location": "Bay108000",
                "description": "Seen108000",
                "immediate_action": "Stopped108000",
            },
        )
        location = dict(headers).get("Location", "")
        return int(location.rstrip("/").rsplit("/", 1)[-1])

    def convert(self, report_pk: int) -> None:
        self.post_ok(
            f"/hazards/{report_pk}/convert",
            # Distinct title per report: converting into an action
            # identical to a standing open one is refused.
            {
                "title": f"Fix108000 report {report_pk}",
                "owner": "Nadia108000",
                "due_date": "2027-02-20",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/reporter-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_reporter_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "reporters: 3",
            "live reports: 4",
            "near misses: 2",
            "hazards: 2",
            "converted: 2",
            "open: 2",
            "converted share: 50.00%",
            "Mona 108000",
            "HZ-108000",
            "9 days",
            "not named",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 108000"), 1)
        status, _h, text = self.c.request("GET", f"/reporter-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertEqual(text.count("Mona 108000"), 1)
        live_col = rows[0].index("live_reports")
        self.assertEqual(sum(int(r[live_col]) for r in rows[1:]), 4)
        self.today = date(2027, 2, 10)
        self.convert(self.omar)
        moved = self.board()
        self.assertIn("reporters: 3", moved)
        self.assertIn("converted: 3", moved)
        self.assertIn("open: 1", moved)
        self.assertIn("converted share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
