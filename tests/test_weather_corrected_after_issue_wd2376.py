"""QUEUE job22: weather stoppage corrected after month issue.

Hand calculation BEFORE running. Today 2027-02-10.
January hours 8000. WS-2376 wind 52 vs threshold 45 at_or_above:
stopped 2027-01-06 10:00, resumed 11:30 = 90 minutes,
14 workers = 1260 worker-minutes.
Issue January. Then resumed is corrected 11:30 -> 12:00 from the
crane log: current 120 minutes, 1680 worker-minutes, difference
+30 minutes / +420 worker-minutes, named old -> new on the list,
the detail and the CSV. Issued January stays frozen.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherCorrectedAfterIssueWd2376Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Weather Co2376",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2376",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2376",
                "is_establishment": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
            },
        )
        self.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "hours.csv",
                    (
                        b"site,period_start,period_end,hours_worked\n"
                        b"Alpha Yard2376,2027-01-01,2027-01-31,8000\n"
                    ),
                )
            },
            ok200=True,
        )
        self.post(
            "/weather-stops",
            {
                "stop_id": "WS-2376",
                "site_id": "1",
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan2376 section 3",
                "work_stopped": "Tower crane",
                "stopped_at": "2027-01-06 10:00",
                "resumed_at": "2027-01-06 11:30",
                "workers_affected": "14",
                "decided_by": "Mona2376",
                "notes": "",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post(self, path, fields, files=None, ok200=False):
        status, headers, body = self.c.post(path, fields, files=files)
        allowed = ("303", "200") if ok200 else ("303",)
        self.assertTrue(status.startswith(allowed), (path, status, body[:400]))
        return headers, body

    def get(self, path):
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[:400]))
        return body

    def test_correction_after_issue_named_issued_frozen(self):
        headers, _body = self.post(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        jan_url = headers["Location"]
        issued_jan = self.get(jan_url)
        self.assertIn("8000", issued_jan)
        listing = self.get("/weather-stops")
        self.assertIn("stopped minutes: 90", listing)
        self.assertIn("worker-minutes: 1260", listing)

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM weather_stops WHERE stop_id='WS-2376'"
        ).fetchone()[0]
        conn.close()
        self.post(
            f"/weather-stops/{pk}",
            {
                "form": "correct",
                "measured_value": "52",
                "threshold_value": "45",
                "resumed_at": "2027-01-06 12:00",
                "reason": "Crane log2376",
                "actor": "Mona2376",
                "event_date": "2027-02-10",
            },
        )

        def sans_tokens(body):
            return re.sub(
                r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+',
                r"\g<1>TOKEN",
                body,
            )

        self.assertEqual(sans_tokens(issued_jan), sans_tokens(self.get(jan_url)))
        listing = self.get("/weather-stops")
        self.assertIn("stopped minutes: 120", listing)
        self.assertIn("worker-minutes: 1680", listing)
        # The +30 minute difference is named old -> new, not silent.
        self.assertIn("2027-01-06 11:30 -&gt; 2027-01-06 12:00", listing)
        self.assertIn("Crane log2376", listing)
        detail = self.get(f"/weather-stops/{pk}")
        self.assertIn("2027-01-06 11:30", detail)
        self.assertIn("2027-01-06 12:00", detail)
        text = self.get("/weather-stops.csv")
        self.assertIn("WS-2376", text)
        self.assertIn(",120,14,1680,", text)
        self.assertIn("2027-01-06 11:30 -> 2027-01-06 12:00", text)
        self.assertIn("Crane log2376", text)


if __name__ == "__main__":
    unittest.main()
