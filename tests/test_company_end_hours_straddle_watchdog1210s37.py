"""Ending a company inside a standing hours period is refused.

Hand numbers first (today 2027-01-11, site Alpha1210S37 opened
2026-12-01, company Sub1210S37, worker W1210S37 hired 2026-12-01):
- Import worker hours 2027-01-01 to 2027-01-10, 80 hours: 1 entry.
- Ending Sub1210S37 on 2027-01-05, inside that period, leaves
  hours dated after the engagement ended, the state the hours
  import refuses whole; it must be refused naming 1 hours
  entr(ies) latest 2027-01-10, ended_date stays empty, hours 80.
- Control: ending on 2027-01-10, the period end itself, stands.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyEndHoursStraddleWatchdog1210s37Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "company_name": "Sub1210S37 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S37",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/companies",
            {
                "name": "Sub1210S37",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel1210s37",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name, site_id, "
            "hire_date, company_id) VALUES('W1210S37','Mona1210S37',1,"
            "'2026-12-01',(SELECT id FROM companies "
            "WHERE name='Sub1210S37'))"
        )
        conn.commit()
        conn.close()
        self.cid = self.sql("SELECT id FROM companies WHERE name='Sub1210S37'")[0][0]
        csv_text = (
            "employee_id,site,period_start,period_end,hours_worked\n"
            "W1210S37,Alpha1210S37,2027-01-01,2027-01-10,80\n"
        )
        status, _h, body = self.c.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("hours1210s37.csv", csv_text.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-600:]))
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(
            self.sql("SELECT period_start, period_end, hours FROM hours_entries"),
            [("2027-01-01", "2027-01-10", "80")],
            body[-600:],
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

    def test_end_inside_hours_period_refused_on_period_end_stands(self) -> None:
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-05", "reason": "done1210s37"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("1 hours entr(ies) (latest 2027-01-10)", body)
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("",)],
        )
        self.assertEqual(self.sql("SELECT hours FROM hours_entries"), [("80",)])
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-10", "reason": "done1210s37"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={self.cid}"),
            [("2027-01-10",)],
        )
        self.assertEqual(self.sql("SELECT hours FROM hours_entries"), [("80",)])


if __name__ == "__main__":
    unittest.main()
