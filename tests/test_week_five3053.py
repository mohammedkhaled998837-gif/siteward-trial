"""The agreed five, from the dashboard, in one week on a fresh DB.

Hand calculation first (week 2027-01-04..2027-01-10, today 01-11,
one site, four roster workers):
- Hazards: one near miss + one hazard, the near miss converted:
  live 2 = near miss 1 + hazard 1; open 1, converted 1, actions 1.
  Export header + 2 rows (one converted, one open).
- Toolbox: expected 4, present 3, missing 1, 75.00%.
  Attendance export header + 4 rows (3 present, 1 missing).
- Equipment: harness (each use) passes 01-11 before use -> cleared; ladder on
  the manager's 7 days passes 01-04, due 01-11 -> due; grinder
  never inspected -> due. cleared 1, failed 0, due 2, retired 0.
  Export header + 3 rows with the same states.
- JHA: 2 steps, reviewed and signed in the week, revision 1.
  Export header + 2 step rows.
- Chemicals: 2 present, 1 with its SDS file, 1 without:
  Present 2, SDS on file 1, SDS missing 1.
  Export header + 2 rows, sds_on_file one yes and one no.
- The dashboard links all five screens.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
    + "".join(
        f"W3053-{n},Worker3053 {n},Fitter,Week Site3053,2027-01-04,"
        "2001-07-08,F,employee,yes\n"
        for n in range(1, 5)
    )
)


class WeekFive3053Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Week Co3053",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Week Site3053",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8", "date_format": "ISO"},
            files={"file": ("roster3053.csv", ROSTER.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(4,)], body[-400:])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str], files: object = None) -> str:
        status, _h, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def sql(
        self, query: str, params: tuple[object, ...] = ()
    ) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def test_five_from_dashboard_one_week_exports_match(self) -> None:
        dash = self.get_ok("/")
        for href in ("/hazards", "/toolbox", "/equipment", "/jha", "/chemicals"):
            self.assertIn(f'href="{href}"', dash)

        # 1. Near miss + hazard, convert the near miss once.
        for report_id, kind in (("NM-3053", "near_miss"), ("HZ-3053", "hazard")):
            self.post_ok(
                "/hazards",
                {
                    "report_id": report_id,
                    "kind": kind,
                    "site_id": "1",
                    "reported_date": "2027-01-05",
                    "reporter": "",
                    "location": "Bay 3053",
                    "description": f"{report_id} seen in the week",
                    "immediate_action": "Area taped off",
                },
            )
        nm = self.sql("SELECT id FROM hazard_reports WHERE report_id='NM-3053'")[0][0]
        self.post_ok(
            f"/hazards/{nm}/convert",
            {"title": "Re-rig lift plan", "owner": "Nadia", "due_date": "2027-01-20"},
        )
        body = self.get_ok("/hazards")
        self.assertIn("2 live report(s): 1 near miss(es), 1 hazard(s)", body)
        self.assertIn("1 open, 1 converted", body)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/hazards.csv"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(sorted(r["status"] for r in rows), ["converted", "open"])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])

        # 2. Toolbox talk: 3 of 4 present.
        self.post_ok(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-06",
                "topic": "Ladder safety3053",
                "presenter": "Nadia3053",
                "notes": "Three points of contact",
                "attendee_1": "1",
                "attendee_2": "1",
                "attendee_3": "1",
            },
        )
        body = self.get_ok("/toolbox/1")
        self.assertIn("Present 3 of 4 (75.00%)", body)
        self.assertIn("Missing 1", body)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/toolbox/1.csv"))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(
            sorted(r["attendance"] for r in rows),
            ["missing", "present", "present", "present"],
        )

        # 3. Equipment: cleared 1, due 2.
        for item_id, kind, basis, interval in (
            ("H-3053", "harness", "each_use", ""),
            ("L-3053", "ladder", "days", "7"),
            ("G-3053", "grinder", "days", "30"),
        ):
            self.post_ok(
                "/equipment",
                {
                    "item_id": item_id,
                    "kind": kind,
                    "description": kind + " desc",
                    "site": "Week Site3053",
                    "basis": basis,
                    "interval_days": interval,
                },
            )
        for item_id, when in (("H-3053", "2027-01-11"), ("L-3053", "2027-01-04")):
            pk = self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[
                0
            ][0]
            self.post_ok(
                f"/equipment/{pk}/inspect",
                {
                    "inspection_date": when,
                    "inspector": "Dina",
                    "result": "pass",
                    "notes": "",
                },
            )
        body = self.get_ok("/equipment")
        self.assertIn("cleared: 1", body)
        self.assertIn("failed: 0", body)
        self.assertIn("inspection due: 2", body)
        self.assertIn("retired: 0", body)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/equipment.csv"))))
        self.assertEqual(len(rows), 3)
        states = {r["item_id"]: r["state"] for r in rows}
        self.assertEqual(states["H-3053"], "cleared")
        self.assertEqual(states["L-3053"], "overdue — inspection due")
        self.assertEqual(states["G-3053"], "never inspected")

        # 4. JHA: two steps, reviewed and signed.
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-3053",
                "site_id": "1",
                "task": "Deck pour",
                "location": "Level 3 deck",
                "prepared_by": "Dina3053",
                "prepared_date": "2027-01-04",
                "review_due_date": "2027-04-10",
            },
        )
        jha_pk = self.sql("SELECT id FROM job_hazard_analyses")[0][0]
        for step, hazard, kind, controls, owner in (
            (
                "Work at deck edge",
                "Fall from edge",
                "engineering",
                "Guardrail on all open edges",
                "Foreman3053",
            ),
            (
                "Screed wet concrete",
                "Wet concrete skin contact",
                "ppe",
                "Gloves and boots, wash station",
                "Crew lead3053",
            ),
        ):
            self.post_ok(
                f"/jha/{jha_pk}",
                {
                    "form": "add_step",
                    "step": step,
                    "hazard": hazard,
                    "control_kind": kind,
                    "controls": controls,
                    "responsible": owner,
                },
            )
        self.post_ok(
            f"/jha/{jha_pk}",
            {
                "form": "review",
                "reviewer": "Rana3053",
                "review_date": "2027-01-06",
                "review_notes": "Walked the deck with the crew",
            },
        )
        self.post_ok(
            f"/jha/{jha_pk}",
            {"form": "sign", "signer": "Omar3053", "sign_date": "2027-01-07"},
        )
        body = self.get_ok(f"/jha/{jha_pk}")
        self.assertIn("signed", body.lower())
        rows = list(csv.DictReader(io.StringIO(self.get_ok(f"/jha/{jha_pk}.csv"))))
        self.assertEqual(len(rows), 2)

        # 5. Chemicals: two present, one SDS on file, one missing.
        base = {
            "site_id": "1",
            "manufacturer": "Acme3053",
            "hazard_wording": "Flammable liquid",
            "work_area": "Store A",
            "quantity": "10",
            "unit": "L",
            "sds_revision_date": "2026-01-15",
            "sds_accessible_at": "Site office shelf",
        }
        self.post_ok(
            "/chemicals",
            {**base, "product_identifier": "Solvent3053"},
            files={"sds_file": ("solvent3053-sds.pdf", b"%PDF-1.4 sds3053")},
        )
        self.post_ok("/chemicals", {**base, "product_identifier": "Paint3053"})
        body = self.get_ok("/chemicals")
        self.assertIn("Present: 2", body)
        self.assertIn("SDS on file: 1", body)
        self.assertIn("SDS missing: 1", body)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/chemicals.csv"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(sorted(r["sds_on_file"] for r in rows), ["no", "yes"])


if __name__ == "__main__":
    unittest.main()
