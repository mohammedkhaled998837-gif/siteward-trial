"""Excavation location correction keeps the old location named.

Hand calculation: today 2027-01-11, EX-2469 opened
2027-01-09, depth 6.5 ft, shoring, inspected safe
2027-01-09, so today's inspection is due (2 days) and
Today names it. Correcting location Nroth trench2469 ->
North trench2469 with a reason names old -> new on the
page; depth, system and due standing do not move.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationLocationHistoryWd2469Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_location_correction_names_old_and_new(self) -> None:
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2469",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-2469",
                "site_id": "1",
                "location": "Nroth trench2469",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-09",
                "notes": "",
            },
        )
        self.post_ok(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-09",
                "competent_person": "Dana2469",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        self.assertIn("EX-2469", self.get_ok("/"))

        fields = {
            "form": "correct",
            "location": "North trench2469",
            "depth_feet": "6.5",
            "protective_system": "shoring",
            "system_detail": "hydraulic shores",
            "actor": "Dina2469",
            "event_date": "2027-01-11",
        }
        _s, _h, resp = self.c.post("/excavations/1", {**fields, "reason": ""})
        self.assertIn("reason", resp.lower())
        self.assertIn("Nroth trench2469", self.get_ok("/excavations/1"))

        self.post_ok("/excavations/1", {**fields, "reason": "Sign spelling2469"})
        detail = self.get_ok("/excavations/1")
        self.assertIn("North trench2469", detail)
        self.assertIn("Nroth trench2469 -&gt; North trench2469", detail)
        self.assertIn("Sign spelling2469", detail)
        self.assertIn("EX-2469", self.get_ok("/"))

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/excavations.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["location"], "North trench2469")

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn(
            "Nroth trench2469 -&gt; North trench2469", self.get_ok("/excavations/1")
        )


if __name__ == "__main__":
    unittest.main()
