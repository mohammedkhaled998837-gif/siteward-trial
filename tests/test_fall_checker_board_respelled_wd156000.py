"""Fall checker board: a respelled checker is one checker.

Hand calculation first, as of 2027-02-10, today 2027-02-20:
"Mona 156000" checked FA-A156000 (Site A156000) ready
2027-01-20; the same checker respelled "mona  156000" checked
FA-B156000 (Site B156000) not_ready 2027-02-01; Omar156000
checked FA-A156000 ready 2027-02-08. Expected: checkers 2,
live checks 3, ready 2, not ready 1, ready share 66.67%; Mona
one row live 2 ready 1 not ready 1, 50.00%, areas 2, sites 2,
latest FA-B156000 not_ready 2027-02-01, 9 days before. CSV
header + 2 rows, live column sums to 3, "Mona 156000" once.
Recording "MONA 156000" checking FA-B156000 ready on
2027-02-09: live 4, ready 3, share 75.00%, checkers still 2.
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


class FallCheckerBoardRespelledWd156000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A156000", "Site B156000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Checker Co156000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.area("FA-A156000", 1)
        self.area("FA-B156000", 2)
        self.record("FC-A156000", "FA-A156000", "2027-01-20", "Mona 156000", "ready")
        self.record(
            "FC-B156000", "FA-B156000", "2027-02-01", "mona  156000", "not_ready"
        )
        self.record("FC-C156000", "FA-A156000", "2027-02-08", "Omar156000", "ready")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def pk(self, area_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM fall_areas WHERE area_id='{area_id}'")[0][0]
        )

    def area(self, area_id: str, site_id: int) -> None:
        self.post_ok(
            "/fall-board",
            {
                "area_id": area_id,
                "site_id": str(site_id),
                "location": f"Roof {area_id}",
                "protection_system": "guardrail system",
                "competent_person": "Lead156000",
                "check_interval_days": "7",
                "opened_date": "2027-01-04",
                "notes": "",
            },
        )

    def record(
        self, check_id: str, area_id: str, day: str, checker: str, result: str
    ) -> None:
        self.post_ok(
            f"/fall-board/{self.pk(area_id)}/check",
            {
                "check_id": check_id,
                "checked_date": day,
                "checked_by": checker,
                "result": result,
                "findings": "rail loose156000" if result == "not_ready" else "",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/fall-checker-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_checker_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "checkers: 2",
            "live checks: 3",
            "ready: 2",
            "not ready: 1",
            "ready share: 66.67%",
            "Mona 156000",
            "2 live · 1 ready · 1 not ready",
            "50.00%",
            "2 areas · 2 sites",
            "FA-B156000 not_ready on 2027-02-01, 9 days before",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  156000", body)
        status, _h, text = self.c.request("GET", f"/fall-checker-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 156000"), 1)
        self.record("FC-D156000", "FA-B156000", "2027-02-09", "MONA 156000", "ready")
        moved = self.board()
        self.assertIn("checkers: 2", moved)
        self.assertIn("live checks: 4", moved)
        self.assertIn("ready: 3", moved)
        self.assertIn("ready share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
