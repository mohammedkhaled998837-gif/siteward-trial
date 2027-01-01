"""A ladder fail needs its defect named on the Equipment door too.

Hand calculation first (today 2027-01-11): LD-2310S32, days basis,
interval 30 entered, pass inspection 2027-01-06 by Mona2310S32, so
next due 2027-02-05 and cleared. A defective ladder is tagged
"Do Not Use" and withdrawn until repaired (29 CFR 1926.1053(b)(16)),
so the Ladder door refuses a fail with no defect notes. The same
ladder is the same record on the Equipment register: recording its
fail there on 2027-01-10 with blank notes must refuse the same way,
inspections staying 1 and cleared standing; with the defect named
("rung cracked2310S32") it stands, do not use. A harness fail with
blank notes still stands (the defect-notes rule is the ladder rule).
Correcting a second ladder's pass to a fail with blank notes on the
Equipment door refuses likewise, the pass standing; with defect
notes the correction stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderFailNotesEquipmentDoorTests(unittest.TestCase):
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

    def register(self, item_id: str, kind: str) -> int:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": kind,
                "description": f"{kind} {item_id}",
                "site": "North2310S32",
                "basis": "days",
                "interval_days": "30",
            },
        )
        return int(
            self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[0][0]
        )

    def test_ladder_fail_blank_notes_refused_on_equipment_door(self) -> None:
        pk = self.register("LD-2310S32", "ladder")
        self.post_ok(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": "2027-01-06",
                "inspector": "Mona2310S32",
                "result": "pass",
                "notes": "",
            },
        )
        page = self.get_ok("/ladders")
        self.assertIn("cleared: 1", page)
        self.assertIn("next due: 2027-02-05", page)

        # The same fail the Ladder door refuses must refuse here too.
        self.post_refused(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Mona2310S32",
                "result": "fail",
                "notes": "",
            },
            "defect is required in notes",
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_inspections WHERE item_id=?", (pk,)
            ),
            [(1,)],
        )
        page = self.get_ok("/ladders")
        self.assertIn("cleared: 1", page)
        self.assertIn("next due: 2027-02-05", page)

        # With the defect named the fail stands: do not use.
        self.post_ok(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Mona2310S32",
                "result": "fail",
                "notes": "rung cracked2310S32",
            },
        )
        page = self.get_ok("/ladders")
        self.assertIn("do not use: 1", page)
        self.assertIn("rung cracked2310S32", page)

        # Control: a harness fail with blank notes still stands.
        harness = self.register("HN-2310S32", "harness")
        self.post_ok(
            f"/equipment/{harness}/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Mona2310S32",
                "result": "fail",
                "notes": "",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT result, notes FROM equipment_inspections WHERE item_id=?",
                (harness,),
            ),
            [("fail", "")],
        )

    def test_ladder_corrected_to_fail_blank_notes_refused(self) -> None:
        pk = self.register("LD-2310S32B", "Ladder")
        self.post_ok(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": "2027-01-06",
                "inspector": "Mona2310S32",
                "result": "pass",
                "notes": "",
            },
        )
        inspection = int(
            self.sql("SELECT id FROM equipment_inspections WHERE item_id=?", (pk,))[0][
                0
            ]
        )
        self.post_refused(
            f"/equipment/inspection/{inspection}/correct-inspector",
            {
                "inspector": "Mona2310S32",
                "inspection_date": "2027-01-06",
                "result": "fail",
                "notes": "",
                "reason": "result typed wrong2310S32",
            },
            "defect is required in notes",
        )
        self.assertEqual(
            self.sql(
                "SELECT result FROM equipment_inspections WHERE id=?", (inspection,)
            ),
            [("pass",)],
        )
        self.post_ok(
            f"/equipment/inspection/{inspection}/correct-inspector",
            {
                "inspector": "Mona2310S32",
                "inspection_date": "2027-01-06",
                "result": "fail",
                "notes": "side rail bent2310S32",
                "reason": "result typed wrong2310S32",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT result, notes FROM equipment_inspections WHERE id=?",
                (inspection,),
            ),
            [("fail", "side rail bent2310S32")],
        )


if __name__ == "__main__":
    unittest.main()
