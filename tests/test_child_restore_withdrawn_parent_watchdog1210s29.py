"""Check/inspection restored onto a withdrawn kit/excavation.

Hand numbers first (today 2027-01-11, Alpha1210S29 opened
2026-12-01):
- Kit FA-1210S29 placed 2026-12-02, interval 7: checks
  2027-01-04 complete and 2027-01-09 missing bandages1210s29:
  live 2, latest missing, next due 2027-01-16, incomplete.
  Withdraw Jan-09 check (live 1), withdraw kit, restore check:
  refused naming FA-1210S29 withdrawn, live stays 1. Restore
  kit: live still 1, next due 2027-01-11, not incomplete.
  Restore check on live kit: live 2, next due 2027-01-16.
- Excavation EX-1210S29 opened 2027-01-05, depth 4,
  none_under_5ft: inspections 2027-01-06 safe_to_enter and
  2027-01-09 hazard_found: live 2, latest hazard. Withdraw
  Jan-09 inspection (live 1), withdraw excavation, restore
  inspection: refused naming EX-1210S29 withdrawn, live 1.
  Restore excavation: live still 1. Restore inspection:
  live 2, latest hazard_found.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChildRestoreWithdrawnParentWatchdog1210s29Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S29",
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

    def event(self, form: str, **extra: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": "entered in error1210s29",
            "actor": "Dana1210S29",
            "event_date": "2027-01-11",
            **extra,
        }

    def test_restore_child_onto_withdrawn_parent_refused(self) -> None:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-1210S29",
                "site_id": "1",
                "location": "Gate cabin1210s29",
                "contents": "bandages1210s29",
                "responsible": "Mona1210S29",
                "placed_date": "2026-12-02",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        kit_pk = int(self.sql("SELECT id FROM first_aid_kits")[0][0])
        for checked, result, missing in (
            ("2027-01-04", "complete", ""),
            ("2027-01-09", "missing", "bandages1210s29"),
        ):
            self.post_ok(
                f"/first-aid/{kit_pk}",
                {
                    "form": "check",
                    "checked_date": checked,
                    "checked_by": "Mona1210S29",
                    "result": result,
                    "missing_items": missing,
                    "notes": "",
                },
            )
        check_pk = int(
            self.sql("SELECT id FROM first_aid_checks WHERE checked_date='2027-01-09'")[
                0
            ][0]
        )
        live_checks = "SELECT COUNT(*) FROM first_aid_checks WHERE withdrawn=0"
        self.assertEqual(self.sql(live_checks), [(2,)])
        self.post_ok(
            f"/first-aid/{kit_pk}",
            self.event("withdraw_check", check_id=str(check_pk)),
        )
        self.assertEqual(self.sql(live_checks), [(1,)])
        self.post_ok(f"/first-aid/{kit_pk}", self.event("withdraw"))
        _status, _h, body = self.c.post(
            f"/first-aid/{kit_pk}",
            self.event("restore_check", check_id=str(check_pk)),
        )
        self.assertIn("FA-1210S29", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.sql(live_checks), [(1,)])
        self.post_ok(f"/first-aid/{kit_pk}", self.event("restore"))
        self.assertEqual(self.sql(live_checks), [(1,)])
        self.post_ok(
            f"/first-aid/{kit_pk}",
            self.event("restore_check", check_id=str(check_pk)),
        )
        self.assertEqual(self.sql(live_checks), [(2,)])

        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-1210S29",
                "site_id": "1",
                "location": "North trench1210s29",
                "depth_feet": "4",
                "protective_system": "none_under_5ft",
                "system_detail": "",
                "opened_date": "2027-01-05",
                "notes": "",
            },
        )
        ex_pk = int(self.sql("SELECT id FROM excavations")[0][0])
        for inspected, result, findings in (
            ("2027-01-06", "safe_to_enter", ""),
            ("2027-01-09", "hazard_found", "water1210s29 in trench"),
        ):
            self.post_ok(
                f"/excavations/{ex_pk}",
                {
                    "form": "inspect",
                    "inspected_date": inspected,
                    "competent_person": "Mona1210S29",
                    "result": result,
                    "findings": findings,
                    "precautions": "",
                    "notes": "",
                },
            )
        insp_pk = int(
            self.sql(
                "SELECT id FROM excavation_inspections "
                "WHERE inspected_date='2027-01-09'"
            )[0][0]
        )
        live_insp = "SELECT COUNT(*) FROM excavation_inspections WHERE withdrawn=0"
        self.assertEqual(self.sql(live_insp), [(2,)])
        self.post_ok(
            f"/excavations/{ex_pk}",
            self.event("withdraw_inspection", inspection_id=str(insp_pk)),
        )
        self.assertEqual(self.sql(live_insp), [(1,)])
        self.post_ok(f"/excavations/{ex_pk}", self.event("withdraw"))
        _status, _h, body = self.c.post(
            f"/excavations/{ex_pk}",
            self.event("restore_inspection", inspection_id=str(insp_pk)),
        )
        self.assertIn("EX-1210S29", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.sql(live_insp), [(1,)])
        self.post_ok(f"/excavations/{ex_pk}", self.event("restore"))
        self.assertEqual(self.sql(live_insp), [(1,)])
        self.post_ok(
            f"/excavations/{ex_pk}",
            self.event("restore_inspection", inspection_id=str(insp_pk)),
        )
        self.assertEqual(self.sql(live_insp), [(2,)])
        self.assertEqual(
            self.sql(
                "SELECT result FROM excavation_inspections WHERE withdrawn=0 "
                "ORDER BY inspected_date DESC, id DESC LIMIT 1"
            ),
            [("hazard_found",)],
        )
