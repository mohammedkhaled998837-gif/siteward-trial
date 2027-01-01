"""A muster entry's name, point, counter and time are correctable.

Hand numbers (today 2027-01-11): drill DR-2315 held 2027-01-10,
expected 3, accounted 2, missing 1. Saraa2315 (typo) Gate A
accounted 09:42, Omar2315 Gate A accounted, Mona2315 Gate C
(typo for Gate B) missing. Named 3, accounted 2, missing 1;
Gate A 2/0, Gate C 0/1. Renaming Saraa2315 to Omar2315 is
refused naming Omar2315; blank name refused. Saraa2315 ->
Sara2315 with counted_at 09:42 -> 09:24, status unchanged,
stands with old -> new in history. Mona2315 Gate C -> Gate B
stands: Gate B 0/1, no Gate C. Re-correcting with standing
values refused. CSV carries Sara2315 09:24 and Mona2315 Gate B.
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


class MusterEntryTypoMain2310s15Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Muster Typo Site2315",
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
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-2315",
                "site_id": "1",
                "drill_date": "2027-01-10",
                "kind": "fire",
                "conducted_by": "Mona2315Lead",
                "scenario": "Workshop fire",
                "assembly_point": "Gate A",
                "evacuation_seconds": "180",
                "expected_headcount": "3",
                "accounted_headcount": "2",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM emergency_drills")[0][0])
        for person, point, status in (
            ("Saraa2315", "Gate A", "accounted"),
            ("Omar2315", "Gate A", "accounted"),
            ("Mona2315", "Gate C", "missing"),
        ):
            self.post_ok(
                f"/drills/{self.pk}",
                {
                    "form": "muster",
                    "person_name": person,
                    "muster_point": point,
                    "status": status,
                    "counted_by": "Warden2315",
                    "counted_at": "09:42",
                },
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry_id(self, person: str) -> str:
        return str(
            self.sql("SELECT id FROM drill_muster WHERE person_name=?", (person,))[0][0]
        )

    def correct(self, person: str, **fields: str) -> str:
        base = {
            "form": "muster_correct",
            "entry_id": self.entry_id(person),
            "reason": "Typo on the roll",
            "actor": "Mona2315Lead",
            "event_date": "2027-01-10",
        }
        base.update(fields)
        return self.post_ok(f"/drills/{self.pk}", base)

    def test_name_point_time_typo_correctable(self) -> None:
        body = self.get_ok(f"/drills/{self.pk}")
        self.assertIn("Named 3 · accounted 2 · missing 1", body)
        self.assertIn("Gate A: accounted 2 · missing 0", body)
        self.assertIn("Gate C: accounted 0 · missing 1", body)

        # Renaming onto a standing person and a blank name refuse.
        body = self.correct(
            "Saraa2315",
            status="accounted",
            person_name="Omar2315",
            muster_point="Gate A",
            counted_by="Warden2315",
            counted_at="09:42",
        )
        self.assertIn("Omar2315", body)
        self.assertIn("already counted", body)
        body = self.correct(
            "Saraa2315",
            status="accounted",
            person_name="",
            muster_point="Gate A",
            counted_by="Warden2315",
            counted_at="09:42",
        )
        self.assertIn("person_name is empty", body)
        self.assertEqual(
            self.sql(
                "SELECT person_name, counted_at FROM drill_muster "
                "WHERE person_name LIKE 'Sara%'"
            ),
            [("Saraa2315", "09:42")],
        )

        # Name and time typo corrected, status unchanged.
        self.correct(
            "Saraa2315",
            status="accounted",
            person_name="Sara2315",
            muster_point="Gate A",
            counted_by="Warden2315",
            counted_at="09:24",
        )
        body = self.get_ok(f"/drills/{self.pk}")
        self.assertIn("Sara2315", body)
        self.assertIn("Saraa2315 -&gt; Sara2315", body)
        self.assertIn("09:42 -&gt; 09:24", body)
        self.assertIn("Named 3 · accounted 2 · missing 1", body)
        self.assertIn("matches the drill headcount", body)

        # Point typo corrected, status unchanged.
        self.correct(
            "Mona2315",
            status="missing",
            person_name="Mona2315",
            muster_point="Gate B",
            counted_by="Warden2315",
            counted_at="09:42",
        )
        body = self.get_ok(f"/drills/{self.pk}")
        self.assertIn("Gate B: accounted 0 · missing 1", body)
        self.assertNotIn("Gate C: accounted", body)
        self.assertIn("Gate C -&gt; Gate B", body)

        # Correcting to the standing values changes nothing: refused.
        body = self.correct(
            "Sara2315",
            status="accounted",
            person_name="Sara2315",
            muster_point="Gate A",
            counted_by="Warden2315",
            counted_at="09:24",
        )
        self.assertIn("changes nothing", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/drills/{self.pk}/muster.csv")))
        )
        self.assertEqual(len(rows), 4)
        by_person = {r[1]: r for r in rows[1:]}
        self.assertEqual(by_person["Sara2315"][2], "Gate A")
        self.assertEqual(by_person["Sara2315"][3], "accounted")
        self.assertIn("09:24", by_person["Sara2315"])
        self.assertEqual(by_person["Mona2315"][2], "Gate B")
        self.assertEqual(by_person["Mona2315"][3], "missing")


if __name__ == "__main__":
    unittest.main()
