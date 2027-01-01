"""Heat-plan gaps named on Today (watchdog1210-site-15).

Hand first, today 2027-07-12, sites opened 2027-07-01, 1 worker
each:
- Alpha1210S15: HP-A1210S15 day 2027-07-12 water not ready,
  corrective action named -> gaps card names it; missing-today
  card does not (a check stands today).
- Beta1210S15: HP-B1210S15 day 2027-07-11 shade not ready, then
  HP-B2-1210S15 day 2027-07-12 all ready -> gaps card absent for
  Beta (later all-ready same site+shift clears it).
- Gamma1210S15: HP-G1210S15 night 2027-07-11 rest not ready,
  HP-G2-1210S15 day 2027-07-12 all ready -> gaps card names the
  night check, 1 day ago (day all-ready does not clear night).
Gap lines 2; correcting HP-A1210S15 water to ready clears Alpha,
leaving Gamma only: gap lines 1.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatPlanGapsTodayWatchdog1210s15Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 12)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Heat Co1210S15",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Alpha1210S15", "Beta1210S15", "Gamma1210S15"):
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
                    "opened_date": "2027-07-01",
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
                        b"E1210S15A,Ana1210S15,Carpenter,Alpha1210S15,"
                        b"2027-01-01,employee\n"
                        b"E1210S15B,Omar1210S15,Carpenter,Beta1210S15,"
                        b"2027-01-01,employee\n"
                        b"E1210S15G,Mona1210S15,Carpenter,Gamma1210S15,"
                        b"2027-01-01,employee\n"
                    ),
                )
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def check(
        self,
        check_id: str,
        site_id: str,
        when: str,
        shift: str,
        gap: str = "",
    ) -> None:
        fields = {
            "check_id": check_id,
            "site_id": site_id,
            "check_date": when,
            "shift": shift,
            "checked_by": "Dina1210S15",
            "water_status": "ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "",
            "notes": "",
        }
        if gap:
            fields[f"{gap}_status"] = "not_ready"
            fields["corrective_action"] = f"Fix {gap}1210S15"
        self.post_ok("/heat-plan", fields)

    def card(self, title: str) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        start = body.find(title)
        self.assertGreaterEqual(start, 0, body[-500:])
        end = body.find("<div class='card'>", start)
        return body[start : end if end > start else len(body)]

    def test_latest_gap_check_named_until_all_ready_same_shift(self) -> None:
        self.check("HP-A1210S15", "1", "2027-07-12", "day", "water")
        self.check("HP-B1210S15", "2", "2027-07-11", "day", "shade")
        self.check("HP-B2-1210S15", "2", "2027-07-12", "day")
        self.check("HP-G1210S15", "3", "2027-07-11", "night", "rest")
        self.check("HP-G2-1210S15", "3", "2027-07-12", "day")

        gaps = self.card("Heat-plan checks with gaps")
        self.assertIn("HP-A1210S15", gaps)
        self.assertIn("Alpha1210S15", gaps)
        self.assertIn("water", gaps)
        self.assertIn("Fix water1210S15", gaps)
        self.assertIn("HP-G1210S15", gaps)
        self.assertIn("Gamma1210S15", gaps)
        self.assertIn("rest", gaps)
        self.assertIn("1 day ago", gaps)
        self.assertNotIn("Beta1210S15", gaps)
        self.assertNotIn("HP-B1210S15", gaps)
        self.assertEqual(gaps.count("not ready"), 2, gaps)

        missing = self.card("Heat-plan check missing today")
        self.assertNotIn("Alpha1210S15", missing)
        self.assertNotIn("Beta1210S15", missing)
        self.assertNotIn("Gamma1210S15", missing)

        # Correcting the water gap to ready clears Alpha only.
        self.post_ok(
            "/heat-plan/1",
            {
                "form": "correct",
                "check_date": "2027-07-12",
                "shift": "day",
                "checked_by": "Dina1210S15",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "Fix water1210S15",
                "notes": "",
                "reason": "Water refilled1210S15",
                "actor": "Dina1210S15",
                "event_date": "2027-07-12",
            },
        )
        gaps = self.card("Heat-plan checks with gaps")
        self.assertNotIn("Alpha1210S15", gaps)
        self.assertIn("Gamma1210S15", gaps)
        self.assertEqual(gaps.count("not ready"), 1, gaps)


if __name__ == "__main__":
    unittest.main()
