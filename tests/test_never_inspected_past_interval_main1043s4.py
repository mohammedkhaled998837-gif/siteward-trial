"""Never-inspected electrical/tool past its interval named on Today.

Hand expectation, written before running. Today 2027-01-11.
EL1043S4 panel in service 2026-12-01, interval 30, never inspected:
due 2026-12-31, 11 days past due, named on Today as never
inspected until a first inspection is recorded.
TL1043S4 grinder in service 2026-12-12, interval 30, never
inspected: due 2027-01-11, named due today as never inspected.
ELB1043S4 in service 2027-01-05 interval 30 never inspected due
2027-02-04: absent. TLB1043S4 passed 2027-01-10 due 2027-02-09:
absent. Passing EL1043S4 on 2027-01-11 (next due 2027-02-10)
clears only EL1043S4; TL1043S4 stays named.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class NeverInspectedPastIntervalMain1043S4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1043S4",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def electrical(self, installation_id: str, in_service: str) -> None:
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": installation_id,
                "site_id": "1",
                "kind": "distribution_panel",
                "location": "Block A riser1043S4",
                "interval_days": "30",
                "interval_basis": "site electrical plan1043S4",
                "decided_by": "Mona1043S4",
                "in_service_date": in_service,
                "notes": "",
            },
        )

    def tool(self, tool_id: str, in_service: str) -> None:
        self.post_ok(
            "/tool-board",
            {
                "tool_id": tool_id,
                "site_id": "1",
                "kind": "power",
                "name": "angle grinder1043S4",
                "serial": f"SN-{tool_id}",
                "location": "Tool store1043S4",
                "interval_days": "30",
                "interval_basis": "site tool plan1043S4",
                "decided_by": "Mona1043S4",
                "in_service_date": in_service,
                "notes": "",
            },
        )

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_never_inspected_past_interval_named_on_today(self) -> None:
        self.electrical("EL1043S4", "2026-12-01")
        self.electrical("ELB1043S4", "2027-01-05")
        self.tool("TL1043S4", "2026-12-12")
        self.tool("TLB1043S4", "2026-12-01")
        self.post_ok(
            "/tool-board/2",
            {
                "form": "inspect",
                "inspection_id": "TI1043S4",
                "inspected_date": "2027-01-10",
                "inspector": "Omar1043S4",
                "result": "pass",
                "guard_state": "present",
                "defect": "",
                "notes": "",
            },
        )

        body = self.today()
        self.assertIn("EL1043S4", body)
        self.assertIn("2026-12-31", body)
        self.assertIn("TL1043S4", body)
        self.assertIn("never inspected", body)
        self.assertNotIn("ELB1043S4", body)
        self.assertNotIn("TLB1043S4", body)

        self.post_ok(
            "/electrical-board/1",
            {
                "form": "inspect",
                "inspection_id": "EI1043S4",
                "inspected_date": "2027-01-11",
                "inspector": "Omar1043S4",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        body = self.today()
        self.assertNotIn("EL1043S4", body)
        self.assertIn("TL1043S4", body)


if __name__ == "__main__":
    unittest.main()
