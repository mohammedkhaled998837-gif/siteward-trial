"""Emergency/fire drill register: evacuation time, headcount
accounted/missing, findings to actions, manager cadence.

Hand calculation first (today 2027-01-11):
- DR-2934 fire drill 2027-01-06, cadence 90 days entered by the
  manager -> next drill due 2027-04-06, not overdue.
- Evacuation 240 seconds. Expected 42, accounted 40 -> missing 2.
- Findings: F1 due 2027-01-09 converted (action open) overdue;
  F2 due 2027-01-20 unconverted not overdue. Findings 2, linked
  1, overdue findings 1. Reconverting F1 is refused; actions 1.
- Correcting accounted 40 -> 41 with a reason: missing 1, and
  the old -> new values stay visible.
- Export for the drill: header + 2 finding rows.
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


class Drills2934Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Drill Site2934",
                "street_address": "4 Alarm Way",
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

    def create_drill(self) -> int:
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-2934",
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Mona2934",
                "scenario": "Workshop fire, north stair blocked",
                "assembly_point": "Gate B",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "cadence_days": "90",
                "notes": "January drill",
            },
        )
        return int(self.sql("SELECT id FROM emergency_drills")[0][0])

    def test_drill_headcount_findings_overdue_export(self) -> None:
        pk = self.create_drill()
        findings = {}
        for text, owner, due in (
            ("Clear north stair", "Omar2934", "2027-01-09"),
            ("=cmd repaint muster sign", "Lina2934", "2027-01-20"),
        ):
            self.post_ok(
                f"/drills/{pk}",
                {"form": "finding", "finding": text, "owner": owner, "due_date": due},
            )
            findings[text] = int(
                self.sql("SELECT id FROM drill_findings WHERE finding=?", (text,))[0][0]
            )
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "convert",
                "finding_id": str(findings["Clear north stair"]),
                "title": "Clear north stair",
                "owner": "Omar2934",
                "due_date": "2027-01-09",
            },
        )
        body = self.get_ok(f"/drills/{pk}")
        self.assertIn("240 seconds", body)
        self.assertIn("expected 42", body)
        self.assertIn("accounted 40", body)
        self.assertIn("missing 2", body)
        self.assertIn("2027-04-06", body)
        self.assertIn("overdue findings: 1", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM drill_findings WHERE action_id IS NOT NULL"),
            [(1,)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE drill_finding_id IS NOT NULL"),
            [(1,)],
        )
        # Converting the same finding again is refused by name.
        _status, _h, body = self.c.post(
            f"/drills/{pk}",
            {
                "form": "convert",
                "finding_id": str(findings["Clear north stair"]),
                "title": "Clear north stair again",
                "owner": "Omar2934",
                "due_date": "2027-01-09",
            },
        )
        self.assertIn("already", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        # Correct the headcount with a reason: missing 2 -> 1.
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "correct",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "41",
                "reason": "one worker was at Gate A",
                "actor": "Mona2934",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/drills/{pk}")
        self.assertIn("accounted 41", body)
        self.assertIn("missing 1", body)
        self.assertIn("40 to 41", body)
        # List shows the same hand counts.
        body = self.get_ok("/drills")
        self.assertIn("DR-2934", body)
        self.assertIn("overdue findings: 1", body)
        # Export: header + 2 rows, formula cell escaped.
        body = self.get_ok(f"/drills/{pk}.csv")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 3)
        flat = [c for row in rows for c in row]
        self.assertIn("'=cmd repaint muster sign", flat)
        self.assertIn("2027-04-06", flat)
        self.assertIn("1", flat)

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        pk = self.create_drill()
        base = {
            "drill_id": "DR-X2934",
            "site_id": "1",
            "drill_date": "2027-01-07",
            "kind": "fire",
            "conducted_by": "Mona2934",
            "scenario": "x",
            "assembly_point": "Gate B",
            "evacuation_seconds": "100",
            "expected_headcount": "10",
            "accounted_headcount": "10",
            "cadence_days": "90",
        }
        # Same drill ID again, different case.
        _status, _h, body = self.c.post("/drills", {**base, "drill_id": "dr-2934"})
        self.assertIn("already recorded", body)
        # Cadence is manager-entered: blank / zero / text refused.
        for cadence in ("", "0", "quarterly"):
            _status, _h, body = self.c.post(
                "/drills", {**base, "cadence_days": cadence}
            )
            self.assertIn("cadence_days", body)
        # Accounted cannot exceed expected; kind is chosen.
        _status, _h, body = self.c.post(
            "/drills", {**base, "accounted_headcount": "11"}
        )
        self.assertIn("accounted", body)
        _status, _h, body = self.c.post("/drills", {**base, "kind": ""})
        self.assertIn("kind", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM emergency_drills"), [(1,)])
        # Withdraw with reason leaves counts; conversion refused;
        # restore brings it back.
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "finding",
                "finding": "Fix alarm",
                "owner": "O2934",
                "due_date": "2027-01-08",
            },
        )
        finding = int(self.sql("SELECT id FROM drill_findings")[0][0])
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice",
                "actor": "Mona2934",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/drills")
        self.assertIn("overdue findings: 0", body)
        _status, _h, body = self.c.post(
            f"/drills/{pk}",
            {
                "form": "convert",
                "finding_id": str(finding),
                "title": "Fix alarm",
                "owner": "O2934",
                "due_date": "2027-01-08",
            },
        )
        self.assertIn("withdrawn", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "restore",
                "reason": "it was the only one",
                "actor": "Mona2934",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/drills")
        self.assertIn("overdue findings: 1", body)

    def test_huge_cadence_refused_by_name_nothing_saved(self) -> None:
        status, _h, body = self.c.post(
            "/drills",
            {
                "drill_id": "DR-BIG2934",
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Mona2934",
                "scenario": "x",
                "assembly_point": "Gate B",
                "evacuation_seconds": "100",
                "expected_headcount": "10",
                "accounted_headcount": "10",
                "cadence_days": "99999999999999999999",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("cadence_days", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM emergency_drills"), [(0,)])
        self.get_ok("/drills")


if __name__ == "__main__":
    unittest.main()
