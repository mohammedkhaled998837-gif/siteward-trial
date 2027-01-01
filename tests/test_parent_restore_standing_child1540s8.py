"""Parent restored reviving a standing child dated after closure.

Hand calculation first (today 2027-01-11): six sites opened
2026-12-01, each with one parent opened/in-service/erected
2027-01-05 and one standing child dated 2027-01-09. Withdraw
each parent, close each site 2027-01-08 (closure stands: the
child is hidden behind its withdrawn parent), then restore:
refused naming the site and 2027-01-08, live parents 0 of 6.
Control: fall area on Beta1540S8 opened 2027-01-05, check
2027-01-08 (closure day), withdraw, close 2027-01-08, restore
stands, live 1. Withdrawing the standing fall check on the
first site then lets its area restore, live 1 there.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

EVENT = {
    "reason": "entered twice1540s8",
    "actor": "Dana1540S8",
    "event_date": "2027-01-10",
}


class ParentRestoreStandingChild1540s8Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.names = [f"Site{i}1540S8" for i in range(1, 7)] + ["Beta1540S8"]
        for name in self.names:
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
                    "opened_date": "2026-12-01",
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

    def pk(self, table: str, col: str, value: str) -> int:
        return int(self.sql(f"SELECT id FROM {table} WHERE {col}='{value}'")[0][0])

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1540s8"},
        )

    def restore_refused(self, path: str, site_name: str) -> None:
        status, _h, body = self.c.post(path, {"form": "restore", **EVENT})
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        self.assertIn(site_name, str(body))
        self.assertIn("2027-01-08", str(body))

    def test_parent_restore_reviving_child_after_closure_refused(self) -> None:
        # 1 fall area + check 2027-01-09
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FA-1540S8",
                "site_id": "1",
                "location": "Roof edge1540s8",
                "protection_system": "guardrail",
                "competent_person": "Mona1540S8",
                "check_interval_days": "7",
                "opened_date": "2027-01-05",
                "notes": "",
            },
        )
        fall_pk = self.pk("fall_areas", "area_id", "FA-1540S8")
        self.post_ok(
            f"/fall-board/{fall_pk}/check",
            {
                "check_id": "FC-1540S8",
                "checked_date": "2027-01-09",
                "checked_by": "Mona1540S8",
                "result": "ready",
                "findings": "",
            },
        )
        # 2 GFCI item + test
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-1540S8",
                "site_id": "2",
                "location": "Gate1540s8",
                "description": "GFCI receptacle",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Mona1540S8",
                "in_service_date": "2027-01-05",
                "test_interval_months": "1",
                "notes": "",
            },
        )
        gfci_pk = self.pk("gfci_items", "item_id", "GF-1540S8")
        self.post_ok(
            f"/gfci/{gfci_pk}",
            {
                "form": "test",
                "tested_date": "2027-01-09",
                "tested_by": "Mona1540S8",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        # 3 tool + inspection
        self.post_ok(
            "/tool-board",
            {
                "tool_id": "TB-1540S8",
                "site_id": "3",
                "kind": "hand",
                "name": "Hammer1540S8",
                "serial": "SN1540S8",
                "location": "Store1540s8",
                "interval_days": "30",
                "interval_basis": "site program",
                "decided_by": "Mona1540S8",
                "in_service_date": "2027-01-05",
                "notes": "",
            },
        )
        tool_pk = self.pk("tools", "tool_id", "TB-1540S8")
        self.post_ok(
            f"/tool-board/{tool_pk}",
            {
                "form": "inspect",
                "inspection_id": "TI-1540S8",
                "inspected_date": "2027-01-09",
                "inspector": "Mona1540S8",
                "result": "pass",
                "guard_state": "present",
                "defect": "",
                "notes": "",
            },
        )
        # 4 electrical installation + inspection
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": "EL-1540S8",
                "site_id": "4",
                "kind": "distribution_panel",
                "location": "Riser1540s8",
                "interval_days": "30",
                "interval_basis": "site plan",
                "decided_by": "Mona1540S8",
                "in_service_date": "2027-01-05",
                "notes": "",
            },
        )
        elec_pk = self.pk("electrical_installations", "installation_id", "EL-1540S8")
        self.post_ok(
            f"/electrical-board/{elec_pk}",
            {
                "form": "inspect",
                "inspection_id": "EI-1540S8",
                "inspected_date": "2027-01-09",
                "inspector": "Mona1540S8",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        # 5 scaffold + inspection
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-1540S8",
                "site_id": "5",
                "location": "Bay1540s8",
                "description": "tube and fitting",
                "erected_date": "2027-01-05",
                "competent_person": "Mona1540S8",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        scaf_pk = self.pk("scaffolds", "tag_id", "SC-1540S8")
        self.post_ok(
            f"/scaffolds/{scaf_pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-09",
                "competent_person": "Mona1540S8",
                "result": "pass",
                "findings": "",
            },
        )
        # 6 excavation + inspection
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-1540S8",
                "site_id": "6",
                "location": "Trench1540s8",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-05",
                "notes": "",
            },
        )
        exc_pk = self.pk("excavations", "excavation_id", "EX-1540S8")
        self.post_ok(
            f"/excavations/{exc_pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-09",
                "competent_person": "Mona1540S8",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )

        parents = [
            (f"/fall-board/{fall_pk}", "fall_areas"),
            (f"/gfci/{gfci_pk}", "gfci_items"),
            (f"/tool-board/{tool_pk}", "tools"),
            (f"/electrical-board/{elec_pk}", "electrical_installations"),
            (f"/scaffolds/{scaf_pk}", "scaffolds"),
            (f"/excavations/{exc_pk}", "excavations"),
        ]
        for i, (path, _table) in enumerate(parents, start=1):
            self.post_ok(path, {"form": "withdraw", **EVENT})
            self.close(i)
        for i, (path, table) in enumerate(parents, start=1):
            self.restore_refused(path, self.names[i - 1])
            self.assertEqual(
                self.sql(f"SELECT COUNT(*) FROM {table} WHERE withdrawn=0"),
                [(0,)],
                table,
            )

        # Control: closure-day check stands.
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FA-B1540S8",
                "site_id": "7",
                "location": "Roof edge B1540s8",
                "protection_system": "guardrail",
                "competent_person": "Mona1540S8",
                "check_interval_days": "7",
                "opened_date": "2027-01-05",
                "notes": "",
            },
        )
        beta_pk = self.pk("fall_areas", "area_id", "FA-B1540S8")
        self.post_ok(
            f"/fall-board/{beta_pk}/check",
            {
                "check_id": "FC-B1540S8",
                "checked_date": "2027-01-08",
                "checked_by": "Mona1540S8",
                "result": "ready",
                "findings": "",
            },
        )
        self.post_ok(f"/fall-board/{beta_pk}", {"form": "withdraw", **EVENT})
        self.close(7)
        status, _h, body = self.c.post(
            f"/fall-board/{beta_pk}", {"form": "restore", **EVENT}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_areas WHERE site_id=7 AND withdrawn=0"),
            [(1,)],
        )

        # Withdrawing the standing check lets the first area restore.
        check_pk = self.pk("fall_area_checks", "check_id", "FC-1540S8")
        self.post_ok(
            f"/fall-board/{fall_pk}",
            {"form": "check_withdraw", "check_pk": str(check_pk), **EVENT},
        )
        status, _h, body = self.c.post(
            f"/fall-board/{fall_pk}", {"form": "restore", **EVENT}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_areas WHERE site_id=1 AND withdrawn=0"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
