"""A mistyped scaffold inspection date/person is correctable.

Hand numbers first (today 2027-01-11): SC-2310S27 erected
2027-01-04, interval 3, inspection typed 2027-01-10 pass by
Mnoa2310S27 -> due 2027-01-13, in service. The real record is
2027-01-05 by Mona2310S27, so correcting date and person makes
due 2027-01-08 and the scaffold overdue, one standing
inspection, old -> new named with the reason.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldInspectionDateCorrectionTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S27",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-2310S27",
                "site_id": "1",
                "location": "North2310S27",
                "description": "Tube2310S27",
                "erected_date": "2027-01-04",
                "competent_person": "Mona2310S27",
                "inspection_interval_days": "3",
                "notes": "",
            },
        )
        self.inspect("2027-01-10", "Mnoa2310S27")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def pk(self) -> int:
        return int(self.sql("SELECT id FROM scaffolds")[0][0])

    def inspect(self, when: str, person: str) -> None:
        self.post_ok(
            f"/scaffolds/{self.pk()}",
            {
                "form": "inspect",
                "inspected_date": when,
                "competent_person": person,
                "result": "pass",
                "findings": "complete2310S27",
            },
        )

    def inspection_id(self, offset: int = 0) -> int:
        return int(
            self.sql("SELECT id FROM scaffold_inspections ORDER BY id")[offset][0]
        )

    def correct(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "correct_inspection",
            "inspection_id": str(self.inspection_id()),
            "inspected_date": "2027-01-05",
            "competent_person": "Mona2310S27",
            "result": "pass",
            "findings": "complete2310S27",
            "reason": "sheet2310S27",
            "actor": "Omar2310S27",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def standing(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT inspected_date, competent_person, result, findings "
            "FROM scaffold_inspections WHERE withdrawn=0 ORDER BY id"
        )

    def test_date_and_person_correction_moves_due_to_overdue(self) -> None:
        page = self.get_ok(f"/scaffolds/{self.pk()}")
        self.assertIn("2027-01-13", page)
        self.assertIn("in service", page)
        self.post_ok(f"/scaffolds/{self.pk()}", self.correct())
        self.assertEqual(
            self.standing(),
            [("2027-01-05", "Mona2310S27", "pass", "complete2310S27")],
        )
        page = self.get_ok(f"/scaffolds/{self.pk()}")
        self.assertIn("2027-01-08", page)
        self.assertIn("overdue", page)
        self.assertIn("2027-01-10 -&gt; 2027-01-05", page)
        self.assertIn("Mnoa2310S27 -&gt; Mona2310S27", page)
        self.assertIn("sheet2310S27", page)
        csv_body = self.get_ok("/scaffolds.csv")
        self.assertIn("2027-01-10 -> 2027-01-05", csv_body)
        self.assertIn("Mnoa2310S27 -> Mona2310S27", csv_body)

    def test_refusals_save_nothing_and_controls_stand(self) -> None:
        before = self.standing()
        cases = [
            (
                {"inspected_date": "2027-01-10", "competent_person": "Mnoa2310S27"},
                "nothing was changed",
            ),
            ({"inspected_date": "2027-01-03"}, "2027-01-04"),
            ({"inspected_date": "2027-01-12"}, "2027-01-11"),
            ({"competent_person": "  "}, "competent_person is empty"),
            ({"inspected_date": "not-a-date"}, "not a valid"),
        ]
        for over, needle in cases:
            body = self.post_refused(f"/scaffolds/{self.pk()}", self.correct(**over))
            self.assertIn(needle, body, over)
            self.assertEqual(self.standing(), before, over)
        # Correcting onto a second standing inspection is refused.
        self.inspect("2027-01-06", "Mona2310S27")
        body = self.post_refused(
            f"/scaffolds/{self.pk()}",
            self.correct(inspected_date="2027-01-06"),
        )
        self.assertIn("twice", body)
        self.assertEqual(len(self.standing()), 2)
        # Absent date/person keep recorded values: result-only
        # correction (site-16 door) still stands.
        fields = self.correct(result="fail", findings="missing tie2310S27")
        del fields["inspected_date"], fields["competent_person"]
        self.post_ok(f"/scaffolds/{self.pk()}", fields)
        self.assertEqual(self.standing()[0][0], "2027-01-10")
        self.assertEqual(self.standing()[0][1], "Mnoa2310S27")
        self.assertEqual(self.standing()[0][2], "fail")


if __name__ == "__main__":
    unittest.main()
