"""A stale certified 300A must not produce an ITA file.

Hand example (2026): one H injury, 10 days away and 4 restricted
(K=10, L=4), plus one J hearing-loss case, certified 2027-01-10.
A late J injury dated 2026-12-20 then moves J 1 -> 2, M1 1 -> 2,
total_cases 2 -> 3. The 300A face says do not submit the stale
summary, so both ITA 300A CSVs must refuse and produce no file
until the summary is re-certified with a change_reason.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

REASON = "Late 2026 case added after certification"


class StaleIta5880Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Riverside Tower",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Commercial building construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.case = {
            "site_id": "1",
            "location": "Bay 2",
            "body_part": "ankle",
            "object_substance": "Ladder",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "medical_beyond_first_aid": "1",
            "days_away": "0",
            "restriction_days": "0",
        }
        self.add(
            employee_name="Hank Away",
            incident_date="2026-03-01",
            description="Fractured ankle",
            days_away="10",
            restricted="1",
            restriction_days="4",
        )
        self.add(
            employee_name="Jane Hearing",
            incident_date="2026-07-01",
            case_type="hearing_loss",
            description="Hearing loss",
        )

    def tearDown(self):
        os.unlink(self.db)

    def add(self, **extra):
        fields = dict(self.case)
        fields.update(extra)
        status, _h, body = self.c.post("/incidents/new", fields)
        self.assertTrue(status.startswith("303"), body[:400])

    def certify(self, **extra):
        fields = {
            "annual_average_employees": "24",
            "total_hours_worked": "46088",
            "certified_by": "Marta Exec",
            "certified_title": "President",
            "certified_phone": "512-555-0100",
            "certified_date": "2027-01-10",
        }
        fields.update(extra)
        status, _h, body = self.c.post("/forms/300a?site=1&year=2026", fields)
        self.assertTrue(status.startswith("303"), body[:400])

    def test_stale_certification_refuses_ita_300a_csvs(self):
        self.certify()
        _s, _h, text = self.c.request("GET", "/ita/300a.csv?site=1&year=2026")
        row = next(iter(csv.DictReader(io.StringIO(text))))
        self.assertEqual(
            (row["total_dafw_cases"], row["total_other_cases"]), ("1", "1")
        )
        self.assertEqual((row["total_dafw_days"], row["total_djtr_days"]), ("10", "4"))

        self.add(
            employee_name="Late Case",
            incident_date="2026-12-20",
            description="Late reported laceration",
        )
        _s, _h, face = self.c.request("GET", "/forms/300a?site=1&year=2026")
        self.assertIn("Changed since certification", face)

        for path in ("/ita/300a.csv?site=1&year=2026", "/ita/300a-all.csv?year=2026"):
            _s, _h, body = self.c.request("GET", path)
            self.assertIn("No file was produced", body, path)
            self.assertIn("stale", body.lower(), path)
            self.assertIn("J: 1 -&gt; 2", body.replace("->", "-&gt;"), path)
            self.assertFalse(body.startswith("establishment_name,"), path)

        self.certify(certified_date="2027-01-15", change_reason=REASON)
        for path in ("/ita/300a.csv?site=1&year=2026", "/ita/300a-all.csv?year=2026"):
            _s, _h, text = self.c.request("GET", path)
            row = next(iter(csv.DictReader(io.StringIO(text))))
            self.assertEqual(row["total_other_cases"], "2", path)
            self.assertEqual(row["total_injuries"], "2", path)
            self.assertEqual(row["change_reason"], REASON, path)


if __name__ == "__main__":
    unittest.main()
