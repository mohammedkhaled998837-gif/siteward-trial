"""Tool inspection on a withdrawn tool (watchdog1210-site-28).

Hand calculation first (today 2027-01-11): Alpha1210S28 opened
2026-12-01, tool TL-1210S28 in service 2027-01-04, interval 30.
TI-A1210S28 inspected 2027-01-06 and TI-B1210S28 inspected
2027-01-07, both Omar1210S28 pass, guard present. Withdraw TI-A,
then withdraw the tool: live tools 0, live inspections 1 (TI-B).
Restoring TI-A onto the withdrawn tool is refused naming
TL-1210S28; TI-A stays withdrawn, live inspections still 1.
Correcting TI-B's inspector to Sara1210S28 while the tool is
withdrawn is refused naming TL-1210S28; inspector stays
Omar1210S28. Control: restore the tool (live tools 1), restoring
TI-A then stands (live inspections 2) and correcting TI-B then
stands (inspector Sara1210S28).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolInspectionWithdrawnToolTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S28",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/tool-board",
            {
                "tool_id": "TL-1210S28",
                "site_id": "1",
                "kind": "hand",
                "name": "Hammer1210S28",
                "serial": "SN-1210S28",
                "location": "Store1210S28",
                "interval_days": "30",
                "interval_basis": "site program1210S28",
                "decided_by": "Mona1210S28",
                "in_service_date": "2027-01-04",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM tools")[0][0])
        for inspection_id, day in (
            ("TI-A1210S28", "2027-01-06"),
            ("TI-B1210S28", "2027-01-07"),
        ):
            self.post_ok(
                f"/tool-board/{self.pk}",
                {
                    "form": "inspect",
                    "inspection_id": inspection_id,
                    "inspected_date": day,
                    "inspector": "Omar1210S28",
                    "result": "pass",
                    "guard_state": "present",
                    "defect": "",
                    "notes": "",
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

    def act(self, form: str, **extra: str) -> tuple[str, str]:
        fields = {
            "form": form,
            "reason": "checked1210S28",
            "actor": "Dana1210S28",
            "event_date": "2027-01-11",
        }
        fields.update(extra)
        status, _h, body = self.c.post(f"/tool-board/{self.pk}", fields)
        return str(status), str(body)

    def live(self) -> tuple[int, int]:
        return (
            int(self.sql("SELECT COUNT(*) FROM tools WHERE withdrawn=0")[0][0]),
            int(
                self.sql("SELECT COUNT(*) FROM tool_inspections WHERE withdrawn=0")[0][
                    0
                ]
            ),
        )

    def test_restore_and_correct_on_withdrawn_tool_refused(self) -> None:
        insp_a, insp_b = (
            int(r[0]) for r in self.sql("SELECT id FROM tool_inspections ORDER BY id")
        )
        status, _ = self.act("withdraw_inspection", inspection_pk=str(insp_a))
        self.assertTrue(status.startswith("303"), status)
        status, _ = self.act("withdraw")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), (0, 1))

        status, body = self.act("restore_inspection", inspection_pk=str(insp_a))
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("TL-1210S28", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.live(), (0, 1))

        status, body = self.act(
            "correct_inspection",
            inspection_pk=str(insp_b),
            inspected_date="2027-01-07",
            inspector="Sara1210S28",
            result="pass",
            guard_state="present",
            defect="",
            notes="",
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("TL-1210S28", body)
        self.assertEqual(
            self.sql("SELECT inspector FROM tool_inspections WHERE id=" + str(insp_b)),
            [("Omar1210S28",)],
        )

        status, _ = self.act("restore")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), (1, 1))
        status, _ = self.act("restore_inspection", inspection_pk=str(insp_a))
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), (1, 2))
        status, _ = self.act(
            "correct_inspection",
            inspection_pk=str(insp_b),
            inspected_date="2027-01-07",
            inspector="Sara1210S28",
            result="pass",
            guard_state="present",
            defect="",
            notes="",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT inspector FROM tool_inspections WHERE id=" + str(insp_b)),
            [("Sara1210S28",)],
        )


if __name__ == "__main__":
    unittest.main()
