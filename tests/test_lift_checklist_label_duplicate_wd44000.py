"""Same pre-lift check under a new item ID is one check, not two.

Hand calculation first (today 2027-01-11):
- LP-44000 load 10 t, chart 20 t, threshold 75 -> 50.00% of chart.
- CH-44000A "Load chart in cab44000" pending, CH-44000B
  "Rigging inspected44000" done: live 2, done 1, pending 1,
  done of applicable 1/2 = 50.00%.
- The same check respelled under CH-44000C refuses naming
  CH-44000A; correcting CH-44000B into that label refuses and B
  stays done; after withdrawing A the respelled label stands as
  CH-44000D and restoring A refuses naming CH-44000D.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftChecklistLabelDuplicateWd44000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Checklist Site44000",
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
            "/lifts",
            {
                "plan_id": "LP-44000",
                "site_id": "1",
                "crane": "Mobile crane 44000",
                "load_description": "Precast beam",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar44000",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM lift_plans WHERE plan_id='LP-44000'")[0][0]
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

    def counts(self) -> tuple[int, int, int]:
        row = self.sql(
            "SELECT SUM(withdrawn=0), "
            "SUM(withdrawn=0 AND status='done'), "
            "SUM(withdrawn=0 AND status='pending') "
            "FROM lift_checklist_items WHERE plan_pk=?",
            (self.pk,),
        )[0]
        return (int(row[0]), int(row[1]), int(row[2]))

    def item_pk(self, item_id: str) -> int:
        return int(
            self.sql(
                "SELECT id FROM lift_checklist_items "
                "WHERE plan_pk=? AND item_id=? ORDER BY id DESC",
                (self.pk, item_id),
            )[0][0]
        )

    def add(self, item_id: str, label: str) -> str:
        return self.post_ok(
            f"/lifts/{self.pk}",
            {"form": "checklist_add", "item_id": item_id, "label": label},
        )

    def act(self, form: str, item_id: str, **extra: str) -> str:
        fields = {
            "form": form,
            "item_pk": str(self.item_pk(item_id)),
            "reason": "sheet44000",
            "actor": "Mona44000",
            "event_date": "2027-01-11",
        }
        fields.update(extra)
        return self.post_ok(f"/lifts/{self.pk}", fields)

    def test_same_check_respelled_refused_at_every_door(self) -> None:
        self.add("CH-44000A", "Load chart in cab44000")
        self.add("CH-44000B", "Rigging inspected44000")
        self.act(
            "checklist_check",
            "CH-44000B",
            checked_by="Mona44000",
            checked_date="2027-01-11",
        )
        self.assertEqual(self.counts(), (2, 1, 1))

        body = self.add("CH-44000C", "load  chart in cab44000")
        self.assertIn("CH-44000A", body)
        self.assertEqual(self.counts(), (2, 1, 1))

        body = self.act(
            "checklist_correct", "CH-44000B", label="load  chart in cab44000"
        )
        self.assertIn("CH-44000A", body)
        self.assertEqual(self.counts(), (2, 1, 1))
        self.assertEqual(
            self.sql(
                "SELECT label, status FROM lift_checklist_items "
                "WHERE item_id='CH-44000B'"
            ),
            [("Rigging inspected44000", "done")],
        )

        self.act("checklist_withdraw", "CH-44000A")
        self.add("CH-44000D", "load  chart in cab44000")
        self.assertEqual(self.counts(), (2, 1, 1))

        body = self.act("checklist_restore", "CH-44000A")
        self.assertIn("CH-44000D", body)
        self.assertEqual(self.counts(), (2, 1, 1))


if __name__ == "__main__":
    unittest.main()
