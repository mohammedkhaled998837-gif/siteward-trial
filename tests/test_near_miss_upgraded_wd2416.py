"""Near miss upgraded to a recordable case counts the event once.

Hand calculation BEFORE running, today 2027-01-11:
Alpha Yard2416, January 2027, 8000 hours. NM-2416 near miss
2027-01-08: monthly near_misses 1, near-miss rate
1 x 200000 / 8000 = 25.00, recordable_cases 0, TRIR 0.00.
Treatment beyond first aid then comes to light for the same event:
record the incident case dated 2027-01-08 and withdraw NM-2416
naming the upgrade. Monthly counts the event once:
recordable_cases 1, TRIR 25.00, near_misses 0, near-miss rate 0.00,
hours still 8000. The withdrawn report stays named with its reason.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class NearMissUpgradedWd2416Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Upgrade Co2416",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2416",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites",
            dict(SITE_ANSWERS, name="Alpha Yard2416", opened_date="2027-01-01"),
        )
        conn = sqlite3.connect(self.db)
        self.site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('',?,'2027-01-01','2027-01-31',"
            "'8000')",
            (self.site,),
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def monthly(self) -> dict[str, str]:
        _s, _h, text = self.c.request(
            "GET",
            f"/reports.csv?start=2027-01-01&end=2027-01-31&site={self.site}",
        )
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_upgrade_counts_event_once(self) -> None:
        status, _h, body = self.c.post(
            "/hazards",
            {
                "report_id": "NM-2416",
                "kind": "near_miss",
                "site_id": str(self.site),
                "reported_date": "2027-01-08",
                "reporter": "Omar2416",
                "location": "Bay 2416",
                "description": "Load swung over walkway2416",
                "immediate_action": "Area taped off2416",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        row = self.monthly()
        self.assertEqual(row["near_misses"], "1")
        self.assertEqual(row["near_miss_rate"], "25.00")
        self.assertEqual(row["recordable_cases"], "0")
        self.assertEqual(row["trir"], "0.00")

        status, _h, body = self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": "",
                "employee_name": "Worker2416",
                "job_title": "Rigger2416",
                "site_id": str(self.site),
                "incident_date": "2027-01-08",
                "learned_date": "2027-01-11",
                "location": "Bay 2416",
                "description": "Struck by swinging load2416",
                "body_part": "shoulder",
                "object_substance": "load2416",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        conn = sqlite3.connect(self.db)
        report_pk = conn.execute(
            "SELECT id FROM hazard_reports WHERE report_id='NM-2416'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/hazards/{report_pk}/withdraw",
            {"reason": "Upgraded to recordable case2416"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        row = self.monthly()
        self.assertIn(row["hours_worked"], ("8000", "8000.00"))
        self.assertEqual(row["recordable_cases"], "1")
        self.assertEqual(row["trir"], "25.00")
        self.assertEqual(row["near_misses"], "0")
        self.assertEqual(row["near_miss_rate"], "0.00")

        _s, _h, hazards = self.c.request("GET", "/hazards")
        self.assertIn("NM-2416", hazards)
        self.assertIn("Upgraded to recordable case2416", hazards)
        _s, _h, screen = self.c.request(
            "GET",
            f"/reports?start=2027-01-01&end=2027-01-31&site={self.site}",
        )
        self.assertIn("25.00", screen)


if __name__ == "__main__":
    unittest.main()
