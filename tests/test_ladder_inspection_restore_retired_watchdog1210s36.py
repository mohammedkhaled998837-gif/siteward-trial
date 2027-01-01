"""Voided ladder inspection restored onto its retired ladder.

Hand calculation first (today 2027-01-11): Alpha1210S36 opened
2026-12-01, ladder LD-1210S36 interval 30 days, pass inspection
2027-01-04 by Mona1210S36 notes "rungs ok1210s36": standing 1,
void 0, due 2027-02-03 (2027-01-04 + 30 days). Voided via the
ladder door: standing 0, void 1. Ladder retired "worn out1210s36"
via the equipment door. Restoring the inspection via the ladder
door is refused naming LD-1210S36 and the retirement reason;
standing stays 0, void stays 1, the ladder stays retired.
Control: restore the ladder via the equipment door, then restore
the inspection via the ladder door stands: standing 1, void 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderInspectionRestoreRetiredWatchdog1210S36Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S36",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/ladders",
            {
                "item_id": "LD-1210S36",
                "description": "Extension ladder1210s36",
                "site": "Alpha1210S36",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.item_pk = int(
            self.sql("SELECT id FROM equipment_items WHERE item_id='LD-1210S36'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def counts(self) -> tuple[int, int]:
        rows = self.sql(
            "SELECT SUM(void_reason=''), SUM(void_reason<>'') "
            f"FROM equipment_inspections WHERE item_id={self.item_pk}"
        )
        return int(rows[0][0]), int(rows[0][1])

    def retired_reason(self) -> str:
        return str(
            self.sql(
                f"SELECT retired_reason FROM equipment_items WHERE id={self.item_pk}"
            )[0][0]
        )

    def test_restore_onto_retired_ladder_refused_control_stands(self) -> None:
        self.post_ok(
            f"/ladders/{self.item_pk}/inspect",
            {
                "inspection_date": "2027-01-04",
                "inspector": "Mona1210S36",
                "result": "pass",
                "notes": "rungs ok1210s36",
            },
        )
        inspection = int(
            self.sql(
                f"SELECT id FROM equipment_inspections WHERE item_id={self.item_pk}"
            )[0][0]
        )
        self.assertEqual(self.counts(), (1, 0))
        self.post_ok(
            f"/ladders/inspection/{inspection}/void",
            {"reason": "entered twice1210s36"},
        )
        self.assertEqual(self.counts(), (0, 1))
        self.post_ok(f"/equipment/{self.item_pk}/retire", {"reason": "worn out1210s36"})
        self.assertEqual(self.retired_reason(), "worn out1210s36")

        status, _h, body = self.c.post(
            f"/ladders/inspection/{inspection}/restore",
            {"reason": "record confirmed1210s36"},
        )
        self.assertIn("LD-1210S36", str(body), (status, str(body)[-400:]))
        self.assertIn("worn out1210s36", str(body))
        self.assertIn("retired", str(body))
        self.assertEqual(self.counts(), (0, 1), (status, str(body)[-400:]))
        self.assertEqual(self.retired_reason(), "worn out1210s36")

        self.post_ok(
            f"/equipment/{self.item_pk}/restore",
            {"reason": "repaired1210s36"},
        )
        self.assertEqual(self.retired_reason(), "")
        self.post_ok(
            f"/ladders/inspection/{inspection}/restore",
            {"reason": "record confirmed1210s36"},
        )
        self.assertEqual(self.counts(), (1, 0))


if __name__ == "__main__":
    unittest.main()
