"""Excavation daily-inspection register.

Hand calculation first (today 2027-01-11):
- EX-1 depth 6.5 ft, shoring, opened 2027-01-09; inspection
  2027-01-11 by Dana (competent person), safe to enter.
- EX-2 depth 4 ft, none under 5 ft, opened 2027-01-09;
  inspection 2027-01-10 hazard found (cracks in wall) ->
  do-not-enter and not inspected today.
- EX-3 depth 8 ft, shielding, opened 2027-01-11, never
  inspected.
- Live 3, not inspected today 2 (EX-2, EX-3), do-not-enter 1
  (EX-2), never inspected 1 (EX-3).
- Safe re-inspection of EX-2 on 2027-01-11 clears
  do-not-enter and not-inspected-today for EX-2: counts 1/0.
- Withdraw that inspection -> back to 2/1; restore -> 1/0.
- Correct EX-1 depth 6.5 -> 7.5, old -> new kept.
- Withdraw EX-3 -> live 2, never inspected 0; restore -> 3/1.
- Refusals store nothing: duplicate id, none at 5 ft, blank
  system, blank depth, unknown site, inspection before opened,
  hazard without findings, blank competent person.
- Export header + 3 rows, formula cell escaped.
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


class Excavations3010Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Trench Site3010",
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
            "excavation_id": "EX-1",
            "site_id": "1",
            "location": "North trench",
            "depth_feet": "6.5",
            "protective_system": "shoring",
            "system_detail": "hydraulic shores",
            "opened_date": "2027-01-09",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/excavations", fields)

    def inspect(self, pk: int, **over: str) -> None:
        fields = {
            "form": "inspect",
            "inspected_date": "2027-01-11",
            "competent_person": "Dana",
            "result": "safe_to_enter",
            "findings": "",
            "precautions": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok(f"/excavations/{pk}", fields)

    def refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status))
        self.assertIn(needle, body)

    def test_register_daily_inspection_and_do_not_enter(self) -> None:
        self.add()
        self.add(
            excavation_id="EX-2",
            location="=SUM(A1) south trench",
            depth_feet="4",
            protective_system="none_under_5ft",
            system_detail="competent person saw no cave-in indication",
        )
        self.add(
            excavation_id="EX-3",
            location="East trench",
            depth_feet="8",
            protective_system="shielding",
            system_detail="trench box",
            opened_date="2027-01-11",
        )
        self.inspect(1)
        self.inspect(
            2,
            inspected_date="2027-01-10",
            result="hazard_found",
            findings="cracks in wall",
            precautions="workers removed",
        )
        body = self.get_ok("/excavations")
        self.assertIn("Live excavations: 3", body)
        self.assertIn("not inspected today: 2", body)
        self.assertIn("do-not-enter: 1", body)
        self.assertIn("never inspected: 1", body)
        self.assertIn("EX-2", body)
        self.assertIn("cracks in wall", body)

        # Safe re-inspection today clears EX-2.
        self.inspect(2, precautions="wall sloped back")
        body = self.get_ok("/excavations")
        self.assertIn("not inspected today: 1", body)
        self.assertIn("do-not-enter: 0", body)

        # Withdraw that inspection: hazard stands again.
        insp_pk = self.sql(
            "SELECT MAX(id) FROM excavation_inspections WHERE excavation_pk=2"
        )[0][0]
        self.post_ok(
            "/excavations/2",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(insp_pk),
                "reason": "recorded on wrong trench",
                "actor": "Dana",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/excavations")
        self.assertIn("not inspected today: 2", body)
        self.assertIn("do-not-enter: 1", body)
        self.post_ok(
            "/excavations/2",
            {
                "form": "restore_inspection",
                "inspection_id": str(insp_pk),
                "reason": "it was this trench",
                "actor": "Dana",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/excavations")
        self.assertIn("do-not-enter: 0", body)

        # Correct EX-1 depth, old -> new kept on the record.
        self.post_ok(
            "/excavations/1",
            {
                "form": "correct",
                "location": "North trench",
                "depth_feet": "7.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "reason": "re-measured",
                "actor": "Dana",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/excavations/1")
        self.assertIn("6.5 -&gt; 7.5", body)

        # Withdraw / restore EX-3.
        self.post_ok(
            "/excavations/3",
            {
                "form": "withdraw",
                "reason": "backfilled",
                "actor": "Dana",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/excavations")
        self.assertIn("Live excavations: 2", body)
        self.assertIn("never inspected: 0", body)
        self.post_ok(
            "/excavations/3",
            {
                "form": "restore",
                "reason": "reopened",
                "actor": "Dana",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/excavations")
        self.assertIn("Live excavations: 3", body)
        self.assertIn("never inspected: 1", body)

        # Export: header + 3, formula cell escaped as text.
        status, _h, text = self.c.request("GET", "/excavations.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertIn("'=SUM(A1) south trench", text)

    def test_refusals_store_nothing(self) -> None:
        self.add()
        base = {
            "excavation_id": "EX-9",
            "site_id": "1",
            "location": "West trench",
            "depth_feet": "6",
            "protective_system": "sloping",
            "system_detail": "1.5H:1V",
            "opened_date": "2027-01-09",
            "notes": "",
        }
        cases = [
            ({"excavation_id": "ex-1"}, "already recorded"),
            (
                {"depth_feet": "5", "protective_system": "none_under_5ft"},
                "1926.652(a)(1)",
            ),
            ({"protective_system": ""}, "protective_system is empty"),
            ({"depth_feet": ""}, "depth_feet is empty"),
            ({"depth_feet": "deep"}, "depth_feet"),
            ({"site_id": "999"}, "not a recorded site"),
            ({"protective_system": "magic"}, "protective_system"),
        ]
        for over, needle in cases:
            fields = dict(base)
            fields.update(over)
            self.refused("/excavations", fields, needle)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM excavations"), [(1,)])

        insp = {
            "form": "inspect",
            "inspected_date": "2027-01-11",
            "competent_person": "Dana",
            "result": "safe_to_enter",
            "findings": "",
            "precautions": "",
            "notes": "",
        }
        for over, needle in [
            ({"inspected_date": "2027-01-08"}, "before"),
            ({"competent_person": ""}, "competent_person is empty"),
            ({"result": "hazard_found"}, "findings is empty"),
            ({"result": ""}, "result is empty"),
            ({"result": "fine"}, "result"),
        ]:
            fields = dict(insp)
            fields.update(over)
            self.refused("/excavations/1", fields, needle)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavation_inspections"), [(0,)]
        )


if __name__ == "__main__":
    unittest.main()
