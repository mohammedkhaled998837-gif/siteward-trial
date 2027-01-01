"""Identical live permit under a new id refused (wd11300).

Hand calculation first (today 2027-01-11): HW-11300 hot_work at
Permit Site11300, location Bay11300, company OWN, issued by
Dan11300, 2027-01-11T08:00 to 2027-01-11T16:00, workers
Ann11300;Bob11300, controls "fire watch Cara11300; extinguishers
checked11300": open permits 1. Resubmitting the identical permit
as HW-11300B must be refused naming HW-11300, open stays 1.
A different permit (location Bay 211300) is accepted: open 2.
After cancelling HW-11300 with a reason, re-recording the
identical permit is accepted because a cancelled permit does
not block: open 2 again, cancelled 1.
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


class PermitDuplicateWd11300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Permit Site11300",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/settings",
            {"company_name": "Permit11300 Co", "import_date_format": "DMY"},
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "Ann11300,Ann11300,Fitter,Permit Site11300,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob11300,Bob11300,Fitter,Permit Site11300,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster11300.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})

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

    def permit(self, **over: str) -> dict[str, str]:
        fields = {
            "permit_id": "HW-11300",
            "type": "hot_work",
            "site": "Permit Site11300",
            "location": "Bay11300",
            "company_id": "OWN",
            "issued_by": "Dan11300",
            "starts_at": "2027-01-11T08:00",
            "ends_at": "2027-01-11T16:00",
            "workers": "Ann11300;Bob11300",
            "controls": "fire watch Cara11300; extinguishers checked11300",
            "work_ended_at": "",
        }
        fields.update(over)
        return fields

    def test_identical_live_permit_refused(self) -> None:
        self.post_ok("/permits", self.permit())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(1,)]
        )
        status, _h, body = self.c.post("/permits", self.permit(permit_id="HW-11300B"))
        self.assertIn("HW-11300", body, (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(1,)]
        )
        self.post_ok(
            "/permits",
            self.permit(permit_id="HW-11300C", location="Bay 211300"),
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(2,)]
        )
        pk = self.sql("SELECT id FROM permits WHERE permit_id='HW-11300'")[0][0]
        self.post_ok(
            f"/permits/{pk}/cancel",
            {
                "cancelled_at": "2027-01-11T09:00",
                "reason": "entered twice11300",
                "actor": "Mona11300",
            },
        )
        self.post_ok("/permits", self.permit(permit_id="HW-11300D"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(2,)]
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state LIKE 'cancelled%'"),
            [(1,)],
        )
