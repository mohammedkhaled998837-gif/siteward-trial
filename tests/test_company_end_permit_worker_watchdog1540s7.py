"""A company cannot end before a permit naming its worker.

Hand calculation first (today 2027-01-11, site opened
2026-12-01): Sub1540S7 worker W1540S7 hired 2026-12-01.
Permit HW1540S7 under Own1540S7 naming W1540S7 starts
2027-01-10T09:00: permits 1, open 1. Ending Sub1540S7 on
2027-01-08 is refused naming 1 permit(s) naming its worker(s)
latest 2027-01-10; ended_date stays empty. Ending on
2027-01-10, the permit start day itself, stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyEndPermitWorker1540S7Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name,opened_date) VALUES('Alpha1540S7','2026-12-01')"
        )
        conn.execute("INSERT INTO companies(name,kind) VALUES('Own1540S7','own')")
        conn.execute(
            "INSERT INTO companies(name,kind) VALUES('Sub1540S7','subcontractor')"
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,hire_date,"
            "employment_type,company_id) VALUES('W1540S7','Mona1540S7',1,"
            "'2026-12-01','subcontractor',2)"
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": "HW1540S7",
                "type": "hot_work",
                "site": "Alpha1540S7",
                "location": "Bay1540S7",
                "company_id": "Own1540S7",
                "issued_by": "Sara1540S7",
                "starts_at": "2027-01-10T09:00",
                "ends_at": "2027-01-10T17:00",
                "workers": "W1540S7",
                "controls": "firewatch1540s7",
            },
        )
        self.assertEqual(status, "303 See Other", body)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_company_end_before_permit_naming_worker_refused(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(1,)]
        )
        _status, _h, body = self.c.post(
            "/companies/2/end",
            {"ended_date": "2027-01-08", "reason": "work done1540s7"},
        )
        body = str(body)
        self.assertIn("permit", body)
        self.assertIn("2027-01-10", body)
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=2"), [("",)]
        )

        status, _h, body = self.c.post(
            "/companies/2/end",
            {"ended_date": "2027-01-10", "reason": "work done1540s7"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, str(body)[-400:]))
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=2"),
            [("2027-01-10",)],
        )


if __name__ == "__main__":
    unittest.main()
