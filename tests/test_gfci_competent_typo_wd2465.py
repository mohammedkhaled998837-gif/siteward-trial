"""GFCI competent-person name typo corrected from the screen (wd2465).

Hand expectation, written before running. Today 2027-01-11.
GF-2465 entered service 2026-10-11, interval 3 months, and
passed its GFCI trip test that day, so the next test is due
2027-01-11: due today, not overdue. The competent person was
typed "Anaa2465" for Ana2465. Correcting it with a reason
names old and new on the item, the CSV carries Ana2465, and
the due-today date and the standing pass do not move. A blank
competent person is refused and nothing changes.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciCompetentTypoWd2465Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2465",
                "opened_date": "2026-09-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-2465",
                "site_id": "1",
                "location": "Gate cabin2465",
                "description": "GFCI receptacle, temp power",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Anaa2465",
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
                "tested_by": "Ana2465",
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

    def correct(self, competent: str) -> tuple[str, object, str]:
        return self.c.post(
            "/gfci/1",
            {
                "form": "correct",
                "location": "Gate cabin2465",
                "description": "GFCI receptacle, temp power",
                "competent_person": competent,
                "test_interval_months": "3",
                "reason": "competent person name typed wrong2465",
                "actor": "Sara2465",
                "event_date": "2027-01-11",
            },
        )

    def detail(self) -> str:
        status, _h, body = self.c.request("GET", "/gfci/1")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_competent_typo_corrected_due_today_stands(self) -> None:
        body = self.detail()
        self.assertIn("Competent person: Anaa2465", body)
        self.assertIn("next test due 2027-01-11", body)

        status, _h, body = self.correct("Ana2465")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

        body = self.detail()
        self.assertIn("Competent person: Ana2465", body)
        self.assertIn("Anaa2465 -&gt; Ana2465", body)
        self.assertIn("next test due 2027-01-11", body)
        self.assertIn("2026-10-11 by Ana2465", body)

        status, _h, body = self.c.request("GET", "/gfci.csv")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Ana2465", body)
        self.assertIn("2027-01-11", body)

        status, _h, body = self.correct("")
        self.assertIn("competent_person is empty", body)
        self.assertIn("Competent person: Ana2465", self.detail())


if __name__ == "__main__":
    unittest.main()
