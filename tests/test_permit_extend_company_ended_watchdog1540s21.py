"""Extending a permit past its company's engagement end refused.

Hand calculation first (today 2027-01-11, site Alpha1540S21 opened
2026-12-01): Steel1540S21 ends its engagement 2027-01-12, worker
E1540S21 belongs to Steel1540S21. PT-A1540S21 under Steel1540S21
and PT-B1540S21 under Other1540S21 naming E1540S21 both start
2027-01-11T08:00 and end 2027-01-12T16:00: open permits 2.
Extending either to 2027-01-13T16:00 would authorize work on
2027-01-13 for a company no longer engaged then, as extending past
a site closure authorizes work at a closed site: refused naming
Steel1540S21 and 2027-01-12, both ends stand, extended events 0.
Control: extending PT-A1540S21 to 2027-01-12T17:00, later on the
engagement's last day itself, stands, extended events 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitExtendCompanyEndedWatchdog1540S21Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name,opened_date) VALUES('Alpha1540S21','2026-12-01')"
        )
        conn.execute(
            "INSERT INTO companies(name,kind) VALUES('Steel1540S21','subcontractor')"
        )
        conn.execute(
            "INSERT INTO companies(name,kind) VALUES('Other1540S21','subcontractor')"
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,hire_date,"
            "employment_type,company_id) VALUES('E1540S21','Sara1540S21',1,"
            "'2026-12-01','subcontractor',1)"
        )
        conn.commit()
        conn.close()
        for permit_id, company, location in (
            ("PT-A1540S21", "Steel1540S21", "Bay A 1540S21"),
            ("PT-B1540S21", "Other1540S21", "Bay B 1540S21"),
        ):
            status, _h, body = self.c.post(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "hot_work",
                    "site": "Alpha1540S21",
                    "location": location,
                    "company_id": company,
                    "issued_by": "Issuer1540S21",
                    "starts_at": "2027-01-11T08:00",
                    "ends_at": "2027-01-12T16:00",
                    "workers": "E1540S21",
                    "controls": "fire watch present",
                },
            )
            self.assertEqual(status, "303 See Other", body)
        status, _h, body = self.c.post(
            "/companies/1/end",
            {"ended_date": "2027-01-12", "reason": "work done1540s21"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, str(body)[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def pk(self, permit_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM permits WHERE permit_id='{permit_id}'")[0][0]
        )

    def test_extension_past_engagement_end_refused_last_day_stands(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(2,)]
        )
        for permit_id in ("PT-A1540S21", "PT-B1540S21"):
            status, _h, body = self.c.post(
                f"/permits/{self.pk(permit_id)}/extend",
                {"ends_at": "2027-01-13T16:00", "reason": "work continues1540s21"},
            )
            self.assertFalse(status.startswith("303"), (permit_id, status, body[-600:]))
            self.assertIn("Steel1540S21", body)
            self.assertIn("2027-01-12", body)
            self.assertEqual(
                self.sql(f"SELECT ends_at FROM permits WHERE permit_id='{permit_id}'"),
                [("2027-01-12T16:00",)],
            )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE event='extended'"),
            [(0,)],
        )

        status, _h, body = self.c.post(
            f"/permits/{self.pk('PT-A1540S21')}/extend",
            {"ends_at": "2027-01-12T17:00", "reason": "work continues1540s21"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT ends_at FROM permits WHERE permit_id='PT-A1540S21'"),
            [("2027-01-12T17:00",)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE event='extended'"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
