"""Inspection/observation restore and reopen need a written reason (wd10600).

Hand calculation first (today 2027-01-11): one site, one done
inspection dated 2027-01-08, one open observation.
- Withdraw inspection "entered twice10600": withdrawn 1, audit 1 row.
- Restore blank: refused, still withdrawn 1, audit still 1 row.
- Restore "round confirmed10600": withdrawn 0 once, audit 2 rows,
  restored detail names both reasons.
- Withdraw observation "duplicate10600", restore blank refused,
  restore "sheet confirmed10600": withdrawn back to 0.
- Close "fixed10600", reopen blank refused (closed, note kept),
  reopen "guard removed10600": open, closure cleared, audit
  reopened detail names closure and reason.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionRestoreReasonWd10600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Quay10600",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-08",
                "inspector": "Sara10600",
                "area": "Steel",
                "status": "done",
            },
        )
        self.post_ok(
            "/inspections/1",
            {
                "form": "observation",
                "description": "Missing guardrail10600",
                "location": "Level 2",
                "severity": "high",
                "observer": "Sara10600",
                "observed_date": "2027-01-08",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def audit(self, entity: str) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT event, detail FROM audit_log "
            "WHERE entity=? AND entity_id='1' ORDER BY id",
            (entity,),
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def test_restore_and_reopen_need_written_reason(self) -> None:
        self.post_ok("/inspections/1/withdraw", {"reason": "entered twice10600"})
        self.assertEqual(self.sql("SELECT withdrawn FROM inspections"), [(1,)])
        self.assertEqual(
            self.audit("inspection"), [("withdrawn", "entered twice10600")]
        )

        _s, _h, body = self.c.post("/inspections/1/restore", {"reason": "  "})
        self.assertIn("reason", body.lower())
        self.assertEqual(self.sql("SELECT withdrawn FROM inspections"), [(1,)])
        self.assertEqual(
            self.audit("inspection"), [("withdrawn", "entered twice10600")]
        )

        self.post_ok("/inspections/1/restore", {"reason": "round confirmed10600"})
        self.assertEqual(self.sql("SELECT withdrawn FROM inspections"), [(0,)])
        self.assertEqual(
            self.audit("inspection"),
            [
                ("withdrawn", "entered twice10600"),
                (
                    "restored",
                    "withdraw was: entered twice10600 — round confirmed10600",
                ),
            ],
        )

        self.post_ok("/observations/1/withdraw", {"reason": "duplicate10600"})
        _s, _h, body = self.c.post("/observations/1/restore", {"reason": ""})
        self.assertIn("reason", body.lower())
        self.assertEqual(self.sql("SELECT withdrawn FROM observations"), [(1,)])
        self.post_ok("/observations/1/restore", {"reason": "sheet confirmed10600"})
        self.assertEqual(self.sql("SELECT withdrawn FROM observations"), [(0,)])

        self.post_ok("/observations/1/close", {"closure_note": "fixed10600"})
        _s, _h, body = self.c.post("/observations/1/reopen", {"reason": ""})
        self.assertIn("reason", body.lower())
        self.assertEqual(
            self.sql("SELECT status, closure_note FROM observations"),
            [("closed", "fixed10600")],
        )
        self.post_ok("/observations/1/reopen", {"reason": "guard removed10600"})
        self.assertEqual(
            self.sql("SELECT status, closure_note FROM observations"),
            [("open", "")],
        )
        self.assertEqual(
            self.audit("observation"),
            [
                ("withdrawn", "duplicate10600"),
                (
                    "restored",
                    "withdraw was: duplicate10600 — sheet confirmed10600",
                ),
                ("closed", "fixed10600"),
                ("reopened", "closure was: fixed10600 — guard removed10600"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
