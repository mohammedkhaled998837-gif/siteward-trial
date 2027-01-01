"""First-aid check restored after its site closed (watchdog0825e2).

Hand calculation first (today 2027-01-11): Alpha0825E2 opened
2026-12-01, kit FA-A0825E2 placed 2026-12-02, interval 7 days,
Mona0825E2; check 2027-01-09 complete by Mona0825E2: live
checks 1. Withdraw it (entered twice0825e2, Dana0825E2,
2027-01-10): live 0. Close Alpha0825E2 on 2027-01-08 (kit
inside site life, Jan-09 check withdrawn, so closure stands):
live 0. Restoring the check is refused naming Alpha0825E2 and
2027-01-08, because 2027-01-09 is after closure; it stays
withdrawn, live 0. Control: Beta0825E2 opened 2026-12-01, kit
FA-B0825E2 placed 2026-12-02, check 2027-01-07 complete;
withdrawn, Beta0825E2 closes 2027-01-08, restore stands
(2027-01-07 inside site life): live checks 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidCheckRestoreSiteLifeWatchdog0825e2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0825E2", "Beta0825E2"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def kit_with_check(
        self, kit_id: str, site_id: str, checked: str
    ) -> tuple[int, int]:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": site_id,
                "location": "Gate cabin0825e2",
                "contents": "bandages0825e2",
                "responsible": "Mona0825E2",
                "placed_date": "2026-12-02",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        pk = int(
            self.sql("SELECT id FROM first_aid_kits WHERE kit_id='" + kit_id + "'")[0][
                0
            ]
        )
        self.post_ok(
            f"/first-aid/{pk}",
            {
                "form": "check",
                "checked_date": checked,
                "checked_by": "Mona0825E2",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        check_id = int(
            self.sql(f"SELECT id FROM first_aid_checks WHERE kit_pk={pk}")[0][0]
        )
        return pk, check_id

    def event(self, form: str, check_id: int, event_date: str) -> dict[str, str]:
        return {
            "form": form,
            "check_id": str(check_id),
            "reason": "entered twice0825e2",
            "actor": "Dana0825E2",
            "event_date": event_date,
        }

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e2"},
        )

    def live(self, pk: int) -> list[tuple[Any, ...]]:
        return self.sql(
            f"SELECT COUNT(*) FROM first_aid_checks WHERE kit_pk={pk} AND withdrawn=0"
        )

    def test_restore_after_site_closed_refused_inside_stands(self) -> None:
        pk, check_id = self.kit_with_check("FA-A0825E2", "1", "2027-01-09")
        self.assertEqual(self.live(pk), [(1,)])
        self.post_ok(
            f"/first-aid/{pk}", self.event("withdraw_check", check_id, "2027-01-10")
        )
        self.assertEqual(self.live(pk), [(0,)])
        self.close(1)
        status, _h, body = self.c.post(
            f"/first-aid/{pk}", self.event("restore_check", check_id, "2027-01-11")
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0825E2", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live(pk), [(0,)])

        pk, check_id = self.kit_with_check("FA-B0825E2", "2", "2027-01-07")
        self.post_ok(
            f"/first-aid/{pk}", self.event("withdraw_check", check_id, "2027-01-10")
        )
        self.close(2)
        self.post_ok(
            f"/first-aid/{pk}", self.event("restore_check", check_id, "2027-01-11")
        )
        self.assertEqual(self.live(pk), [(1,)])


if __name__ == "__main__":
    unittest.main()
