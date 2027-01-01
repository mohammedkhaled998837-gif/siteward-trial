"""Hours correction resubmitted with the recorded value.

Worked figures first (today 2027-04-15): January 2027 site hours
8000. Payroll finds 400 hours missing, so the entry is corrected
8000 -> 8400 and the audit log holds exactly one edit. Sending
the same correction form again (8400, and 8400.00, the same
hours) changes nothing, so it is refused by name and no second
audit row is written; submitting the recorded 8000 before any
correction is refused the same way. The January total stands at
8400 either way.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HoursSameCorrectionWd2660Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Hours Co2660",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2660",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2660",
                "is_establishment": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
            },
        )
        self.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "hours-jan.csv",
                    (
                        b"site,period_start,period_end,hours_worked\n"
                        b"Alpha Yard2660,2027-01-01,2027-01-31,8000\n"
                    ),
                )
            },
            ok200=True,
        )
        self.entry = self.sql("SELECT id FROM hours_entries")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post(
        self,
        path: str,
        fields: dict[str, str],
        files: dict[str, Any] | None = None,
        ok200: bool = False,
    ) -> str:
        status, _headers, body = self.c.post(path, fields, files=files)
        allowed = ("303", "200") if ok200 else ("303",)
        self.assertTrue(status.startswith(allowed), (path, status, body[:400]))
        return str(body)

    def edits(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT detail FROM audit_log WHERE entity='hours entry' "
            "AND entity_id=? AND event='edited'",
            (str(self.entry),),
        )

    def hours(self) -> str:
        return str(
            self.sql("SELECT hours FROM hours_entries WHERE id=?", (self.entry,))[0][0]
        )

    def test_same_correction_refused_audit_once(self) -> None:
        # The recorded value sent back unchanged: refused, no audit.
        body = self.post(f"/hours/{self.entry}/edit", {"hours": "8000"}, ok200=True)
        self.assertIn("already stands", body)
        self.assertEqual(self.hours(), "8000")
        self.assertEqual(self.edits(), [])
        # The real payroll correction: 8000 -> 8400, one audit row.
        self.post(f"/hours/{self.entry}/edit", {"hours": "8400"})
        self.assertEqual(self.hours(), "8400")
        self.assertEqual(self.edits(), [("8000 -> 8400",)])
        # The same form again, both spellings: refused, audit once.
        for spelling in ("8400", "8400.00"):
            body = self.post(
                f"/hours/{self.entry}/edit", {"hours": spelling}, ok200=True
            )
            self.assertIn("already stands", body)
            self.assertEqual(self.hours(), "8400")
            self.assertEqual(self.edits(), [("8000 -> 8400",)])


if __name__ == "__main__":
    unittest.main()
