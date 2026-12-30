"""Named muster headcount linked to an emergency drill.

Hand calculation first (today 2027-01-11): drill expected 5,
accounted 4, missing 1. Gate A: Ann accounted, Bob accounted,
Cid missing. Gate B: Dee accounted, Eli accounted. Named 5,
accounted 4, missing 1, matching the drill totals. Correcting
Cid to accounted gives named accounted 5 / missing 0 and the
screen names the mismatch with the drill's accounted 4.
Withdrawing Eli leaves named 4; restoring returns named 5.
Export is header + 5 rows.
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


class Muster3095Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Muster Site3095",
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
                "drill_id": "DR-3095",
                "site_id": "1",
                "drill_date": "2027-01-10",
                "kind": "fire",
                "conducted_by": "Mona3095",
                "scenario": "Workshop fire",
                "assembly_point": "Gate A",
                "evacuation_seconds": "180",
                "expected_headcount": "5",
                "accounted_headcount": "4",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM emergency_drills")[0][0])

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

    def muster(self, person: str, point: str, status: str) -> None:
        self.post_ok(
            f"/drills/{self.pk}",
            {
                "form": "muster",
                "person_name": person,
                "muster_point": point,
                "status": status,
                "counted_by": "Warden3095",
                "counted_at": "09:42",
            },
        )

    def test_named_muster_counts_correct_withdraw_export(self) -> None:
        for person, point, status in (
            ("Ann3095", "Gate A", "accounted"),
            ("Bob3095", "Gate A", "accounted"),
            ("Cid3095", "Gate A", "missing"),
            ("Dee3095", "Gate B", "accounted"),
            ("Eli3095", "Gate B", "accounted"),
        ):
            self.muster(person, point, status)
        body = self.get_ok(f"/drills/{self.pk}")
        self.assertIn("Named 5", body)
        self.assertIn("Gate A: accounted 2 · missing 1", body)
        self.assertIn("Gate B: accounted 2 · missing 0", body)
        self.assertIn("Cid3095", body)
        self.assertIn("matches the drill headcount", body)

        # Same person twice and a blank status are refused, nothing saved.
        self.muster("ann3095", "Gate B", "accounted")
        self.muster("Fay3095", "Gate A", "")
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM drill_muster WHERE withdrawn=0"), [(5,)]
        )

        cid = int(
            self.sql("SELECT id FROM drill_muster WHERE person_name='Cid3095'")[0][0]
        )
        self.post_ok(
            f"/drills/{self.pk}",
            {
                "form": "muster_correct",
                "entry_id": str(cid),
                "status": "accounted",
                "reason": "Found at Gate B",
                "actor": "Mona3095",
                "event_date": "2027-01-10",
            },
        )
        body = self.get_ok(f"/drills/{self.pk}")
        self.assertIn("Gate A: accounted 3 · missing 0", body)
        self.assertIn("does not match the drill headcount", body)
        self.assertIn("missing -&gt; accounted", body)

        eli = int(
            self.sql("SELECT id FROM drill_muster WHERE person_name='Eli3095'")[0][0]
        )
        self.post_ok(
            f"/drills/{self.pk}",
            {
                "form": "muster_withdraw",
                "entry_id": str(eli),
                "reason": "Visitor, not on roster",
                "actor": "Mona3095",
                "event_date": "2027-01-10",
            },
        )
        self.assertIn("Named 4", self.get_ok(f"/drills/{self.pk}"))
        self.post_ok(
            f"/drills/{self.pk}",
            {
                "form": "muster_restore",
                "entry_id": str(eli),
                "reason": "On roster after all",
                "actor": "Mona3095",
                "event_date": "2027-01-10",
            },
        )
        self.assertIn("Named 5", self.get_ok(f"/drills/{self.pk}"))

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/drills/{self.pk}/muster.csv")))
        )
        self.assertEqual(len(rows), 6)
        self.assertEqual(
            rows[0][:4], ["drill_id", "person_name", "muster_point", "status"]
        )
        statuses = {r[1]: r[3] for r in rows[1:]}
        self.assertEqual(statuses["Cid3095"], "accounted")
        self.assertEqual(sum(1 for s in statuses.values() if s == "accounted"), 5)


if __name__ == "__main__":
    unittest.main()
