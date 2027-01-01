"""Ladder description typo corrected from the screen, due stands.

Hand calculation first (today 2027-01-11): LD-2524, days basis,
interval 7 entered, pass inspection 2027-01-05 by Dana2524, so
next due 2027-01-12 and cleared: live 1, cleared 1, share
100.00%. Description written "Extension laddre2524"; the tag
reads "Extension ladder2524". Correcting it with a written
reason leaves due, state and inspection standing, names the old
description and reason on the ladder screen, and CSV carries the
corrected description with the correction history. Blank and
no-reason refused, nothing stored. A second correction keeps
the first recorded description named.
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


class LadderDescriptionWd2524Tests(unittest.TestCase):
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

    def test_description_typo_corrected_due_stands(self) -> None:
        self.post_ok(
            "/ladders",
            {
                "item_id": "LD-2524",
                "description": "Extension laddre2524",
                "site": "North2524",
                "basis": "days",
                "interval_days": "7",
            },
        )
        pk = int(
            self.sql("SELECT id FROM equipment_items WHERE item_id='LD-2524'")[0][0]
        )
        self.post_ok(
            f"/ladders/{pk}/inspect",
            {
                "inspection_date": "2027-01-05",
                "inspector": "Dana2524",
                "result": "pass",
                "notes": "",
            },
        )
        page = self.get_ok("/ladders")
        self.assertIn("Live ladders: 1", page)
        self.assertIn("cleared: 1", page)
        self.assertIn("next due: 2027-01-12", page)

        # Blank description and missing reason refused, nothing stored.
        self.post_refused(
            f"/equipment/{pk}/correct",
            {
                "description": "",
                "basis": "days",
                "interval_days": "7",
                "site": "North2524",
                "reason": "tag reads ladder2524",
            },
            "description",
        )
        self.post_refused(
            f"/equipment/{pk}/correct",
            {
                "description": "Extension ladder2524",
                "basis": "days",
                "interval_days": "7",
                "site": "North2524",
                "reason": "",
            },
            "reason",
        )
        self.assertEqual(
            self.sql("SELECT description FROM equipment_items WHERE id=?", (pk,)),
            [("Extension laddre2524",)],
        )

        self.post_ok(
            f"/equipment/{pk}/correct",
            {
                "description": "Extension ladder2524",
                "basis": "days",
                "interval_days": "7",
                "site": "North2524",
                "reason": "tag reads ladder2524",
            },
        )
        page = self.get_ok("/ladders")
        self.assertIn("Extension ladder2524", page)
        self.assertIn("Extension laddre2524", page)
        self.assertIn("tag reads ladder2524", page)
        self.assertIn("next due: 2027-01-12", page)
        self.assertIn("cleared: 1", page)

        # Second correction keeps the first recorded description named.
        self.post_ok(
            f"/equipment/{pk}/correct",
            {
                "description": "Extension ladder 2524 north",
                "basis": "days",
                "interval_days": "7",
                "site": "North2524",
                "reason": "north tag confirmed2524",
            },
        )
        page = self.get_ok("/ladders")
        self.assertIn("Extension laddre2524", page)
        self.assertIn("north tag confirmed2524", page)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/ladders.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["description"], "Extension ladder 2524 north")
        self.assertEqual(rows[0]["next_due"], "2027-01-12")
        self.assertIn("Extension laddre2524", rows[0]["correction_note"])
        self.assertIn("tag reads ladder2524", rows[0]["correction_note"])


if __name__ == "__main__":
    unittest.main()
