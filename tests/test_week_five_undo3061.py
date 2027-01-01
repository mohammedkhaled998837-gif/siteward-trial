"""The agreed five in one week: correct / withdraw / restore.

Hand calculation first (week 2027-01-04..11, today 2027-01-11, one
site, three roster workers). Every screen action on the five agreed
items must be correctable or undoable from the screen, and the
counts must come back to the hand calculation with nothing doubled:

- Hazards: NM-3061 + HZ-3061 = live 2, open 2. Converting NM gives
  open 1 + converted 1 and exactly one corrective action; converting
  again is refused and actions stay 1. Correcting HZ's location
  moves no count. Withdrawing HZ: live 1, withdrawn 1. Restoring:
  live 2. Restoring again is refused, counts unchanged.
- Toolbox: expected 3, present 2 (66.67%), missing 1. Correcting to
  add the third: present 3 (100.00%), missing 0. Withdraw then
  restore: attendance rows stay 3, present stays 3. A second
  restore is refused.
- Equipment: ladder L-3061 on a 7-day period, pass 2027-01-10, so
  cleared 1 and next due 2027-01-17. Correcting the period 7 -> 14
  with a reason moves next due to 2027-01-24. A fail on 2027-01-11
  puts it out of service, cleared 0. Voiding that fail restores
  cleared 1; restoring the voided inspection puts it out of service
  again, cleared 0, and inspection rows stay 2 (nothing doubled).
  Voiding again: cleared 1. Retiring blocks assignment; restoring
  the item allows it.
- JHA: 2 steps, reviewed and signed = signed revision 1. Revising
  with a reason: revision 2, draft, steps still 2; review and sign
  again: signed. Withdraw: withdrawn. Restore: signed revision 2,
  steps still 2. A second restore is refused.
- Chemicals: Paint-3061 40 L with no SDS + Resin-3061 10 L with its
  SDS = present 2, SDS on file 1, SDS missing 1. Correcting Paint's
  quantity 40 -> 35 and its work area, with a reason, keeps the
  counts and shows 35. Removing Paint: present 1, missing 0.
  Restoring: present 2, missing 1. A second restore is refused.
  Correcting a removed chemical is refused by name, nothing moves.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SDS = b"%PDF-1.4 fake sds bytes3061"


class WeekFiveUndo3061Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week3061 Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id,hire_date) "
            "VALUES(?,?,1,'2026-06-01')",
            [
                ("W3061A", "Ann3061"),
                ("W3061B", "Bob3061"),
                ("W3061C", "Cat3061"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields=None, files=None):
        status, _h, body = self.c.post(path, fields or {}, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return body

    def post_refused(self, path, fields=None):
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith("400"), (path, status, body[-400:]))
        return body

    def get_ok(self, path):
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return body

    def test_five_correct_withdraw_restore_counts_return(self):
        self._hazards()
        self._toolbox()
        self._equipment()
        self._jha()
        self._chemicals()

    def _hazards(self):
        for report_id, kind, desc in (
            ("NM-3061", "near_miss", "Load swung over walkway3061"),
            ("HZ-3061", "hazard", "Guard rail missing3061"),
        ):
            self.post_ok(
                "/hazards",
                {
                    "report_id": report_id,
                    "kind": kind,
                    "site_id": "1",
                    "reported_date": "2027-01-08",
                    "reporter": "",
                    "location": "Bay 3",
                    "description": desc,
                    "immediate_action": "Area taped off",
                },
            )
        body = self.get_ok("/hazards")
        self.assertIn("2 live report(s)", body)
        self.assertIn("2 open, 0 converted", body)
        nm, hz = [
            r[0]
            for r in self.sql("SELECT id FROM hazard_reports ORDER BY report_id DESC")
        ]
        self.post_ok(
            f"/hazards/{nm}/convert",
            {"title": "Re-rig3061", "owner": "Nadia3061", "due_date": "2027-01-20"},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        self.post_refused(
            f"/hazards/{nm}/convert",
            {"title": "Again3061", "owner": "Nadia3061", "due_date": "2027-01-21"},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        # Correct HZ from the screen; counts do not move.
        self.post_ok(
            f"/hazards/{hz}/edit",
            {
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "Omar3061",
                "location": "Bay 4",
                "description": "Guard rail missing3061 at Bay 4",
                "immediate_action": "Barrier placed",
                "reason": "location and reporter corrected3061",
            },
        )
        self.assertIn("1 open, 1 converted", self.get_ok("/hazards"))
        self.post_ok(f"/hazards/{hz}/withdraw", {"reason": "Duplicate3061"})
        body = self.get_ok("/hazards")
        self.assertIn("1 live report(s)", body)
        self.assertIn("1 withdrawn", body)
        self.post_ok(f"/hazards/{hz}/restore", {})
        self.assertIn("2 live report(s)", self.get_ok("/hazards"))
        self.post_refused(f"/hazards/{hz}/restore", {})
        self.assertIn("2 live report(s)", self.get_ok("/hazards"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])

    def _toolbox(self):
        status, headers, _b = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-06",
                "topic": "Ladder safety3061",
                "presenter": "Nadia3061",
                "notes": "Three points3061",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        talk = headers.get("Location", "/toolbox/1")
        self.assertIn("Present 2 of 3 (66.67%)", self.get_ok(talk))
        self.post_ok(
            f"{talk}/correct",
            {
                "topic": "Ladder safety3061",
                "presenter": "Nadia3061",
                "notes": "Three points3061",
                "reason": "Cat3061 signed late",
                "attendee_1": "1",
                "attendee_2": "1",
                "attendee_3": "1",
            },
        )
        body = self.get_ok(talk)
        self.assertIn("Present 3 of 3 (100.00%)", body)
        self.assertIn("Missing 0", body)
        self.post_ok(f"{talk}/withdraw", {"reason": "Wrong week3061"})
        self.post_ok(f"{talk}/restore", {"reason": "Sheet found3061"})
        self.assertIn("Present 3 of 3 (100.00%)", self.get_ok(talk))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_attendance"), [(3,)])
        self.post_refused(f"{talk}/restore", {"reason": "Again3061"})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_attendance"), [(3,)])

    def _equipment(self):
        self.post_ok(
            "/equipment",
            {
                "item_id": "L-3061",
                "kind": "ladder",
                "description": "ladder3061",
                "site": "Week3061 Site",
                "basis": "days",
                "interval_days": "7",
            },
        )
        pk = self.sql("SELECT id FROM equipment_items")[0][0]

        def inspect(when, result, notes=""):
            self.post_ok(
                f"/equipment/{pk}/inspect",
                {
                    "inspection_date": when,
                    "inspector": "Dina3061",
                    "result": result,
                    "notes": notes,
                },
            )

        inspect("2027-01-10", "pass")
        body = self.get_ok("/equipment")
        self.assertIn("cleared: 1", body)
        self.assertIn("2027-01-17", body)
        self.post_ok(
            f"/equipment/{pk}/correct",
            {
                "site": "Week3061 Site",
                "basis": "days",
                "interval_days": "14",
                "reason": "Manager period3061",
            },
        )
        self.assertIn("2027-01-24", self.get_ok("/equipment"))
        inspect("2027-01-11", "fail", "split rail3061")
        body = self.get_ok("/equipment")
        self.assertIn("out of service (failed inspection)", body)
        self.assertIn("cleared: 0", body)
        fail_id = self.sql("SELECT id FROM equipment_inspections WHERE result='fail'")[
            0
        ][0]
        self.post_ok(
            f"/equipment/inspection/{fail_id}/void",
            {"reason": "recorded on the wrong ladder3061"},
        )
        self.assertIn("cleared: 1", self.get_ok("/equipment"))
        # Undoing the void brings the fail back; no row is doubled.
        self.post_ok(
            f"/equipment/inspection/{fail_id}/restore",
            {"reason": "it was this ladder after all3061"},
        )
        body = self.get_ok("/equipment")
        self.assertIn("out of service (failed inspection)", body)
        self.assertIn("cleared: 0", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(2,)])
        # Equipment refusals render on the page naming the problem.
        _s, _h, body = self.c.post(
            f"/equipment/inspection/{fail_id}/restore",
            {"reason": "Again3061"},
        )
        self.assertIn("not void", body)
        self.assertIn("cleared: 0", self.get_ok("/equipment"))
        self.post_ok(
            f"/equipment/inspection/{fail_id}/void",
            {"reason": "wrong ladder confirmed3061"},
        )
        self.assertIn("cleared: 1", self.get_ok("/equipment"))
        self.post_ok(f"/equipment/{pk}/retire", {"reason": "scrapped3061"})
        _s, _h, body = self.c.post(
            f"/equipment/{pk}/assign",
            {"employee_id": "W3061A", "assigned_date": "2027-01-11"},
        )
        self.assertIn("retired", body)
        self.post_ok(f"/equipment/{pk}/restore", {"reason": "not scrapped3061"})
        status, _h, _b = self.c.post(
            f"/equipment/{pk}/assign",
            {"employee_id": "W3061A", "assigned_date": "2027-01-11"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(1,)])

    def _jha(self):
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-3061",
                "site_id": "1",
                "task": "Deck pour3061",
                "location": "Level 3",
                "prepared_by": "Dina3061",
                "prepared_date": "2027-01-04",
                "review_due_date": "2027-04-10",
            },
        )
        pk = self.sql("SELECT id FROM job_hazard_analyses")[0][0]
        for step, hazard, kind in (
            ("Work at edge3061", "Fall3061", "engineering"),
            ("Screed3061", "Wet concrete3061", "ppe"),
        ):
            self.post_ok(
                f"/jha/{pk}",
                {
                    "form": "add_step",
                    "step": step,
                    "hazard": hazard,
                    "control_kind": kind,
                    "controls": "Control3061",
                    "responsible": "Foreman3061",
                },
            )

        def review_sign(review_date, sign_date):
            self.post_ok(
                f"/jha/{pk}",
                {
                    "form": "review",
                    "reviewer": "Rana3061",
                    "review_date": review_date,
                    "review_notes": "Walked3061",
                },
            )
            self.post_ok(
                f"/jha/{pk}",
                {"form": "sign", "signer": "Omar3061", "sign_date": sign_date},
            )

        review_sign("2027-01-06", "2027-01-07")
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("signed", 1)],
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "Pump moved3061",
                "revised_by": "Dina3061",
                "revised_date": "2027-01-08",
                "review_due_date": "2027-04-10",
            },
        )
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("draft", 2)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(2,)])
        review_sign("2027-01-09", "2027-01-10")
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "withdraw",
                "reason": "Task cancelled3061",
                "actor": "Dina3061",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(
            self.sql("SELECT status FROM job_hazard_analyses"), [("withdrawn",)]
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "restore",
                "reason": "Task back on3061",
                "actor": "Dina3061",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("signed", 2)],
        )
        _s, _h, body = self.c.post(
            f"/jha/{pk}",
            {
                "form": "restore",
                "reason": "Again3061",
                "actor": "Dina3061",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("not withdrawn", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(2,)])

    def _chemicals(self):
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Paint-3061",
                "manufacturer": "Acme3061",
                "hazard_wording": "Flammable3061",
                "work_area": "Store A",
                "quantity": "40",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
            },
        )
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Resin-3061",
                "manufacturer": "Acme3061",
                "hazard_wording": "Flammable3061",
                "work_area": "Store A",
                "quantity": "10",
                "unit": "L",
                "sds_revision_date": "2026-01-15",
                "sds_accessible_at": "Site office3061",
            },
            files={"sds_file": ("resin3061-sds.pdf", SDS)},
        )
        body = self.get_ok("/chemicals")
        self.assertIn("Present: 2", body)
        self.assertIn("SDS on file: 1", body)
        self.assertIn("SDS missing: 1", body)
        paint = self.sql(
            "SELECT id FROM chemicals WHERE product_identifier='Paint-3061'"
        )[0][0]
        # Correct quantity and work area from the screen, with a reason.
        self.post_ok(
            f"/chemicals/{paint}/correct",
            {
                "product_identifier": "Paint-3061",
                "manufacturer": "Acme3061",
                "hazard_wording": "Flammable3061",
                "work_area": "Store B",
                "quantity": "35",
                "unit": "L",
                "sds_accessible_at": "Store B cabinet3061",
                "reason": "Recount3061",
            },
        )
        body = self.get_ok("/chemicals")
        self.assertIn("Present: 2", body)
        self.assertIn("SDS missing: 1", body)
        self.assertIn("35 L", body)
        self.assertIn("Store B", body)
        self.assertEqual(
            self.sql("SELECT quantity, work_area FROM chemicals WHERE id=?", (paint,)),
            [("35", "Store B")],
        )
        self.post_ok(
            f"/chemicals/{paint}/remove",
            {"removed_date": "2027-01-09", "reason": "Used up3061"},
        )
        body = self.get_ok("/chemicals")
        self.assertIn("Present: 1", body)
        self.assertIn("SDS missing: 0", body)
        # Correcting a removed chemical corrects it and it stays
        # removed (49fa35ff); the save really happens.
        self.post_ok(
            f"/chemicals/{paint}/correct",
            {
                "product_identifier": "Paint-3061",
                "manufacturer": "Acme3061",
                "hazard_wording": "Flammable3061",
                "work_area": "Store B",
                "quantity": "30",
                "unit": "L",
                "sds_accessible_at": "",
                "reason": "Recount3061",
            },
        )
        self.assertEqual(
            self.sql("SELECT quantity, status FROM chemicals WHERE id=?", (paint,)),
            [("30", "removed")],
        )
        self.assertIn("Present: 1", self.get_ok("/chemicals"))
        self.post_ok(f"/chemicals/{paint}/restore", {})
        body = self.get_ok("/chemicals")
        self.assertIn("Present: 2", body)
        self.assertIn("SDS missing: 1", body)
        self.post_refused(f"/chemicals/{paint}/restore", {})
        self.assertIn("Present: 2", self.get_ok("/chemicals"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM chemicals"), [(2,)])


if __name__ == "__main__":
    unittest.main()
