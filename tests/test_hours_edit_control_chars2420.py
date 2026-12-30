"""Whitespace control characters around the hours-correction number.

Correcting an hours entry strips the typed value before the
plain-number parser, so VT/FF/NEL at either end of the number was
trimmed away and the clean number saved in silence — while the same
character at the edge of an hours import cell is refused by line.
Hand calc: entry starts at 160 hours; each poisoned correction is
refused naming Hours and the U+ code and the entry stays 160; a
number typed with ordinary spaces and a tab records 164.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HoursEditControlCharTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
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
                "name": "Quarry2420",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W2420-1',1,'2028-02-01',"
            "'2028-02-29','160')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def hours_of(self) -> str:
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT hours FROM hours_entries WHERE id=1").fetchone()
        conn.close()
        return str(row[0])

    def test_poisoned_number_refused_named_nothing_changed(self) -> None:
        for typed, code in (
            ("161\x0b", "U+000B"),
            ("\x0c162", "U+000C"),
            ("163\x85", "U+0085"),
        ):
            _status, _headers, body = self.c.post("/hours/1/edit", {"hours": typed})
            self.assertIn("Hours", body)
            self.assertIn(code, body)
            self.assertEqual(self.hours_of(), "160")

    def test_ordinary_spaces_and_tab_record(self) -> None:
        status, _headers, _body = self.c.post("/hours/1/edit", {"hours": " 164\t"})
        self.assertEqual(status, "303 See Other")
        self.assertEqual(self.hours_of(), "164")


if __name__ == "__main__":
    unittest.main()
