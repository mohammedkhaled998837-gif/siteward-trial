"""Equipment board: live items per site at an entered date.

Hand calculation first (29 CFR 1926.502(d)(21) fall-arrest
systems inspected before each use, defective removed from
service; 1926.1053(b)(15) ladders periodically and
1926.20(b)(2) equipment frequently and regularly name no
number of days, so the entered basis/interval is the site
program's own), as of 2027-02-10:
- Site A3595: EQ-A1 days/30 pass 2027-01-20, due 2027-02-19,
  cleared, assigned 2027-02-01 still out; EQ-A2 days/30 pass
  2026-12-20, due 2027-01-19, overdue 22 days, assigned
  2027-01-10 while cleared and still out, so recall;
  EQ-A3 each-use pass 2027-02-09, due before next use;
  EQ-A4 days/90 fail 2027-01-15, out of service; EQ-A5
  days/30 never inspected; EQ-A6 retired; EQ-A7 each-use
  pass 2027-02-10 cleared, a fail dated 2027-02-20 is after
  the as-of date and enters no count. Live 6, cleared 2,
  cleared share 2/6 = 33.33%, overdue 1, due before use 1,
  out of service 1, never inspected 1, assigned 2, recall 1,
  retired 1, oldest overdue EQ-A2 due 2027-01-19.
- Site B3595: EQ-B1 days/7 pass 2027-02-05, due 2027-02-12,
  cleared. Live 1, share 100.00%.
- Site C3595: no item, live 0, share undefined.
- Site =D3595: one retired item only, live 0, retired 1,
  share undefined.
Totals: sites 4, live 7, cleared 3, cleared share 3/7 =
42.86%, overdue 1, due before use 1, out of service 1,
never inspected 1, assigned 2, recall 1, retired 2.
CSV: header + 4 rows, asof in every row, formula-leading site
escaped. Recording a pass for EQ-A4 on the equipment screen
(2027-02-10) moves the board: out of service 0, cleared 4.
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


class EquipmentBoard3595Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3595", "Site B3595", "Site C3595", "=D3595"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eq Co3595",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "W3595,Worker3595,Fitter,Site A3595,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.item("EQ-A1", "Site A3595", "days", "30")
        self.item("EQ-A2", "Site A3595", "days", "30")
        self.item("EQ-A3", "Site A3595", "each_use", "")
        self.item("EQ-A4", "Site A3595", "days", "90")
        self.item("EQ-A5", "Site A3595", "days", "30")
        self.item("EQ-A6", "Site A3595", "days", "30")
        self.item("EQ-A7", "Site A3595", "each_use", "")
        self.item("EQ-B1", "Site B3595", "days", "7")
        self.item("EQ-D1", "=D3595", "days", "30")
        self.inspect("EQ-A1", "2027-01-20", "pass")
        self.inspect("EQ-A2", "2026-12-20", "pass")
        self.inspect("EQ-A3", "2027-02-09", "pass")
        self.inspect("EQ-A4", "2027-01-15", "fail")
        self.inspect("EQ-A7", "2027-02-10", "pass")
        self.inspect("EQ-A7", "2027-02-20", "fail")
        self.inspect("EQ-B1", "2027-02-05", "pass")
        self.assign("EQ-A1", "2027-02-01")
        self.assign("EQ-A2", "2027-01-10")
        for item_id in ("EQ-A6", "EQ-D1"):
            self.post_ok(
                f"/equipment/{self.pk(item_id)}/retire",
                {"reason": "retired3595"},
            )

    def pk(self, item_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id=?", (item_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def item(self, item_id: str, site: str, basis: str, days: str) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": "harness",
                "description": f"Kit {item_id}",
                "site": site,
                "basis": basis,
                "interval_days": days,
            },
        )

    def inspect(self, item_id: str, when: str, result: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/inspect",
            {
                "inspection_date": when,
                "inspector": "Pat3595",
                "result": result,
                "notes": "defect3595" if result == "fail" else "",
            },
        )

    def assign(self, item_id: str, when: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/assign",
            {"employee_id": "W3595", "assigned_date": when},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/equipment-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_counts_match_hand_calc(self) -> None:
        body = self.board()
        self.assertIn("sites: 4", body)
        self.assertIn("live: 7", body)
        self.assertIn("cleared: 3", body)
        self.assertIn("cleared share: 42.86%", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("due before use: 1", body)
        self.assertIn("out of service: 1", body)
        self.assertIn("never inspected: 1", body)
        self.assertIn("assigned: 2", body)
        self.assertIn("recall: 1", body)
        self.assertIn("retired: 2", body)
        self.assertIn("Site A3595", body)
        self.assertIn("33.33%", body)
        self.assertIn("EQ-A2", body)
        self.assertIn("2027-01-19", body)
        self.assertIn("overdue, oldest 22 days", body)
        self.assertIn("100.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("no live item", body)
        self.assertIn("/equipment-board.csv?asof=2027-02-10", body)
        status, _h, nav = self.c.request("GET", "/equipment")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("/equipment-board", nav)

    def test_csv_rows_and_formula_escape(self) -> None:
        status, _h, body = self.c.request("GET", f"/equipment-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        by_site = {row[1]: row for row in rows[1:]}
        self.assertIn("'=D3595", by_site)
        a = by_site["Site A3595"]
        self.assertEqual(a[2:5], ["6", "2", "1"])
        self.assertEqual(a[5], "33.33%")
        self.assertEqual(by_site["Site C3595"][5], "undefined")

    def test_no_asof_no_counts_and_bad_asof_named(self) -> None:
        body = self.board("")
        self.assertIn("live: 7", body)
        self.assertNotIn("cleared share: 42.86%", body)
        self.assertIn("undefined", body)
        _status, _h, body = self.c.request("GET", "/equipment-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=2027-13-40")
        self.assertIn("not a valid YYYY-MM-DD date", body)
        self.assertNotIn("live: 7", body)

    def test_pass_on_screen_moves_board(self) -> None:
        self.inspect("EQ-A4", "2027-02-10", "pass")
        body = self.board()
        self.assertIn("out of service: 0", body)
        self.assertIn("cleared: 4", body)


if __name__ == "__main__":
    unittest.main()
