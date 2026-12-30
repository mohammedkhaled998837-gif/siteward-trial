"""Equipment inspection register: hand-calc in the sheet.

Today pinned 2027-01-11.
- H-1 harness, before-each-use: pass 01-05 clears 01-05 only;
  assign 01-06 refused; fail 01-06 out of service; pass 01-07
  clears 01-07, due again 01-11.
- L-1 ladder, manager-entered 7 days: pass 01-04, next due
  01-11, overdue on the due date; pass 01-11, next due 01-18.
- G-1 grinder, 30 days, never inspected: not cleared.
Counts 01-11 before L-1 re-inspection: cleared 0, due/overdue/
never 3. After L-1 pass: cleared 1.
Import: duplicate id + empty interval => 0 imported, both lines
named; corrected file imports; semicolon file read, delimiter
shown; windows-1256 Arabic kind kept whole.
"""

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
    "W1,Worker One,Fitter,Eq Site,2027-01-04,2001-07-08,F,employee,yes\n"
)


class Equipment2879Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eq Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Eq Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post(self, path, fields=None, files=None):
        return self.c.post(path, fields or {}, files=files)

    def add_item(self, item_id, kind, basis, interval=""):
        status, _h, body = self.post(
            "/equipment",
            {
                "item_id": item_id,
                "kind": kind,
                "description": kind + " desc",
                "site": "Eq Site",
                "basis": basis,
                "interval_days": interval,
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        return self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[
            0
        ][0]

    def inspect(self, pk, when, result, notes=""):
        return self.post(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Dina",
                "result": result,
                "notes": notes,
            },
        )

    def assign(self, pk, when, who="W1"):
        return self.post(
            f"/equipment/{pk}/assign",
            {"employee_id": who, "assigned_date": when},
        )

    def page(self):
        status, _h, body = self.c.request("GET", "/equipment")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_register_states_assignment_block_and_counts(self):
        h = self.add_item("H-1", "harness", "each_use")
        lad = self.add_item("L-1", "ladder", "days", "7")
        g = self.add_item("G-1", "grinder", "days", "30")

        # Never inspected: not cleared, assignment refused by name.
        _s, _h, body = self.assign(g, "2027-01-11")
        self.assertIn("never inspected", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(0,)])

        # Harness: pass clears that day only.
        self.inspect(h, "2027-01-05", "pass")
        status, _h, _b = self.assign(h, "2027-01-05")
        self.assertTrue(status.startswith("303"), status)
        self.post(
            f"/equipment/{h}/return",
            {"returned_date": "2027-01-05", "note": "back"},
        )
        _s, _h, body = self.assign(h, "2027-01-06")
        self.assertIn("before each use", body)

        # Fail: out of service, assignment refused naming the fail.
        self.inspect(h, "2027-01-06", "fail", "cut webbing")
        _s, _h, body = self.assign(h, "2027-01-06")
        self.assertIn("out of service", body)
        self.assertIn("2027-01-06", body)
        # Backdating before the fail does not dodge the block.
        _s, _h, body = self.assign(h, "2027-01-05")
        self.assertIn("out of service", body)
        self.inspect(h, "2027-01-07", "pass", "replaced")

        # Ladder: pass 01-04 + 7 days = due 01-11, overdue that day.
        self.inspect(lad, "2027-01-04", "pass")
        body = self.page()
        self.assertIn("2027-01-11", body)  # next due shown
        self.assertIn("cleared: 0", body)
        _s, _h, body = self.assign(lad, "2027-01-11")
        self.assertIn("overdue", body)
        self.assertIn("2027-01-11", body)
        # Cleared the day before the due date.
        status, _h, _b = self.assign(lad, "2027-01-10")
        self.assertTrue(status.startswith("303"), status)
        # Failing while assigned flags the open assignment for recall.
        self.inspect(lad, "2027-01-11", "fail", "split rail")
        body = self.page()
        self.assertIn("recall", body.lower())
        self.post(
            f"/equipment/{lad}/return",
            {"returned_date": "2027-01-11", "note": "tagged do not use"},
        )
        self.inspect(lad, "2027-01-11", "pass", "repaired")
        body = self.page()
        self.assertIn("cleared: 1", body)
        self.assertIn("2027-01-18", body)  # next due after re-inspection

        # Export carries state and next due.
        status, _h, body = self.c.request("GET", "/equipment.csv")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("L-1,ladder", body)
        self.assertIn("2027-01-18", body)
        self.assertIn("G-1", body)
        self.assertIn("never inspected", body)

    def test_no_invented_interval_or_result_and_corrections(self):
        # Days basis without the manager's number: refused, no default.
        _s, _h, body = self.post(
            "/equipment",
            {
                "item_id": "X-1",
                "kind": "ladder",
                "description": "x",
                "site": "Eq Site",
                "basis": "days",
                "interval_days": "",
            },
        )
        self.assertIn("interval", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(0,)])
        # No basis chosen: refused, nothing preselected.
        _s, _h, body = self.post(
            "/equipment",
            {
                "item_id": "X-1",
                "kind": "ladder",
                "description": "x",
                "site": "Eq Site",
                "basis": "",
                "interval_days": "7",
            },
        )
        self.assertIn("basis", body.lower())
        pk = self.add_item("X-1", "ladder", "days", "7")
        # Duplicate identity (case variant) refused by id.
        _s, _h, body = self.post(
            "/equipment",
            {
                "item_id": "x-1",
                "kind": "ladder",
                "description": "dup",
                "site": "Eq Site",
                "basis": "days",
                "interval_days": "7",
            },
        )
        self.assertIn("x-1", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(1,)])
        # Inspection without an explicit result: refused.
        _s, _h, body = self.inspect(pk, "2027-01-11", "")
        self.assertIn("result", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(0,)])
        # Voiding a wrong fail restores the earlier pass state.
        self.inspect(pk, "2027-01-10", "pass")
        self.inspect(pk, "2027-01-11", "fail", "wrong item")
        self.assertIn("out of service (failed inspection)", self.page())
        fail_id = self.sql("SELECT id FROM equipment_inspections WHERE result='fail'")[
            0
        ][0]
        self.post(
            f"/equipment/inspection/{fail_id}/void",
            {"reason": "recorded on the wrong ladder"},
        )
        body = self.page()
        self.assertNotIn("out of service (failed inspection)", body)
        self.assertIn("cleared: 1", body)
        # Retire blocks assignment; restore brings it back.
        self.post(f"/equipment/{pk}/retire", {"reason": "scrapped"})
        _s, _h, body = self.assign(pk, "2027-01-11")
        self.assertIn("retired", body)
        self.post(f"/equipment/{pk}/restore", {"reason": "not scrapped after all"})
        status, _h, _b = self.assign(pk, "2027-01-11")
        self.assertTrue(status.startswith("303"), status)

    def test_import_all_errors_zero_then_corrected_and_semicolon(self):
        bad = (
            "item_id,kind,description,site,basis,interval_days\n"
            "A-1,harness,blue,Eq Site,each_use,\n"
            "a-1,harness,duplicate,Eq Site,each_use,\n"
            "B-1,ladder,long,Eq Site,days,\n"
        )
        _s, _h, body = self.post(
            "/equipment/import",
            {"encoding": "utf-8"},
            files={"file": ("eq.csv", bad.encode())},
        )
        self.assertIn("0 imported", body)
        self.assertIn("Line 3", body)
        self.assertIn("Line 4", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(0,)])

        good = (
            "item_id;kind;description;site;basis;interval_days\n"
            "A-1;حزام;أزرق;Eq Site;each_use;\n"
            "B-1;ladder;long;Eq Site;days;14\n"
        )
        _s, _h, body = self.post(
            "/equipment/import",
            {"encoding": "windows-1256"},
            files={"file": ("eq.csv", good.encode("cp1256"))},
        )
        self.assertIn("2 imported", body)
        self.assertIn(";", body)
        self.assertEqual(
            self.sql("SELECT kind FROM equipment_items WHERE item_id='A-1'"),
            [("حزام",)],
        )
        # Same file again: identities refused, nothing doubled.
        _s, _h, body = self.post(
            "/equipment/import",
            {"encoding": "windows-1256"},
            files={"file": ("eq.csv", good.encode("cp1256"))},
        )
        self.assertIn("0 imported", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(2,)])


if __name__ == "__main__":
    unittest.main()
