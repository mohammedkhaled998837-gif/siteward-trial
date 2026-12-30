"""Equipment kind board: live items per kind as recorded.

Hand calculation first (29 CFR 1926.502(d)(21) fall-arrest
systems inspected before each use, defective removed from
service; 1926.1053(b)(15) ladders periodically and
1926.20(b)(2) equipment frequently and regularly name no
number of days, so the entered basis/interval is the site
program's own), as of 2027-02-10:
- =Harness4053: EQ-H1-4053 days/30 pass 2027-01-20, due
  2027-02-19, cleared, assigned 2027-02-01 still out;
  EQ-H2-4053 days/30 pass 2026-12-20, due 2027-01-19,
  overdue 22 days, assigned 2027-01-10 while cleared and
  still out, so recall; EQ-H3-4053 each-use pass
  2027-02-09, due before next use; EQ-H4-4053 retired.
  Live 3, cleared 1, cleared share 1/3 = 33.33%, overdue 1,
  due before use 1, assigned 2, recall 1, retired 1,
  sites 2, oldest overdue EQ-H2-4053 due 2027-01-19.
- Ladder4053: EQ-L1-4053 days/90 fail 2027-01-15, out of
  service; EQ-L2-4053 days/30 never inspected;
  EQ-L3-4053 each-use pass 2027-02-10 cleared, a fail
  dated 2027-02-20 is after the as-of date and enters no
  count. Live 3, cleared 1, share 33.33%, out of service 1,
  never inspected 1, sites 2.
- Hoist4053: one retired item only, live 0, retired 1,
  share undefined.
Totals: kinds 3, live 6, cleared 2, cleared share 2/6 =
33.33%, overdue 1, due before use 1, out of service 1,
never inspected 1, assigned 2, recall 1, retired 2.
CSV: header + 3 rows, asof in every row, formula-leading
kind escaped. Recording a pass for EQ-L1-4053 on the
equipment screen (2027-02-10) moves the board: out of
service 0, cleared 3, cleared share 50.00%.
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


class EquipmentKindBoard4053Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A4053", "Site B4053"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eq Co4053",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "W4053,Worker4053,Fitter,Site A4053,2026-11-02,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.item("EQ-H1-4053", "=Harness4053", "Site A4053", "days", "30")
        self.item("EQ-H2-4053", "=Harness4053", "Site A4053", "days", "30")
        self.item("EQ-H3-4053", "=Harness4053", "Site B4053", "each_use", "")
        self.item("EQ-H4-4053", "=Harness4053", "Site A4053", "days", "30")
        self.item("EQ-L1-4053", "Ladder4053", "Site A4053", "days", "90")
        self.item("EQ-L2-4053", "Ladder4053", "Site B4053", "days", "30")
        self.item("EQ-L3-4053", "Ladder4053", "Site B4053", "each_use", "")
        self.item("EQ-X1-4053", "Hoist4053", "Site A4053", "days", "30")
        self.inspect("EQ-H1-4053", "2027-01-20", "pass")
        self.inspect("EQ-H2-4053", "2026-12-20", "pass")
        self.inspect("EQ-H3-4053", "2027-02-09", "pass")
        self.inspect("EQ-L1-4053", "2027-01-15", "fail")
        self.inspect("EQ-L3-4053", "2027-02-10", "pass")
        self.inspect("EQ-L3-4053", "2027-02-20", "fail")
        self.assign("EQ-H1-4053", "2027-02-01")
        self.assign("EQ-H2-4053", "2027-01-10")
        for item_id in ("EQ-H4-4053", "EQ-X1-4053"):
            self.post_ok(
                f"/equipment/{self.pk(item_id)}/retire",
                {"reason": "retired4053"},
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

    def item(self, item_id: str, kind: str, site: str, basis: str, days: str) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": kind,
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
                "inspector": "Pat4053",
                "result": result,
                "notes": "defect4053" if result == "fail" else "",
            },
        )

    def assign(self, item_id: str, when: str) -> None:
        self.post_ok(
            f"/equipment/{self.pk(item_id)}/assign",
            {"employee_id": "W4053", "assigned_date": when},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/equipment-kind-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_counts_match_hand_calc(self) -> None:
        body = self.board()
        self.assertIn("kinds: 3", body)
        self.assertIn("live: 6", body)
        self.assertIn("cleared: 2", body)
        self.assertIn("cleared share: 33.33%", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("due before use: 1", body)
        self.assertIn("out of service: 1", body)
        self.assertIn("never inspected: 1", body)
        self.assertIn("assigned: 2", body)
        self.assertIn("recall: 1", body)
        self.assertIn("retired: 2", body)
        self.assertIn("=Harness4053", body)
        self.assertIn("Ladder4053", body)
        self.assertIn("EQ-H2-4053", body)
        self.assertIn("2027-01-19", body)
        self.assertIn("overdue, oldest 22 days", body)
        self.assertIn("undefined", body)
        self.assertIn("no live item", body)
        self.assertIn("/equipment-kind-board.csv?asof=2027-02-10", body)
        status, _h, nav = self.c.request("GET", "/equipment")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("/equipment-kind-board", nav)

    def test_csv_rows_and_formula_escape(self) -> None:
        status, _h, body = self.c.request(
            "GET", f"/equipment-kind-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        by_kind = {row[1]: row for row in rows[1:]}
        self.assertIn("'=Harness4053", by_kind)
        harness = by_kind["'=Harness4053"]
        self.assertEqual(harness[2:5], ["3", "1", "1"])
        self.assertEqual(harness[5], "33.33%")
        self.assertEqual(by_kind["Hoist4053"][5], "undefined")

    def test_no_asof_no_counts_and_bad_asof_named(self) -> None:
        body = self.board("")
        self.assertIn("live: 6", body)
        self.assertNotIn("cleared share: 33.33%", body)
        self.assertIn("undefined", body)
        _status, _h, body = self.c.request("GET", "/equipment-kind-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=2027-13-40")
        self.assertIn("not a valid YYYY-MM-DD date", body)
        self.assertNotIn("live: 6", body)

    def test_pass_on_screen_moves_board(self) -> None:
        self.inspect("EQ-L1-4053", "2027-02-10", "pass")
        body = self.board()
        self.assertIn("out of service: 0", body)
        self.assertIn("cleared: 3", body)
        self.assertIn("cleared share: 50.00%", body)


if __name__ == "__main__":
    unittest.main()
