"""Tool or inspection dated outside its site's life refused (wd107000).

Hand calculation first (today 2027-01-11): Alpha107000 opened
2026-12-01 and closed 2027-01-08. TL-107000 in service
2027-01-07, interval 30 days, pass inspection 2027-01-08 stands:
live 1, inspections 1, next due 2027-02-07. An inspection dated
2027-01-09 is after closure: refused naming Alpha107000 and
2027-01-08, inspections stay 1. A new tool TL-107001 in service
2027-01-09 on Alpha107000 is refused the same way, live stays 1.
Beta107000 opened 2027-01-05: a tool in service 2027-01-04 is
refused naming Beta107000 and 2027-01-05. TL-107002 in service
2027-01-06 on Beta107000 stands (live 2) and its pass inspection
2027-01-09 stands (inspections 2, due 2027-02-08). Closing
Beta107000 at 2027-01-08 would strand that inspection, so closure
is refused naming the tool inspection and 2027-01-09 and
Beta107000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolSiteLifeWd107000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha107000", "2026-12-01"),
            ("Beta107000", "2027-01-05"),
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

    def tool(self, tool_id: str, site_id: str, in_service: str) -> dict[str, str]:
        return {
            "tool_id": tool_id,
            "site_id": site_id,
            "kind": "power",
            "name": f"angle grinder{tool_id}",
            "serial": f"SN{tool_id}",
            "location": f"Tool store{tool_id}",
            "interval_days": "30",
            "interval_basis": "site tool plan107000",
            "decided_by": "Mona107000",
            "in_service_date": in_service,
            "notes": "",
        }

    def inspect_fields(self, inspection_id: str, inspected: str) -> dict[str, str]:
        return {
            "form": "inspect",
            "inspection_id": inspection_id,
            "inspected_date": inspected,
            "inspector": "Omar107000",
            "result": "pass",
            "guard_state": "present",
            "defect": "",
            "notes": "",
        }

    def pk(self, tool_id: str) -> int:
        return int(self.sql(f"SELECT id FROM tools WHERE tool_id='{tool_id}'")[0][0])

    def test_tool_and_inspection_outside_site_life_refused(self) -> None:
        self.post_ok("/tool-board", self.tool("TL-107000", "1", "2027-01-07"))
        self.post_ok(
            f"/tool-board/{self.pk('TL-107000')}",
            self.inspect_fields("TI-107000-1", "2027-01-08"),
        )
        _s, _h, page = self.c.request("GET", "/tool-board")
        self.assertIn("2027-02-07", str(page))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished107000"},
        )
        self.refused(
            f"/tool-board/{self.pk('TL-107000')}",
            self.inspect_fields("TI-107000-2", "2027-01-09"),
            "Alpha107000",
            "2027-01-08",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM tool_inspections"), [(1,)])
        self.refused(
            "/tool-board",
            self.tool("TL-107001", "1", "2027-01-09"),
            "Alpha107000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM tools WHERE withdrawn=0"), [(1,)]
        )
        self.refused(
            "/tool-board",
            self.tool("TL-107003", "2", "2027-01-04"),
            "Beta107000",
            "2027-01-05",
        )
        self.post_ok("/tool-board", self.tool("TL-107002", "2", "2027-01-06"))
        self.post_ok(
            f"/tool-board/{self.pk('TL-107002')}",
            self.inspect_fields("TI-107002-1", "2027-01-09"),
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM tools WHERE withdrawn=0"), [(2,)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM tool_inspections"), [(2,)])
        _s, _h, page = self.c.request("GET", "/tool-board")
        self.assertIn("2027-02-08", str(page))
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished107000"},
            "tool inspection",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
