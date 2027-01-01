"""Case 17: cancel 11 Dec, re-enter dated 20 Nov; Nov never double counts.
Hand: Nov hours 10000, 1 case TRIR 20.00; variants stay 1/20.00;
second real same-day case -> 2/40.00."""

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


class Case17Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 11)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "CO17",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "MGR17",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post(
            "/sites",
            {
                "name": "SITE17",
                "is_establishment": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Rd",
                "city": "CITY17",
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
                    b"employee_id,full_name,job_title,site,hire_date,employment_type\nA17,A17,Carpenter,SITE17,2026-01-01,employee\nB17,B17,Carpenter,SITE17,2026-01-01,employee\n",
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
                    b"site,period_start,period_end,hours_worked\nSITE17,2026-11-01,2026-11-30,10000\n",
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
        self, worker="A17", day="2026-11-20", desc="D17", body="arm", obj="tool"
    ):
        return self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": worker,
                "site_id": str(self.site_id),
                "incident_date": day,
                "learned_date": day,
                "location": "LOC17",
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

    def test_case17(self):
        s, _h, b = self.incident()
        self.assertTrue(s.startswith("303"), (s, b[:800]))
        nov = self.nov()
        self.assertIn("20.00", nov)
        h, _ = self.post(
            "/reports/issue", {"start": "2026-11-01", "end": "2026-11-30", "reason": ""}
        )
        v1_url, v1 = h["Location"], self.get(h["Location"])

        variants = [
            {"desc": "D17 reworded entirely"},
            {"body": "leg", "obj": "ladder"},
            {"day": "2026-11-19"},
        ]
        for kw in variants:
            iid = self.latest_id()
            self.post(f"/incidents/{iid}/withdraw", {"reason": "entered in error"})
            # withdrawn alone: Nov live drops to 0 cases / TRIR
            # 0.00; the issued line still names 20.00 issued
            # (1*200000/10000) beside 0.00 now, by hand.
            nov0 = self.nov()
            self.assertIn("TRIR 20.00 issued, 0.00 now", nov0)
            detail = self.get(f"/incidents/{iid}")
            self.assertIn("2026-12-11", detail)
            s, _h, b = self.incident(**kw)
            self.assertTrue(s.startswith("303"), ("re-enter refused", kw, s, b[:1000]))
            nov = self.nov()
            self.assertIn("20.00", nov, kw)
            self.assertNotIn("40.00", nov, kw)
            self.assertEqual(sans(v1), sans(self.get(v1_url)))

        # second real purchase/incident same day enters normally
        s, _h, b = self.incident(worker="B17", desc="second real")
        self.assertTrue(s.startswith("303"), (s, b[:800]))
        self.assertIn("40.00", self.nov())
        self.assertEqual(sans(v1), sans(self.get(v1_url)))


if __name__ == "__main__":
    unittest.main()
