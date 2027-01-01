"""Heat-plan check missing today named on Today (QUEUE job21).

Hand first, today 2027-07-12:
- Alpha Yard2375 opened 2027-07-01, 2 workers on the roster,
  last heat-plan check 2027-07-11 -> no check today, named
  with its 2 workers.
- Beta Yard2375 opened 2027-07-01, 1 worker, heat-plan check
  recorded today 2027-07-12 -> absent from the card.
- Gamma Yard2375 opened 2027-07-01, no workers -> absent.
- Delta Yard2375 opens 2027-08-01, 1 worker -> not open yet,
  absent.
Recording today's check for Alpha clears only Alpha; reopening
before that keeps it named.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatMorningWd2375Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 12)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Heat Co2375",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name, opened in (
            ("Alpha Yard2375", "2027-07-01"),
            ("Beta Yard2375", "2027-07-01"),
            ("Gamma Yard2375", "2027-07-01"),
            ("Delta Yard2375", "2027-08-01"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "roster.csv",
                    (
                        b"employee_id,full_name,job_title,site,hire_date,"
                        b"employment_type\n"
                        b"E2375A,Ana2375,Carpenter,Alpha Yard2375,"
                        b"2027-01-01,employee\n"
                        b"E2375B,Omar2375,Labourer,Alpha Yard2375,"
                        b"2027-01-01,employee\n"
                        b"E2375C,Mona2375,Carpenter,Beta Yard2375,"
                        b"2027-01-01,employee\n"
                        b"E2375D,Sara2375,Carpenter,Delta Yard2375,"
                        b"2027-01-01,employee\n"
                    ),
                )
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        import sqlite3

        conn = sqlite3.connect(self.db)
        workers = conn.execute("SELECT COUNT(*) FROM workers").fetchone()[0]
        conn.close()
        self.assertEqual(workers, 4, body[-400:])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def check(self, check_id: str, site_id: str, when: str) -> None:
        self.post_ok(
            "/heat-plan",
            {
                "check_id": check_id,
                "site_id": site_id,
                "check_date": when,
                "shift": "day2375",
                "checked_by": "Dina2375",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "",
                "notes": "",
            },
        )

    def card(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        start = body.find("Heat-plan check missing today")
        self.assertGreaterEqual(start, 0, body[-500:])
        end = body.find("<div class='card'>", start)
        return body[start : end if end > start else len(body)]

    def test_missing_today_named_until_check_recorded(self) -> None:
        self.check("HP-A2375", "1", "2027-07-11")
        self.check("HP-B2375", "2", "2027-07-12")

        card = self.card()
        self.assertIn("Alpha Yard2375", card)
        self.assertIn("2 workers", card)
        self.assertIn("2027-07-11", card)
        self.assertNotIn("Beta Yard2375", card)
        self.assertNotIn("Gamma Yard2375", card)
        self.assertNotIn("Delta Yard2375", card)

        # Reopening keeps it; recording today's check clears it.
        self.assertIn("Alpha Yard2375", self.card())
        self.check("HP-A2-2375", "1", "2027-07-12")
        card = self.card()
        self.assertNotIn("Alpha Yard2375", card)
        self.assertTrue(card.startswith("Heat-plan check missing today</li>"))
        self.assertNotIn("None.", card)


if __name__ == "__main__":
    unittest.main()
