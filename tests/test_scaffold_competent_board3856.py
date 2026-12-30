"""Scaffold competent person board: inspections per person.

Hand calculation first (README, Scaffold tags: 1926.451(f)(3)
competent-person inspection before each shift, 1926.32(f);
no inspection quota or pass-rate target is assumed), as of
2027-02-10:
- =Mona3856 <b>lead</b>: SC-A3856 pass 2027-01-20, SC-B3856
  fail 2027-02-01, SC-C3856 pass 2027-02-05 withdrawn,
  SC-A3856 pass 2027-02-15 after. Live 2, pass 1, fail 1,
  share 50.00%, scaffolds 2, sites 2, latest SC-B3856 fail
  2027-02-01, 9 days before.
- Omar3856: SC-C3856 pass 2027-02-03, SC-A3856 pass
  2027-02-08. Live 2, pass 2, share 100.00%, scaffolds 2,
  sites 1, latest SC-A3856 pass, 2 days before.
- Sara3856: SC-B3856 pass 2027-02-20 only, after. Live 0,
  share undefined, no live inspection by then.
Totals: competent persons 3, live inspections 4, pass 3,
fail 1, pass share 75.00%, withdrawn 1, after as-of 2. CSV
header + 3 rows, asof in every row, formula name escaped.
Recording Sara3856 passing SC-A3856 on 2027-02-09 moves the
board: live 5, pass 4, share 80.00%.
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
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
MONA = "=Mona3856 <b>lead</b>"


class ScaffoldCompetentBoard3856Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3856", "Site B3856"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Scaffold Co3856",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.scaffold("SC-A3856", 1)
        self.scaffold("SC-B3856", 2)
        self.scaffold("SC-C3856", 1)
        self.inspect("SC-A3856", "2027-01-20", MONA, "pass")
        self.inspect("SC-B3856", "2027-02-01", MONA, "fail")
        gone = self.inspect("SC-C3856", "2027-02-05", MONA, "pass")
        self.post_ok(
            f"/scaffolds/{self.pk('SC-C3856')}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(gone),
                "reason": "wrong scaffold3856",
                "actor": "Lead3856",
                "event_date": "2027-02-05",
            },
        )
        self.inspect("SC-A3856", "2027-02-15", MONA, "pass")
        self.inspect("SC-C3856", "2027-02-03", "Omar3856", "pass")
        self.inspect("SC-A3856", "2027-02-08", "Omar3856", "pass")
        self.inspect("SC-B3856", "2027-02-20", "Sara3856", "pass")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def pk(self, tag_id: str) -> int:
        return int(self.sql(f"SELECT id FROM scaffolds WHERE tag_id='{tag_id}'")[0][0])

    def scaffold(self, tag_id: str, site_id: int) -> None:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": str(site_id),
                "location": f"Elevation {tag_id}",
                "description": "Tube and coupler3856",
                "erected_date": "2027-01-04",
                "competent_person": "Lead3856",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )

    def inspect(self, tag_id: str, day: str, person: str, result: str) -> int:
        self.post_ok(
            f"/scaffolds/{self.pk(tag_id)}",
            {
                "form": "inspect",
                "inspected_date": day,
                "competent_person": person,
                "result": result,
                "findings": "Guardrail missing3856"
                if result == "fail"
                else "Complete3856",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM scaffold_inspections")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/scaffold-competent-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Scaffold competent person board",
            "competent persons: 3",
            "live inspections: 4",
            "pass: 3",
            "fail: 1",
            "withdrawn: 1",
            "after as-of: 2",
            "pass share: 75.00%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "SC-B3856",
            "9 days",
            "no live inspection by then",
            "/scaffold-competent-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/scaffold-competent-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3856", text)
        self.inspect("SC-A3856", "2027-02-09", "Sara3856", "pass")
        moved = self.board()
        self.assertIn("live inspections: 5", moved)
        self.assertIn("pass: 4", moved)
        self.assertIn("pass share: 80.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("pass share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live inspections:", bad)
        _status, _h, text = self.c.request("GET", "/scaffold-competent-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
