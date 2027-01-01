"""Electrical installation dated outside its site's life is refused.

Hand calculation first (today 2027-01-11): Alpha110000 opened
2026-12-01 and closed 2027-01-08. EL-110000 in service
2027-01-07, interval 30 days, stands (live 1); its pass
inspection 2027-01-08 stands (inspections 1, next due
2027-02-07). An inspection or a new installation dated
2027-01-09 is after closure: refused naming Alpha110000 and
2027-01-08, counts stand. Beta110000 opened 2027-01-05: an
installation in service 2027-01-04 is refused naming the
opening; EL-110002 in service 2027-01-06 with a 2027-01-09
pass inspection stands (live 2, inspections 2, due 2027-02-08).
Closing Beta110000 at 2027-01-08 would strand that inspection,
so closure is refused naming the electrical inspection and
Beta110000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalSiteLifeWd110000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha110000", "2026-12-01"),
            ("Beta110000", "2027-01-05"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def install(
        self, installation_id: str, site_id: str, in_service: str
    ) -> dict[str, str]:
        return {
            "installation_id": installation_id,
            "site_id": site_id,
            "kind": "distribution_panel",
            "location": f"Block {installation_id}",
            "interval_days": "30",
            "interval_basis": "site electrical plan110000",
            "decided_by": "Mona110000",
            "in_service_date": in_service,
            "notes": "",
        }

    def inspect(self, inspection_id: str, inspected: str) -> dict[str, str]:
        return {
            "form": "inspect",
            "inspection_id": inspection_id,
            "inspected_date": inspected,
            "inspector": "Omar110000",
            "result": "pass",
            "defect": "",
            "notes": "",
        }

    def test_installation_and_inspection_outside_site_life_refused(self) -> None:
        self.post_ok("/electrical-board", self.install("EL-110000", "1", "2027-01-07"))
        self.post_ok("/electrical-board/1", self.inspect("EI-110000", "2027-01-08"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished110000"},
        )
        self.refused(
            "/electrical-board/1",
            self.inspect("EI-110001", "2027-01-09"),
            "Alpha110000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM electrical_inspections"), [(1,)]
        )
        self.refused(
            "/electrical-board",
            self.install("EL-110001", "1", "2027-01-09"),
            "Alpha110000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM electrical_installations WHERE withdrawn=0"),
            [(1,)],
        )
        self.refused(
            "/electrical-board",
            self.install("EL-110003", "2", "2027-01-04"),
            "Beta110000",
            "2027-01-05",
        )
        self.post_ok("/electrical-board", self.install("EL-110002", "2", "2027-01-06"))
        self.post_ok("/electrical-board/2", self.inspect("EI-110002", "2027-01-09"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM electrical_installations WHERE withdrawn=0"),
            [(2,)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM electrical_inspections"), [(2,)]
        )
        status, _h, body = self.c.request("GET", "/electrical-board")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2027-02-07", body)
        self.assertIn("2027-02-08", body)
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished110000"},
            "electrical inspection",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])
        # Correcting the in-service date to before Beta110000
        # opened is the same refusal; the recorded date stands.
        fields = self.install("EL-110002", "2", "2027-01-04")
        fields.update(
            {
                "form": "correct",
                "reason": "date typo110000",
                "actor": "Mona110000",
                "event_date": "2027-01-11",
            }
        )
        self.refused("/electrical-board/2", fields, "Beta110000", "2027-01-05")
        self.assertEqual(
            self.sql("SELECT in_service_date FROM electrical_installations WHERE id=2"),
            [("2027-01-06",)],
        )


if __name__ == "__main__":
    unittest.main()
