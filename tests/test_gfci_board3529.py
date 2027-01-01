"""GFCI board: live items per site at an entered date.

Hand calculation first (29 CFR 1926.404(b)(1)(ii) GFCI route
sets no federal test interval, so the entered interval is the
site program's own; (b)(1)(iii)(E) assured-grounding tests at
intervals not exceeding 3 months, 6 months fixed and not
exposed to damage; (F) no use of equipment that has not met
the paragraph), as of 2027-02-10:
- Site A3529: GF-A1 gfci in service 2026-11-10, interval 3,
  pass 2026-11-10, due 2027-02-10, due today; GF-A2 assured
  in 2026-10-01, interval 3, pass 2026-10-15, due 2027-01-15,
  overdue 26 days; GF-A3 assured fixed-not-exposed=no,
  interval 6 (over the 3-month cap, flagged), in 2027-01-01,
  fail 2027-01-20, due 2027-07-20 in date but do not use;
  GF-A4 gfci in 2027-02-01, interval 1, never tested, due
  2027-03-01 in date; GF-A5 withdrawn; GF-A6 in service
  2027-03-01 is after the as-of date, no count. Live 4,
  overdue 1, due today 1, in date 2, not-overdue share
  3/4 = 75.00%, do not use 1, never tested 1, cap-flagged 1,
  routes gfci 2 / assured 2, withdrawn 1, oldest overdue
  GF-A2 due 2027-01-15.
- Site B3529: GF-B1 assured fixed yes, interval 6, in
  2026-09-01, pass 2026-09-10, due 2027-03-10 in date; a
  pass dated 2027-02-20 is after the as-of date and enters
  no count. Live 1, in date 1, share 100.00%.
- Site C3529: no item, live 0, share undefined.
- Site =D3529: one withdrawn item only, live 0, withdrawn 1,
  share undefined.
Totals: sites 4, live 5, overdue 1, due today 1, in date 3,
not-overdue share 4/5 = 80.00%, do not use 1, never tested 1,
cap-flagged 1, withdrawn 2, in service after as-of 1.
CSV: header + 4 rows, asof in every row, formula-leading site
escaped. Recording a pass for GF-A3 on the GFCI screen
(2027-02-10, due 2027-08-10) moves the board: do not use 0.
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
    "opened_date": "2026-08-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
ASOF = "2027-02-10"


class GfciBoard3529Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 5)))
        for name in ("Site A3529", "Site B3529", "Site C3529", "=D3529"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.item("GF-A1", 1, "gfci", "no", "2026-11-10", "3")
        self.item("GF-A2", 1, "assured_grounding", "no", "2026-10-01", "3")
        self.item("GF-A3", 1, "assured_grounding", "no", "2027-01-01", "6")
        self.item("GF-A4", 1, "gfci", "no", "2027-02-01", "1")
        self.item("GF-A5", 1, "gfci", "no", "2027-01-05", "3")
        self.item("GF-A6", 1, "gfci", "no", "2027-03-01", "3")
        self.item("GF-B1", 2, "assured_grounding", "yes", "2026-09-01", "6")
        self.item("GF-D1", 4, "gfci", "no", "2027-01-05", "3")
        self.record_test("GF-A1", "2026-11-10", "gfci_trip", "pass", "")
        self.record_test("GF-A2", "2026-10-15", "continuity", "pass", "")
        self.record_test("GF-A2", "2026-10-15", "correct_attachment", "pass", "")
        self.record_test("GF-A3", "2027-01-20", "continuity", "fail", "open ground3529")
        self.record_test("GF-B1", "2026-09-10", "continuity", "pass", "")
        self.record_test("GF-B1", "2026-09-10", "correct_attachment", "pass", "")
        self.record_test("GF-B1", "2027-02-20", "continuity", "pass", "")
        for item_id in ("GF-A5", "GF-D1"):
            self.post_ok(
                f"/gfci/{self.pk(item_id)}",
                {
                    "form": "withdraw",
                    "reason": "retired3529",
                    "actor": "Mgr3529",
                    "event_date": "2027-02-01",
                },
            )

    def pk(self, item_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM gfci_items WHERE item_id=?", (item_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def item(
        self,
        item_id: str,
        site_id: int,
        kind: str,
        fixed: str,
        in_service: str,
        months: str,
    ) -> None:
        self.post_ok(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": str(site_id),
                "location": f"Bay {item_id}",
                "description": f"Cord set {item_id}",
                "protection_kind": kind,
                "fixed_not_exposed": fixed,
                "competent_person": "Pat3529",
                "in_service_date": in_service,
                "test_interval_months": months,
                "notes": "",
            },
        )

    def record_test(
        self, item_id: str, tested: str, kind: str, result: str, defect: str
    ) -> None:
        self.post_ok(
            f"/gfci/{self.pk(item_id)}",
            {
                "form": "test",
                "tested_date": tested,
                "tested_by": "Pat3529",
                "test_kind": kind,
                "trigger": "periodic",
                "result": result,
                "defect": defect,
                "notes": "",
            },
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/gfci-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_counts_match_hand_calc(self) -> None:
        body = self.board()
        self.assertIn("sites: 4", body)
        self.assertIn("live: 5", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("due today: 1", body)
        self.assertIn("in date: 3", body)
        self.assertIn("not-overdue share: 80.00%", body)
        self.assertIn("do not use: 1", body)
        self.assertIn("never tested: 1", body)
        self.assertIn("cap-flagged: 1", body)
        self.assertIn("withdrawn: 2", body)
        self.assertIn("in service after as-of: 1", body)
        self.assertIn("Site A3529", body)
        self.assertIn("75.00%", body)
        self.assertIn("GF-A2", body)
        self.assertIn("2027-01-15", body)
        self.assertIn("overdue, oldest 26 days", body)
        self.assertIn("100.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("no live item", body)
        self.assertIn("/gfci-board.csv?asof=2027-02-10", body)
        status, _h, nav = self.c.request("GET", "/gfci")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("/gfci-board", nav)

    def test_csv_rows_and_formula_escape(self) -> None:
        status, _h, body = self.c.request("GET", f"/gfci-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        by_site = {row[1]: row for row in rows[1:]}
        self.assertIn("'=D3529", by_site)
        a = by_site["Site A3529"]
        self.assertEqual(a[2:6], ["4", "1", "1", "2"])
        self.assertEqual(a[6], "75.00%")
        self.assertEqual(by_site["Site C3529"][6], "undefined")

    def test_no_asof_no_counts_and_bad_asof_named(self) -> None:
        body = self.board("")
        self.assertIn("live: 6", body)
        self.assertNotIn("not-overdue share: 80.00%", body)
        self.assertIn("undefined", body)
        _status, _h, body = self.c.request("GET", "/gfci-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=2027-13-40")
        self.assertIn("not a valid YYYY-MM-DD date", body)
        self.assertNotIn("live: 5", body)

    def test_pass_on_screen_moves_board(self) -> None:
        self.record_test("GF-A3", "2027-02-10", "continuity", "pass", "")
        body = self.board()
        self.assertIn("do not use: 0", body)
        self.assertIn("live: 5", body)


if __name__ == "__main__":
    unittest.main()
