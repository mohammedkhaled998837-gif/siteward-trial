"""First-aid board: a respelled responsible person is one person.

Hand calculation first, as of 2027-02-10, site Alpha190000,
check interval 7 days on every kit:
- FA-A190000 placed 2027-01-20, responsible "Mona 190000",
  never checked, due 2027-01-27, overdue.
- FA-B190000 placed 2027-02-01, responsible "mona  190000"
  (the same person respelled), never checked, due
  2027-02-08, overdue.
- FA-C190000 placed 2027-02-08, responsible Omar190000,
  due 2027-02-15, in date.
Expected: sites 1, live 3, overdue 2, due today 0, in date 1,
incomplete 0, never checked 3, not-overdue share 33.33%,
oldest overdue due 2027-01-27, and the responsible-overdue
names read "Mona 190000 (2 overdue)" once, not two spellings
with one each. CSV: header + 1 row, responsible_overdue
"Mona 190000 (2)".
Recording a complete check on FA-B190000 dated 2027-02-09 by
"MONA 190000" on the kit screen moves the board: due
2027-02-16, overdue 1, in date 2, share 66.67%, never
checked 2, responsible overdue still "Mona 190000 (1 overdue)".
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
ASOF = "2027-02-10"


class FirstAidBoardRespelledWd190000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok("/sites", {"name": "Alpha190000", **SITE})
        self.kit("FA-A190000", "Mona 190000", "2027-01-20")
        self.kit("FA-B190000", "mona  190000", "2027-02-01")
        self.kit("FA-C190000", "Omar190000", "2027-02-08")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def kit(self, kit_id: str, responsible: str, placed: str) -> None:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": "1",
                "location": "Gate cabin190000",
                "contents": "bandages; gauze; gloves",
                "responsible": responsible,
                "placed_date": placed,
                "check_interval_days": "7",
                "notes": "",
            },
        )

    def pk(self, kit_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM first_aid_kits WHERE kit_id=?", (kit_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_responsible_counted_once(self) -> None:
        body = self.get_ok(f"/first-aid-board?asof={ASOF}")
        self.assertIn("sites: 1", body)
        self.assertIn("live: 3", body)
        self.assertIn("overdue: 2", body)
        self.assertIn("due today: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("not-overdue share: 33.33%", body)
        self.assertIn("incomplete: 0", body)
        self.assertIn("never checked: 3", body)
        self.assertIn("2027-01-27", body)
        self.assertIn("Mona 190000 (2 overdue)", body)
        self.assertEqual(body.count("Mona 190000"), 1)
        self.assertNotIn("mona  190000", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/first-aid-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 2)  # header + 1 site
        self.assertEqual(rows[1][0], ASOF)
        flat = [cell for row in rows for cell in row]
        self.assertIn("Mona 190000 (2)", flat)
        self.assertIn("33.33%", flat)

        self.post_ok(
            f"/first-aid/{self.pk('FA-B190000')}",
            {
                "form": "check",
                "checked_date": "2027-02-09",
                "checked_by": "MONA 190000",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        body = self.get_ok(f"/first-aid-board?asof={ASOF}")
        self.assertIn("live: 3", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("in date: 2", body)
        self.assertIn("not-overdue share: 66.67%", body)
        self.assertIn("never checked: 2", body)
        self.assertIn("Mona 190000 (1 overdue)", body)
