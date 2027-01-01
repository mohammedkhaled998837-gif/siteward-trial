"""A permit naming a worker before their hire date is refused
(watchdog1025q9).

Hand calculation first (today 2027-01-11): site Alpha1025Q9 opened
2026-12-01, company Own1025Q9. W1025Q9-A hired 2027-01-08,
W1025Q9-B hired 2026-12-01. Permit HW1025Q9 starting
2027-01-06T09:00 naming both starts 2 days before A's hire, so it
is refused naming W1025Q9-A and 2027-01-08 and permits stay 0.
Control HW1025Q9-B starting 2027-01-08T09:00, A's hire date
itself, stands: permits 1, open 1. Importing HW1025Q9-C starting
2027-01-07T09:00 naming A imports 0 and permits stay 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitBeforeHireWatchdog1025q9Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name,opened_date) VALUES('Alpha1025Q9','2026-12-01')"
        )
        conn.execute("INSERT INTO companies(name,kind) VALUES('Own1025Q9','own')")
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,hire_date,"
            "employment_type) VALUES('W1025Q9-A','Mona1025Q9',1,"
            "'2027-01-08','employee')"
        )
        conn.execute(
            "INSERT INTO workers(employee_id,full_name,site_id,hire_date,"
            "employment_type) VALUES('W1025Q9-B','Omar1025Q9',1,"
            "'2026-12-01','employee')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def permit_fields(self, permit_id: str, starts: str, ends: str) -> dict[str, str]:
        return {
            "permit_id": permit_id,
            "type": "hot_work",
            "site": "Alpha1025Q9",
            "location": "Bay1025Q9",
            "company_id": "Own1025Q9",
            "issued_by": "Sara1025Q9",
            "starts_at": starts,
            "ends_at": ends,
            "workers": "W1025Q9-A;W1025Q9-B",
            "controls": "firewatch1025q9",
        }

    def test_permit_before_hire_refused_hire_day_stands(self) -> None:
        status, _h, body = self.c.post(
            "/permits",
            self.permit_fields("HW1025Q9", "2027-01-06T09:00", "2027-01-06T17:00"),
        )
        self.assertNotEqual(status, "303 See Other")
        self.assertIn("W1025Q9-A", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM permits"), [(0,)])

        status, _h, _b = self.c.post(
            "/permits",
            self.permit_fields("HW1025Q9-B", "2027-01-08T09:00", "2027-01-08T17:00"),
        )
        self.assertEqual(status, "303 See Other")
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(1,)]
        )

        text = (
            "permit_id,type,site,location,company_id,issued_by,"
            "starts_at,ends_at,state,workers,controls,closed_at,"
            "close_note\n"
            "HW1025Q9-C,hot_work,Alpha1025Q9,Bay1025Q9,Own1025Q9,"
            "Sara1025Q9,2027-01-07T09:00,2027-01-07T17:00,open,"
            "W1025Q9-A,firewatch1025q9,,\n"
        )
        _status, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("permits1025q9.csv", text.encode())},
        )
        self.assertIn("0 imported", body)
        self.assertIn("W1025Q9-A", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM permits"), [(1,)])


if __name__ == "__main__":
    unittest.main()
