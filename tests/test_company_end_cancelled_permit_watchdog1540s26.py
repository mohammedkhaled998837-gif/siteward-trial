"""Ending a company is not blocked by a cancelled permit.

Hand calculation first (today 2027-01-11, Alpha1540S26 opened
2026-12-01): Steel1540S26 worker E1540S26 hired 2026-12-01.
Permit A1540S26 under Steel starts 2027-01-12, B1540S26 under
Own1540S26 naming E1540S26 starts 2027-01-13, D1540S26 confined
under Steel starts 2027-01-14. Cancel all three on 2027-01-11:
cancelled 2, cancelled_retained 1, standing 0. A cancelled permit
authorizes nothing and is never reopened, so ending Steel on
2027-01-11 stands and ended_date is 2027-01-11.
Control: Copper1540S26 permit C1540S26 starts 2027-01-12 and
stands open (1); ending Copper on 2027-01-11 is refused naming
the permit and its ended_date stays empty.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyEndCancelledPermit1540S26Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name,opened_date) VALUES('Alpha1540S26','2026-12-01')"
        )
        conn.execute("INSERT INTO companies(name,kind) VALUES('Own1540S26','own')")
        conn.execute(
            "INSERT INTO companies(name,kind) VALUES('Steel1540S26','subcontractor')"
        )
        conn.execute(
            "INSERT INTO companies(name,kind) VALUES('Copper1540S26','subcontractor')"
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,hire_date,"
            "employment_type,company_id) VALUES('E1540S26','Mona1540S26',1,"
            "'2026-12-01','subcontractor',2)"
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,hire_date,"
            "employment_type,company_id) VALUES('F1540S26','Omar1540S26',1,"
            "'2026-12-01','subcontractor',3)"
        )
        conn.commit()
        conn.close()
        self.permit("A1540S26", "hot_work", "Steel1540S26", "2027-01-12", "E1540S26")
        self.permit("B1540S26", "hot_work", "Own1540S26", "2027-01-13", "E1540S26")
        self.permit(
            "D1540S26",
            "confined_space",
            "Steel1540S26",
            "2027-01-14",
            "E1540S26",
            controls="attendant Sara1540S26; rescue team on call",
        )
        self.permit("C1540S26", "hot_work", "Copper1540S26", "2027-01-12", "F1540S26")
        for permit_id in ("A1540S26", "B1540S26", "D1540S26"):
            status, _h, body = self.c.post(
                f"/permits/{self.pk(permit_id)}/cancel",
                {
                    "cancelled_at": "2027-01-11T09:00",
                    "reason": "work called off1540s26",
                },
            )
            self.assertEqual(status, "303 See Other", (permit_id, str(body)[-400:]))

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

    def permit(
        self,
        permit_id: str,
        kind: str,
        company: str,
        day: str,
        worker: str,
        controls: str = "firewatch1540s26",
    ) -> None:
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": kind,
                "site": "Alpha1540S26",
                "location": "Bay1540S26",
                "company_id": company,
                "issued_by": "Sara1540S26",
                "starts_at": f"{day}T08:00",
                "ends_at": f"{day}T16:00",
                "workers": worker,
                "controls": controls,
            },
        )
        self.assertEqual(status, "303 See Other", (permit_id, str(body)[-400:]))

    def test_cancelled_permits_do_not_block_company_end(self) -> None:
        self.assertEqual(
            self.sql(
                "SELECT state, COUNT(*) FROM permits GROUP BY state ORDER BY state"
            ),
            [("cancelled", 2), ("cancelled_retained", 1), ("open", 1)],
        )
        # Control first: a standing permit still blocks the end.
        _status, _h, body = self.c.post(
            "/companies/3/end",
            {"ended_date": "2027-01-11", "reason": "work done1540s26"},
        )
        self.assertIn("permit", str(body))
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=3"), [("",)]
        )
        # Cancelled permits, its own and one naming its worker under
        # another company, authorize nothing: the end stands.
        status, _h, body = self.c.post(
            "/companies/2/end",
            {"ended_date": "2027-01-11", "reason": "work done1540s26"},
        )
        self.assertEqual(status, "303 See Other", str(body)[-600:])
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=2"),
            [("2027-01-11",)],
        )


if __name__ == "__main__":
    unittest.main()
