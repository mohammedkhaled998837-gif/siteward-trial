"""Task 459 / SW-BREAKER447-OWNER-GHOST: a ghost or garbage site on
the owner monthly report must be refused by name on the draft, the
draft CSV and issue — never shown or frozen as ALL with zero
figures. Fixture from test_owner_report: Riverside Tower, April
2027, 7,200 hours, TRIR 55.56."""

import unittest

from tests import test_owner_report as _owner


class OwnerGhostSite459Tests(unittest.TestCase):
    setUp = _owner.OwnerReportTests.setUp
    tearDown = _owner.OwnerReportTests.tearDown
    sql = _owner.OwnerReportTests.sql
    issue = _owner.OwnerReportTests.issue

    def issued_count(self):
        return self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='owner'")[0][0]

    def test_draft_ghost_and_garbage_site_refused_named(self):
        for site, named in (
            ("999459", "does not exist"),
            ("0", "does not exist"),
            ("garbage459", "does not exist"),
            ("-1", "does not exist"),
        ):
            status, _h, body = self.c.request(
                "GET", f"/reports/owner?month=2027-04&site={site}"
            )
            self.assertTrue(status.startswith("400"), (site, status))
            self.assertIn(site, body)
            self.assertIn(named, body)
            self.assertNotIn("OR-2027-04-ALL", body)
            self.assertNotIn("7200", body)

    def test_draft_csv_ghost_and_garbage_site_refused_named(self):
        for site, named in (
            ("999459", "does not exist"),
            ("garbage459", "does not exist"),
        ):
            status, _h, body = self.c.request(
                "GET", f"/reports/owner.csv?month=2027-04&site={site}"
            )
            self.assertTrue(status.startswith("400"), (site, status))
            self.assertIn(named, body)
            self.assertNotIn("OR-2027-04-ALL", body)

    def test_issue_ghost_site_refused_nothing_frozen(self):
        for site, named in (
            ("999459", "does not exist"),
            ("garbage459", "does not exist"),
        ):
            status, _h, body = self.issue(site=site, issuer="GhostIssuer459")
            self.assertFalse(status.startswith("303"), (site, status))
            self.assertIn(named, body)
            self.assertEqual(self.issued_count(), 0)
            self.assertEqual(
                self.sql(
                    "SELECT COUNT(*) FROM audit_log WHERE "
                    "detail LIKE '%GhostIssuer459%'"
                ),
                [(0,)],
            )

    def test_issue_ghost_site_and_missing_choices_all_at_once(self):
        status, _h, body = self.c.post(
            "/reports/owner/issue", {"month": "2027-04", "site": "999459"}
        )
        self.assertFalse(status.startswith("303"), status)
        for text in ("does not exist", "issuer", "cutoff", "narrative", "names"):
            self.assertIn(text, body.lower())
        self.assertEqual(self.issued_count(), 0)

    def test_real_and_all_sites_still_work(self):
        status, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2027-04&site={self.site}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("7200", body)
        self.assertIn("55.56", body)
        status, _h, body = self.c.request(
            "GET", "/reports/owner?month=2027-04&site=all"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("OR-2027-04-ALL", body)
        status, _h, _b = self.issue()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.issued_count(), 1)


if __name__ == "__main__":
    unittest.main()
