"""First-aid kit inspection register.

Hand calculation first (today 2027-01-11):
- FA-1 interval 7 placed 2026-12-28, check 2027-01-04
  complete -> due 2027-01-11, due today, not overdue.
- FA-2 interval 7 placed 2026-12-20, check 2026-12-28
  missing gloves -> due 2027-01-04, overdue by 7 days,
  incomplete.
- FA-3 interval 14 placed 2027-01-02, never checked ->
  due 2027-01-16, never checked, interval flagged longer
  than the weekly check in 1926.50(d)(2).
- Live 3, overdue 1, incomplete 1, never checked 1.
- Recheck FA-2 2027-01-11 complete -> due 2027-01-18,
  overdue 0, incomplete 0; withdraw that check -> back to
  1 and 1; restore -> 0 and 0.
- Correct FA-1 interval 7 -> 5 -> due 2027-01-09,
  overdue by 2 days.
- Withdraw FA-3 -> live 2, never checked 0; restore ->
  live 3, never checked 1.
- Export header + 3 rows.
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


class FirstAid2984Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2984",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, **over: str) -> None:
        fields = {
            "kit_id": "FA-1",
            "site_id": "1",
            "location": "Gate cabin",
            "contents": "bandages; gauze; gloves",
            "responsible": "Ana2984",
            "placed_date": "2026-12-28",
            "check_interval_days": "7",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/first-aid", fields)

    def pk(self, kit_id: str) -> int:
        return int(
            self.sql("SELECT id FROM first_aid_kits WHERE kit_id=?", (kit_id,))[0][0]
        )

    def check(self, kit_id: str, **over: str) -> None:
        fields = {
            "form": "check",
            "checked_date": "2027-01-04",
            "checked_by": "Ana2984",
            "result": "complete",
            "missing_items": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok(f"/first-aid/{self.pk(kit_id)}", fields)

    def test_kits_overdue_incomplete_never_checked_export(self) -> None:
        self.add()
        self.add(
            kit_id="FA-2",
            location="=SUM(A1) store",
            placed_date="2026-12-20",
        )
        self.add(
            kit_id="FA-3",
            location="Tower base",
            placed_date="2027-01-02",
            check_interval_days="14",
        )
        self.check("FA-1")
        self.check(
            "FA-2",
            checked_date="2026-12-28",
            result="missing",
            missing_items="gloves",
        )
        body = self.get_ok("/first-aid")
        self.assertIn("Live kits: 3", body)
        self.assertIn("overdue checks: 1", body)
        self.assertIn("incomplete: 1", body)
        self.assertIn("never checked: 1", body)
        self.assertIn("2027-01-11", body)  # FA-1 due today
        self.assertIn("due today", body)
        self.assertIn("2027-01-04", body)  # FA-2 due, passed
        self.assertIn("overdue by 7 days", body)
        self.assertIn("gloves", body)  # FA-2 missing, named
        self.assertIn("2027-01-16", body)  # FA-3 due from placed
        self.assertIn("longer than the weekly", body)

        # Refusals by name, nothing stored.
        base = {
            "kit_id": "FA-9",
            "site_id": "1",
            "location": "Office",
            "contents": "bandages",
            "responsible": "Ana2984",
            "placed_date": "2027-01-11",
            "check_interval_days": "7",
            "notes": "",
        }
        for fields, needle in (
            ({"kit_id": "fa-1"}, "already recorded"),
            ({"contents": ""}, "contents is empty"),
            ({"check_interval_days": ""}, "check_interval_days"),
            ({"check_interval_days": "0"}, "check_interval_days"),
            ({"check_interval_days": "weekly"}, "check_interval_days"),
            (
                {"check_interval_days": "99999999999999999999"},
                "check_interval_days",
            ),
            ({"site_id": "99"}, "not a recorded site"),
            ({"location": ""}, "location is empty"),
        ):
            _status, _h, resp = self.c.post("/first-aid", {**base, **fields})
            self.assertIn(needle, resp, fields)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_kits"), [(3,)])

        # Check refusals: result/missing mismatch, unknown
        # result, check before the kit was placed.
        for fields, needle in (
            (
                {"result": "missing", "missing_items": ""},
                "missing_items is empty",
            ),
            (
                {"result": "complete", "missing_items": "gloves"},
                "complete check",
            ),
            ({"result": "fine"}, "result"),
            ({"checked_date": "2026-12-19"}, "before the kit was placed"),
        ):
            _status, _h, resp = self.c.post(
                f"/first-aid/{self.pk('FA-2')}",
                {
                    "form": "check",
                    "checked_date": "2027-01-11",
                    "checked_by": "Ana2984",
                    "result": "complete",
                    "missing_items": "",
                    "notes": "",
                    **fields,
                },
            )
            self.assertIn(needle, resp, fields)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_checks"), [(2,)])

        # Recheck FA-2 complete: overdue and incomplete clear.
        self.check("FA-2", checked_date="2027-01-11")
        body = self.get_ok("/first-aid")
        self.assertIn("overdue checks: 0", body)
        self.assertIn("incomplete: 0", body)
        self.assertIn("2027-01-18", body)
        check_pk = self.sql("SELECT id FROM first_aid_checks ORDER BY id DESC LIMIT 1")[
            0
        ][0]
        # Withdraw that check: the kit is overdue/incomplete
        # again; restore brings the recheck back.
        self.post_ok(
            f"/first-aid/{self.pk('FA-2')}",
            {
                "form": "withdraw_check",
                "check_id": str(check_pk),
                "reason": "Checked the wrong kit",
                "actor": "Ana2984",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/first-aid")
        self.assertIn("overdue checks: 1", body)
        self.assertIn("incomplete: 1", body)
        self.post_ok(
            f"/first-aid/{self.pk('FA-2')}",
            {
                "form": "restore_check",
                "check_id": str(check_pk),
                "reason": "It was this kit",
                "actor": "Ana2984",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/first-aid")
        self.assertIn("overdue checks: 0", body)
        self.assertIn("incomplete: 0", body)

        # Correct FA-1 interval 7 -> 5: due moves back,
        # old -> new kept on the record.
        self.post_ok(
            f"/first-aid/{self.pk('FA-1')}",
            {
                "form": "correct",
                "location": "Gate cabin",
                "contents": "bandages; gauze; gloves; eye wash",
                "check_interval_days": "5",
                "reason": "Busier gate than expected",
                "actor": "Ana2984",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/first-aid/{self.pk('FA-1')}")
        self.assertIn("2027-01-09", detail)
        self.assertIn("overdue by 2 days", detail)
        self.assertIn("7 -&gt; 5", detail)
        self.assertIn("eye wash", detail)

        # Withdraw and restore FA-3.
        self.post_ok(
            f"/first-aid/{self.pk('FA-3')}",
            {
                "form": "withdraw",
                "reason": "Tower work finished",
                "actor": "Ana2984",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/first-aid")
        self.assertIn("Live kits: 2", body)
        self.assertIn("never checked: 0", body)
        self.post_ok(
            f"/first-aid/{self.pk('FA-3')}",
            {
                "form": "restore",
                "reason": "Tower work resumed",
                "actor": "Ana2984",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/first-aid")
        self.assertIn("Live kits: 3", body)
        self.assertIn("never checked: 1", body)

        # Export: header + 3 rows, formula location escaped.
        rows = list(csv.reader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "kit_id")
        by_id = {r[0]: r for r in rows[1:]}
        self.assertIn("2027-01-09", by_id["FA-1"])
        self.assertIn("2027-01-18", by_id["FA-2"])
        self.assertTrue(any(c.startswith("'=") for c in by_id["FA-2"]))

    def test_huge_ids_and_far_check_refused_or_named_not_500(self) -> None:
        self.add()
        base = {
            "kit_id": "FA-9",
            "site_id": "1",
            "location": "Office",
            "contents": "bandages",
            "responsible": "Ana2984",
            "placed_date": "2027-01-11",
            "check_interval_days": "7",
            "notes": "",
        }
        for site_id in ("9" * 5000, "²"):
            status, _h, body = self.c.post("/first-aid", {**base, "site_id": site_id})
            self.assertTrue(status.startswith("200"), status)
            self.assertIn("is not a recorded site", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_kits"), [(1,)])
        status, _h, body = self.c.post(
            f"/first-aid/{self.pk('FA-1')}",
            {
                "form": "withdraw_check",
                "check_id": "9" * 5000,
                "reason": "wrong",
                "actor": "Ana2984",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("is not a check of this kit", body)
        # A long entered interval puts the next due past the
        # last showable date; it is refused by name, nothing is
        # stored, and the list and export still answer.
        _status, _h, body = self.c.post(
            "/first-aid",
            {
                "kit_id": "FA-F",
                "site_id": "1",
                "location": "Office",
                "contents": "bandages",
                "responsible": "Ana2984",
                "placed_date": "2027-01-11",
                "check_interval_days": "4000000",
                "notes": "",
            },
        )
        self.assertIn("past any date that can be shown", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_kits"), [(1,)])
        self.assertIn("FA-1", self.get_ok("/first-aid"))
        self.assertIn("FA-1", self.get_ok("/first-aid.csv"))


if __name__ == "__main__":
    unittest.main()
