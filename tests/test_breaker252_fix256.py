"""Task 256: breaker252 defects (ghost site, bad year, site case dupe).

Chronology/sanity defects from 252 are task 246's exclusive scope.
"""

from tests.test_quarter_month import QuarterBase


class Breaker252Tests(QuarterBase):
    def setUp(self):
        super().setUp()
        self.make_site("Site256")
        self.site = self.site_id("Site256")

    def test_ghost_site_incident_named_refusal_nothing_saved(self):
        status, _h, body = self.c.post(
            "/incidents/new",
            {
                "employee_name": "Ghost Worker",
                "site_id": "99999",
                "incident_date": "2027-01-10",
                "learned_date": "2027-01-10",
                "description": "Cut",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
            },
        )
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("99999", body)
        self.assertIn("not found", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(0,)])

    def test_bad_year_named_refusal_not_500(self):
        for path in (
            "/forms/300",
            "/forms/300a",
            "/ita/300a.csv",
            "/ita/cases.csv",
            "/year",
        ):
            status, _h, body = self.c.request(
                "GET", f"{path}?site={self.site}&year=xyz"
            )
            self.assertFalse(status.startswith("500"), (path, status))
            self.assertIn("xyz", body, path)
            self.assertIn("year", body.lower(), path)

    def test_site_case_variant_duplicate_refused(self):
        status, _h, body = self.make_site("SITE256")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already exists", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(1,)])
