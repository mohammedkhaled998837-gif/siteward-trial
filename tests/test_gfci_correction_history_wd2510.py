"""GFCI correction history names old location/description (wd2510).

Hand expectation, written before running. Today 2027-01-11.
GF-2510 entered service 2026-10-11, interval 3 months, passed
its GFCI trip test that day, so next due 2027-01-11 (due
today). Location typed "Gate cabni2510" for "Gate cabin2510"
and description "GFCI receptcale2510" for "GFCI
receptacle2510". Correcting both with a reason must name old
and new for each on the item screen and in the CSV export,
and the due date and standing pass must not move. A second
correction (competent person) must not erase the first
correction's history.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciCorrectionHistoryWd2510Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2510",
                "opened_date": "2026-09-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-2510",
                "site_id": "1",
                "location": "Gate cabni2510",
                "description": "GFCI receptcale2510",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Anaa2510",
                "in_service_date": "2026-10-11",
                "test_interval_months": "3",
                "notes": "",
            },
        )
        self.post_ok(
            "/gfci/1",
            {
                "form": "test",
                "tested_date": "2026-10-11",
                "tested_by": "Ana2510",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def correct(self, location: str, description: str, competent: str) -> None:
        self.post_ok(
            "/gfci/1",
            {
                "form": "correct",
                "location": location,
                "description": description,
                "competent_person": competent,
                "test_interval_months": "3",
                "reason": "typed wrong2510",
                "actor": "Sara2510",
                "event_date": "2027-01-11",
            },
        )

    def detail(self) -> str:
        status, _h, body = self.c.request("GET", "/gfci/1")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_old_location_and_description_kept_named(self) -> None:
        self.assertIn("next test due 2027-01-11", self.detail())

        self.correct("Gate cabin2510", "GFCI receptacle2510", "Anaa2510")
        body = self.detail()
        self.assertIn("Gate cabni2510 -&gt; Gate cabin2510", body)
        self.assertIn("GFCI receptcale2510 -&gt; GFCI receptacle2510", body)
        self.assertIn("next test due 2027-01-11", body)
        self.assertIn("2026-10-11 by Ana2510", body)

        status, _h, body = self.c.request("GET", "/gfci.csv")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("correction_note", body)
        self.assertIn("Gate cabni2510 -> Gate cabin2510", body)
        self.assertIn("GFCI receptcale2510 -> GFCI receptacle2510", body)
        self.assertIn("2027-01-11", body)

        self.correct("Gate cabin2510", "GFCI receptacle2510", "Ana2510")
        body = self.detail()
        self.assertIn("Anaa2510 -&gt; Ana2510", body)
        self.assertIn("Gate cabni2510 -&gt; Gate cabin2510", body)
        self.assertIn("next test due 2027-01-11", body)


if __name__ == "__main__":
    unittest.main()
