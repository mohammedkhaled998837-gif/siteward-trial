"""Case 11: issued December copy differs from live.
Hand: Dec hours 10000, 2 cases TRIR 2*200000/10000=40.00 issued;
January withdrawal leaves live 1 case, 1*200000/10000=20.00, and the
live report names the issued 40.00, live 20.00, dated reason."""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


def sans(body):
    return re.sub(r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+', r"\g<1>T", body)


class Case11Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 5)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "CO11",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "MGR11",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post(
            "/sites",
            {
                "name": "SITE11",
                "is_establishment": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Rd",
                "city": "CITY11",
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
            "/import/roster",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "roster.csv",
                    b"employee_id,full_name,job_title,site,hire_date,employment_type\nA11,A11,Carpenter,SITE11,2026-01-01,employee\nB11,B11,Carpenter,SITE11,2026-01-01,employee\n",
                )
            },
            ok200=True,
        )
        self.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "hours.csv",
                    b"site,period_start,period_end,hours_worked\nSITE11,2026-12-01,2026-12-31,10000\n",
                )
            },
            ok200=True,
        )
        conn = sqlite3.connect(self.db)
        self.site_id = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def post(self, path, fields, files=None, ok200=False):
        s, h, b = self.c.post(path, fields, files=files)
        self.assertTrue(
            s.startswith(("303", "200") if ok200 else ("303",)), (path, s, b[:800])
        )
        return h, b

    def get(self, path):
        s, _h, b = self.c.request("GET", path)
        self.assertTrue(s.startswith("200"), (path, s, b[:500]))
        return b

    def incident(
        self, worker="A11", day="2026-11-20", desc="D17", body="arm", obj="tool"
    ):
        return self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": worker,
                "site_id": str(self.site_id),
                "incident_date": day,
                "learned_date": day,
                "location": "LOC11",
                "description": desc,
                "body_part": body,
                "object_substance": obj,
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            },
        )

    def nov(self):
        return self.get(f"/reports?site={self.site_id}&start=2026-11-01&end=2026-11-30")

    def latest_id(self):
        conn = sqlite3.connect(self.db)
        i = conn.execute("SELECT MAX(id) FROM incidents").fetchone()[0]
        conn.close()
        return i

    def test_case11(self):
        for w, day, desc in [
            ("A11", "2026-12-10", "D11 one"),
            ("B11", "2026-12-20", "D11 two"),
        ]:
            s, _h, b = self.incident(worker=w, day=day, desc=desc)
            self.assertTrue(s.startswith("303"), (s, b[:800]))
        urls = [
            f"/reports?site={self.site_id}&start=2026-12-01&end=2026-12-31",
            "/reports/quarter?year=2026&quarter=4",
            "/reports/annual?year=2026",
        ]
        for u in urls:
            self.assertIn("40.00", self.get(u), u)
        h, _ = self.post(
            "/reports/issue", {"start": "2026-12-01", "end": "2026-12-31", "reason": ""}
        )
        v1_url, v1 = h["Location"], self.get(h["Location"])
        self.assertIn("40.00", v1)
        # January: withdraw the 20 Dec case
        iid = self.latest_id()
        self.post(f"/incidents/{iid}/withdraw", {"reason": "entered in error"})
        body = self.get(urls[0])
        self.assertIn("20.00", body)
        self.assertIn("issued version 1", body)
        self.assertIn("TRIR 40.00 issued, 20.00 now", body)
        self.assertIn("2027-01-05", body)
        self.assertEqual(sans(v1), sans(self.get(v1_url)))


if __name__ == "__main__":
    unittest.main()
