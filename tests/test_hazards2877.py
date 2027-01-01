"""Near miss + hazard reports: screen, convert once, CSV in/out.

Hand calculation first:
- NM-1 near miss + HZ-1 hazard at one site: live 2 = near miss 1 +
  hazard 1 = open 2 + converted 0.
- Convert NM-1: open 1 + converted 1, exactly one corrective action.
  Converting NM-1 again is refused naming that action; still one.
- Withdraw HZ-1: live 1 (near miss 1, hazard 0, open 0, converted 1),
  withdrawn 1. Restore: live 2 again.
- Import NM-2, HZ-2, NM-2 (line 4): duplicate refused by number,
  0 imported. Corrected NM-2 + HZ-2: 2 imported. Same file again:
  both ids refused, 0 new. Export: header + 4 live rows.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "report_id;kind;site;reported_date;reporter;location;description;immediate_action\n"
)


class HazardReportTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name, opened_date) VALUES('North Yard', '2026-01-01')"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post(self, path, fields=None, files=None):
        return self.c.post(path, fields or {}, files=files)

    def create(self, report_id, kind, description):
        status, _h, body = self.post(
            "/hazards",
            {
                "report_id": report_id,
                "kind": kind,
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "",
                "location": "Bay 3",
                "description": description,
                "immediate_action": "Area taped off",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def counts(self):
        return self.sql(
            "SELECT kind, COUNT(*) FROM hazard_reports "
            "WHERE withdrawn=0 GROUP BY kind ORDER BY kind"
        )

    def test_screen_convert_once_withdraw_restore(self):
        self.create("NM-1", "near_miss", "Load swung over walkway")
        self.create("HZ-1", "hazard", "Guard rail missing")
        self.assertEqual(self.counts(), [("hazard", 1), ("near_miss", 1)])
        status, _h, body = self.c.request("GET", "/hazards")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2 live report(s): 1 near miss(es), 1 hazard(s)", body)
        self.assertIn("2 open, 0 converted", body)
        self.assertIn("not named", body)

        nm = self.sql("SELECT id FROM hazard_reports WHERE report_id='NM-1'")[0][0]
        status, _h, body = self.post(
            f"/hazards/{nm}/convert",
            {
                "title": "Re-rig lift plan",
                "owner": "Nadia",
                "due_date": "2027-01-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE hazard_report_id=?", (nm,)),
            [(1,)],
        )
        action_id = self.sql("SELECT action_id FROM hazard_reports WHERE id=?", (nm,))[
            0
        ][0]
        self.assertIsNotNone(action_id)

        # Converting again must not create a second action or move counts.
        status, _h, body = self.post(
            f"/hazards/{nm}/convert",
            {"title": "Again", "owner": "Nadia", "due_date": "2027-01-21"},
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn(f"action #{action_id}", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])

        status, _h, body = self.c.request("GET", "/hazards")
        self.assertIn("1 open, 1 converted", body)

        hz = self.sql("SELECT id FROM hazard_reports WHERE report_id='HZ-1'")[0][0]
        status, _h, _b = self.post(f"/hazards/{hz}/withdraw", {"reason": "Duplicate"})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), [("near_miss", 1)])
        status, _h, body = self.c.request("GET", "/hazards")
        self.assertIn("1 live report(s): 1 near miss(es), 0 hazard(s)", body)
        self.assertIn("0 open, 1 converted", body)
        self.assertIn("1 withdrawn", body)

        status, _h, _b = self.post(f"/hazards/{hz}/restore", {})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), [("hazard", 1), ("near_miss", 1)])

        # Correction from the screen keeps the same identity.
        status, _h, body = self.post(
            f"/hazards/{hz}/edit",
            {
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "Omar",
                "location": "Bay 4",
                "description": "Guard rail missing at Bay 4",
                "immediate_action": "Barrier placed",
                "reason": "location and reporter corrected",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT location, reporter FROM hazard_reports WHERE id=?", (hz,)),
            [("Bay 4", "Omar")],
        )

    def test_import_duplicate_then_corrected_then_export(self):
        self.create("NM-1", "near_miss", "Load swung over walkway")
        self.create("HZ-1", "hazard", "Guard rail missing")
        rows = (
            "NM-2;near_miss;North Yard;2027-01-09;;منطقة التحميل;"
            "Forklift reversed without spotter;Spotter assigned\n"
            "HZ-2;hazard;North Yard;2027-01-09;Sara;Stairs;"
            "Oil on steps;Steps cleaned\n"
        )
        dup = (
            HEADER
            + rows
            + ("NM-2;near_miss;North Yard;2027-01-10;;Bay 3;Same again;\n")
        )
        status, _h, body = self.post(
            "/hazards/import",
            {"encoding": "windows-1256"},
            files={"file": ("hazards.csv", dup.encode("cp1256"))},
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("Line 4", body)
        self.assertIn("NM-2", body)
        self.assertIn("0 imported", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hazard_reports"), [(2,)])

        status, _h, body = self.post(
            "/hazards/import",
            {"encoding": "windows-1256"},
            files={"file": ("hazards.csv", (HEADER + rows).encode("cp1256"))},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2 imported", body)
        self.assertIn("semicolon", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hazard_reports"), [(4,)])
        self.assertEqual(
            self.sql("SELECT location FROM hazard_reports WHERE report_id='NM-2'"),
            [("منطقة التحميل",)],
        )

        # The same file again: every id refused by number, nothing doubles.
        status, _h, body = self.post(
            "/hazards/import",
            {"encoding": "windows-1256"},
            files={"file": ("hazards.csv", (HEADER + rows).encode("cp1256"))},
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("0 imported", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hazard_reports"), [(4,)])

        status, _h, body = self.c.request("GET", "/hazards.csv")
        self.assertTrue(status.startswith("200"), status)
        lines = [line for line in body.strip().splitlines() if line]
        self.assertEqual(len(lines), 5)  # header + 4 live rows
        self.assertIn("NM-1", body)
        self.assertIn("منطقة التحميل", body)

    def test_import_all_wrong_reports_every_line(self):
        bad = (
            "report_id,kind,site,reported_date,reporter,location,"
            "description,immediate_action\n"
            ",near_miss,North Yard,2027-01-09,,Bay 3,No id,\n"
            "NM-9,explosion,North Yard,2027-01-09,,Bay 3,Bad kind,\n"
            "NM-10,hazard,Nowhere,2027-01-09,,Bay 3,Bad site,\n"
        )
        status, _h, body = self.post(
            "/hazards/import",
            {"encoding": "utf-8"},
            files={"file": ("bad.csv", bad.encode())},
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("0 imported", body)
        for line in ("Line 2", "Line 3", "Line 4"):
            self.assertIn(line, body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hazard_reports"), [(0,)])


if __name__ == "__main__":
    unittest.main()
