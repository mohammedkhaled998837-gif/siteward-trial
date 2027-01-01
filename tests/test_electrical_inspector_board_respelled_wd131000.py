"""Electrical inspector board counts a respelled inspector once.

Hand calculation first, as of 2027-02-10:
- "Mona 131000": EB-A131000 pass 2027-01-20 (Site A131000).
- Same inspector respelled "mona  131000": EB-B131000 fail
  2027-02-01 (Site B131000).
- Omar131000: EB-A131000 pass 2027-02-08.
Expected: inspectors 2, live 3, pass 2, fail 1, pass share
66.67%. Mona row: live 2, pass 1, fail 1, 50.00%,
installations 2, sites 2, latest EB-B131000 fail
2027-02-01, 9 days before. CSV header + 2 rows, live sums
to 3, "Mona 131000" once. Recording "MONA 131000" inspecting
EB-B131000 pass on 2027-02-09: live 4, pass 3, share
75.00%, inspectors still 2, Mona live 3, pass 2, 66.67%.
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


class ElectricalInspectorBoardRespelledWd131000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A131000", "Site B131000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Inspector Co131000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.installation("EB-A131000", 1)
        self.installation("EB-B131000", 2)
        self.record("EI-A1-131000", "EB-A131000", "2027-01-20", "Mona 131000", "pass")
        self.record("EI-B1-131000", "EB-B131000", "2027-02-01", "mona  131000", "fail")
        self.record("EI-A2-131000", "EB-A131000", "2027-02-08", "Omar131000", "pass")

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
                "interval_basis": "site program131000",
                "decided_by": "Lead131000",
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
    ) -> None:
        self.post_ok(
            f"/electrical-board/{self.pk(installation_id)}",
            {
                "form": "inspect",
                "inspection_id": inspection_id,
                "inspected_date": day,
                "inspector": inspector,
                "result": result,
                "defect": "cover missing131000" if result == "fail" else "",
                "notes": "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request(
            "GET", f"/electrical-inspector-board?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_inspector_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "inspectors: 2",
            "live inspections: 3",
            "pass: 2",
            "fail: 1",
            "pass share: 66.67%",
            "50.00%",
            "EB-B131000",
            "9 days",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/electrical-inspector-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        header = rows[0]
        live_at = header.index("live_inspections")
        self.assertEqual(sum(int(r[live_at]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 131000"), 1)
        mona = next(r for r in rows[1:] if "Mona 131000" in r)
        self.assertEqual(mona[live_at], "2")
        self.assertEqual(mona[header.index("pass_share")], "50.00%")
        self.assertEqual(mona[header.index("installations")], "2")
        self.assertEqual(mona[header.index("sites")], "2")
        self.record("EI-B2-131000", "EB-B131000", "2027-02-09", "MONA 131000", "pass")
        moved = self.board()
        self.assertIn("inspectors: 2", moved)
        self.assertIn("live inspections: 4", moved)
        self.assertIn("pass: 3", moved)
        self.assertIn("pass share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
