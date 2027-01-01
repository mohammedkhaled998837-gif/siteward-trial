"""A mistyped excavation opened date is correctable on its screen.

Hand calculation: today 2027-01-11, site opened 2027-01-04,
EX-1646S2 recorded opened 2027-01-10 though it really opened
2027-01-06. The 2027-01-08 daily inspection is refused against the
typed date (standing inspections 0). Correcting opened_date
2027-01-10 -> 2027-01-06 must stand and be named on the detail page
and in the CSV correction_note; the same inspection then stands
(standing inspections 1). Correcting opened_date to 2027-01-09 after
that inspection, or to 2027-01-03 before the site opened
2027-01-04, is refused and opened stays 2027-01-06; resubmitting
every recorded value changes nothing and is refused.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationOpenedCorrectionMain1646S2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, body = self.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return body

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(str(status).startswith("200"), (path, status))
        return str(body)

    def correct(self, opened_date: str) -> tuple[str, str]:
        return self.post(
            "/excavations/1",
            {
                "form": "correct",
                "location": "North trench1646S2",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores1646S2",
                "opened_date": opened_date,
                "reason": "opened date mistyped1646S2",
                "actor": "Dana1646S2",
                "event_date": "2027-01-11",
            },
        )

    def test_opened_date_correction_unstrands_inspection(self) -> None:
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1646S2",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-1646S2",
                "site_id": "1",
                "location": "North trench1646S2",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores1646S2",
                "opened_date": "2027-01-10",
                "notes": "",
            },
        )
        inspection = {
            "form": "inspect",
            "inspected_date": "2027-01-08",
            "competent_person": "Dana1646S2",
            "result": "safe_to_enter",
            "findings": "",
            "precautions": "",
            "notes": "",
        }
        status, body = self.post("/excavations/1", inspection)
        self.assertIn("2027-01-10", body)
        self.assertNotIn("2027-01-08 by Dana1646S2", self.get_ok("/excavations/1"))

        status, body = self.correct("2027-01-06")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        detail = self.get_ok("/excavations/1")
        self.assertIn("Opened: 2027-01-06", detail)
        self.assertIn("opened_date 2027-01-10 -&gt; 2027-01-06", detail)
        self.assertIn(
            "opened_date 2027-01-10 -> 2027-01-06",
            self.get_ok("/excavations.csv"),
        )

        self.post_ok("/excavations/1", inspection)
        self.assertIn("2027-01-08 by Dana1646S2", self.get_ok("/excavations/1"))

        _status, body = self.correct("2027-01-09")
        self.assertIn("2027-01-08", body)
        self.assertIn("Opened: 2027-01-06", self.get_ok("/excavations/1"))

        _status, body = self.correct("2027-01-03")
        self.assertIn("2027-01-04", body)
        self.assertIn("Opened: 2027-01-06", self.get_ok("/excavations/1"))

        _status, body = self.correct("2027-01-06")
        self.assertIn("changes nothing", body)


if __name__ == "__main__":
    unittest.main()
