"""Conductor board counts a respelled conductor once.

Hand calculation first (today 2027-02-25, board as of
2027-02-10): DR-82000 North82000 2027-01-20 by "Mona 82000",
expected 10 accounted 9, one finding converted; DR-82001
South82000 2027-02-01 by "mona  82000" (same conductor
respelled), expected 5 accounted 5, one finding open;
DR-82002 North82000 2027-02-08 Omar82000, expected 4
accounted 2. Conductors 2, live 3, expected 19, accounted
16, share 84.21%, findings 2, converted 1. Mona: live 2,
expected 15, accounted 14, 93.33%, sites 2, findings 2,
converted 1, latest DR-82001 9 days before. CSV header + 2
rows, "Mona 82000" once, live sums to 3.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_drill_board3363 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class ConductorBoardRespelledWd82000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("North82000", "South82000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.drill("DR-82000", "1", "2027-01-20", "Mona 82000", "10", "9")
        self.finding("DR-82000", "Fix sign82000", convert=True)
        self.drill("DR-82001", "2", "2027-02-01", "mona  82000", "5", "5")
        self.finding("DR-82001", "Paint line82000", convert=False)
        self.drill("DR-82002", "1", "2027-02-08", "Omar82000", "4", "2")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def drill(self, drill_id, site, day, by, expected, accounted) -> None:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": site,
                "drill_date": day,
                "kind": "fire",
                "conducted_by": by,
                "scenario": "Scenario82000",
                "assembly_point": "Gate82000",
                "evacuation_seconds": "180",
                "expected_headcount": expected,
                "accounted_headcount": accounted,
                "cadence_days": "30",
                "notes": "",
            },
        )

    def drill_pk(self, drill_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM emergency_drills WHERE drill_id=?", (drill_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def finding(self, drill_id: str, text: str, *, convert: bool) -> None:
        pk = self.drill_pk(drill_id)
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "finding",
                "finding": text,
                "owner": "Nadia82000",
                "due_date": "2027-03-01",
            },
        )
        if convert:
            conn = sqlite3.connect(self.db)
            finding_pk = conn.execute(
                "SELECT id FROM drill_findings WHERE drill_id=?", (pk,)
            ).fetchone()[0]
            conn.close()
            self.post_ok(
                f"/drills/{pk}",
                {
                    "form": "convert",
                    "finding_id": str(finding_pk),
                    "title": "Fix82000",
                    "owner": "Nadia82000",
                    "due_date": "2027-03-01",
                },
            )

    def test_respelled_conductor_counts_once(self) -> None:
        status, _h, body = self.c.request("GET", f"/conductor-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        for needle in (
            "conductors: 2",
            "live drills: 3",
            "withdrawn: 0",
            "after as-of: 0",
            "expected: 19",
            "accounted: 16",
            "accounted share: 84.21%",
            "findings: 2",
            "converted: 1",
            "93.33%",
            "DR-82001",
            "9 days",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 82000"), 1)
        self.assertNotIn("mona  82000", body)
        status, _h, text = self.c.request("GET", f"/conductor-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 82000"), 1)
        self.assertNotIn("mona  82000", text)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        mona = [r for r in rows[1:] if r[1] == "Mona 82000"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(
            mona[0][2:12],
            ["2", "0", "0", "15", "14", "93.33%", "2", "2", "1", "DR-82001"],
        )
