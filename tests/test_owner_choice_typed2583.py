"""Owner report narrative/names choices read as typed.

Hand calc: issue April 2027 with names_choice=<VT>yes,
narrative_choice=<FF>none, narrative_choice=banana, names_choice=YES
each refused naming the field and typed value/U+XXXX, issued owner
rows stay 0; empty choices still "required", rows 0; clean
none/no issues 303, rows 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class OwnerChoiceTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Owner Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Riverside Tower", opened_date="2027-01-01")
        self.c.post("/sites", fields)
        self.site = self.sql("SELECT id FROM sites")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple = ()) -> list:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def rows(self) -> int:
        return self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='owner'")[0][0]

    def issue(self, **over: str) -> tuple:
        fields = {
            "month": "2027-04",
            "site": str(self.site),
            "issuer": "Layla Mansour",
            "cutoff": "2027-05-03",
            "narrative_choice": "none",
            "narrative": "",
            "names_choice": "no",
            "reason": "",
        }
        fields.update(over)
        return self.c.post("/reports/owner/issue", fields)

    def test_typed_choices_refused_by_name_nothing_issued(self) -> None:
        for over, named in (
            ({"names_choice": "\x0byes"}, ("names_choice", "U+000B")),
            ({"narrative_choice": "\x0cnone"}, ("narrative_choice", "U+000C")),
            ({"narrative_choice": "banana"}, ("narrative_choice", "banana")),
            ({"names_choice": "YES"}, ("names_choice", "YES")),
            ({"names_choice": "<script>x"}, ("names_choice", "&lt;script&gt;x")),
        ):
            status, _h, body = self.issue(**over)
            # This door's refusals return the errors page (200), as
            # every other owner-issue refusal does; not issued is
            # the assertion that matters.
            self.assertFalse(status.startswith("303"), (over, status))
            for text in named:
                self.assertIn(text, body, over)
            self.assertEqual(self.rows(), 0, over)
        status, _h, body = self.issue(narrative_choice="", names_choice="")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("narrative choice is required", body)
        self.assertIn("names choice is required", body)
        self.assertEqual(self.rows(), 0)
        status, _h, _b = self.issue()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.rows(), 1)


if __name__ == "__main__":
    unittest.main()
