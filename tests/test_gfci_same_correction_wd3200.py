"""GFCI correction with the recorded values refused (wd3200).

Worked figures, written before running. Today 2027-01-11.
GF-3200 entered service 2026-10-11, interval 3 months, and
passed its GFCI trip test that day, so the next test is due
2027-01-11: due today, not overdue. The competent person was
typed "Anaa3200" for Ana3200. Resubmitting the correction
form with every recorded value unchanged must be refused by
name and write no correction history. A real correction of
the competent person then names only that change (no false
"test_interval_months 3 -> 3"), and the due date stands.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciSameCorrectionWd3200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha3200",
                "opened_date": "2026-09-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-3200",
                "site_id": "1",
                "location": "Gate cabin3200",
                "description": "GFCI receptacle, temp power",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Anaa3200",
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
                "tested_by": "Ana3200",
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
                "location": "Gate cabin3200",
                "description": "GFCI receptacle, temp power",
                "competent_person": competent,
                "test_interval_months": "3",
                "reason": "competent person name typed wrong3200",
                "actor": "Sara3200",
                "event_date": "2027-01-11",
            },
        )

    def detail(self) -> str:
        status, _h, body = self.c.request("GET", "/gfci/1")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_same_correction_refused_real_one_stands(self) -> None:
        body = self.detail()
        self.assertIn("Competent person: Anaa3200", body)
        self.assertIn("next test due 2027-01-11", body)

        _status, _h, body = self.correct("Anaa3200")
        self.assertIn("already stands with these values", body)
        body = self.detail()
        self.assertIn("Competent person: Anaa3200", body)
        self.assertNotIn("test_interval_months 3", body)
        self.assertIn("next test due 2027-01-11", body)

        status, _h, body = self.correct("Ana3200")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        body = self.detail()
        self.assertIn("Competent person: Ana3200", body)
        self.assertIn("Anaa3200 -&gt; Ana3200", body)
        self.assertNotIn("test_interval_months 3", body)
        self.assertIn("next test due 2027-01-11", body)


if __name__ == "__main__":
    unittest.main()
