"""Visitor board counts a respelled host/company once.

Hand calculation: as of 2027-01-11 12:00 at North52000, Amal52000
(host "Mona 52000", company "Acme 52000") and Omar52000 (host
"mona  52000", company "acme  52000") are on site, Sara52000
(host Omar52000, company BuildCo52000, expected 11:00) is overdue
60 minutes. On site 3, overdue 1, share 33.33%; per site hosts 2
and companies 2, not 3 and 3.
"""

import os
import tempfile
import unittest
from datetime import date
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorBoardRespelledWd52000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "North52000",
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
            "entry_id": "V-52000A",
            "site_id": "1",
            "person_name": "Amal52000",
            "kind": "visitor",
            "company": "Acme 52000",
            "host": "Mona 52000",
            "purpose": "Delivery52000",
            "entry_at": "2027-01-11 08:00",
            "expected_departure": "2027-01-11 16:00",
            "induction_confirmed": "yes",
            "induction_by": "Dina52000",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_respelled_host_and_company_counted_once(self) -> None:
        self.post_ok("/visitors", self.entry())
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="V-52000B",
                person_name="Omar52000",
                company="acme  52000",
                host="mona  52000",
                entry_at="2027-01-11 09:00",
            ),
        )
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="V-52000C",
                person_name="Sara52000",
                company="BuildCo52000",
                host="Omar52000",
                entry_at="2027-01-11 10:00",
                expected_departure="2027-01-11 11:00",
            ),
        )
        status, _h, body = self.c.request(
            "GET", "/visitor-board?asof=" + quote("2027-01-11 12:00")
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("on site: 3", body)
        self.assertIn("overdue on site: 1", body)
        self.assertIn("overdue share: 33.33%", body)
        self.assertIn(
            "<tr><td>North52000</td><td>3</td><td>1</td><td>2</td><td>2</td></tr>",
            body,
        )
