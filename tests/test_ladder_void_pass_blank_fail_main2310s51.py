"""Voiding a pass must not strand a blank-notes fail on a ladder.

Hand calculation first (today 2027-01-11): a defective ladder is
tagged "Do Not Use" and withdrawn until repaired
(29 CFR 1926.1053(b)(16)), so a standing ladder fail must name the
defect. LD-2310S51 (days basis, interval 30) registered kind harness
takes a blank-notes fail on 2027-01-05, then a pass on 2027-01-09
(next due 2027-02-08), and its kind corrected to ladder stands
cleared. Voiding that pass on either door would leave the
blank-notes fail standing latest — do not use with no defect named —
so it must refuse until the defect is named on the fail; then the
void stands and /ladders shows do not use 1 with the defect.
Control LD-2310S51B stays harness: voiding its pass stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderVoidPassBlankFailTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")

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

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("400"), (path, status, body[-400:]))
        self.assertIn(needle, body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def register(self, item_id: str) -> int:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": "harness",
                "description": f"kit {item_id}",
                "site": "North2310S51",
                "basis": "days",
                "interval_days": "30",
            },
        )
        return int(
            self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[0][0]
        )

    def inspect(self, pk: int, when: str, result: str) -> int:
        self.post_ok(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Mona2310S51",
                "result": result,
                "notes": "",
            },
        )
        return int(
            self.sql(
                "SELECT MAX(id) FROM equipment_inspections WHERE item_id=?", (pk,)
            )[0][0]
        )

    def test_void_pass_revealing_blank_ladder_fail_refused_both_doors(self) -> None:
        pk = self.register("LD-2310S51")
        fail = self.inspect(pk, "2027-01-05", "fail")
        passed = self.inspect(pk, "2027-01-09", "pass")
        self.post_ok(
            f"/equipment/{pk}/correct",
            {
                "kind": "ladder",
                "description": "kit LD-2310S51",
                "site": "North2310S51",
                "basis": "days",
                "interval_days": "30",
                "reason": "it is a ladder2310S51",
            },
        )
        page = self.get_ok("/ladders")
        self.assertIn("cleared: 1", page)
        self.assertIn("next due: 2027-02-08", page)

        for path in (
            f"/equipment/inspection/{passed}/void",
            f"/ladders/inspection/{passed}/void",
        ):
            self.post_refused(
                path,
                {"reason": "pass on wrong ladder2310S51"},
                "defect is required in notes",
            )
        self.assertEqual(
            self.sql(
                "SELECT void_reason FROM equipment_inspections WHERE id=?", (passed,)
            ),
            [("",)],
        )
        page = self.get_ok("/ladders")
        self.assertIn("cleared: 1", page)
        self.assertIn("do not use: 0", page)

        # Name the defect on the standing fail first, then void stands.
        self.post_ok(
            f"/equipment/inspection/{fail}/correct-inspector",
            {
                "inspector": "Mona2310S51",
                "result": "fail",
                "notes": "rung cracked2310S51",
                "reason": "defect named2310S51",
            },
        )
        self.post_ok(
            f"/ladders/inspection/{passed}/void",
            {"reason": "pass on wrong ladder2310S51"},
        )
        page = self.get_ok("/ladders")
        self.assertIn("do not use: 1", page)
        self.assertIn("rung cracked2310S51", page)

    def test_void_pass_on_harness_stands(self) -> None:
        pk = self.register("LD-2310S51B")
        self.inspect(pk, "2027-01-05", "fail")
        passed = self.inspect(pk, "2027-01-09", "pass")
        self.post_ok(
            f"/equipment/inspection/{passed}/void",
            {"reason": "pass on wrong item2310S51"},
        )
        self.assertEqual(
            self.sql(
                "SELECT void_reason FROM equipment_inspections WHERE id=?", (passed,)
            ),
            [("pass on wrong item2310S51",)],
        )
