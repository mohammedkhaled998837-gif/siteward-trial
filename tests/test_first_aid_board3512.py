"""First-aid board: live kits per site at an entered date.

Hand calculation first (29 CFR 1926.50(d)(1) supplies easily
accessible, (d)(2) kit checked before being sent out on each
job and at least weekly on each job; contents and the check
interval stay as entered per kit, Appendix A non-mandatory),
as of 2027-02-10:
- Site A3512: FA-A1 placed 2027-01-01 interval 7, complete
  check 2027-01-03, due 2027-01-10, overdue; FA-A2 placed
  2027-01-27 interval 7, missing check 2027-02-03, due
  2027-02-10, due today and incomplete; FA-A3 placed
  2027-02-01 interval 7, never checked, due 2027-02-08,
  overdue; FA-A4 withdrawn; FA-A5 placed 2027-02-20 is after
  the as-of date and enters no count. Live 3, overdue 2, due
  today 1, in date 0, incomplete 1, never checked 1,
  not-overdue share 1/3 = 33.33%, oldest overdue due
  2027-01-10, withdrawn 1.
- Site B3512: FA-B1 placed 2027-02-03 interval 7, complete
  check 2027-02-09, due 2027-02-16, in date; a missing check
  dated 2027-02-20 is after the as-of date and enters no
  count, so incomplete 0. Live 1, share 100.00%.
- Site C3512: no kit, live 0, share undefined.
- Site =D3512: one withdrawn kit only, live 0, withdrawn 1,
  share undefined.
Totals: sites 4, live 4, overdue 2, due today 1, in date 1,
not-overdue share 2/4 = 50.00%, incomplete 1, never checked
1, withdrawn 2, placed after as-of 1.
CSV: header + 4 rows, asof in every row, formula site escaped.
Recording a complete check on FA-A1 dated 2027-02-10 (due
2027-02-17) on the kit screen moves the board: overdue 1,
in date 2, share 75.00%.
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


class FirstAidBoard3512Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Setup records kits/checks dated up to 2027-02-20, so the
        # recording day is that date; the board is read as of
        # 2027-02-10 and must exclude what was placed after it.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3512", "Site B3512", "Site C3512", "=D3512"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.kit("FA-A1-3512", "1", "Ana3512", "2027-01-01")
        self.kit("FA-A2-3512", "1", "Ben3512", "2027-01-27")
        self.kit("FA-A3-3512", "1", "Cleo3512", "2027-02-01")
        self.kit("FA-A4-3512", "1", "Ana3512", "2027-01-05")
        self.kit("FA-A5-3512", "1", "Ana3512", "2027-02-20")
        self.kit("FA-B1-3512", "2", "Dan3512", "2027-02-03")
        self.kit("FA-D1-3512", "4", "Eve3512", "2027-01-05")
        self.check("FA-A1-3512", "2027-01-03", "complete", "")
        self.check("FA-A2-3512", "2027-02-03", "missing", "gauze3512")
        self.check("FA-B1-3512", "2027-02-09", "complete", "")
        self.check("FA-B1-3512", "2027-02-20", "missing", "gloves3512")
        for kit_id in ("FA-A4-3512", "FA-D1-3512"):
            self.post_ok(
                f"/first-aid/{self.pk(kit_id)}",
                {
                    "form": "withdraw",
                    "reason": "Replaced3512",
                    "actor": "Dina3512",
                    "event_date": "2027-01-06",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def kit(self, kit_id: str, site_id: str, responsible: str, placed: str) -> None:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": site_id,
                "location": "Gate cabin3512",
                "contents": "bandages; gauze; gloves",
                "responsible": responsible,
                "placed_date": placed,
                "check_interval_days": "7",
                "notes": "",
            },
        )

    def check(self, kit_id: str, checked: str, result: str, missing: str) -> None:
        self.post_ok(
            f"/first-aid/{self.pk(kit_id)}",
            {
                "form": "check",
                "checked_date": checked,
                "checked_by": "Checker3512",
                "result": result,
                "missing_items": missing,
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

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/first-aid-board?asof={ASOF}")
        self.assertIn("First-aid board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("live: 4", body)
        self.assertIn("overdue: 2", body)
        self.assertIn("due today: 1", body)
        self.assertIn("in date: 1", body)
        self.assertIn("not-overdue share: 50.00%", body)
        self.assertIn("incomplete: 1", body)
        self.assertIn("never checked: 1", body)
        self.assertIn("withdrawn: 2", body)
        self.assertIn("placed after as-of: 1", body)
        self.assertIn("33.33%", body)
        self.assertIn("100.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3512", body)
        self.assertIn("2027-01-10", body)
        self.assertIn("Ana3512", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/first-aid-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3512", flat)
        self.assertIn("33.33%", flat)
        self.assertIn("undefined", flat)

        self.check("FA-A1-3512", "2027-02-10", "complete", "")
        body = self.get_ok(f"/first-aid-board?asof={ASOF}")
        self.assertIn("live: 4", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("in date: 2", body)
        self.assertIn("not-overdue share: 75.00%", body)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/first-aid-board")
        self.assertIn("Enter the as-of date", body)
        self.assertNotIn("overdue: 2", body)
        # No date read yet: no not-overdue share is shown.
        self.assertNotIn("100.00%", body)
        self.assertIn("undefined", body)
        body = self.get_ok("/first-aid-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/first-aid-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertIn("No counts are shown", body)
