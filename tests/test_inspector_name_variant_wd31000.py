"""Inspector name variant is the same inspector (wd31000).

Hand calculation first (today 2027-01-11): EB-31000 panel,
interval 30, in service 2027-01-01. Inspection EI-31000 on
2027-01-04 by "Mona 31000" pass: live inspections 1, next due
2027-02-03. Resubmitting the same inspection under a new ID
with the inspector respelled "Mona  31000" (double space) must
be refused naming EI-31000 and live stays 1. A different
inspector the same day stands: live 2. After withdrawing
EI-31000, re-recording the respelled name stands again:
live 2, total rows 3.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectorNameVariant31000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Electrical Site31000",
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
            "/electrical-board",
            {
                "installation_id": "EB-31000",
                "site_id": "1",
                "kind": "distribution_panel",
                "location": "Block A riser31000",
                "interval_days": "30",
                "interval_basis": "site electrical plan31000",
                "decided_by": "Lead31000",
                "in_service_date": "2027-01-01",
                "notes": "",
            },
        )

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

    def inspect(self, inspection_id: str, inspector: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/electrical-board/1",
            {
                "form": "inspect",
                "inspection_id": inspection_id,
                "inspected_date": "2027-01-04",
                "inspector": inspector,
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        return str(status), str(body)

    def live_and_total(self) -> tuple[int, int]:
        return (
            self.sql("SELECT COUNT(*) FROM electrical_inspections WHERE withdrawn=0")[
                0
            ][0],
            self.sql("SELECT COUNT(*) FROM electrical_inspections")[0][0],
        )

    def test_respelled_inspector_same_day_refused(self) -> None:
        status, _body = self.inspect("EI-31000", "Mona 31000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_and_total(), (1, 1))

        status, body = self.inspect("EI-31000B", "Mona  31000")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("EI-31000", body)
        self.assertEqual(self.live_and_total(), (1, 1))

        status, _body = self.inspect("EI-31000C", "Omar31000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_and_total(), (2, 2))

        pk = self.sql(
            "SELECT id FROM electrical_inspections WHERE inspection_id='EI-31000'"
        )[0][0]
        self.post_ok(
            "/electrical-board/1",
            {
                "form": "withdraw_inspection",
                "inspection_pk": str(pk),
                "reason": "entered twice31000",
                "actor": "Lead31000",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live_and_total(), (1, 2))

        status, _body = self.inspect("EI-31000D", "Mona  31000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_and_total(), (2, 3))
