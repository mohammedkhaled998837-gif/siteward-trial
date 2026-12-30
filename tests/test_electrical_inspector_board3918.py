"""Electrical inspector board: inspections per inspector.

Hand calculation first (README, Electrical inspection board:
1926.20(b)(2) frequent and regular inspections by designated
competent persons and 1926.405 covers electrical
installations; no per-inspector quota or pass-rate target is
assumed), as of 2027-02-10:
- =Mona3918 <b>lead</b>: EB-A3918 pass 2027-01-20, EB-B3918
  fail 2027-02-01, EB-C3918 pass 2027-02-05 withdrawn,
  EB-A3918 pass 2027-02-15 after. Live 2, pass 1, fail 1,
  share 50.00%, installations 2, sites 2, latest EB-B3918
  fail 2027-02-01, 9 days before.
- Omar3918: EB-C3918 pass 2027-02-03 (installation later
  withdrawn), EB-A3918 pass 2027-02-08. Live 1, pass 1,
  share 100.00%, installations 1, sites 1, latest EB-A3918
  pass, 2 days before.
- Sara3918: EB-B3918 pass 2027-02-20 only, after. Live 0,
  share undefined, no live inspection by then.
Totals: inspectors 3, live inspections 3, pass 2, fail 1,
pass share 66.67%, withdrawn 1, on withdrawn installations
1, after as-of 2. CSV header + 3 rows, asof in every row,
formula inspector escaped. Recording Sara3918 inspecting
EB-A3918 pass on 2027-02-09 moves the board: live 4, pass 3,
share 75.00%.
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
MONA = "=Mona3918 <b>lead</b>"


class ElectricalInspectorBoard3918Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3918", "Site B3918"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Inspector Co3918",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.installation("EB-A3918", 1)
        self.installation("EB-B3918", 2)
        self.installation("EB-C3918", 1)
        self.record("EI-A1-3918", "EB-A3918", "2027-01-20", MONA, "pass")
        self.record("EI-B1-3918", "EB-B3918", "2027-02-01", MONA, "fail")
        gone = self.record("EI-C1-3918", "EB-C3918", "2027-02-05", MONA, "pass")
        self.post_ok(
            f"/electrical-board/{self.pk('EB-C3918')}",
            {
                "form": "withdraw_inspection",
                "inspection_pk": str(gone),
                "reason": "wrong panel3918",
                "actor": "Lead3918",
                "event_date": "2027-02-05",
            },
        )
        self.record("EI-A2-3918", "EB-A3918", "2027-02-15", MONA, "pass")
        self.record("EI-C2-3918", "EB-C3918", "2027-02-03", "Omar3918", "pass")
        self.record("EI-A3-3918", "EB-A3918", "2027-02-08", "Omar3918", "pass")
        self.record("EI-B2-3918", "EB-B3918", "2027-02-20", "Sara3918", "pass")
        self.post_ok(
            f"/electrical-board/{self.pk('EB-C3918')}",
            {
                "form": "withdraw",
                "reason": "panel retired3918",
                "actor": "Lead3918",
                "event_date": "2027-02-09",
            },
        )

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

    def pk(self, installation_id: str) -> int:
        return int(
            self.sql(
                "SELECT id FROM electrical_installations "
                f"WHERE installation_id='{installation_id}'"
            )[0][0]
        )

    def installation(self, installation_id: str, site_id: int) -> None:
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": installation_id,
                "site_id": str(site_id),
                "kind": "distribution_panel",
                "location": f"Riser {installation_id}",
                "interval_days": "30",
                "interval_basis": "site program3918",
                "decided_by": "Lead3918",
                "in_service_date": "2027-01-04",
                "notes": "",
            },
        )

    def record(
        self,
        inspection_id: str,
        installation_id: str,
        day: str,
        inspector: str,
        result: str,
    ) -> int:
        self.post_ok(
            f"/electrical-board/{self.pk(installation_id)}",
            {
                "form": "inspect",
                "inspection_id": inspection_id,
                "inspected_date": day,
                "inspector": inspector,
                "result": result,
                "defect": "cover missing3918" if result == "fail" else "",
                "notes": "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM electrical_inspections")[0][0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/electrical-inspector-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Electrical inspector board",
            "inspectors: 3",
            "live inspections: 3",
            "pass: 2",
            "fail: 1",
            "withdrawn: 1",
            "on withdrawn installations: 1",
            "after as-of: 2",
            "pass share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "EB-B3918",
            "9 days",
            "no live inspection by then",
            "/electrical-inspector-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/electrical-inspector-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3918", text)
        self.record("EI-A4-3918", "EB-A3918", "2027-02-09", "Sara3918", "pass")
        moved = self.board()
        self.assertIn("live inspections: 4", moved)
        self.assertIn("pass: 3", moved)
        self.assertIn("pass share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("pass share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live inspections:", bad)
        _status, _h, text = self.c.request("GET", "/electrical-inspector-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
