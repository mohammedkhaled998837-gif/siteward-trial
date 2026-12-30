"""SW-YEARFORMS-CERT-STALE (task 113): a certified 300A must not
silently change under its certification, and the ITA change_reason
must be enterable on screen.

Hand example: one H injury, days_away 7 -> K=7 certified by Marta;
correction days_away 7 -> 9 makes K=9, so the face must warn
changed-since-certification / stale until re-certified, and the
re-certification's change_reason must reach the ITA 300A CSV
(single-site and all-establishments), never invented.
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

REASON = "Correction: days away 7 to 9 after certification"


class CertStale113Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 1, 15)))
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
        self.incident = {
            "employee_name": "Boris Yearform",
            "site_id": "1",
            "incident_date": "2027-03-04",
            "location": "Bay 2",
            "description": "Fractured ankle",
            "body_part": "ankle",
            "object_substance": "Ladder",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "7",
            "restricted": "1",
            "restriction_days": "3",
            "medical_beyond_first_aid": "1",
        }
        status, _h, _b = self.c.post("/incidents/new", self.incident)
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self):
        os.unlink(self.db)

    def certify(self, **extra):
        fields = {
            "annual_average_employees": "8",
            "total_hours_worked": "13800",
            "certified_by": "Marta Yearform",
            "certified_title": "President",
            "certified_phone": "512-555-0100",
            "certified_date": "2028-01-10",
        }
        fields.update(extra)
        return self.c.post("/forms/300a?site=1&year=2027", fields)

    def face(self):
        _s, _h, body = self.c.request("GET", "/forms/300a?site=1&year=2027")
        return body

    def test_correction_after_certification_marks_300a_stale(self):
        self.certify()
        body = self.face()
        self.assertIn("(K) Total days away</th><td>7</td>", body)
        self.assertIn("Certified by Marta Yearform", body)
        self.assertNotIn("Changed since certification", body)
        # Correction K 7 -> 9 after certification.
        self.c.post("/incidents/1/edit", dict(self.incident, days_away="9"))
        body = self.face()
        self.assertIn("(K) Total days away</th><td>9</td>", body)
        self.assertIn("Changed since certification", body)
        self.assertIn("stale", body.lower())
        self.assertIn("re-certif", body.lower())
        self.assertIn("K: 7 -&gt; 9", body.replace("->", "-&gt;"))
        # Not silently certified over the new totals.
        self.assertNotIn("<div class='ok'>Certified by Marta", body)
        # Re-certifying (new date) with a change_reason clears stale.
        self.assertIn("name='change_reason'", body)
        self.certify(certified_date="2028-01-15", change_reason=REASON)
        body = self.face()
        self.assertIn("Certified by Marta Yearform", body)
        self.assertNotIn("Changed since certification", body)
        self.assertIn(REASON, body)

    def test_change_reason_reaches_ita_300a_csvs(self):
        self.certify()
        _s, _h, text = self.c.request("GET", "/ita/300a.csv?site=1&year=2027")
        row = next(iter(csv.DictReader(io.StringIO(text))))
        self.assertEqual(row["change_reason"], "")
        self.assertEqual(row["total_dafw_days"], "7")
        self.c.post("/incidents/1/edit", dict(self.incident, days_away="9"))
        self.certify(certified_date="2028-01-15", change_reason=REASON)
        for path in ("/ita/300a.csv?site=1&year=2027", "/ita/300a-all.csv?year=2027"):
            _s, _h, text = self.c.request("GET", path)
            row = next(iter(csv.DictReader(io.StringIO(text))))
            self.assertEqual(row["total_dafw_days"], "9", path)
            self.assertEqual(row["change_reason"], REASON, path)

    def test_change_reason_over_100_refused_not_truncated(self):
        self.certify()
        _s, _h, body = self.certify(change_reason="x" * 101)
        self.assertIn("change_reason", body)
        self.assertIn("100", body)
        _s, _h, text = self.c.request("GET", "/ita/300a.csv?site=1&year=2027")
        row = next(iter(csv.DictReader(io.StringIO(text))))
        self.assertEqual(row["change_reason"], "")

    def test_legacy_certification_without_snapshot_warns(self):
        # A certification recorded before certified totals were kept:
        # current totals must not be presented as the certified ones.
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO annual_summaries(site_id,year,"
            "annual_average_employees,total_hours_worked,certified_by,"
            "certified_title,certified_phone,certified_date) "
            "VALUES(1,2027,'8','13800','Marta Yearform','President',"
            "'512-555-0100','2028-01-10')"
        )
        conn.commit()
        conn.close()
        body = self.face()
        self.assertIn("Changed since certification", body)
        self.assertIn("re-certif", body.lower())
        self.assertNotIn("<div class='ok'>Certified by Marta", body)

    def test_clear_certification_clears_stale_state(self):
        self.certify()
        self.c.post("/incidents/1/edit", dict(self.incident, days_away="9"))
        self.assertIn("Changed since certification", self.face())
        self.c.post("/forms/300a?site=1&year=2027", {"form": "clear"})
        body = self.face()
        self.assertIn("Not yet certified", body)
        self.assertNotIn("Changed since certification", body)


if __name__ == "__main__":
    unittest.main()
