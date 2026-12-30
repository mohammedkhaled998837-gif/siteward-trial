"""One table for every page's address parameters.

A parameter name a page does not read is refused naming the
parameter (a control character by its code, a blank name as
blank), with no substituted list or figures shown; the names a
page declares, and absence, behave as before. The check is the
one copy in web.py; each route declares its names there.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

# path, status, named in body, absent from body
REFUSED = (
    ("/?site=1", "400", "site", "Fix2875"),
    ("/?%0Bsite=1", "400", "U+000B", "Fix2875"),
    ("/?=1", "400", "blank", "Fix2875"),
    ("/settings?savd=1", "400", "savd", "Settings saved."),
    ("/settings?saved=1&site=1", "400", "site", "Settings saved."),
    ("/settings?%0Bsaved=1", "400", "U+000B", "Settings saved."),
    ("/settings?%20=1", "400", "blank", "Settings saved."),
    ("/sites?statu=open", "400", "statu", "Alpha2875"),
    ("/sites?%0B=1", "400", "U+000B", "Alpha2875"),
    ("/sites?=1", "400", "blank", "Alpha2875"),
    ("/import?encodng=utf-8", "400", "encodng", "/import/roster"),
    ("/import?%1Bowner=7", "400", "U+001B", "/import/roster"),
    ("/import?=1", "400", "blank", "/import/roster"),
    ("/workers?site=1", "400", "site", "<th>Job title</th>"),
    ("/workers?%0Bsite=1", "400", "U+000B", "<th>Job title</th>"),
    ("/workers?=1", "400", "blank", "<th>Job title</th>"),
    ("/companies?strat=2027-03-01", "200", "strat", "workers:"),
    ("/companies?%0Bstart=2027-03-01", "200", "U+000B", "workers:"),
    ("/companies?=2027-03-01", "200", "blank", "workers:"),
    ("/plan?mont=2027-02", "200", "mont", "Planned"),
    ("/plan?%0Bmonth=2027-02", "200", "U+000B", "Planned"),
    ("/plan?=2027-02", "200", "blank", "Planned"),
    ("/inspections?statu=done", "400", "statu", "<th>Inspector</th>"),
    ("/inspections?%0Bsite=1", "400", "U+000B", "<th>Inspector</th>"),
    ("/inspections?=1", "400", "blank", "<th>Inspector</th>"),
    ("/actions?veiw=overdue", "400", "veiw", "Fix2875"),
    ("/actions?view=all&site=1", "400", "site", "Fix2875"),
    ("/actions?%0Bview=all", "400", "U+000B", "Fix2875"),
    ("/actions?=all", "400", "blank", "Fix2875"),
    ("/actions/1?veiw=closed", "400", "veiw", "Fix2875"),
    ("/actions/1?%0B=1", "400", "U+000B", "Fix2875"),
    ("/actions/1?=1", "400", "blank", "Fix2875"),
    ("/incidents?yaer=2027", "400", "yaer", "<th>Decision</th>"),
    ("/incidents?%0Bsite=1", "400", "U+000B", "<th>Decision</th>"),
    ("/incidents?=1", "400", "blank", "<th>Decision</th>"),
    ("/reports?strat=2027-03-01", "400", "strat", "All sites —"),
    ("/reports?%0Bstart=2027-03-01", "400", "U+000B", "All sites —"),
    ("/reports?=2027-03-01", "400", "blank", "All sites —"),
    ("/reports.csv?strat=2027-03-01", "400", "strat", "period_start"),
    ("/reports/quarter?yaer=2027&quarter=1", "400", "yaer", "Quarterly report — Q"),
    ("/reports/quarter?%0Byear=2027", "400", "U+000B", "Quarterly report — Q"),
    ("/reports/quarter?year=2027&quarter=1&=1", "400", "blank", "Quarterly report — Q"),
    ("/reports/annual?yaer=2026", "200", "yaer", "All sites combined"),
    ("/reports/annual?%0Byear=2026", "200", "U+000B", "All sites combined"),
    ("/reports/annual?=2026", "200", "blank", "All sites combined"),
    ("/reports/owner?mont=2027-04", "400", "mont", "DRAFT, not issued"),
    ("/reports/owner?%0Bmonth=2027-04", "400", "U+000B", "DRAFT, not issued"),
    ("/reports/owner?=2027-04", "400", "blank", "DRAFT, not issued"),
    ("/reports/owner.csv?mont=2027-04", "400", "mont", "period_start"),
    ("/year?yaer=2026", "400", "yaer", "Alpha2875 —"),
    ("/year?%0Byear=2026", "400", "U+000B", "Alpha2875 —"),
    ("/year?=2026", "400", "blank", "Alpha2875 —"),
    ("/forms/privacy-list?yaer=2026", "400", "yaer", "Confidential privacy"),
    ("/hours?site=1", "400", "site", "<th>Hours</th>"),
    ("/hours?%0Bsite=1", "400", "U+000B", "<th>Hours</th>"),
    ("/hours?=1", "400", "blank", "<th>Hours</th>"),
    ("/training?asoff=2027-03-20", "200", "asoff", "As of 2027-04-15"),
    ("/training?%0Basof=2027-03-20", "200", "U+000B", "As of 2027-04-15"),
    ("/permits?view=all", "200", "view", "As of 2027-04-15"),
    ("/permits?%0Basof=2027-03-20", "200", "U+000B", "As of 2027-04-15"),
    ("/corrections?entity=permit", "400", "entity", "<th>Detail</th>"),
    ("/corrections?%0Bentity=permit", "400", "U+000B", "<th>Detail</th>"),
    ("/corrections?=1", "400", "blank", "<th>Detail</th>"),
)

# path, present in body: absence and declared names as before
SHOWN = (
    ("/", "Fix2875"),
    ("/settings?saved=1", "Settings saved."),
    ("/sites", "Alpha2875"),
    ("/import", "/import/roster"),
    ("/workers", "Workers"),
    ("/companies?start=2027-03-01&end=2027-03-31&site=all", "2027-03-01"),
    ("/plan?month=2027-02&as_of=2027-02-28", "2027-02 as of 2027-02-28"),
    ("/inspections", "Inspection rounds"),
    ("/actions?view=all", "Fix2875"),
    ("/actions/1", "Fix2875"),
    ("/incidents", "Injuries"),
    ("/reports?start=2027-03-01&end=2027-03-31&site=all", "2027-03-01"),
    ("/reports.csv?start=2027-03-01&end=2027-03-31&site=all", "period_start"),
    ("/reports/quarter?year=2027&quarter=1", "Quarterly report — Q1 2027"),
    ("/reports/annual?year=2026", "Annual report — 2026"),
    ("/reports/owner?month=2027-04&site=all", "DRAFT, not issued"),
    ("/reports/owner.csv?month=2027-04", "2027-04"),
    ("/year?site=1&year=2026", "Alpha2875 — 2026"),
    ("/forms/privacy-list?site=1&year=2026", "Confidential privacy case list —"),
    ("/hours", "Hours entries"),
    ("/training?asof=2027-03-20", "As of 2027-03-20"),
    ("/permits?asof=2027-03-20", "As of 2027-03-20"),
    ("/corrections", "Corrections"),
)


class AddressParamsTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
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
                "name": "Alpha2875",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix2875",
                "site_id": "1",
                "owner": "Nadia2875",
                "due_date": "2027-04-10",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_refused_by_name_no_substitute(self) -> None:
        for path, status, named, absent in REFUSED:
            got, _h, body = self.c.request("GET", path)
            self.assertTrue(got.startswith(status), (path, got, body))
            self.assertIn(named, body, path)
            if named not in ("U+000B", "U+001B"):
                self.assertIn("not read by this page", body, path)
            self.assertNotIn(absent, body, path)

    def test_absent_and_declared_names_shown(self) -> None:
        for path, present in SHOWN:
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("200"), (path, status, body))
            self.assertIn(present, body, path)
            self.assertNotIn("not read by this page", body, path)

    def test_first_only_and_collect_pages(self) -> None:
        # Actions names only the first bad name, sorted.
        _s, _h, body = self.c.request("GET", "/actions?zzz=1&aaa=1")
        self.assertIn("aaa", body)
        self.assertNotIn("zzz", body)
        # Today names every bad name.
        _s, _h, body = self.c.request("GET", "/?zzz=1&aaa=1")
        self.assertIn("aaa", body)
        self.assertIn("zzz", body)

    def test_settings_post_ignores_address_as_before(self) -> None:
        status, _h, _body = self.c.post(
            "/settings?savd=1",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.assertTrue(status.startswith("303"), status)


if __name__ == "__main__":
    unittest.main()
