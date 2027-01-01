"""Returner board counts a respelled returner once.

Hand calculation first, as of 2027-02-10:
- "Mona 114000": round A site 1 North114000, submitter
  "Omar 114000", returned 2027-01-22, still returned.
- "mona  114000" (the same returner respelled): round B site 2
  Yard114000, submitter "omar  114000" (the same submitter
  respelled), returned 2027-02-01, resubmitted 2027-02-03,
  superseded.
- Omar114000 as returner: round D site 1 Gate114000 returned
  2027-02-08, still returned.
Expected: returners 2, live returns 3, still returned 2,
superseded 1, still-returned share 66.67%. Mona row: live 2,
still 1, superseded 1, 50.00%, sites 2, areas 2, submitters 1,
latest Yard114000 9 days before, oldest still North114000
waiting 19 days. CSV header + 2 rows, "Mona 114000" once, live
sum 3. Resubmitting round D on the screen moves the board:
still returned 1, superseded 2, share 33.33%, returners 2.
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


class ReturnerBoardRespelledWd114000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 20)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A114000", "Site B114000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Returner Co114000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.rounds: dict[str, int] = {}
        self.returned(
            "A", 1, "North114000", "Omar 114000", "Mona 114000", date(2027, 1, 22)
        )
        self.returned(
            "B", 2, "Yard114000", "omar  114000", "mona  114000", date(2027, 2, 1)
        )
        self.today = date(2027, 2, 3)
        self.post_ok(
            f"/inspections/{self.rounds['B']}/resubmit",
            {"submitted_by": "omar  114000"},
        )
        self.returned(
            "D", 1, "Gate114000", "Sara114000", "Omar114000", date(2027, 2, 8)
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def returned(
        self,
        key: str,
        site_id: int,
        area: str,
        submitter: str,
        returner: str,
        day: date,
    ) -> None:
        self.today = day
        headers = self.post_ok(
            "/inspections",
            {
                "site_id": str(site_id),
                "inspection_date": day.isoformat(),
                "inspector": "Inspector114000",
                "area": area,
                "status": "done",
                "notes": "",
            },
        )
        pk = int(headers["Location"].rsplit("/", 1)[1])
        self.rounds[key] = pk
        self.post_ok(f"/inspections/{pk}/submit", {"submitted_by": submitter})
        self.post_ok(
            f"/inspections/{pk}/return",
            {"reason": "photos missing114000", "returned_by": returner},
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/returner-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_returner_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "returners: 2",
            "live returns: 3",
            "still returned: 2",
            "superseded: 1",
            "still-returned share: 66.67%",
            "50.00%",
            "2 sites · 2 areas · 1 submitters",
            "Yard114000",
            "9 days before",
            "waiting 19 days",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 114000"), 1)
        status, _h, text = self.c.request("GET", f"/returner-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 114000"), 1)
        live_col = rows[0].index("live_returns")
        self.assertEqual(sum(int(r[live_col]) for r in rows[1:]), 3)
        self.today = date(2027, 2, 10)
        self.post_ok(
            f"/inspections/{self.rounds['D']}/resubmit",
            {"submitted_by": "Sara114000"},
        )
        moved = self.board()
        self.assertIn("returners: 2", moved)
        self.assertIn("still returned: 1", moved)
        self.assertIn("superseded: 2", moved)
        self.assertIn("still-returned share: 33.33%", moved)


if __name__ == "__main__":
    unittest.main()
