"""Visitor board: a respelled host or company counts once per site.

Hand calculation first (today 2027-01-11, site North50000):
- V-50000A in 08:00 expected 16:00, host "Mona 50000",
  company "Acme 50000": on site.
- V-50000B in 09:00 expected 16:00, host "mona  50000",
  company "acme  50000": on site, same host and company again.
- V-50000C in 09:30 expected 11:00, host Omar50000,
  company BuildCo50000: overdue at 13:00.
Board as of 13:00: on site 3, overdue 1, share 33.33%.
Per site: on site 3, overdue 1, hosts 2, companies 2.
"""

import os
import tempfile
import unittest
from datetime import date
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorBoardRespelledWd50000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "North50000",
                "street_address": "1 Gate Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "V-50000A",
            "site_id": "1",
            "person_name": "Amal50000",
            "kind": "visitor",
            "company": "Acme 50000",
            "host": "Mona 50000",
            "purpose": "Delivery50000",
            "entry_at": "2027-01-11 08:00",
            "expected_departure": "2027-01-11 16:00",
            "induction_confirmed": "yes",
            "induction_by": "Dina50000",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_respelled_host_and_company_count_once(self) -> None:
        self.post_ok("/visitors", self.entry())
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="V-50000B",
                person_name="Omar50000",
                company="acme  50000",
                host="mona  50000",
                entry_at="2027-01-11 09:00",
            ),
        )
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="V-50000C",
                person_name="Sara50000",
                company="BuildCo50000",
                host="Omar50000",
                entry_at="2027-01-11 09:30",
                expected_departure="2027-01-11 11:00",
            ),
        )
        status, _h, body = self.c.request(
            "GET", "/visitor-board?asof=" + quote("2027-01-11 13:00")
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("on site: 3", body)
        self.assertIn("overdue on site: 1", body)
        self.assertIn("overdue share: 33.33%", body)
        start = body.index("North50000")
        row = body[start : body.index("</tr>", start)]
        self.assertIn(
            "North50000</td><td>3</td><td>1</td><td>2</td><td>2</td>",
            row,
        )


if __name__ == "__main__":
    unittest.main()
