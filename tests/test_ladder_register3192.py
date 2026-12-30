"""Ladder register: dedicated screen over equipment records.

Hand calculation first (today 2027-03-10):
- L-A days/30, pass 2027-03-01 -> due 2027-03-31, cleared.
- L-B days/7, pass 2027-03-01 -> due 2027-03-08, overdue.
- L-C days/30, fail 2027-03-09 "rung cracked" -> do not use.
- L-D each_use, never inspected -> due before first use.
- Harness H-X passes today; it is not a ladder and must not
  appear in ladder counts or the ladder CSV.
Live ladders 4 = cleared 1, do not use 1, due 2; share 25.00%.
Assign L-A, then fail it from the ladder screen: recall named,
cleared 0, do not use 2, share 0.00%. Void that fail with a
reason: cleared 1, do not use 1. Restore the void: do not use 2.
Repair pass the same day: cleared 1, do not use 1 (L-C only).
Retire L-D on the equipment screen: live 3, retired 1,
share 1/3 = 33.33%.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderRegister3192Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.c.request("GET", "/")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO workers(employee_id, full_name) VALUES ('W1','Ann3192')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("400"), (path, status, body[-400:]))
        self.assertIn(needle, body)
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def register(self, item_id: str, basis: str, interval: str, desc: str = "") -> int:
        self.post_ok(
            "/ladders",
            {
                "item_id": item_id,
                "description": desc,
                "site": "Yard3192",
                "basis": basis,
                "interval_days": interval,
            },
        )
        return int(
            self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[0][0]
        )

    def inspect(self, pk: int, when: str, result: str, notes: str = "") -> None:
        self.post_ok(
            f"/ladders/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Comp3192",
                "result": result,
                "notes": notes,
            },
        )

    def test_ladder_register(self) -> None:
        la = self.register("L-A", "days", "30", "=SUM(A1:A2) extension")
        lb = self.register("L-B", "days", "7")
        lc = self.register("L-C", "days", "30")
        ld = self.register("L-D", "each_use", "")
        self.inspect(la, "2027-03-01", "pass")
        self.inspect(lb, "2027-03-01", "pass")
        self.inspect(lc, "2027-03-09", "fail", "rung cracked3192")
        # A harness on the equipment register is not a ladder.
        self.post_ok(
            "/equipment",
            {
                "item_id": "H-X",
                "kind": "harness",
                "description": "blue",
                "site": "Yard3192",
                "basis": "each_use",
                "interval_days": "",
            },
        )
        hx = int(self.sql("SELECT id FROM equipment_items WHERE item_id='H-X'")[0][0])
        self.post_ok(
            f"/equipment/{hx}/inspect",
            {
                "inspection_date": "2027-03-10",
                "inspector": "Comp3192",
                "result": "pass",
                "notes": "",
            },
        )

        body = self.get_ok("/ladders")
        self.assertIn("Live ladders: 4", body)
        self.assertIn("cleared: 1", body)
        self.assertIn("do not use: 1", body)
        self.assertIn("inspection due: 2", body)
        self.assertIn("retired: 0", body)
        self.assertIn("cleared share: 25.00%", body)
        self.assertIn("2027-03-31", body)  # L-A next due
        self.assertIn("2027-03-08", body)  # L-B overdue due date
        self.assertIn("rung cracked3192", body)
        self.assertNotIn("H-X", body)

        csv_body = self.get_ok("/ladders.csv")
        lines = [ln for ln in csv_body.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 5)  # header + 4 ladders
        self.assertIn("'=SUM(A1:A2) extension", csv_body)
        self.assertNotIn("H-X", csv_body)

        # Refusals save nothing.
        before = self.sql("SELECT COUNT(*) FROM equipment_items")[0][0]
        self.post_refused(
            "/ladders",
            {
                "item_id": "l-a",
                "description": "",
                "site": "Yard3192",
                "basis": "days",
                "interval_days": "30",
            },
            "already in the register",
        )
        self.post_refused(
            "/ladders",
            {
                "item_id": "L-E",
                "description": "",
                "site": "",
                "basis": "days",
                "interval_days": "30",
            },
            "site is required",
        )
        self.post_refused(
            "/ladders",
            {
                "item_id": "L-E",
                "description": "",
                "site": "Yard3192",
                "basis": "",
                "interval_days": "",
            },
            "basis must be chosen",
        )
        self.post_refused(
            f"/ladders/{hx}/inspect",
            {
                "inspection_date": "2027-03-10",
                "inspector": "Comp3192",
                "result": "pass",
                "notes": "",
            },
            "not a ladder",
        )
        self.post_refused(
            f"/ladders/{la}/inspect",
            {
                "inspection_date": "2027-03-11",
                "inspector": "Comp3192",
                "result": "pass",
                "notes": "",
            },
            "in the future",
        )
        self.post_refused(
            f"/ladders/{la}/inspect",
            {
                "inspection_date": "2027-03-10",
                "inspector": "Comp3192",
                "result": "fail",
                "notes": "",
            },
            "defect",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items")[0][0], before)

        # Assign L-A, fail it from the ladder screen: recall named.
        self.post_ok(
            f"/equipment/{la}/assign",
            {"employee_id": "W1", "assigned_date": "2027-03-10"},
        )
        self.inspect(la, "2027-03-10", "fail", "foot bent3192")
        body = self.get_ok("/ladders")
        self.assertIn("cleared: 0", body)
        self.assertIn("do not use: 2", body)
        self.assertIn("cleared share: 0.00%", body)
        self.assertIn("recall", body)
        self.assertIn("foot bent3192", body)

        # Void that fail with a reason, restore the void, then a
        # repair pass clears L-A again.
        fail_pk = int(
            self.sql(
                "SELECT id FROM equipment_inspections WHERE item_id=? "
                "AND result='fail' ORDER BY id DESC LIMIT 1",
                (la,),
            )[0][0]
        )
        self.post_refused(
            f"/ladders/inspection/{fail_pk}/void", {"reason": ""}, "reason is required"
        )
        self.post_ok(
            f"/ladders/inspection/{fail_pk}/void",
            {"reason": "recorded on wrong ladder3192"},
        )
        body = self.get_ok("/ladders")
        self.assertIn("cleared: 1", body)
        self.assertIn("do not use: 1", body)
        self.post_ok(
            f"/ladders/inspection/{fail_pk}/restore",
            {"reason": "it was this ladder3192"},
        )
        body = self.get_ok("/ladders")
        self.assertIn("do not use: 2", body)
        self.inspect(la, "2027-03-10", "pass", "foot replaced3192")
        body = self.get_ok("/ladders")
        self.assertIn("cleared: 1", body)
        self.assertIn("do not use: 1", body)

        # Retire L-D on the equipment screen: live 3, share 33.33%.
        self.post_ok(f"/equipment/{ld}/retire", {"reason": "scrapped3192"})
        body = self.get_ok("/ladders")
        self.assertIn("Live ladders: 3", body)
        self.assertIn("retired: 1", body)
        self.assertIn("cleared share: 33.33%", body)
        self.post_refused(
            f"/ladders/{ld}/inspect",
            {
                "inspection_date": "2027-03-10",
                "inspector": "Comp3192",
                "result": "pass",
                "notes": "",
            },
            "retired",
        )


if __name__ == "__main__":
    unittest.main()
