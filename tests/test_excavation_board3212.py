"""Excavation daily-inspection board over the excavation records.

Hand calculation first (today 2027-03-10):
- EX-A opened 03-08, safe inspection 03-10 -> cleared today.
- EX-B opened 03-01, last safe 03-07 -> awaiting, waited 3 days.
- EX-C opened 03-09, never inspected -> awaiting, waited 1 day
  (today minus opened); formula location for CSV escaping.
- EX-D opened 03-05, hazard 03-08 "cracks in wall" ->
  do-not-enter only (not also awaiting), hazard age 2 days.
- EX-E opened 03-12, never -> not yet opened, outside the share.
- EX-F opened 03-02, safe 03-09, withdrawn -> withdrawn.
Live opened 4 = cleared 1 + awaiting 2 + do-not-enter 1;
not yet opened 1, withdrawn 1, cleared share 25.00%.
Inline safe inspection of EX-B on 03-10 from the board ->
cleared 2, awaiting 1, share 50.00%. Hazard for EX-D without
findings refused, counts unchanged; safe re-inspection 03-10 ->
cleared 3, do-not-enter 0, awaiting 1, share 75.00%.
Board CSV header + 6 rows in board order, formula escaped.
History CSV header + 6 inspection rows (A1 B2 C0 D2 F1);
withdrawing EX-B's 03-07 inspection names it withdrawn there
while the board stays cleared from the standing 03-10 record.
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


class ExcavationBoard3212Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 3, 10)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok(
            "/sites",
            {
                "name": "Board Site3212",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-02-01",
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
            "excavation_id": "EX-A",
            "site_id": "1",
            "location": "North trench",
            "depth_feet": "6",
            "protective_system": "shoring",
            "system_detail": "hydraulic shores",
            "opened_date": "2027-03-08",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/excavations", fields)

    def inspect(self, pk: int, **over: str) -> None:
        fields = {
            "form": "inspect",
            "inspected_date": "2027-03-10",
            "competent_person": "Dana",
            "result": "safe_to_enter",
            "findings": "",
            "precautions": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok(f"/excavations/{pk}", fields)

    def board_inspect(self, pk: int, **over: str) -> str:
        fields = {
            "inspected_date": "2027-03-10",
            "competent_person": "Dana",
            "result": "safe_to_enter",
            "findings": "",
            "precautions": "",
            "notes": "",
        }
        fields.update(over)
        return self.post_ok(f"/excavation-board/{pk}/inspect", fields)

    def seed(self) -> None:
        self.add()  # EX-A pk1
        self.add(
            excavation_id="EX-B",
            location="South trench",
            depth_feet="8",
            protective_system="shielding",
            system_detail="trench box",
            opened_date="2027-03-01",
        )
        self.add(
            excavation_id="EX-C",
            location="=SUM(A1) east trench",
            depth_feet="7",
            protective_system="sloping",
            system_detail="1.5H:1V",
            opened_date="2027-03-09",
        )
        self.add(
            excavation_id="EX-D",
            location="West trench",
            protective_system="benching",
            system_detail="benched",
            opened_date="2027-03-05",
        )
        self.today = date(2027, 3, 13)
        self.add(
            excavation_id="EX-E",
            location="Future trench",
            opened_date="2027-03-12",
        )
        self.today = date(2027, 3, 10)
        self.add(
            excavation_id="EX-F",
            location="Old trench",
            opened_date="2027-03-02",
        )
        self.inspect(1)
        self.inspect(2, inspected_date="2027-03-07")
        self.inspect(
            4,
            inspected_date="2027-03-08",
            result="hazard_found",
            findings="cracks in wall",
            precautions="workers removed",
        )
        self.inspect(6, inspected_date="2027-03-09")
        self.post_ok(
            "/excavations/6",
            {
                "form": "withdraw",
                "reason": "backfilled",
                "actor": "Dana",
                "event_date": "2027-03-10",
            },
        )

    def test_board_counts_days_and_inline_inspection(self) -> None:
        self.seed()
        body = self.get_ok("/excavation-board")
        self.assertIn("Live opened excavations: 4", body)
        self.assertIn("cleared today: 1", body)
        self.assertIn("awaiting today's inspection: 2", body)
        self.assertIn("do-not-enter: 1", body)
        self.assertIn("not yet opened: 1", body)
        self.assertIn("withdrawn: 1", body)
        self.assertIn("cleared share: 25.00%", body)
        self.assertIn("EX-D", body)
        self.assertIn("cracks in wall", body)
        self.assertIn("hazard age 2 days", body)
        self.assertIn("waited 3 days", body)
        self.assertIn("waited 1 days", body)
        # Do-not-enter row comes before awaiting and cleared rows.
        self.assertLess(body.index("EX-D"), body.index("EX-B"))
        self.assertLess(body.index("EX-B"), body.index("EX-A"))

        # Inline inspection of EX-B from the board.
        self.board_inspect(2)
        body = self.get_ok("/excavation-board")
        self.assertIn("cleared today: 2", body)
        self.assertIn("awaiting today's inspection: 1", body)
        self.assertIn("cleared share: 50.00%", body)

        # Hazard without findings refused by name, nothing saved.
        before = self.sql("SELECT COUNT(*) FROM excavation_inspections")
        status, _h, body = self.c.post(
            "/excavation-board/4/inspect",
            {
                "inspected_date": "2027-03-10",
                "competent_person": "Dana",
                "result": "hazard_found",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("findings is empty", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavation_inspections"), before
        )

        # Safe re-inspection clears the do-not-enter flag.
        self.board_inspect(4, precautions="wall sloped back")
        body = self.get_ok("/excavation-board")
        self.assertIn("cleared today: 3", body)
        self.assertIn("do-not-enter: 0", body)
        self.assertIn("awaiting today's inspection: 1", body)
        self.assertIn("cleared share: 75.00%", body)

        # Board CSV: header + 6, board order, formula escaped.
        status, _h, text = self.c.request("GET", "/excavation-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertIn("'=SUM(A1) east trench", text)
        ids = [row[0] for row in rows[1:]]
        self.assertEqual(ids[0], "EX-C")  # only awaiting left first
        self.assertEqual(set(ids), {"EX-A", "EX-B", "EX-C", "EX-D", "EX-E", "EX-F"})

        # History CSV: header + 6 inspections (A1 B2 D2 F1).
        status, _h, text = self.c.request("GET", "/excavation-inspections.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        self.assertIn("cracks in wall", text)

        # Withdraw EX-B's older inspection: history names it, the
        # board stays cleared from the standing 03-10 record.
        old_pk = self.sql(
            "SELECT MIN(id) FROM excavation_inspections WHERE excavation_pk=2"
        )[0][0]
        self.post_ok(
            "/excavations/2",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(old_pk),
                "reason": "wrong date recorded",
                "actor": "Dana",
                "event_date": "2027-03-10",
            },
        )
        status, _h, text = self.c.request("GET", "/excavation-inspections.csv")
        self.assertIn("withdrawn", text)
        body = self.get_ok("/excavation-board")
        self.assertIn("cleared today: 3", body)

    def test_board_refusals_store_nothing(self) -> None:
        self.seed()
        before = self.sql("SELECT COUNT(*) FROM excavation_inspections")
        cases = [
            (6, {}, "withdrawn"),
            (2, {"competent_person": ""}, "competent_person is empty"),
            (2, {"result": ""}, "result is empty"),
            (2, {"inspected_date": "2027-02-28"}, "before"),
        ]
        for pk, over, needle in cases:
            fields = {
                "inspected_date": "2027-03-10",
                "competent_person": "Dana",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            }
            fields.update(over)
            status, _h, body = self.c.post(f"/excavation-board/{pk}/inspect", fields)
            self.assertTrue(status.startswith("200"), (pk, status))
            self.assertIn(needle, body)
        status, _h, _body = self.c.post(
            "/excavation-board/9999/inspect",
            {
                "inspected_date": "2027-03-10",
                "competent_person": "Dana",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("404"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavation_inspections"), before
        )

    def test_empty_board_share_undefined(self) -> None:
        body = self.get_ok("/excavation-board")
        self.assertIn("Live opened excavations: 0", body)
        self.assertIn("cleared share: undefined", body)


if __name__ == "__main__":
    unittest.main()
