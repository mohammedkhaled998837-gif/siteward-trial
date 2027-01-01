"""Hours import and hours edit must read one plain-number format.

The edit screen refused exponent/underscore forms ('1e2', '1_0')
while the hours import silently stored them ('1e2' imported
and stored as '1E+2'), and '+40' imported while the
edit refused it. One parser for both: digits with an optional
decimal point; Arabic-Indic digits are accepted in both and stored
canonical. Anything else is refused by name, importing nothing
from that row / changing nothing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import importing
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BAD = ("1e2", "1E2", "4_0", "+40", "-40", "NaN", "Infinity", "4 0", "40,5", ".5e1", "²")
GOOD = {
    "40": "40",
    "41.5": "41.5",
    ".5": "0.5",
    "40.": "40",
    "٤٠": "40",
    "٤٠.٥": "40.5",
    "040": "40",
}


def site_hours(value):
    return importing.parse_hours(
        "site,period_start,period_end,hours_worked\n"
        f"Yard821,2046-01-01,2046-01-28,{value}\n"
        if "," not in value
        else "site,period_start,period_end,hours_worked\n"
        f'Yard821,2046-01-01,2046-01-28,"{value}"\n',
        site_names={"Yard821"},
        employee_ids=set(),
        existing_keys=set(),
        slash_format="DMY",
        grain="site",
    )


class HoursImportPlainNumber821Tests(unittest.TestCase):
    def test_import_refuses_non_plain_named_by_line(self):
        for bad in BAD:
            rows, errors, _d = site_hours(bad)
            self.assertEqual(rows, [], bad)
            self.assertTrue(
                any(
                    e.startswith("Line 2:") and bad in e and "plain" in e
                    for e in errors
                ),
                (bad, errors),
            )

    def test_import_plain_stored_canonical(self):
        for raw, stored in GOOD.items():
            rows, errors, _d = site_hours(raw)
            self.assertEqual(errors, [], raw)
            self.assertEqual([r["hours"] for r in rows], [stored], raw)

    def test_mixed_file_keeps_valid_names_bad_line(self):
        rows, errors, _d = importing.parse_hours(
            "site,period_start,period_end,hours_worked\n"
            "Yard821,2046-01-01,2046-01-28,40\n"
            "Yard821,2046-02-01,2046-02-28,1e2\n",
            site_names={"Yard821"},
            employee_ids=set(),
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
        )
        self.assertEqual([r["hours"] for r in rows], ["40"])
        self.assertTrue(
            any(e.startswith("Line 3:") and "1e2" in e for e in errors), errors
        )


class HoursEditPlainNumber821Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1)))
        self.c.request("GET", "/")
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Fix821 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina821",
                "safety_manager_since": "2046-01-01",
            },
        )
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Yard821",
                "opened_date": "2046-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        hours = (
            "site,period_start,period_end,hours_worked\n"
            "Yard821,2046-01-01,2046-01-28,40\n"
        )
        _s, _h, body = self.c.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("hours821.csv", hours.encode())},
        )
        entry = self.sql("SELECT id, hours FROM hours_entries")
        self.assertEqual(len(entry), 1, body)
        self.entry_id = entry[0][0]

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, args=()):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query, args).fetchall()
        finally:
            conn.close()

    def test_edit_refuses_same_forms_import_refuses(self):
        for bad in BAD:
            _s, _h, body = self.c.post(f"/hours/{self.entry_id}/edit", {"hours": bad})
            self.assertIn("Nothing changed", body, bad)
            self.assertEqual(
                self.sql(
                    "SELECT hours FROM hours_entries WHERE id=?", (self.entry_id,)
                ),
                [("40",)],
                bad,
            )

    def test_edit_plain_stored_canonical(self):
        for raw, stored in GOOD.items():
            current = self.sql(
                "SELECT hours FROM hours_entries WHERE id=?", (self.entry_id,)
            )[0][0]
            if current == stored:
                # Same-value edit is refused as changing nothing;
                # step aside first, then the written form stands.
                self.c.post(f"/hours/{self.entry_id}/edit", {"hours": "39"})
            status, _h, body = self.c.post(
                f"/hours/{self.entry_id}/edit", {"hours": raw}
            )
            self.assertTrue(status.startswith("303"), (raw, body))
            self.assertEqual(
                self.sql(
                    "SELECT hours FROM hours_entries WHERE id=?", (self.entry_id,)
                ),
                [(stored,)],
                raw,
            )


if __name__ == "__main__":
    unittest.main()
