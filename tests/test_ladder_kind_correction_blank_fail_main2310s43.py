"""Correcting the kind to ladder must not strand a blank-notes fail.

Hand calculation first (today 2027-01-11): a defective ladder is
tagged "Do Not Use" and withdrawn until repaired
(29 CFR 1926.1053(b)(16)), so a ladder fail must name the defect.
LD-2310S43 (days basis, interval 30) registered kind harness takes
a fail on 2027-01-10 by Mona2310S43 with blank notes, which stands
for a harness. Correcting its kind to ladder must refuse naming
the defect required, kind staying harness and ladders live 0;
after the inspection notes are corrected to "rung cracked2310S43"
the kind correction stands: ladders live 1, do not use 1, defect
named. LD-2310S43B: blank-notes harness fail 2027-01-10 voided,
kind corrected to ladder (no standing fail), then restoring the
void fail on either door must refuse, the inspection staying
void. Control LD-2310S43C: blank-notes fail 2027-01-05 then pass
2027-01-09 (next due 2027-02-08), so kind to ladder stands cleared.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderKindCorrectionBlankFailTests(unittest.TestCase):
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
                "site": "North2310S43",
                "basis": "days",
                "interval_days": "30",
            },
        )
        return int(
            self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[0][0]
        )

    def inspect(self, pk: int, when: str, result: str, notes: str = "") -> int:
        self.post_ok(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Mona2310S43",
                "result": result,
                "notes": notes,
            },
        )
        return int(
            self.sql(
                "SELECT MAX(id) FROM equipment_inspections WHERE item_id=?", (pk,)
            )[0][0]
        )

    def correct_kind(self, pk: int) -> dict[str, str]:
        return {
            "kind": "ladder",
            "description": "kit",
            "site": "North2310S43",
            "basis": "days",
            "interval_days": "30",
            "reason": "it is a ladder2310S43",
        }

    def kind_of(self, pk: int) -> str:
        return str(self.sql("SELECT kind FROM equipment_items WHERE id=?", (pk,))[0][0])

    def test_kind_to_ladder_over_blank_notes_fail_refused(self) -> None:
        pk = self.register("LD-2310S43")
        insp = self.inspect(pk, "2027-01-10", "fail")
        self.post_refused(
            f"/equipment/{pk}/correct",
            self.correct_kind(pk),
            "defect is required in notes",
        )
        self.assertEqual(self.kind_of(pk), "harness")
        self.assertIn("Live ladders: 0", self.get_ok("/ladders"))

        # Name the defect on the standing fail first, then it stands.
        self.post_ok(
            f"/equipment/inspection/{insp}/correct-inspector",
            {
                "inspector": "Mona2310S43",
                "result": "fail",
                "notes": "rung cracked2310S43",
                "reason": "defect named2310S43",
            },
        )
        self.post_ok(f"/equipment/{pk}/correct", self.correct_kind(pk))
        self.assertEqual(self.kind_of(pk), "ladder")
        page = self.get_ok("/ladders")
        self.assertIn("Live ladders: 1", page)
        self.assertIn("do not use: 1", page)
        self.assertIn("rung cracked2310S43", page)

    def test_restore_blank_notes_fail_onto_ladder_refused_both_doors(self) -> None:
        pk = self.register("LD-2310S43B")
        insp = self.inspect(pk, "2027-01-10", "fail")
        self.post_ok(
            f"/equipment/inspection/{insp}/void",
            {"reason": "entered on wrong item2310S43"},
        )
        self.post_ok(f"/equipment/{pk}/correct", self.correct_kind(pk))
        self.assertEqual(self.kind_of(pk), "ladder")
        for path in (
            f"/equipment/inspection/{insp}/restore",
            f"/ladders/inspection/{insp}/restore",
        ):
            self.post_refused(
                path,
                {"reason": "it was this ladder2310S43"},
                "defect is required in notes",
            )
        self.assertEqual(
            self.sql(
                "SELECT void_reason FROM equipment_inspections WHERE id=?", (insp,)
            ),
            [("entered on wrong item2310S43",)],
        )
        self.assertIn("do not use: 0", self.get_ok("/ladders"))

    def test_kind_to_ladder_after_later_pass_stands(self) -> None:
        pk = self.register("LD-2310S43C")
        self.inspect(pk, "2027-01-05", "fail")
        self.inspect(pk, "2027-01-09", "pass")
        self.post_ok(f"/equipment/{pk}/correct", self.correct_kind(pk))
        self.assertEqual(self.kind_of(pk), "ladder")
        page = self.get_ok("/ladders")
        self.assertIn("cleared: 1", page)
        self.assertIn("next due: 2027-02-08", page)
