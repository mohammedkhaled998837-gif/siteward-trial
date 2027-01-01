"""Tool restored outside site life (watchdog0808c7).

Hand calculation first (today 2027-01-11): Alpha0808C7 opened
2026-12-01, tool TL-A0808C7 in service 2027-01-09. The tool is
withdrawn, then Alpha0808C7 closes 2027-01-08 (a withdrawn tool
does not block closure). Restoring it is refused naming
Alpha0808C7 and 2027-01-08; it stays withdrawn and live tools at
Alpha0808C7 stay 0. Control: Beta0808C7 opened 2026-12-01, tool
TL-B0808C7 in service 2027-01-07; withdrawn, Beta0808C7 closes
2027-01-08, restore stands (inside site life): live tools at
Beta0808C7 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolRestoreSiteLifeWatchdog0808c7Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0808C7", "Beta0808C7"):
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

    def tool(self, tool_id: str, site_id: str, in_service: str, serial: str) -> int:
        self.post_ok(
            "/tool-board",
            {
                "tool_id": tool_id,
                "site_id": site_id,
                "kind": "hand",
                "name": "Hammer0808C7",
                "serial": serial,
                "location": "Store0808C7",
                "interval_days": "30",
                "interval_basis": "site program0808C7",
                "decided_by": "Mona0808C7",
                "in_service_date": in_service,
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM tools WHERE tool_id='" + tool_id + "'")[0][0]
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/tool-board/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0808C7",
                "actor": "Dana0808C7",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0808C7"},
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.tool("TL-A0808C7", "1", "2027-01-09", "SN-A0808C7")
        self.withdraw(pk)
        self.close(1)
        status, _h, body = self.c.post(
            f"/tool-board/{pk}",
            {
                "form": "restore",
                "reason": "roster confirmed0808C7",
                "actor": "Dana0808C7",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0808C7", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM tools WHERE site_id=1 AND withdrawn=0"),
            [(0,)],
        )

        pk = self.tool("TL-B0808C7", "2", "2027-01-07", "SN-B0808C7")
        self.withdraw(pk)
        self.close(2)
        self.post_ok(
            f"/tool-board/{pk}",
            {
                "form": "restore",
                "reason": "roster confirmed0808C7",
                "actor": "Dana0808C7",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM tools WHERE site_id=2 AND withdrawn=0"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
