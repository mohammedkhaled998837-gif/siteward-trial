"""Excavation correction resubmitted with recorded values (wd2610).

Hand calculation: today 2027-01-11, EX-2610 opened 2027-01-09,
depth 6.5 ft, shoring, inspected safe 2027-01-09, so today's
inspection is due. Correcting location "Nroth trench2610" ->
"North trench2610" writes one correction. Sending the same
recorded values again (location, depth 6.5, shoring, detail)
changes nothing, so it is refused by name and no second
history row is written; submitting the recorded values before
any correction is refused the same way.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationSameCorrectionWd2610Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2610",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-2610",
                "site_id": "1",
                "location": "Nroth trench2610",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores2610",
                "opened_date": "2027-01-09",
                "notes": "",
            },
        )
        self.post_ok(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-09",
                "competent_person": "Dana2610",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def correct(self, location: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/excavations/1",
            {
                "form": "correct",
                "location": location,
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores2610",
                "reason": "sign spelling2610",
                "actor": "Dina2610",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def detail(self) -> str:
        status, _h, body = self.c.request("GET", "/excavations/1")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_same_values_refused_history_stands(self) -> None:
        _status, body = self.correct("Nroth trench2610")
        self.assertIn("already stands", body)
        self.assertNotIn("sign spelling2610", self.detail())

        status, _body = self.correct("North trench2610")
        self.assertTrue(status.startswith("303"), status)
        detail = self.detail()
        self.assertIn("Nroth trench2610 -&gt; North trench2610", detail)
        self.assertEqual(detail.count("sign spelling2610"), 1)

        _status, body = self.correct("North trench2610")
        self.assertIn("already stands", body)
        detail = self.detail()
        self.assertEqual(detail.count("sign spelling2610"), 1)
        self.assertIn("EX-2610", detail)


if __name__ == "__main__":
    unittest.main()
