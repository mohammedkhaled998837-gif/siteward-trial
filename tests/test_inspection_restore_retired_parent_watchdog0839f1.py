"""Inspection restored under a retired/withdrawn parent is refused.

Hand calculation first (today 2027-01-11, site Alpha0839F1 opened
2026-12-01):
- Equipment EQ-0839F1 ladder, interval 7 days, inspection pass
  2027-01-10 by Mona0839F1: live inspections 1, cleared 1, next
  due 2027-01-17. Void it: live 0. Retire the item: retired 1.
  Restoring the inspection while retired is refused naming
  EQ-0839F1; live stays 0 and the void reason is kept. Restoring
  the item, then the inspection: live 1 once, cleared 1.
- Electrical EL-0839F1 interval 7 days, in service 2026-12-01,
  inspection EI-0839F1 pass 2027-01-04 by Mona0839F1: live
  inspections 1, next due 2027-01-11. Withdraw the inspection:
  live 0. Withdraw the installation: withdrawn 1. Restoring the
  inspection while withdrawn is refused naming EL-0839F1; live
  stays 0. Restoring the installation, then the inspection:
  live 1 once.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionRestoreRetiredParentWatchdog0839F1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0839F1",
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

    def test_equipment_inspection_restore_under_retired_item_refused(self) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": "EQ-0839F1",
                "kind": "ladder",
                "description": "ladder0839f1",
                "site": "Alpha0839F1",
                "basis": "days",
                "interval_days": "7",
            },
        )
        pk = self.sql("SELECT id FROM equipment_items")[0][0]
        self.post_ok(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Mona0839F1",
                "result": "pass",
                "notes": "",
            },
        )
        live = "SELECT COUNT(*) FROM equipment_inspections WHERE void_reason=''"
        self.assertEqual(self.sql(live), [(1,)])
        insp = self.sql("SELECT id FROM equipment_inspections")[0][0]
        self.post_ok(
            f"/equipment/inspection/{insp}/void",
            {"reason": "wrong ladder0839f1"},
        )
        self.assertEqual(self.sql(live), [(0,)])
        self.post_ok(f"/equipment/{pk}/retire", {"reason": "scrapped0839f1"})

        _s, _h, body = self.c.post(
            f"/equipment/inspection/{insp}/restore",
            {"reason": "it was this ladder0839f1"},
        )
        self.assertIn("EQ-0839F1", body)
        self.assertIn("retired", body)
        self.assertEqual(self.sql(live), [(0,)])
        self.assertEqual(
            self.sql("SELECT void_reason FROM equipment_inspections"),
            [("wrong ladder0839f1",)],
        )

        self.post_ok(f"/equipment/{pk}/restore", {"reason": "not scrapped0839f1"})
        self.post_ok(
            f"/equipment/inspection/{insp}/restore",
            {"reason": "it was this ladder0839f1"},
        )
        self.assertEqual(self.sql(live), [(1,)])
        status, _h, body = self.c.request("GET", "/equipment")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("cleared: 1", body)

    def test_electrical_inspection_restore_under_withdrawn_refused(self) -> None:
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": "EL-0839F1",
                "site_id": "1",
                "kind": "distribution_panel",
                "location": "Gate cabin0839f1",
                "interval_days": "7",
                "interval_basis": "site electrical plan0839f1",
                "decided_by": "Omar0839F1",
                "in_service_date": "2026-12-01",
                "notes": "",
            },
        )
        self.post_ok(
            "/electrical-board/1",
            {
                "form": "inspect",
                "inspection_id": "EI-0839F1",
                "inspected_date": "2027-01-04",
                "inspector": "Mona0839F1",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        live = "SELECT COUNT(*) FROM electrical_inspections WHERE withdrawn=0"
        self.assertEqual(self.sql(live), [(1,)])
        for form, reason in (
            ("withdraw_inspection", "wrong panel0839f1"),
            ("withdraw", "panel removed0839f1"),
        ):
            fields = {
                "form": form,
                "reason": reason,
                "actor": "Lead0839F1",
                "event_date": "2027-01-11",
            }
            if form == "withdraw_inspection":
                fields["inspection_pk"] = "1"
            self.post_ok("/electrical-board/1", fields)
        self.assertEqual(self.sql(live), [(0,)])
        self.assertEqual(
            self.sql("SELECT withdrawn FROM electrical_installations"), [(1,)]
        )

        _s, _h, body = self.c.post(
            "/electrical-board/1",
            {
                "form": "restore_inspection",
                "inspection_pk": "1",
                "reason": "sheet confirmed0839f1",
                "actor": "Lead0839F1",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("EL-0839F1", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.sql(live), [(0,)])

        self.post_ok(
            "/electrical-board/1",
            {
                "form": "restore",
                "reason": "panel back0839f1",
                "actor": "Lead0839F1",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            "/electrical-board/1",
            {
                "form": "restore_inspection",
                "inspection_pk": "1",
                "reason": "sheet confirmed0839f1",
                "actor": "Lead0839F1",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.sql(live), [(1,)])


if __name__ == "__main__":
    unittest.main()
