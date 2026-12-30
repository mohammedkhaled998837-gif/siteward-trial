"""Detail pages: a POST whose form value is not one of the page's
forms (or is missing) is refused by name, never a silent 200 render
that looks like a submission while nothing was saved."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DetailFormTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Riverside Tower",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        # Hand calc, today 2028-06-15: one open action due 06-20 and
        # one planned inspection on 06-15, both at site 1.
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix guardrail2532",
                "site_id": "1",
                "owner": "Nadia2532",
                "due_date": "2028-06-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2028-06-15",
                "inspector": "Omar2532",
                "area": "Deck",
                "status": "planned",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_unknown_or_missing_action_form_refused_by_name(self) -> None:
        for fields in (
            {
                "form": "closed",
                "evidence_note": "Rail replaced2532",
                "verified_by": "Nadia2532",
            },
            {"form": "banana", "reason": "Fix rejected2532"},
            {"evidence_note": "Rail replaced2532", "verified_by": "Nadia2532"},
        ):
            status, _h, body = self.c.post("/actions/1", fields)
            self.assertTrue(status.startswith("400"), (fields, status, body))
            if "form" in fields:
                self.assertIn(fields["form"], body)
            self.assertIn("close", body)
            self.assertIn("reopen", body)
            self.assertEqual(
                self.sql("SELECT status FROM actions WHERE id=1"), [("open",)]
            )

    def test_known_action_forms_unchanged(self) -> None:
        status, _h, body = self.c.post(
            "/actions/1",
            {
                "form": "close",
                "evidence_note": "Rail replaced2532",
                "verified_by": "Nadia2532",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=1"), [("closed",)]
        )
        status, _h, body = self.c.post(
            "/actions/1", {"form": "reopen", "reason": "Fix rejected2532"}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.sql("SELECT status FROM actions WHERE id=1"), [("open",)])

    def test_unknown_or_missing_inspection_form_refused_by_name(self) -> None:
        for fields in (
            {
                "form": "observations",
                "description": "Guardrail gap2532",
                "observed_date": "2028-06-15",
            },
            {"form": "finished"},
            {"description": "Guardrail gap2532", "observed_date": "2028-06-15"},
        ):
            status, _h, body = self.c.post("/inspections/1", fields)
            self.assertTrue(status.startswith("400"), (fields, status, body))
            if "form" in fields:
                self.assertIn(fields["form"], body)
            self.assertIn("observation", body)
            self.assertIn("finish", body)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM observations"), [(0,)])
            self.assertEqual(
                self.sql("SELECT status FROM inspections WHERE id=1"),
                [("planned",)],
            )

    def test_known_inspection_forms_unchanged(self) -> None:
        status, _h, body = self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "description": "Guardrail gap2532",
                "observed_date": "2028-06-15",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM observations"), [(1,)])
        status, _h, body = self.c.post("/inspections/1", {"form": "finish"})
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT status FROM inspections WHERE id=1"), [("done",)]
        )


if __name__ == "__main__":
    unittest.main()
