"""A mistyped GFCI in-service date is correctable on its screen.

Hand calculation: today 2027-01-11, site opened 2026-12-01,
item GF-1855S4 interval 1 month, in-service typed 2027-01-10
(really 2027-01-06), so never tested next due 2027-02-10.
A test on 2027-01-08 is refused before the typed date.
Correcting in-service to 2027-01-06 moves next due to
2027-02-06; the same test then stands and next due becomes
2027-02-08 (test + 1 month).
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciInServiceCorrectionMain1855s4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1855S4",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-1855S4",
                "site_id": "1",
                "location": "Gate cabin1855S4",
                "description": "receptacle1855S4",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Omar1855S4",
                "in_service_date": "2027-01-10",
                "test_interval_months": "1",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM gfci_items")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return status, str(body)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, body = self.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def record_test(self) -> tuple[str, str]:
        return self.post(
            f"/gfci/{self.pk}",
            {
                "form": "test",
                "tested_date": "2027-01-08",
                "tested_by": "Omar1855S4",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "location": "Gate cabin1855S4",
            "description": "receptacle1855S4",
            "competent_person": "Omar1855S4",
            "in_service_date": "2027-01-06",
            "test_interval_months": "1",
            "reason": "in-service day typed wrong1855S4",
            "actor": "Nadia1855S4",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post(f"/gfci/{self.pk}", fields)

    def test_mistyped_in_service_date_corrected(self) -> None:
        page = self.get_ok(f"/gfci/{self.pk}")
        self.assertIn("In service: 2027-01-10", page)
        self.assertIn("next test due 2027-02-10", page)

        _status, body = self.record_test()
        self.assertIn("before the item entered service (2027-01-10)", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM gfci_tests"), [(0,)])

        status, body = self.correct()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        page = self.get_ok(f"/gfci/{self.pk}")
        self.assertIn("In service: 2027-01-06", page)
        self.assertIn("next test due 2027-02-06", page)
        self.assertIn("in_service_date 2027-01-10 -&gt; 2027-01-06", page)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/gfci.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertIn(
            "in_service_date 2027-01-10 -> 2027-01-06",
            rows[0]["correction_note"],
        )

        status, body = self.record_test()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM gfci_tests WHERE withdrawn=0"), [(1,)]
        )
        page = self.get_ok(f"/gfci/{self.pk}")
        self.assertIn("next test due 2027-02-08", page)

        # Controls: nothing stored.
        for over, needle in (
            ({"in_service_date": ""}, "in_service_date is empty"),
            ({"in_service_date": "2027-01-12"}, "2027-01-12"),
            ({"in_service_date": "2026-11-30"}, "2026-12-01"),
            ({"in_service_date": "2027-01-09"}, "2027-01-08"),
            ({"in_service_date": "2027-01-06"}, "nothing was changed"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body, over)
            self.assertEqual(
                self.sql("SELECT in_service_date FROM gfci_items"),
                [("2027-01-06",)],
            )


if __name__ == "__main__":
    unittest.main()
