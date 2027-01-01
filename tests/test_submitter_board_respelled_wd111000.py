"""Submitter board counts a respelled submitter once, counts stand.

Hand calculation first (as-of 2027-02-10): "Mona 111000"
round A site A area "Yard 111000" submitted 2027-01-20,
returned 2027-01-22; "mona  111000" (same submitter
respelled) round B site B area "yard  111000" submitted
2027-02-01, awaiting; Omar111000 round C site A Gate111000
submitted 2027-02-08, awaiting. Totals: submitters 2 not 3,
live 3, awaiting 2, returned 1, superseded 0, withdrawn 0,
after 0, returned share 33.33%. Mona row (first spelling
stands): live 2, awaiting 1, returned 1, share 50.00%,
sites 2, areas 1, latest on 2027-02-01, 9 days before,
oldest awaiting waiting 9 days. CSV header + 2 rows,
"Mona 111000" once, live submissions sum to 3. Submitting
round D by "MONA 111000" on 2027-02-09 moves the board:
live 4, awaiting 3, returned share 25.00%, submitters
still 2.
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


class SubmitterBoardRespelledWd111000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 20)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("Site A111000", "Site B111000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Submitter Co111000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.rounds: dict[str, int] = {}
        self.submit("A", 1, "Yard 111000", "Mona 111000", date(2027, 1, 20))
        self.today = date(2027, 1, 22)
        self.post_ok(
            f"/inspections/{self.rounds['A']}/return",
            {"reason": "photos missing111000", "returned_by": "Lead111000"},
        )
        self.submit("B", 2, "yard  111000", "mona  111000", date(2027, 2, 1))
        self.submit("C", 1, "Gate111000", "Omar111000", date(2027, 2, 8))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> dict[str, str]:
        status, headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def submit(
        self, key: str, site_id: int, area: str, submitter: str, day: date
    ) -> None:
        self.today = day
        headers = self.post_ok(
            "/inspections",
            {
                "site_id": str(site_id),
                "inspection_date": day.isoformat(),
                "inspector": "Inspector111000",
                "area": area,
                "status": "done",
                "notes": "",
            },
        )
        pk = int(headers["Location"].rsplit("/", 1)[1])
        self.rounds[key] = pk
        self.post_ok(f"/inspections/{pk}/submit", {"submitted_by": submitter})

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/submitter-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_submitter_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "submitters: 2",
            "live submissions: 3",
            "awaiting review: 2",
            "returned: 1",
            "returned share: 33.33%",
            "Mona 111000",
            "2 live submissions · 1 awaiting review · 1 returned",
            "2 sites · 1 areas",
            "50.00%",
            "on 2027-02-01, 9 days before",
            "waiting 9 days",
            "Omar111000",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 111000"), 1)

        status, _h, text = self.c.request("GET", f"/submitter-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 111000"), 1)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)

        self.submit("D", 1, "Gate111000", "MONA 111000", date(2027, 2, 9))
        moved = self.board()
        self.assertIn("submitters: 2", moved)
        self.assertIn("live submissions: 4", moved)
        self.assertIn("awaiting review: 3", moved)
        self.assertIn("returned share: 25.00%", moved)


if __name__ == "__main__":
    unittest.main()
