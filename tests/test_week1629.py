"""One case through a full week, across import/case/actions/report.

Hand calculation first (week 2027-01-04..2027-01-10):
- The first hours file says Mon-Fri 8h + Sat 4h = 44h. That is wrong:
  Friday was a partial 4h day. Reversing that batch and importing the
  corrected file gives Mon-Thu 8 + Fri 4 + Sat 4 = 40 hours.
- One recordable H case in the week; its days are changed from
  2 away / 1 restricted to 3 away / 2 restricted (K=3, L=2).
- TRIR = 1 * 200,000 / 40 = 5000.00. DART counts the same H case,
  so DART is also 5000.00.
- Three corrective actions: one closed (partial completion), one
  withdrawn, one left open: closed/withdrawn/open = 1/1/1.
- Equipment: harness H-1629 (before each use) passes 2027-01-05, is
  assigned to W1629 that day and returned; ladder L-1629 on the
  manager's 7-day period passes 2027-01-04, so next due is
  2027-01-11 and assigning it that day is refused as overdue.
- Ladder register in the same week: L-1629 alone is a ladder
  (H-1629 is not), due 2027-01-11, so on 2027-01-11 live 1,
  cleared 0, do not use 0, inspection due 1, share 0.00%.
- The week's job hazard analysis: 2 steps, reviewed and signed inside
  the week, revision 1, export header + 2 step rows.
- The week's safety committee meets 2027-01-07 on the manager's
  30-day cadence (next due 2027-02-06): 2 present, 1 absent, one
  decision due 2027-01-12 converted to an action (actions 4 + 1
  = 5, closed/withdrawn/open = 1/1/3), overdue decisions 0 on
  2027-01-11. It is not a recordable case; hours/rates do not move.
- One near miss converted to a corrective action and one hazard
  report left open in the same week: live reports 2 = near miss 1 +
  hazard 1 = open 1 + converted 1; actions 3 + 1 converted = 4
  (closed/withdrawn/open = 1/1/2). A near miss is not a recordable
  case, so hours/TRIR/DART do not move.
- One toolbox talk in the week with the week's only roster worker
  attending: present 1 of 1 (100.00%), missing 0.
The final report and its issued snapshot must carry those numbers,
not the 44-hour first file's (which would give 4545.45).
- Chemicals in the same week (1910.1200 list + SDS): register two
  substances, one with its SDS file attached, then remove the other
  with a reason: present 1, SDS on file 1, SDS missing 0.
- The week's emergency drill is held 2027-01-08 on the manager's
  90-day cadence (next due 2027-04-08): evacuation 95 seconds,
  expected 1, accounted 1, missing 0, one finding due 2027-01-15
  converted to an action, overdue findings 0 on 2027-01-11. It is
  not a recordable case; hours/rates do not move.
- One silica exposure sample in the week measured 62 against the
  manager-entered limit 50 (124.00% of limit, over), converted to
  one corrective action. Drill finding + exposure together:
  actions 5 + 1 + 1 = 7 (closed/withdrawn/open = 1/1/5). An
  exposure sample is not a recordable case, so hours/TRIR/DART
  do not move.
- One confined-space entry in the week on permit CS-1629:
  entrant W1629, attendant Nadia1629, oxygen 20.9 at_least the
  manager-entered 19.5, exit recorded: inside 0, closed 1.
  Not a recordable case; hours/rates/actions do not move.
- One contractor entry in the week (induction confirmed, host
  named, expected out 2027-01-08 16:00, signed out 15:30): on
  site 0 and overdue 0 checked as of 2027-01-08 17:00, departed
  1. Not a recordable case; hours/rates/actions do not move.
- One crane lift plan in the week: LP-1629 load 12 t, chart
  capacity 16 t at radius 15 m, threshold 75 as entered ->
  75.00% of chart, critical 1. Its pre-lift checklist has 2
  manager items, 1 done and 1 not applicable with a reason:
  pending 0, done of applicable 1/1 = 100.00%. Not a
  recordable case; hours/rates/actions do not move.
- One heat reading in the week: band at WBGT C 28 or above ->
  45 work / 15 rest as entered, reading WBGT 29 + adjustment 0
  = effective 29, so 45/15. Not a recordable case;
  hours/rates/actions do not move.
- Lone worker in the same week: W1629 alone 2027-01-07 18:00-20:00
  on the manager's 60-minute interval, due 19:00 and 20:00, one
  check-in at 18:50: as of 20:00 met 1, missed 1, not yet due 0.
- First-aid kit in the same week: FA-1629 placed 2027-01-04 on
  the manager's 7-day check interval, checked complete that day,
  so next due is 2027-01-11 (due today): live 1, overdue 0,
  incomplete 0, never checked 0. Not a recordable case;
  hours/actions do not move.
- Hot work in the same week: permit HW-1629 work ends
  2027-01-07 15:00, manager-entered fire watch 45 minutes, so
  watch until 15:45; checked as of 16:00 overdue 1 (15 minutes);
  a clear watch check at 15:20 (standing 1, clear 1, 20 minutes
  after work ended), signed off 15:50, then overdue 0 and
  completed 1. Actions
  stay 7; hours/rates do not move.
- Emergency card in the same week: assembly Gate A1629, numbers
  verified 2027-01-04 on the manager's 30-day review interval, so
  next review due is 2027-02-03 and overdue is 0 on 2027-01-11;
  2 live contacts. Not a recordable case; hours/actions do not
  move.
- Excavation in the same week: EX-1629, 6 ft, shoring entered
  by the manager, opened 2027-01-08, inspected 2027-01-11 by
  the competent person safe to enter: live 1, not inspected
  today 0, do-not-enter 0, never inspected 0. Not a recordable
  case; hours/actions do not move.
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
    "W1629,Week Worker1629,Fitter,Week Site1629,2027-01-04,"
    "2001-07-08,F,employee,yes\n"
)
HOURS_HEADER = "employee_id,site,period_start,period_end,hours_worked\n"
# Wrong first file: Friday counted as a full 8h day (44 total).
HOURS_WRONG = HOURS_HEADER + (
    "W1629,Week Site1629,2027-01-04,2027-01-08,40\n"
    "W1629,Week Site1629,2027-01-09,2027-01-09,4\n"
)
# Corrected file: Friday partial 4h (40 total).
HOURS_FIXED = HOURS_HEADER + (
    "W1629,Week Site1629,2027-01-04,2027-01-07,32\n"
    "W1629,Week Site1629,2027-01-08,2027-01-08,4\n"
    "W1629,Week Site1629,2027-01-09,2027-01-09,4\n"
)
INCIDENT = {
    "worker_employee_id": "W1629",
    "employee_name": "",
    "site_id": "1",
    "incident_date": "2027-01-06",
    "learned_date": "2027-01-06",
    "location": "Bay1629",
    "description": "week1629 case",
    "case_type": "injury",
    "new_case": "1",
    "work_related": "1",
    "medical_beyond_first_aid": "1",
    "days_away": "2",
    "restriction_days": "1",
    "hire_date": "2027-01-04",
    "date_of_birth": "2001-07-08",
}


class Week1629Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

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

    def test_one_case_full_week(self):
        # Registration: settings, site, roster import.
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Week1629 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina1629",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Week Site1629",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster1629.csv", ROSTER.encode())},
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W1629'"),
            [(1,)],
        )

        # First (wrong) hours file: 44h.
        self.post_ok(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("hours1629-wrong.csv", HOURS_WRONG.encode())},
        )
        self.assertEqual(
            self.sql("SELECT COALESCE(SUM(CAST(hours AS REAL)),0) FROM hours_entries"),
            [(44.0,)],
        )
        wrong_batch = self.sql(
            "SELECT id FROM applied_files WHERE filename='hours1629-wrong.csv'"
        )[0][0]

        # The case, mid-week.
        self.post_ok("/incidents/new", INCIDENT)
        incident_id = self.sql("SELECT id FROM incidents")[0][0]
        self.assertEqual(
            self.sql(
                "SELECT outcome, recordable, days_away, restriction_days "
                "FROM incidents WHERE id=?",
                (incident_id,),
            ),
            [("H", 1, 2, 1)],
        )

        # Three corrective actions linked to the case.
        action_ids = []
        for title in ("Guard1629", "Brief1629", "Inspect1629"):
            self.post_ok(
                "/actions/new",
                {
                    "title": title,
                    "site_id": "1",
                    "owner": "Nadia1629",
                    "due_date": "2027-01-15",
                    "incident_id": str(incident_id),
                },
            )
            action_ids.append(self.sql("SELECT MAX(id) FROM actions")[0][0])

        # Change: the case's days are corrected 2/1 -> 3/2.
        self.post_ok(
            f"/incidents/{incident_id}/edit",
            dict(INCIDENT, days_away="3", restriction_days="2"),
        )
        self.assertEqual(
            self.sql(
                "SELECT outcome, days_away, restriction_days FROM incidents WHERE id=?",
                (incident_id,),
            ),
            [("H", 3, 2)],
        )

        # Partial completion: close one action with evidence.
        self.post_ok(
            f"/actions/{action_ids[0]}",
            {
                "form": "close",
                "evidence_note": "Guard refitted1629",
                "verified_by": "Vera1629",
            },
        )
        # Cancel: withdraw the second with a reason; third stays open.
        self.post_ok(
            f"/actions/{action_ids[1]}/withdraw",
            {"reason": "Covered by Guard1629"},
        )
        self.assertEqual(
            self.sql(
                "SELECT status, COUNT(*) FROM actions GROUP BY status ORDER BY status"
            ),
            [("closed", 1), ("open", 1), ("withdrawn", 1)],
        )

        # Action board at 2027-01-11: the week's three actions
        # due 2027-01-15 read counted 2 (one closed that day on
        # time, one open upcoming), one withdrawn apart, closed
        # share 50.00%.
        status, _h, body = self.c.request("GET", "/action-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("counted: 2", body)
        self.assertIn("open: 1", body)
        self.assertIn("upcoming: 1", body)
        self.assertIn("closed: 1", body)
        self.assertIn("closed share: 50.00%", body)
        self.assertIn("withdrawn: 1", body)

        # Plan board at 2027-01-11: the week entered no plan
        # item, so counted 0 and completion undefined.
        status, _h, body = self.c.request("GET", "/plan-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("counted: 0", body)
        self.assertIn("completion: undefined", body)

        # Completer board at 2027-01-11: no plan occurrence
        # was completed in the week, so completers 0 and the
        # on-time share undefined.
        status, _h, body = self.c.request("GET", "/completer-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("completers: 0", body)
        self.assertIn("live completions: 0", body)
        self.assertIn("on-time share: undefined", body)

        # Corrected import: reverse the wrong hours batch (the case and
        # actions must survive), then import the corrected 40h file.
        self.post_ok(f"/import/batch/{wrong_batch}/reverse")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(0,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(3,)])
        self.post_ok(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("hours1629-fixed.csv", HOURS_FIXED.encode())},
        )
        self.assertEqual(
            self.sql("SELECT COALESCE(SUM(CAST(hours AS REAL)),0) FROM hours_entries"),
            [(40.0,)],
        )

        # Equipment in the same week: harness cleared the day it
        # passes, ladder due 2027-01-11 (pass 01-04 + manager's 7
        # days) and refused that day.
        for fields in (
            {
                "item_id": "H-1629",
                "kind": "harness",
                "description": "blue",
                "site": "Week Site1629",
                "basis": "each_use",
                "interval_days": "",
            },
            {
                "item_id": "L-1629",
                "kind": "ladder",
                "description": "long",
                "site": "Week Site1629",
                "basis": "days",
                "interval_days": "7",
            },
        ):
            self.post_ok("/equipment", fields)
        harness = self.sql("SELECT id FROM equipment_items WHERE item_id='H-1629'")[0][
            0
        ]
        ladder = self.sql("SELECT id FROM equipment_items WHERE item_id='L-1629'")[0][0]
        self.post_ok(
            f"/equipment/{harness}/inspect",
            {
                "inspection_date": "2027-01-05",
                "inspector": "Dina1629",
                "result": "pass",
                "notes": "",
            },
        )
        self.post_ok(
            f"/equipment/{harness}/assign",
            {"employee_id": "W1629", "assigned_date": "2027-01-05"},
        )
        self.post_ok(
            f"/equipment/{harness}/return",
            {"returned_date": "2027-01-05", "note": "back1629"},
        )
        self.post_ok(
            f"/equipment/{ladder}/inspect",
            {
                "inspection_date": "2027-01-04",
                "inspector": "Dina1629",
                "result": "pass",
                "notes": "",
            },
        )
        status, _h, body = self.c.post(
            f"/equipment/{ladder}/assign",
            {"employee_id": "W1629", "assigned_date": "2027-01-11"},
        )
        self.assertIn("overdue", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_assignments WHERE returned_date=''"
            ),
            [(0,)],
        )

        # Same week, equipment board at 2027-01-05: harness
        # inspected that day (each use) and ladder inspected
        # 2027-01-04 on a 7-day basis, both cleared, share
        # 100.00%, none assigned (harness returned same day).
        status, _h, body = self.c.request("GET", "/equipment-board?asof=2027-01-05")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 2", body)
        self.assertIn("cleared: 2", body)
        self.assertIn("cleared share: 100.00%", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("assigned: 0", body)
        self.assertIn("recall: 0", body)

        # Same week, equipment kind board at 2027-01-05: the
        # harness and ladder kinds, live 1 each, both cleared,
        # kinds 2, live 2, cleared 2, share 100.00%, none
        # assigned (harness returned same day).
        status, _h, body = self.c.request(
            "GET", "/equipment-kind-board?asof=2027-01-05"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("kinds: 2", body)
        self.assertIn("live: 2", body)
        self.assertIn("cleared: 2", body)
        self.assertIn("cleared share: 100.00%", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("assigned: 0", body)
        self.assertIn("harness", body)
        self.assertIn("ladder", body)

        # Near miss + hazard in the same week: the near miss becomes
        # exactly one more corrective action; the hazard stays open.
        self.post_ok(
            "/hazards",
            {
                "report_id": "NM-1629",
                "kind": "near_miss",
                "site_id": "1",
                "reported_date": "2027-01-07",
                "reporter": "",
                "location": "Bay1629",
                "description": "Load swung over the walkway1629",
                "immediate_action": "Lift stopped1629",
            },
        )
        self.post_ok(
            "/hazards",
            {
                "report_id": "HZ-1629",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "Week Worker1629",
                "location": "Stairs1629",
                "description": "Oil on the steps1629",
                "immediate_action": "Steps cleaned1629",
            },
        )
        nm_id = self.sql("SELECT id FROM hazard_reports WHERE report_id='NM-1629'")[0][
            0
        ]
        self.post_ok(
            f"/hazards/{nm_id}/convert",
            {
                "title": "Re-rig lift1629",
                "owner": "Nadia1629",
                "due_date": "2027-01-15",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT kind, COUNT(*) FROM hazard_reports "
                "WHERE withdrawn=0 GROUP BY kind ORDER BY kind"
            ),
            [("hazard", 1), ("near_miss", 1)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM hazard_reports "
                "WHERE withdrawn=0 AND action_id IS NOT NULL"
            ),
            [(1,)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(4,)])
        self.assertEqual(
            self.sql(
                "SELECT status, COUNT(*) FROM actions GROUP BY status ORDER BY status"
            ),
            [("closed", 1), ("open", 2), ("withdrawn", 1)],
        )
        # Hazard board in the same week at 2027-01-08, age 0 days:
        # NM-1629 converted, HZ-1629 open aged 0, share 50.00%.
        status, _h, body = self.c.request(
            "GET", "/hazard-board?asof=2027-01-08&age_days=0"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 2", body)
        self.assertIn("open: 1", body)
        self.assertIn("converted: 1", body)
        self.assertIn("converted share: 50.00%", body)
        self.assertIn("open older than 0 days: 0", body)
        # Toolbox talk in the week: the one roster worker attends.
        self.post_ok(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-06",
                "topic": "Guarding1629",
                "presenter": "Dina1629",
                "notes": "Refit before restart1629",
                "attendee_1": "1",
            },
        )
        status, _h, body = self.c.request("GET", "/toolbox/1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Present 1 of 1 (100.00%)", body)
        self.assertIn("Missing 0", body)
        # Toolbox board at 2027-01-08 on the manager's 7-day
        # cadence: the week's talk is the only live talk, present
        # 1 of 1, share 100.00%, next due 2027-01-13, in date.
        status, _h, body = self.c.request(
            "GET", "/toolbox-board?asof=2027-01-08&cadence_days=7"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live talks: 1", body)
        self.assertIn("present: 1", body)
        self.assertIn("expected: 1", body)
        self.assertIn("attendance share: 100.00%", body)
        self.assertIn("2027-01-13", body)
        self.assertIn("in date: 1", body)
        # Presenter board at 2027-01-08: Dina1629 presented the
        # week's only live talk, present 1 of 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/presenter-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("presenters: 1", body)
        self.assertIn("live talks: 1", body)
        self.assertIn("attendance share: 100.00%", body)
        self.assertIn("Dina1629", body)
        # Topic board at 2027-01-08: Guarding1629 is the week's
        # only topic, 1 live talk, present 1 of 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/topic-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("topics: 1", body)
        self.assertIn("Guarding1629", body)
        self.assertIn("live talks: 1", body)
        self.assertIn("attendance share: 100.00%", body)
        # Reporter board at 2027-01-08: the week's near miss was
        # not named and converted, the hazard is Week Worker1629's
        # and open; live 2, converted share 50.00%.
        status, _h, body = self.c.request("GET", "/reporter-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("reporters: 2", body)
        self.assertIn("live reports: 2", body)
        self.assertIn("converted share: 50.00%", body)
        self.assertIn("not named", body)
        self.assertIn("Week Worker1629", body)
        # Attendance board at 2027-01-08: the week's only roster
        # worker was expected at the talk and present, 100.00%.
        status, _h, body = self.c.request("GET", "/attendance-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("workers: 1", body)
        self.assertIn("expected: 1", body)
        self.assertIn("present: 1", body)
        self.assertIn("attendance share: 100.00%", body)

        # Final account for the week: 40h, 1 recordable H, TRIR/DART
        # 5000.00 by hand; the wrong file's 4545.45 must be gone.
        status, _h, body = self.c.request(
            "GET", "/reports?site=all&start=2027-01-04&end=2027-01-10"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("5000.00", body)
        self.assertNotIn("4545.45", body)

        # Issue January (the issued report is a calendar month; the
        # week is its only data, so the snapshot carries the same
        # account: 40h, 1 case, 5000.00).
        self.post_ok(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        status, _h, body = self.c.request("GET", "/reports/issued/1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("5000.00", body)
        self.assertNotIn("4545.45", body)

        # The week's job hazard analysis for the same site: prepared
        # Monday, 2 steps, reviewed Wednesday, signed Thursday.
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-1629",
                "site_id": "1",
                "task": "Guard refit",
                "location": "Bay1629",
                "prepared_by": "Dina1629",
                "prepared_date": "2027-01-04",
                "review_due_date": "2027-04-04",
            },
        )
        jha_pk = self.sql("SELECT id FROM job_hazard_analyses")[0][0]
        for step, hazard, kind, controls in (
            (
                "Isolate machine",
                "Unexpected start-up",
                "engineering",
                "Lock and tag the isolator",
            ),
            ("Refit guard", "Cut on guard edge", "ppe", "Cut-resistant gloves"),
        ):
            self.post_ok(
                f"/jha/{jha_pk}",
                {
                    "form": "add_step",
                    "step": step,
                    "hazard": hazard,
                    "control_kind": kind,
                    "controls": controls,
                    "responsible": "Nadia1629",
                },
            )
        self.post_ok(
            f"/jha/{jha_pk}",
            {
                "form": "review",
                "reviewer": "Vera1629",
                "review_date": "2027-01-06",
                "review_notes": "Walked Bay1629",
            },
        )
        self.post_ok(
            f"/jha/{jha_pk}",
            {"form": "sign", "signer": "Dina1629", "sign_date": "2027-01-07"},
        )
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("signed", 1)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(2,)])
        status, _h, body = self.c.request("GET", f"/jha/{jha_pk}.csv")
        self.assertTrue(status.startswith("200"), status)
        self.assertEqual(len(body.strip().splitlines()), 3)  # header + 2
        self.assertIn("Unexpected start-up", body)
        # The JHA board in the same week, read at 2027-01-08: the
        # signed analysis is live, due 2027-04-04, so overdue
        # review 0 and signed share 100.00%.
        status, _h, body = self.c.request("GET", "/jha-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live analyses: 1", body)
        self.assertIn("signed: 1", body)
        self.assertIn("overdue review: 0", body)
        self.assertIn("100.00%", body)
        # Same week, reviser board: JHA-1629 was signed in the
        # week and never revised, so revisers 0, live revisions
        # 0, signed-again share undefined.
        status, _h, body = self.c.request("GET", "/reviser-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("revisers: 0", body)
        self.assertIn("live revisions: 0", body)
        self.assertIn("signed-again share: undefined", body)
        # Same week, signer board: Dina1629 signed JHA-1629 on
        # 2027-01-07 and it stands, so signers 1, live
        # signings 1, still current 1, current share 100.00%.
        status, _h, body = self.c.request("GET", "/signer-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("signers: 1", body)
        self.assertIn("live signings: 1", body)
        self.assertIn("still current: 1", body)
        self.assertIn("current share: 100.00%", body)
        # Same week, reviewer board: Vera1629 reviewed JHA-1629
        # and it was signed, so reviewers 1, live reviews 1,
        # signed 1, signed share 100.00%.
        status, _h, body = self.c.request("GET", "/reviewer-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("reviewers: 1", body)
        self.assertIn("live reviews: 1", body)
        self.assertIn("signed: 1", body)
        self.assertIn("signed share: 100.00%", body)
        self.assertIn("Vera1629", body)
        # Same week, chemicals: two substances registered, one with
        # its SDS file, the other removed with a reason.
        # Hand count: present 1, SDS on file 1, SDS missing 0.
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Week Solvent1629",
                "manufacturer": "Acme1629",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store1629",
                "quantity": "5",
                "unit": "L",
                "sds_revision_date": "2026-06-01",
                "sds_accessible_at": "Site office1629",
            },
            files={"sds_file": ("week-solvent1629-sds.pdf", b"%PDF-1.4 sds1629")},
        )
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Week Paint1629",
                "manufacturer": "Acme1629",
                "hazard_wording": "May cause drowsiness",
                "work_area": "Store1629",
                "quantity": "2",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
            },
        )
        paint_id = self.sql(
            "SELECT id FROM chemicals WHERE product_identifier='Week Paint1629'"
        )[0][0]
        self.post_ok(
            f"/chemicals/{paint_id}/remove",
            {"removed_date": "2027-01-09", "reason": "Returned1629"},
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*), SUM(sds_data IS NOT NULL),"
                " SUM(sds_data IS NULL) FROM chemicals"
                " WHERE status='present'"
            ),
            [(1, 1, 0)],
        )
        status, _h, body = self.c.request("GET", "/chemicals")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("SDS missing: 0", body)
        # Same week on the storage board: Store1629 holds the
        # solvent alone (5 L, SDS on file); the removed paint is
        # counted apart and in no total. Hand count: present 1,
        # SDS missing 0, removed 1, one storage place.
        status, _h, body = self.c.request("GET", "/chemical-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Present: 1", body)
        self.assertIn("SDS missing: 0", body)
        self.assertIn("removed: 1", body)
        self.assertIn("storage places: 1", body)
        self.assertIn("Store1629", body)
        self.assertIn("5 L", body)
        # Same week on the SDS access board: the solvent alone is
        # present at the entered access point with its SDS on file;
        # the removed paint is counted apart. Hand count: present
        # 1, on file 1, missing 0, share 100.00%, removed 1.
        status, _h, body = self.c.request("GET", "/sds-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Present: 1", body)
        self.assertIn("SDS on file: 1", body)
        self.assertIn("SDS missing: 0", body)
        self.assertIn("100.00%", body)
        self.assertIn("Site office1629", body)
        self.assertIn("removed: 1", body)
        # Same week on the container label board: the solvent alone
        # is present in Store1629 with its hazard wording entered;
        # the removed paint is counted apart. Hand count: present
        # 1, entered 1, missing 0, share 100.00%, removed 1.
        status, _h, body = self.c.request("GET", "/label-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Present: 1", body)
        self.assertIn("hazard wording entered: 1", body)
        self.assertIn("hazard wording missing: 0", body)
        self.assertIn("100.00%", body)
        self.assertIn("Store1629", body)
        self.assertIn("removed: 1", body)

        # The week's safety committee for the same site.
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-1629",
                "site_id": "1",
                "meeting_date": "2027-01-07",
                "chair": "Dina1629",
                "cadence_days": "30",
                "notes": "Week committee",
            },
        )
        meeting_pk = self.sql("SELECT id FROM committee_meetings")[0][0]
        for name, present in (
            ("W1629", "present"),
            ("Nadia1629", "present"),
            ("Vera1629", "absent"),
        ):
            self.post_ok(
                f"/committee/{meeting_pk}",
                {
                    "form": "attendee",
                    "name": name,
                    "role": "member",
                    "present": present,
                },
            )
        self.post_ok(
            f"/committee/{meeting_pk}",
            {
                "form": "decision",
                "decision": "Refit guard",
                "owner": "Nadia1629",
                "due_date": "2027-01-12",
            },
        )
        decision_pk = self.sql("SELECT id FROM committee_decisions")[0][0]
        self.post_ok(
            f"/committee/{meeting_pk}",
            {
                "form": "convert",
                "decision_id": str(decision_pk),
                "title": "Refit guard",
                "owner": "Nadia1629",
                "due_date": "2027-01-12",
            },
        )
        status, _h, body = self.c.request("GET", "/committee")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-02-06", body)
        self.assertIn("overdue decisions: 0", body)
        # Same week on the committee board at 2027-01-11: the
        # week's meeting (2027-01-07, cadence 30) is due
        # 2027-02-06, in date; present 2, absent 1, share
        # 66.67%; its one decision is open, not overdue.
        status, _h, body = self.c.request("GET", "/committee-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("with live meeting: 1", body)
        self.assertIn("in date: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("2027-02-06", body)
        self.assertIn("66.67%", body)
        self.assertIn("open decisions: 1", body)
        self.assertIn("overdue decisions: 0", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(5,)])
        self.assertEqual(
            self.sql(
                "SELECT status, COUNT(*) FROM actions GROUP BY status ORDER BY status"
            ),
            [("closed", 1), ("open", 3), ("withdrawn", 1)],
        )

        # The week's emergency drill for the same site.
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-1629",
                "site_id": "1",
                "drill_date": "2027-01-08",
                "kind": "fire",
                "conducted_by": "Dina1629",
                "scenario": "Week drill",
                "assembly_point": "Gate A",
                "evacuation_seconds": "95",
                "expected_headcount": "1",
                "accounted_headcount": "1",
                "cadence_days": "90",
                "notes": "Week drill",
            },
        )
        drill_pk = self.sql("SELECT id FROM emergency_drills")[0][0]
        self.post_ok(
            f"/drills/{drill_pk}",
            {
                "form": "finding",
                "finding": "Repaint muster sign",
                "owner": "Nadia1629",
                "due_date": "2027-01-15",
            },
        )
        # Muster count by name for the week's drill: one person
        # accounted at Gate A, matching the drill totals 1/1/0.
        self.post_ok(
            f"/drills/{drill_pk}",
            {
                "form": "muster",
                "person_name": "Worker1629",
                "muster_point": "Gate A",
                "status": "accounted",
                "counted_by": "Dina1629",
                "counted_at": "09:42",
            },
        )
        status, _h, body = self.c.request("GET", f"/drills/{drill_pk}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Named 1", body)
        self.assertIn("Gate A: accounted 1 · missing 0", body)
        self.assertIn("matches the drill headcount", body)
        # The muster roll board reads the same week drill.
        status, _h, body = self.c.request("GET", "/muster-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("expected: 1", body)
        self.assertIn("accounted share: 100.00%", body)
        self.assertIn("named accounted: 1", body)
        self.assertIn("unnamed gap: 0", body)
        # Conductor board reads the same week drill per conductor:
        # Dina1629, live 1, expected/accounted 1/1, share 100.00%,
        # one finding not yet converted at this point.
        status, _h, body = self.c.request("GET", "/conductor-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("conductors: 1", body)
        self.assertIn("live drills: 1", body)
        self.assertIn("accounted share: 100.00%", body)
        self.assertIn("findings: 1", body)
        self.assertIn("converted: 0", body)
        self.assertIn("Dina1629", body)
        # The muster point board reads the same week muster:
        # Gate A, one named and accounted, 100.00%.
        status, _h, body = self.c.request("GET", "/muster-point-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("points: 1", body)
        self.assertIn("named: 1", body)
        self.assertIn("accounted share: 100.00%", body)
        self.assertIn("Gate A", body)
        # The counter board reads the same week muster per
        # counter: Dina1629 counted Worker1629 accounted, so
        # counters 1, named 1, accounted 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/counter-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Counter board", body)
        self.assertIn("counters: 1", body)
        self.assertIn("named: 1", body)
        self.assertIn("accounted: 1", body)
        self.assertIn("missing: 0", body)
        self.assertIn("accounted share: 100.00%", body)
        self.assertIn("Dina1629", body)
        # The assembly point board reads the same week drill per
        # assembly point as recorded: Gate A, live 1, fully
        # accounted 1, expected/accounted 1/1, share 100.00%,
        # fastest live 95s.
        status, _h, body = self.c.request(
            "GET", "/assembly-point-board?asof=2027-01-08"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("assembly points: 1", body)
        self.assertIn("live drills: 1", body)
        self.assertIn("fully accounted: 1", body)
        self.assertIn("accounted share: 100.00%", body)
        self.assertIn("Gate A", body)
        self.assertIn("fastest live 95s", body)
        finding_pk = self.sql("SELECT id FROM drill_findings")[0][0]
        self.post_ok(
            f"/drills/{drill_pk}",
            {
                "form": "convert",
                "finding_id": str(finding_pk),
                "title": "Repaint muster sign",
                "owner": "Nadia1629",
                "due_date": "2027-01-15",
            },
        )
        # Same week on the drill board at 2027-01-11: the week's
        # drill (2027-01-08, cadence 90) is due 2027-04-08, in
        # date; expected/accounted 1/1, share 100.00%; its finding
        # due 2027-01-15 is open, not yet overdue.
        status, _h, body = self.c.request("GET", "/drill-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("with live drill: 1", body)
        self.assertIn("in date: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("2027-04-08", body)
        self.assertIn("100.00%", body)
        self.assertIn("open findings: 1", body)
        self.assertIn("overdue findings: 0", body)
        # Scenario board reads the same week drill per scenario
        # as recorded: Week drill, live 1, fully accounted 1,
        # expected/accounted 1/1, share 100.00%.
        status, _h, body = self.c.request("GET", "/scenario-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("scenarios: 1", body)
        self.assertIn("live drills: 1", body)
        self.assertIn("fully accounted: 1", body)
        self.assertIn("accounted share: 100.00%", body)
        self.assertIn("Week drill", body)
        # The week's silica exposure sample, over its entered limit.
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-1629",
                "site_id": "1",
                "agent": "Respirable crystalline silica",
                "task_area": "Cutting bay",
                "sampled_date": "2027-01-08",
                "sampled_by": "Lab1629",
                "worker_or_area": "W1629",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "29 CFR 1926.1153 PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "Week sample",
            },
        )
        sample_pk = self.sql("SELECT id FROM exposure_samples")[0][0]
        status, _h, body = self.c.request("GET", "/exposure")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("124.00% of limit", body)
        self.assertIn("over limit: 1", body)
        # The exposure board reads the same week sample as of
        # 2027-01-08: 1 sample, over 1, share 100.00%, highest
        # EX-1629 at 124.00%, over without action 1 before convert.
        status, _h, body = self.c.request("GET", "/exposure-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("samples: 1", body)
        self.assertIn("over share: 100.00%", body)
        self.assertIn("highest EX-1629 at 124.00% of limit", body)
        self.assertIn("over without action: 1", body)
        # The sampler board reads the same week sample by its
        # sampler Lab1629: 1 sample, over 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/sampler-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("samplers: 1", body)
        self.assertIn("samples: 1", body)
        self.assertIn("over share: 100.00%", body)
        self.assertIn("Lab1629", body)
        # The agent board reads the same week sample by its
        # agent: 1 agent, 1 sample, over 1, share 100.00%,
        # highest EX-1629 at 124.00% of limit.
        status, _h, body = self.c.request("GET", "/agent-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("agents: 1", body)
        self.assertIn("Respirable crystalline silica", body)
        self.assertIn("samples: 1", body)
        self.assertIn("over share: 100.00%", body)
        self.assertIn("highest EX-1629 at 124.00% of limit", body)
        self.post_ok(
            f"/exposure/{sample_pk}",
            {
                "form": "convert",
                "title": "Wet cutting and ventilation",
                "owner": "Nadia1629",
                "due_date": "2027-01-15",
            },
        )
        # The week's contractor entry at the gate.
        self.post_ok(
            "/visitors",
            {
                "entry_id": "C-1629",
                "site_id": "1",
                "person_name": "Visitor1629",
                "kind": "contractor",
                "company": "GateCo1629",
                "host": "Nadia1629",
                "purpose": "Week visit",
                "entry_at": "2027-01-08 09:00",
                "expected_departure": "2027-01-08 16:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina1629",
                "notes": "",
            },
        )
        visitor_pk = self.sql("SELECT id FROM visitor_entries")[0][0]
        self.post_ok(
            f"/visitors/{visitor_pk}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-08 15:30",
                "actor": "Gate1629",
            },
        )
        status, _h, body = self.c.post(
            "/visitors", {"form": "check", "as_of": "2027-01-08 17:00"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("on site: 0", body)
        self.assertIn("overdue on site: 0", body)
        self.assertIn("departed: 1", body)
        # Same week on the visitor board at the same moment:
        # C-1629 signed out 15:30, so on site 0, overdue 0,
        # share undefined, departed 1.
        status, _h, body = self.c.request(
            "GET", "/visitor-board?asof=2027-01-08%2017%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("on site: 0", body)
        self.assertIn("overdue on site: 0", body)
        self.assertIn("overdue share: undefined", body)
        self.assertIn("departed: 1", body)
        # Host board at 2027-01-08: Nadia1629 hosted C-1629,
        # departed that day; hosts 1, live 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/host-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("hosts: 1", body)
        self.assertIn("live entries: 1", body)
        self.assertIn("departed share: 100.00%", body)
        self.assertIn("Nadia1629", body)
        # Departure recorder board at 2027-01-08: Gate1629
        # recorded C-1629 out 15:30, expected 16:00, on/before;
        # recorders 1, live 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/departure-recorder-board?asof=2027-01-08"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("recorders: 1", body)
        self.assertIn("live departures: 1", body)
        self.assertIn("Gate1629", body)
        self.assertIn("on-time share: 100.00%", body)
        self.assertIn("C-1629 departed 2027-01-08", body)
        # Induction confirmer board at 2027-01-08: Dina1629
        # confirmed C-1629, departed that day; confirmers 1,
        # live 1, departed share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/induction-confirmer-board?asof=2027-01-08"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("confirmers: 1", body)
        self.assertIn("live entries: 1", body)
        self.assertIn("Dina1629", body)
        self.assertIn("departed share: 100.00%", body)
        self.assertIn("C-1629 entered 2027-01-08", body)

        # The week's PPE issue for the same worker: hard hat
        # issued 2027-01-04, interval 30 days as entered, due
        # 2027-02-03, live 1 and nothing overdue.
        self.post_ok(
            "/ppe",
            {
                "issue_id": "PPE-1629",
                "employee_id": "W1629",
                "item": "Hard hat",
                "specification": "Type I, size M",
                "issued_date": "2027-01-04",
                "issued_by": "Nadia1629",
                "replacement_interval_days": "30",
                "notes": "Week issue",
            },
        )
        status, _h, body = self.c.request("GET", "/ppe")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live issues: 1", body)
        self.assertIn("overdue replacements: 0", body)
        self.assertIn("2027-02-03", body)
        # PPE board at 2027-01-08: the week's hard hat is the
        # only live issue, due 2027-02-03, in date, share 100%.
        status, _h, body = self.c.request("GET", "/ppe-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("not-overdue share: 100.00%", body)
        # PPE item board in the same week at 2027-01-08: the
        # week's hard hat is the only item, live 1, in date 1,
        # not-overdue share 100.00%.
        status, _h, body = self.c.request("GET", "/ppe-item-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("items: 1", body)
        self.assertIn("live issues: 1", body)
        self.assertIn("in date: 1", body)
        self.assertIn("not-overdue share: 100.00%", body)
        self.assertIn("Hard hat", body)
        # The week's confined-space entry on its permit.
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-1629",
                "type": "confined_space",
                "site": "Week Site1629",
                "location": "Tank1629",
                "company_id": "OWN",
                "issued_by": "Dina1629",
                "starts_at": "2027-01-08T08:00",
                "ends_at": "2027-01-08T16:00",
                "workers": "W1629",
                "controls": "attendant Nadia1629; rescue plan RP-1629",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-1629",
                "permit_id": "CS-1629",
                "space": "Tank1629",
                "entrants": "W1629",
                "attendant": "Nadia1629",
                "entry_supervisor": "Dina1629",
                "entered_at": "2027-01-08 09:00",
                "rescue": "Rescue team1629, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve1629,2027-01-08 08:55",
                "notes": "",
            },
        )
        confined_pk = self.sql("SELECT id FROM confined_entries")[0][0]
        self.post_ok(
            f"/confined-entries/{confined_pk}",
            {"form": "exit", "exited_at": "2027-01-08 10:00", "actor": "Nadia1629"},
        )
        status, _h, body = self.c.request("GET", "/confined-entries")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("inside now: 0", body)
        self.assertIn("closed entries: 1", body)
        # The week's crane lift plan: 12/16 = 75.00% of chart,
        # critical at the entered threshold.
        self.post_ok(
            "/lifts",
            {
                "plan_id": "LP-1629",
                "site_id": "1",
                "crane": "Mobile crane1629",
                "load_description": "Precast beam1629",
                "load_weight": "12",
                "weight_unit": "t",
                "weight_source": "Maker plate1629",
                "radius": "15",
                "radius_unit": "m",
                "chart_capacity": "16",
                "critical_threshold_percent": "75",
                "operator": "Omar1629",
                "planned_date": "2027-01-09",
                "notes": "Week lift",
            },
        )
        status, _h, body = self.c.request("GET", "/lifts")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Lift plans: 1", body)
        self.assertIn("critical: 1", body)
        self.assertIn("75.00%", body)
        # The week's pre-lift checklist on LP-1629: 2 manager
        # items, 1 done + 1 not applicable -> pending 0, done
        # of applicable 1/1 = 100.00%.
        lift_pk = self.sql("SELECT id FROM lift_plans WHERE plan_id='LP-1629'")[0][0]
        for item_id, label in (
            ("C1", "Ground bearing checked1629"),
            ("C2", "Signal person named1629"),
        ):
            self.post_ok(
                f"/lifts/{lift_pk}",
                {"form": "checklist_add", "item_id": item_id, "label": label},
            )
        item1 = self.sql("SELECT id FROM lift_checklist_items WHERE item_id='C1'")[0][0]
        item2 = self.sql("SELECT id FROM lift_checklist_items WHERE item_id='C2'")[0][0]
        self.post_ok(
            f"/lifts/{lift_pk}",
            {
                "form": "checklist_check",
                "item_pk": str(item1),
                "checked_by": "Nadia1629",
                "checked_date": "2027-01-09",
            },
        )
        self.post_ok(
            f"/lifts/{lift_pk}",
            {
                "form": "checklist_na",
                "item_pk": str(item2),
                "reason": "Operator has full view1629",
                "actor": "Nadia1629",
                "event_date": "2027-01-09",
            },
        )
        status, _h, body = self.c.request("GET", f"/lifts/{lift_pk}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Checklist items: 2", body)
        self.assertIn("pending: 0", body)
        self.assertIn("done of applicable: 100.00%", body)
        status, _h, body = self.c.request("GET", "/lifts-checklist.csv")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("LP-1629", body)
        self.assertIn("Ground bearing checked1629", body)
        # The lift board in the same week, read at 2027-01-09:
        # LP-1629 planned that day, not approved or completed,
        # critical at its entered threshold, pending 0 after
        # the checks above, completed share 0.00%.
        status, _h, body = self.c.request("GET", "/lift-board?asof=2027-01-09")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live plans: 1", body)
        self.assertIn("planned: 1", body)
        self.assertIn("critical: 1", body)
        self.assertIn("pending checklist items: 0", body)
        self.assertIn("0.00%", body)
        # The operator board in the same week, read at
        # 2027-01-09: Omar1629 has the week's one live plan,
        # planned and critical, pending 0, completed share
        # 0.00%.
        status, _h, body = self.c.request("GET", "/operator-board?asof=2027-01-09")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("operators: 1", body)
        self.assertIn("Omar1629", body)
        self.assertIn("live plans: 1", body)
        self.assertIn("planned: 1", body)
        self.assertIn("critical: 1", body)
        self.assertIn("pending checklist items: 0", body)
        self.assertIn("completed share: 0.00%", body)
        # The crane board in the same week, read at
        # 2027-01-09: Mobile crane1629 has the week's one live
        # plan, planned and critical, pending 0, completed
        # share 0.00%.
        status, _h, body = self.c.request("GET", "/crane-board?asof=2027-01-09")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("cranes: 1", body)
        self.assertIn("Mobile crane1629", body)
        self.assertIn("live plans: 1", body)
        self.assertIn("planned: 1", body)
        self.assertIn("critical: 1", body)
        self.assertIn("pending checklist items: 0", body)
        self.assertIn("completed share: 0.00%", body)
        # The week's lift director approves LP-1629 on
        # 2027-01-09; the lift director board then reads
        # Director1629 with 1 live approved plan, critical,
        # pending 0, completed share 0.00%.
        self.post_ok(
            f"/lifts/{lift_pk}",
            {
                "form": "approve",
                "approved_by": "Director1629",
                "approved_date": "2027-01-09",
            },
        )
        status, _h, body = self.c.request("GET", "/lift-director-board?asof=2027-01-09")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("lift directors: 1", body)
        self.assertIn("Director1629", body)
        self.assertIn("live plans: 1", body)
        self.assertIn("approved: 1", body)
        self.assertIn("critical: 1", body)
        self.assertIn("pending checklist items: 0", body)
        self.assertIn("completed share: 0.00%", body)
        # The week's heat reading: band at WBGT C 28 or above ->
        # 45 work / 15 rest as entered; WBGT 29 + adjustment 0 =
        # effective 29, so the reading takes 45/15.
        self.post_ok(
            "/heat",
            {
                "form": "band",
                "band_id": "HB-1629",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water1629",
            },
        )
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": "H-1629",
                "site_id": "1",
                "area": "Deck1629",
                "measured_at": "2027-01-08 11:00",
                "wbgt": "29",
                "unit": "C",
                "workload": "heavy1629",
                "clothing_adjustment": "0",
                "measured_by": "Dina1629",
                "notes": "Week heat",
            },
        )
        status, _h, body = self.c.request("GET", "/heat")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Heat readings: 1", body)
        self.assertIn("in a band: 1", body)
        self.assertIn("45 work / 15 rest", body)
        # Same week on the heat board at 2027-01-08 12:00: the
        # one live reading is in a band, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/heat-board?as_of=2027-01-08%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("in a band: 1", body)
        self.assertIn("in-band share: 100.00%", body)
        # Same week on the measurer board: Dina1629 measured
        # H-1629, one live reading in a band, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/measurer-board?as_of=2027-01-08%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("measurers: 1", body)
        self.assertIn("live: 1", body)
        self.assertIn("in-band share: 100.00%", body)
        status, _h, body = self.c.request("GET", "/drills")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-04-08", body)
        self.assertIn("missing 0", body)
        self.assertIn("overdue findings: 0", body)
        # Same week, GFCI item trip-tested on entry into
        # service; due again in the manager's entered month,
        # nothing overdue or do-not-use.
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-1629",
                "site_id": "1",
                "location": "Gate cabin1629",
                "description": "GFCI receptacle1629",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Week Worker1629",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "Week GFCI",
            },
        )
        gfci_pk = self.sql("SELECT id FROM gfci_items")[0][0]
        self.post_ok(
            f"/gfci/{gfci_pk}",
            {
                "form": "test",
                "tested_date": "2027-01-04",
                "tested_by": "Week Worker1629",
                "test_kind": "gfci_trip",
                "trigger": "first_use",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/gfci")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live items: 1", body)
        self.assertIn("overdue tests: 0", body)
        self.assertIn("do not use: 0", body)
        self.assertIn("never tested: 0", body)
        self.assertIn("2027-02-04", body)
        # Same week, GFCI board at the due date: the one live
        # item is due today, none overdue, share 100.00%.
        status, _h, body = self.c.request("GET", "/gfci-board?asof=2027-02-04")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("due today: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("not-overdue share: 100.00%", body)
        self.assertIn("do not use: 0", body)
        # Tester board at the same date: Week Worker1629
        # trip-tested GF-1629 pass on 2027-01-04; testers 1,
        # live 1, pass share 100.00%.
        status, _h, body = self.c.request("GET", "/tester-board?asof=2027-02-04")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("testers: 1", body)
        self.assertIn("live tests: 1", body)
        self.assertIn("pass share: 100.00%", body)
        self.assertIn("Week Worker1629", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        self.assertEqual(
            self.sql(
                "SELECT status, COUNT(*) FROM actions GROUP BY status ORDER BY status"
            ),
            [("closed", 1), ("open", 5), ("withdrawn", 1)],
        )
        # Same week, lone worker: W1629 alone Thu evening on the
        # manager's 60-minute interval. Hand count: due 19:00 and
        # 20:00, check-in 18:50 meets the first, so as of 20:00
        # met 1, missed 1, not yet due 0.
        worker_pk = self.sql("SELECT id FROM workers WHERE employee_id='W1629'")[0][0]
        self.post_ok(
            "/lone-workers",
            {
                "worker_id": str(worker_pk),
                "site_id": "1",
                "work_date": "2027-01-07",
                "start_time": "18:00",
                "end_time": "20:00",
                "interval_minutes": "60",
                "contact_name": "Week Contact1629",
                "location": "Night gate1629",
                "task": "Gate watch1629",
            },
        )
        lone_pk = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        self.post_ok(
            f"/lone-workers/{lone_pk}/check-in",
            {
                "checked_at": "2027-01-07T18:50",
                "method": "phone1629",
                "taken_by": "Week Contact1629",
                "note": "",
            },
        )
        status, _h, body = self.c.request("GET", "/lone-workers?as_of=2027-01-07T20:00")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Met 1, missed 1, not yet due 0", body)
        self.assertIn("2027-01-07 20:00", body)
        # Same week on the lone worker board: the shift has ended
        # with no safe return recorded, met 1 of 2 due = 50.00%.
        status, _h, body = self.c.request("GET", "/lone-board?as_of=2027-01-07T20:00")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("ended not returned: 1", body)
        self.assertIn("met 1 of 2 due (50.00%)", body)
        # Same week on the receiver board: Week Contact1629 took
        # the one 18:50 check-in as the shift's named contact, so
        # receivers 1, live 1, as named contact 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/receiver-board?as_of=2027-01-07T20:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("receivers: 1", body)
        self.assertIn("live check-ins: 1", body)
        self.assertIn("as named contact: 1", body)
        self.assertIn("100.00%", body)
        # Same week, lockout: pump locked Fri 09:00, released
        # 15:00. Hand count as of 16:00: still locked 0,
        # released 1; as of 12:00 it was still locked, age
        # 180 minutes.
        self.post_ok(
            "/loto",
            {
                "lock_id": "LO-1629",
                "site_id": "1",
                "equipment": "Pump1629",
                "energy_source": "electrical as entered1629",
                "isolation_point": "Disconnect1629",
                "device_kind": "lock",
                "applied_by": "W1629",
                "applied_at": "2027-01-08 09:00",
                "work_task": "Seal1629",
                "notes": "",
            },
        )
        loto_pk = self.sql("SELECT id FROM loto_entries")[0][0]
        status, _h, body = self.c.post(
            "/loto", {"form": "check", "as_of": "2027-01-08 12:00"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("still locked: 1", body)
        self.assertIn("180 minutes", body)
        self.post_ok(
            f"/loto/{loto_pk}",
            {
                "form": "release",
                "released_at": "2027-01-08 15:00",
                "released_by": "W1629",
            },
        )
        status, _h, body = self.c.post(
            "/loto", {"form": "check", "as_of": "2027-01-08 16:00"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("still locked: 0", body)
        self.assertIn("released: 1", body)
        # Same week on the lockout/tagout board: at 12:00 the pump
        # lock was still on, age 180 minutes, released share
        # 0.00%; at 16:00 released 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/loto-board?as_of=2027-01-08%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("still locked: 1", body)
        self.assertIn("180 minutes", body)
        self.assertIn("0.00%", body)
        status, _h, body = self.c.request(
            "GET", "/loto-board?as_of=2027-01-08%2016%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("still locked: 0", body)
        self.assertIn("released: 1", body)
        self.assertIn("100.00%", body)
        # Same week on the lock owner board: W1629 applied
        # LO-1629, so at 12:00 owners 1, still locked 1,
        # released share 0.00%, oldest LO-1629 age 180 minutes;
        # at 16:00 released 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/lock-owner-board?as_of=2027-01-08%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("owners: 1", body)
        self.assertIn("W1629", body)
        self.assertIn("still locked: 1", body)
        self.assertIn("released share: 0.00%", body)
        self.assertIn("LO-1629", body)
        self.assertIn("180 minutes", body)
        status, _h, body = self.c.request(
            "GET", "/lock-owner-board?as_of=2027-01-08%2016%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("released: 1", body)
        self.assertIn("released share: 100.00%", body)
        # Same week on the lock releaser board: W1629 released
        # their own LO-1629 at 15:00, so at 16:00 releasers 1,
        # live releases 1, own lock 1, own-lock share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/lock-releaser-board?as_of=2027-01-08%2016%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("releasers: 1", body)
        self.assertIn("live releases: 1", body)
        self.assertIn("own lock: 1", body)
        self.assertIn("own-lock share: 100.00%", body)
        # Same week, first-aid kit checked complete on the day
        # it was placed; due again today, nothing overdue.
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-1629",
                "site_id": "1",
                "location": "Gate cabin1629",
                "contents": "bandages; gauze; gloves",
                "responsible": "Week Worker1629",
                "placed_date": "2027-01-04",
                "check_interval_days": "7",
                "notes": "Week kit",
            },
        )
        kit_pk = self.sql("SELECT id FROM first_aid_kits")[0][0]
        self.post_ok(
            f"/first-aid/{kit_pk}",
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Week Worker1629",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/first-aid")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live kits: 1", body)
        self.assertIn("overdue checks: 0", body)
        self.assertIn("incomplete: 0", body)
        self.assertIn("never checked: 0", body)
        self.assertIn("2027-01-11", body)
        # First-aid board at 2027-01-08: the week's kit is the
        # only live kit, due 2027-01-11, in date, share 100%.
        status, _h, body = self.c.request("GET", "/first-aid-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("not-overdue share: 100.00%", body)
        # Kit checker board at 2027-01-08: Week Worker1629
        # checked FA-1629 complete on 2027-01-04.
        status, _h, body = self.c.request("GET", "/kit-checker-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("checkers: 1", body)
        self.assertIn("live checks: 1", body)
        self.assertIn("complete share: 100.00%", body)
        # Same week, hot work: fire watch on the manager's
        # 45 minutes after work ends 15:00, until 15:45.
        self.post_ok(
            "/companies",
            {
                "name": "WeekCo1629",
                "kind": "own",
                "contact": "Week contact1629",
                "scope": "site work",
            },
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "HW-1629",
                "type": "hot_work",
                "site": "Week Site1629",
                "location": "Welding bay1629",
                "company_id": "WeekCo1629",
                "issued_by": "Nadia1629",
                "starts_at": "2027-01-07T13:00",
                "ends_at": "2027-01-07T15:00",
                "workers": "W1629",
                "controls": "attendant named1629",
                "work_ended_at": "2027-01-07T15:00",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-1629",
                "watcher": "Nadia1629",
                "work_ended_at": "2027-01-07 15:00",
                "watch_minutes": "45",
            },
        )
        body = self.post_ok(
            "/fire-watch", {"form": "check", "as_of": "2027-01-07 16:00"}
        )
        self.assertIn("overdue watches: 1", body)
        self.assertIn("15 minutes overdue", body)
        self.assertIn("2027-01-07 15:45", body)
        fw_pk = self.sql("SELECT id FROM fire_watches")[0][0]
        self.post_ok(
            f"/fire-watch/{fw_pk}",
            {
                "form": "record_check",
                "checked_at": "2027-01-07 15:20",
                "checked_by": "Nadia1629",
                "result": "clear",
                "note": "",
            },
        )
        status, _h, body = self.c.request("GET", f"/fire-watch/{fw_pk}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("standing checks: 1", body)
        self.assertIn("clear: 1", body)
        self.assertIn("20 minutes after work ended", body)
        self.post_ok(
            f"/fire-watch/{fw_pk}",
            {
                "form": "complete",
                "completed_at": "2027-01-07 15:50",
                "completed_by": "Nadia1629",
            },
        )
        body = self.post_ok(
            "/fire-watch", {"form": "check", "as_of": "2027-01-07 16:00"}
        )
        self.assertIn("overdue watches: 0", body)
        self.assertIn("completed: 1", body)
        status, _h, body = self.c.request(
            "GET", "/fire-watch-board?as_of=2027-01-07T16:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("watches: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("completed share: 100.00%", body)
        # Fire-watch checker board at 2027-01-07 16:00:
        # Nadia1629 checked HW-1629 clear at 15:20.
        status, _h, body = self.c.request(
            "GET", "/fire-watch-checker-board?as_of=2027-01-07T16:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("checkers: 1", body)
        self.assertIn("live checks: 1", body)
        self.assertIn("clear share: 100.00%", body)
        # Same week, watcher board at 2027-01-07 16:00:
        # Nadia1629 watched HW-1629, completed 15:50, so
        # watchers 1, live 1, completed 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/watcher-board?as_of=2027-01-07T16:00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("watchers: 1", body)
        self.assertIn("live watches: 1", body)
        self.assertIn("completed: 1", body)
        self.assertIn("completed share: 100.00%", body)
        self.assertIn("Nadia1629", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week, excavation inspected today by the
        # competent person, safe to enter.
        self.post_ok(
            "/excavations",
            {
                "excavation_id": "EX-1629",
                "site_id": "1",
                "location": "Week trench1629",
                "depth_feet": "6",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-08",
                "notes": "Week excavation",
            },
        )
        excavation_pk = self.sql("SELECT id FROM excavations")[0][0]
        self.post_ok(
            f"/excavations/{excavation_pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": "Week Worker1629",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/excavations")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live excavations: 1", body)
        self.assertIn("not inspected today: 0", body)
        self.assertIn("do-not-enter: 0", body)
        self.assertIn("never inspected: 0", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week, excavation board: EX-1629 was inspected
        # safe today, so the board clears it. Hand count: live
        # opened 1, cleared 1, awaiting 0, do-not-enter 0,
        # cleared share 100.00%.
        status, _h, body = self.c.request("GET", "/excavation-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live opened excavations: 1", body)
        self.assertIn("cleared today: 1", body)
        self.assertIn("awaiting today's inspection: 0", body)
        self.assertIn("do-not-enter: 0", body)
        self.assertIn("cleared share: 100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Excavation competent board at 2027-01-11: Week
        # Worker1629 inspected EX-1629 safe that day.
        status, _h, body = self.c.request(
            "GET", "/excavation-competent-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("competent people: 1", body)
        self.assertIn("live inspections: 1", body)
        self.assertIn("safe share: 100.00%", body)
        # Same week, scaffold tag: erected Mon 2027-01-04 on the
        # manager's 7-day interval, pass inspection that day by
        # the named competent person. Hand count: next due
        # 2027-01-11, live 1, overdue 0, do-not-use 0.
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-1629",
                "site_id": "1",
                "location": "Week elevation1629",
                "description": "Tube and coupler1629",
                "erected_date": "2027-01-04",
                "competent_person": "Week Competent1629",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        scaffold_pk = self.sql("SELECT id FROM scaffolds")[0][0]
        self.post_ok(
            f"/scaffolds/{scaffold_pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-04",
                "competent_person": "Week Competent1629",
                "result": "pass",
                "findings": "Complete1629",
            },
        )
        status, _h, body = self.c.request("GET", "/scaffolds")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live scaffolds: 1", body)
        self.assertIn("overdue inspections: 0", body)
        self.assertIn("do not use: 0", body)
        self.assertIn("2027-01-11", body)
        # Its printable tag card the same day: due 2027-01-11
        # is today, so the card reads INSPECTION DUE TODAY,
        # live tags 1, in-service share 0.00%.
        status, _h, body = self.c.request("GET", f"/scaffolds/{scaffold_pk}/tag")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("INSPECTION DUE TODAY", body)
        self.assertIn("SC-1629", body)
        status, _h, body = self.c.request("GET", "/scaffold-tags")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live tags: 1", body)
        self.assertIn("0.00%", body)
        # The scaffold board in the same week, read at
        # 2027-01-11: the one scaffold is live and due that
        # day (pass 2027-01-04 + 7), so due today 1, overdue
        # 0, in-service share 0.00%.
        status, _h, body = self.c.request("GET", "/scaffold-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live scaffolds: 1", body)
        self.assertIn("due today: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("0.00%", body)
        # Scaffold competent person board the same week, read
        # at 2027-01-11: Week Competent1629 made the one live
        # inspection (SC-1629 pass 2027-01-04), share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/scaffold-competent-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("competent persons: 1", body)
        self.assertIn("live inspections: 1", body)
        self.assertIn("pass share: 100.00%", body)
        self.assertIn("Week Competent1629", body)

        # Same week, emergency card for the site: verified Mon
        # 2027-01-04 on the manager's 30-day interval, so next
        # review due 2027-02-03, overdue 0 on 2027-01-11, with
        # 2 live contacts; actions stay 7.
        self.post_ok(
            "/emergency-card",
            {
                "card_id": "EC-1629",
                "site_id": "1",
                "assembly_point": "Gate A1629",
                "reporting_means": "radio then phone1629",
                "verified_date": "2027-01-04",
                "verified_by": "Week Manager1629",
                "review_interval_days": "30",
                "notes": "",
            },
        )
        card_pk = self.sql("SELECT id FROM emergency_cards")[0][0]
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "add_contact",
                "contact_id": "CT-1629-A",
                "person_name": "Week Manager1629",
                "role": "site manager",
                "phone": "0100-1629",
                "duty_note": "accounts for all at Gate A1629",
            },
        )
        self.post_ok(
            f"/emergency-card/{card_pk}",
            {
                "form": "add_contact",
                "contact_id": "CT-1629-B",
                "person_name": "Week FirstAider1629",
                "role": "first aider",
                "phone": "0101-1629",
                "duty_note": "",
            },
        )
        status, _h, body = self.c.request("GET", "/emergency-card")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live cards: 1", body)
        self.assertIn("live contacts: 2", body)
        self.assertIn("overdue for review: 0", body)
        self.assertIn("sites without a live card: 0", body)
        self.assertIn("2027-02-03", body)
        # Emergency board in the same week at 2027-01-11: live 1,
        # in date 1, share 100.00%, live contacts 2.
        status, _h, body = self.c.request("GET", "/emergency-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("in date: 1", body)
        self.assertIn("not-overdue share: 100.00%", body)
        self.assertIn("live contacts: 2", body)
        # Contact board in the same week at 2027-01-11: roles
        # site manager and first aider, both live, share
        # 100.00%.
        status, _h, body = self.c.request("GET", "/contact-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("roles: 2", body)
        self.assertIn("live contacts: 2", body)
        self.assertIn("live share: 100.00%", body)
        self.assertIn("site manager", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])

        # Same week, weather stop: wind 50 km/h against the
        # manager-entered 45 at_or_above threshold, stopped
        # 2027-01-07 09:00-10:00. Hand count: threshold met,
        # 60 minutes, live 1.
        self.post_ok(
            "/weather-stops",
            {
                "stop_id": "WS-1629",
                "site_id": "1",
                "condition": "wind",
                "measured_value": "50",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Week weather plan1629",
                "work_stopped": "Roof work1629",
                "stopped_at": "2027-01-07 09:00",
                "resumed_at": "2027-01-07 10:00",
                "workers_affected": "5",
                "decided_by": "Week Worker1629",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/weather-stops")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live weather stops: 1", body)
        self.assertIn("threshold met: 1", body)
        self.assertIn("stopped minutes: 60", body)
        self.assertIn("worker-minutes: 300", body)
        # Weather board at 2027-01-10 12:00: the week's stop is
        # the only live stop, threshold met, resumed, 60
        # minutes, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/weather-board?asof=2027-01-10%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("threshold met: 1", body)
        self.assertIn("still stopped: 0", body)
        self.assertIn("threshold-met share: 100.00%", body)
        self.assertIn("stopped minutes: 60", body)
        # Decider board in the same week at 2027-01-10 12:00:
        # Week Worker1629 decided the week's only live stop,
        # threshold met and resumed, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/decider-board?asof=2027-01-10%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("deciders: 1", body)
        self.assertIn("live: 1", body)
        self.assertIn("threshold-met share: 100.00%", body)
        self.assertIn("Week Worker1629", body)
        # Same week on the permit board at 2027-01-11: HW-1629
        # entered end 2027-01-07 and CS-1629 entered end
        # 2027-01-08, both still open, so active 0,
        # expired-unclosed 2 (4 and 3 days past), not yet
        # started 0, finished 0.
        status, _h, body = self.c.request("GET", "/permit-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Active today: 0", body)
        self.assertIn("expired-unclosed: 2", body)
        self.assertIn("not yet started: 0", body)
        self.assertIn("finished: 0", body)
        self.assertIn("HW-1629", body)
        self.assertIn("CS-1629", body)
        self.assertIn("4 days past", body)
        self.assertIn("3 days past", body)
        # Same week, subcontractor orientation for the crew on
        # site: 2 attendees, 1 acknowledged on the session date
        # and 1 pending by name, so 50.00%; actions stay 7.
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-1629",
                "site_id": "1",
                "company_name": "Week Steel1629",
                "session_date": "2027-01-05",
                "presenter": "Week Manager1629",
                "topics": "site rules1629",
                "notes": "",
            },
        )
        session_pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{session_pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-1629-A",
                "person_name": "Week SubA1629",
                "trade": "steel fixer",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-05",
                "ack_method": "signed sheet",
            },
        )
        self.post_ok(
            f"/subcontractor-orientation/{session_pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-1629-B",
                "person_name": "Week SubB1629",
                "trade": "welder",
                "acknowledgement": "not_acknowledged",
                "ack_date": "",
                "ack_method": "",
            },
        )
        status, _h, body = self.c.request(
            "GET", f"/subcontractor-orientation/{session_pk}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live attendees: 2", body)
        self.assertIn("acknowledged: 1", body)
        self.assertIn("not acknowledged: 1", body)
        self.assertIn("50.00%", body)
        self.assertIn("Week SubB1629", body)
        # Same week, orientation board at Mon 2027-01-11: the
        # session above held 2027-01-05, 2 live attendees, 1
        # acknowledged and Week SubB1629 pending waiting 6
        # days, share 50.00%, sessions held 1, empty roster 0.
        status, _h, body = self.c.request("GET", "/orientation-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live attendees: 2", body)
        self.assertIn("pending acknowledgement: 1", body)
        self.assertIn("waiting 6 days", body)
        self.assertIn("acknowledged share: 50.00%", body)
        self.assertIn("sessions held: 1", body)
        self.assertIn("empty roster: 0", body)
        # Same week, management safety walk: walked Thu 2027-01-07,
        # 2 findings, 1 closed Fri 2027-01-08, 1 open due
        # 2027-01-14 -> open 1, closed 1, overdue 0, closed share
        # 50.00% on 2027-01-11; actions stay 7.
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-1629",
                "site_id": "1",
                "walk_date": "2027-01-07",
                "walked_by": "Week Manager1629",
                "area": "Whole site1629",
                "notes": "",
            },
        )
        walk_pk = self.sql("SELECT id FROM safety_walks")[0][0]
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "add_finding",
                "finding_id": "F-1629-A",
                "location": "Gate1629",
                "description": "Sign faded1629",
                "priority": "this week1629",
                "owner": "Week Foreman1629",
                "action_agreed": "Replace sign1629",
                "due_date": "2027-01-14",
            },
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "add_finding",
                "finding_id": "F-1629-B",
                "location": "Store1629",
                "description": "Blocked aisle1629",
                "priority": "today1629",
                "owner": "Week Foreman1629",
                "action_agreed": "Clear aisle1629",
                "due_date": "2027-01-08",
            },
        )
        b_pk = self.sql("SELECT id FROM safety_findings WHERE finding_id='F-1629-B'")[
            0
        ][0]
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{b_pk}",
            {
                "form": "close",
                "closed_by": "Week Manager1629",
                "closed_date": "2027-01-08",
                "evidence": "Aisle clear1629",
            },
        )
        status, _h, body = self.c.request("GET", "/safety-walk")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live walks: 1", body)
        self.assertIn("open findings: 1", body)
        self.assertIn("closed: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("closed share: 50.00%", body)
        # The walk board reads the same week walk as of 2027-01-08:
        # 1 walk, 2 findings, 1 open, 1 closed, 0 overdue, 50.00%.
        status, _h, body = self.c.request("GET", "/walk-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("walks: 1", body)
        self.assertIn("findings: 2", body)
        self.assertIn("open: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("closed share: 50.00%", body)
        self.assertIn("latest walk 2027-01-07", body)
        # The walker board reads the same week walk per walker
        # as of 2027-01-08: Week Manager1629, 1 live walk,
        # 2 findings, 1 open, 1 closed, 0 overdue, 50.00%.
        status, _h, body = self.c.request("GET", "/walker-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("walkers:", body)
        self.assertIn("Week Manager1629", body)
        self.assertIn("closed share: 50.00%", body)
        self.assertIn("SW-1629", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # The finding closer board reads the same week closure
        # per closer as of 2027-01-08: Week Manager1629 closed
        # F-1629-B due and closed 2027-01-08, on time.
        status, _h, body = self.c.request(
            "GET", "/finding-closer-board?asof=2027-01-08"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("closers: 1", body)
        self.assertIn("live closures: 1", body)
        self.assertIn("Week Manager1629", body)
        self.assertIn("on-time share: 100.00%", body)
        self.assertIn("F-1629-B closed 2027-01-08", body)

        # Same week, training matrix: fall protection required on
        # the manager's 365-day interval; W1629 has no record, so
        # the single cell is missing and coverage is 0.00%.
        self.post_ok(
            "/training-matrix",
            {
                "requirement_id": "TR-1629",
                "topic": "Fall protection1629",
                "interval_days": "365",
                "basis": "Week training plan1629",
                "decided_by": "Week Manager1629",
            },
        )
        status, _h, body = self.c.request("GET", "/training-matrix")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Cells: 1", body)
        self.assertIn("missing: 1", body)
        self.assertIn("coverage: 0.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])

        # Same week, training board: no training record in the
        # week, so live 0 and the in-date share is undefined.
        status, _h, body = self.c.request(
            "GET", "/training-board?asof=2027-01-11&horizon_days=30"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 0", body)
        self.assertIn("in-date share: undefined", body)

        # Same week, case board at 2027-01-11: the week's one
        # incident is live and recordable, undecided 0.
        status, _h, body = self.c.request("GET", "/case-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("recordable: 1", body)
        self.assertIn("undecided: 0", body)
        # Same week, treatment facility board at 2027-01-11:
        # the week's one case has no facility recorded, so
        # facilities 1 (not recorded), live 1, treated in ER 0,
        # ER share 0.00%.
        status, _h, body = self.c.request(
            "GET", "/treatment-facility-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("facilities: 1", body)
        self.assertIn("live cases: 1", body)
        self.assertIn("treated in ER: 0", body)
        self.assertIn("ER share: 0.00%", body)
        self.assertIn("not recorded", body)

        # Same week, incident follow-up on the week's incident:
        # one item due 2027-01-09 still open on 2027-01-11 is
        # 2 days overdue; live 1, open 1, done 0, done percent
        # 0.00%. Completing it with evidence makes done 1 and
        # 100.00%; actions stay 7.
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": "FU-1629",
                "incident_id": str(incident_id),
                "item": "Witness statements1629",
                "owner": "Week Manager1629",
                "due_date": "2027-01-09",
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/incident-followups")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live follow-ups: 1", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("2 days overdue", body)
        self.assertIn("done percent: 0.00%", body)
        fu_pk = self.sql("SELECT id FROM incident_followups")[0][0]
        self.post_ok(
            f"/incident-followups/{fu_pk}",
            {
                "form": "complete",
                "done_date": "2027-01-11",
                "done_by": "Week Manager1629",
                "evidence_note": "Statements signed1629",
            },
        )
        status, _h, body = self.c.request("GET", "/incident-followups")
        self.assertIn("done percent: 100.00%", body)
        # Follow-up board in the same week at 2027-01-11: the one
        # item was completed that day, so live 1, open 0, done 1,
        # done share 100.00%.
        status, _h, body = self.c.request("GET", "/followup-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("open: 0", body)
        self.assertIn("done: 1", body)
        self.assertIn("done share: 100.00%", body)
        # Follow-up doer board in the same week at 2027-01-11:
        # FU-1629 due 2027-01-09 was done 2027-01-11 by Week
        # Manager1629, so doers 1, live done 1, late 1, on-time
        # share 0.00%.
        status, _h, body = self.c.request("GET", "/followup-doer-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("doers: 1", body)
        self.assertIn("live done: 1", body)
        self.assertIn("late: 1", body)
        self.assertIn("on-time share: 0.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week, one visitor induction acknowledged on the
        # induction date with 30 entered validity days: live 1,
        # acknowledged 1, pending 0, expired 0, 100.00%; actions
        # stay 7.
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": "VI-1629",
                "site_id": "1",
                "visitor_name": "Week Visitor1629",
                "organisation": "Week Org1629",
                "host_name": "Week Manager1629",
                "inductor": "Week Manager1629",
                "induction_date": "2027-01-11",
                "topics": "assembly point1629, PPE",
                "escort": "escorted",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-11",
                "ack_method": "signed sheet",
                "validity_days": "30",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/visitor-inductions")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live visitor inductions: 1", body)
        self.assertIn("acknowledged: 1", body)
        self.assertIn("pending acknowledgement: 0", body)
        self.assertIn("expired: 0", body)
        self.assertIn("100.00%", body)
        # Same week on the induction board at 2027-01-11:
        # VI-1629 acknowledged, valid through 2027-02-10, so
        # live 1, pending 0, expired 0, in date 1, share
        # 100.00%; actions stay 7.
        status, _h, body = self.c.request(
            "GET", "/induction-board?asof=2027-01-11&within=7"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("pending acknowledgement: 0", body)
        self.assertIn("expired: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("in-date share: 100.00%", body)
        self.assertIn("expiring within 7 days: 0", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Inductor board in the same week at 2027-01-11:
        # Week Manager1629 gave VI-1629 that day, acknowledged,
        # valid through 2027-02-10, so inductors 1, live 1,
        # in date 1, in-date share 100.00%; actions stay 7.
        status, _h, body = self.c.request("GET", "/inductor-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("inductors: 1", body)
        self.assertIn("live inductions: 1", body)
        self.assertIn("in date: 1", body)
        self.assertIn("in-date share: 100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Organisation board in the same week at 2027-01-11:
        # Week Org1629 sent VI-1629 that day, acknowledged,
        # valid through 2027-02-10, so organisations 1, live
        # 1, in date 1, escorted 1, in-date share 100.00%;
        # actions stay 7.
        status, _h, body = self.c.request("GET", "/organisation-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("organisations: 1", body)
        self.assertIn("live inductions: 1", body)
        self.assertIn("in date: 1", body)
        self.assertIn("escorted: 1", body)
        self.assertIn("in-date share: 100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week, ladder register: L-1629 is the only ladder,
        # due 2027-01-11, so today it is inspection due, not
        # cleared and not do not use; actions stay 7.
        status, _h, body = self.c.request("GET", "/ladders")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live ladders: 1", body)
        self.assertIn("cleared: 0", body)
        self.assertIn("do not use: 0", body)
        self.assertIn("inspection due: 1", body)
        self.assertIn("cleared share: 0.00%", body)
        self.assertNotIn("H-1629", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Ladder board at 2027-01-11: L-1629 due that day, so
        # live 1, cleared 0, overdue 1, share 0.00%.
        status, _h, body = self.c.request("GET", "/ladder-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live ladders: 1", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("cleared share: 0.00%", body)
        self.assertIn("L-1629", body)
        # Same week, heat-plan check HP-1629 on 2027-01-11 day
        # shift, all four elements ready: live 1, all-ready 1,
        # gaps 0 per element, share 100.00%; actions stay 7.
        self.post_ok(
            "/heat-plan",
            {
                "check_id": "HP-1629",
                "site_id": "1",
                "check_date": "2027-01-11",
                "shift": "day1629",
                "checked_by": "Week Manager1629",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/heat-plan")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live heat-plan checks: 1", body)
        self.assertIn("all-ready: 1", body)
        self.assertIn("with gaps: 0", body)
        self.assertIn("water gaps: 0", body)
        self.assertIn("shade gaps: 0", body)
        self.assertIn("all-ready share: 100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week on the heat-plan board at 2027-01-11:
        # HP-1629 is the one live check, all-ready, share
        # 100.00%, no gaps; actions stay 7.
        status, _h, body = self.c.request("GET", "/heat-plan-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("all-ready: 1", body)
        self.assertIn("with gaps: 0", body)
        self.assertIn("all-ready share: 100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Heat-plan checker board at 2027-01-11: Week
        # Manager1629 checked HP-1629 all-ready that day.
        status, _h, body = self.c.request(
            "GET", "/heat-plan-checker-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("checkers: 1", body)
        self.assertIn("live checks: 1", body)
        self.assertIn("all-ready share: 100.00%", body)
        # Same week on the hours board at 2027-01-11: the
        # corrected 40h in 3 complete entries for 1 worker,
        # share 100.00%; actions stay 7.
        status, _h, body = self.c.request("GET", "/hours-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("complete entries: 3", body)
        self.assertIn("total hours: 40", body)
        self.assertIn("workers: 1", body)
        self.assertIn("100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week, confined-space entry board: CE-1629 was
        # closed on 2027-01-08, so as of week today 2027-01-11
        # nobody is inside, none is open past its permit end,
        # one is closed; actions stay 7.
        status, _h, body = self.c.request("GET", "/confined-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("People inside now: 0", body)
        self.assertIn("open past permit end: 0", body)
        self.assertIn("closed: 1", body)
        self.assertIn("CE-1629", body)
        # Same week, attendant board at 2027-01-11: Nadia1629
        # attended CE-1629, closed 2027-01-08, so attendants 1,
        # live 1, closed 1, closed share 100.00%.
        status, _h, body = self.c.request("GET", "/attendant-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("attendants: 1", body)
        self.assertIn("live entries: 1", body)
        self.assertIn("closed share: 100.00%", body)
        self.assertIn("Nadia1629", body)
        # Same week, entry supervisor board at 2027-01-11:
        # Dina1629 supervised CE-1629, closed 2027-01-08, so
        # entry supervisors 1, live 1, closed 1, share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/entry-supervisor-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("entry supervisors: 1", body)
        self.assertIn("live entries: 1", body)
        self.assertIn("closed share: 100.00%", body)
        self.assertIn("Dina1629", body)
        # Same week, exit recorder board at 2027-01-11:
        # Nadia1629 recorded CE-1629 exit 2027-01-08, permit
        # ended 2027-01-08, so recorders 1, live exits 1,
        # within window 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/exit-recorder-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("exit recorders: 1", body)
        self.assertIn("live exits: 1", body)
        self.assertIn("within window: 1", body)
        self.assertIn("within-window share: 100.00%", body)
        self.assertIn("Nadia1629", body)
        # Same week, fall protection board: FB-1629 opened
        # 2027-01-04 on the manager's 7-day interval, ready
        # check 2027-01-08, so next due 2027-01-15 and today
        # (2027-01-11) it is ready: live 1, ready 1, share
        # 100.00%; actions stay 7.
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FB-1629",
                "site_id": "1",
                "location": "Week roof edge1629",
                "protection_system": "guardrail system",
                "competent_person": "Week Competent1629",
                "check_interval_days": "7",
                "opened_date": "2027-01-04",
                "notes": "",
            },
        )
        fall_pk = self.sql("SELECT id FROM fall_areas")[0][0]
        self.post_ok(
            f"/fall-board/{fall_pk}/check",
            {
                "check_id": "FC-1629",
                "checked_date": "2027-01-08",
                "checked_by": "Week Competent1629",
                "result": "ready",
                "findings": "",
            },
        )
        status, _h, body = self.c.request("GET", "/fall-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live fall-protection areas: 1", body)
        self.assertIn("ready: 1", body)
        self.assertIn("not ready: 0", body)
        self.assertIn("ready share: 100.00%", body)
        self.assertIn("2027-01-15", body)
        # Fall checker board at 2027-01-11: Week Competent1629
        # checked FB-1629 ready on 2027-01-08.
        status, _h, body = self.c.request("GET", "/fall-checker-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("checkers: 1", body)
        self.assertIn("live checks: 1", body)
        self.assertIn("ready share: 100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])

        # Same week, electrical board: EB-1629 panel interval 30
        # days in service 2027-01-01, pass 2027-01-10, so next
        # due 2027-02-09 and today it is current; live 1,
        # current 1, share 100.00%; actions stay 7.
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": "EB-1629",
                "site_id": "1",
                "kind": "distribution_panel",
                "location": "Week riser1629",
                "interval_days": "30",
                "interval_basis": "week electrical plan1629",
                "decided_by": "Week Manager1629",
                "in_service_date": "2027-01-01",
                "notes": "",
            },
        )
        self.post_ok(
            "/electrical-board/1",
            {
                "form": "inspect",
                "inspection_id": "EI-1629",
                "inspected_date": "2027-01-10",
                "inspector": "Week Electrician1629",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/electrical-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live electrical installations: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("due today: 0", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("failed do-not-use: 0", body)
        self.assertIn("never inspected: 0", body)
        self.assertIn("current share: 100.00%", body)
        self.assertIn("2027-02-09", body)
        # Electrical inspector board at 2027-01-11: Week
        # Electrician1629 passed EB-1629 on 2027-01-10.
        status, _h, body = self.c.request(
            "GET", "/electrical-inspector-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("inspectors: 1", body)
        self.assertIn("live inspections: 1", body)
        self.assertIn("pass share: 100.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])

        # Same week, gate log board for 2027-01-08: C-1629 in
        # 09:00 and out 15:30 that day, so entries 1,
        # departures 1, carried in 0, present 1, still on site
        # at end of day 0, share 0.00%; actions stay 7.
        status, _h, body = self.c.request("GET", "/gate-board?asof=2027-01-08")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("entries: 1", body)
        self.assertIn("departures: 1", body)
        self.assertIn("carried in: 0", body)
        self.assertIn("present that day: 1", body)
        self.assertIn("still on site at end of day: 0", body)
        self.assertIn("still-on-site share: 0.00%", body)

        # Same week, tool board: TB-1629 angle grinder interval
        # 30 days in service 2027-01-01, pass 2027-01-10 guard
        # present, so next due 2027-02-09 and today it is
        # current; live 1, current 1, share 100.00%; actions
        # stay 7.
        self.post_ok(
            "/tool-board",
            {
                "tool_id": "TB-1629",
                "site_id": "1",
                "kind": "power",
                "name": "angle grinder1629",
                "serial": "SN-1629",
                "location": "Week tool store1629",
                "interval_days": "30",
                "interval_basis": "week tool plan1629",
                "decided_by": "Week Manager1629",
                "in_service_date": "2027-01-01",
                "notes": "",
            },
        )
        self.post_ok(
            "/tool-board/1",
            {
                "form": "inspect",
                "inspection_id": "TI-1629",
                "inspected_date": "2027-01-10",
                "inspector": "Week Inspector1629",
                "result": "pass",
                "guard_state": "present",
                "defect": "",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/tool-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live tools: 1", body)
        self.assertIn("current: 1", body)
        self.assertIn("due today: 0", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("failed do-not-use: 0", body)
        self.assertIn("never inspected: 0", body)
        self.assertIn("current share: 100.00%", body)
        self.assertIn("2027-02-09", body)
        # Same week on the worker board at 2027-01-11: the
        # week's only roster worker W1629 hired 2027-01-04,
        # employee, no company: dated 1, with company 0,
        # share 0.00%, latest hire 2027-01-04.
        status, _h, body = self.c.request("GET", "/worker-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("dated: 1", body)
        self.assertIn("with company: 0", body)
        self.assertIn("company share: 0.00%", body)
        self.assertIn("2027-01-04", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])

        # Same week on the site board at 2027-01-11: the week's
        # only site opened 2027-01-04 with every identity field
        # entered, so operating 1, complete 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/site-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("sites: 1", body)
        self.assertIn("operating: 1", body)
        self.assertIn("complete identity: 1", body)
        self.assertIn("complete share: 100.00%", body)

        # Same week on the manager board at 2027-01-11: Dina1629
        # took over 2027-01-04 and no handover followed, so
        # tenures 1, started 1, handovers 0, in post Dina1629,
        # 7 days in post, completed 0, coverage 100.00%.
        status, _h, body = self.c.request("GET", "/manager-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("tenures: 1", body)
        self.assertIn("started by then: 1", body)
        self.assertIn("handovers by then: 0", body)
        self.assertIn("in post: Dina1629", body)
        self.assertIn("days in post: 7", body)
        self.assertIn("completed: 0", body)
        self.assertIn("coverage: 100.00%", body)

        # Same week, inspection board: one done round on
        # 2027-01-09, so at 2027-01-11 live 1, done 1, share
        # 100.00%, open observations 0; actions stay 7.
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-09",
                "inspector": "Week Inspector1629",
                "area": "Week area1629",
                "status": "done",
                "notes": "",
            },
        )
        status, _h, body = self.c.request("GET", "/inspection-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("live: 1", body)
        self.assertIn("done: 1", body)
        self.assertIn("done share: 100.00%", body)
        self.assertIn("open observations: 0", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])

        # Same week, submitter board: the week round submitted
        # by Week Submitter1629 on 2027-01-11 (today), so at
        # 2027-01-11 submitters 1, live 1, awaiting 1,
        # returned 0, returned share 0.00%.
        week_round = self.sql("SELECT id FROM inspections")[0][0]
        self.post_ok(
            f"/inspections/{week_round}/submit",
            {"submitted_by": "Week Submitter1629"},
        )
        status, _h, body = self.c.request("GET", "/submitter-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("submitters: 1", body)
        self.assertIn("Week Submitter1629", body)
        self.assertIn("live submissions: 1", body)
        self.assertIn("awaiting review: 1", body)
        self.assertIn("returned share: 0.00%", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])

        # Same week, returner board: the week round was
        # submitted, not returned, so at 2027-01-11 returners
        # 0, live returns 0, still-returned share undefined.
        status, _h, body = self.c.request("GET", "/returner-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("returners: 0", body)
        self.assertIn("live returns: 0", body)
        self.assertIn("still-returned share: undefined", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])

        # Same week, year board for 2027: the one site has no
        # 2027 summary yet, so present 0, certified 0, draft 0,
        # missing 1, certified share 0.00%; actions stay 7.
        status, _h, body = self.c.request("GET", "/year-board?year=2027")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("summaries present: 0", body)
        self.assertIn("certified: 0", body)
        self.assertIn("draft: 0", body)
        self.assertIn("missing: 1", body)
        self.assertIn("certified share: 0.00%", body)
        # Same week, certifier board: no summary is certified in
        # the week, so certifiers 0, live certifications 0, and
        # the share is undefined.
        status, _h, body = self.c.request("GET", "/certifier-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("certifiers: 0", body)
        self.assertIn("live certifications: 0", body)
        self.assertIn("undefined", body)
        # Same week, company board: a company created in the week
        # reads active at 2027-01-11 with no workers yet.
        self.post_ok(
            "/companies",
            {
                "name": "Week BoardCo1629",
                "kind": "own",
                "contact": "Week contact1629",
                "scope": "site work",
            },
        )
        status, _h, body = self.c.request("GET", "/company-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Week BoardCo1629", body)
        self.assertIn("active", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(7,)])
        # Same week, import board at 2027-01-11: roster batch
        # standing (1 row), hours wrong batch reversed and the
        # corrected hours batch standing (3 rows): kinds 2,
        # applied 3, standing 2, reversed 1, standing rows 4,
        # standing share 66.67%.
        status, _h, body = self.c.request("GET", "/import-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("kinds: 2", body)
        self.assertIn("applied: 3", body)
        self.assertIn("standing: 2", body)
        self.assertIn("reversed: 1", body)
        self.assertIn("standing rows: 4", body)
        self.assertIn("standing share: 66.67%", body)

        # Same week, issued-reports board: January monthly issued
        # 2027-01-11 and standing, so at 2027-01-11 kinds 4,
        # issued 1, standing 1, standing share 100.00%.
        status, _h, body = self.c.request("GET", "/issued-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("kinds: 4", body)
        self.assertIn("issued: 1", body)
        self.assertIn("standing: 1", body)
        self.assertIn("standing share: 100.00%", body)

        # Same week, issuer board: Dina1629 issued the January
        # monthly on 2027-01-11 and it stands, so issuers 1,
        # issued 1, standing 1, standing share 100.00%.
        status, _h, body = self.c.request("GET", "/issuer-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("issuers: 1", body)
        self.assertIn("Dina1629", body)
        self.assertIn("issued: 1", body)
        self.assertIn("standing: 1", body)
        self.assertIn("standing share: 100.00%", body)

        # Same week, corrections board at 2027-01-11: every
        # correction the week recorded by then is counted, so
        # the board total equals the audit rows dated by then.
        counted = self.sql(
            "SELECT COUNT(*) FROM audit_log WHERE event_date<>'' "
            "AND event_date<='2027-01-11'"
        )[0][0]
        status, _h, body = self.c.request("GET", "/corrections-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Corrections board", body)
        self.assertIn(f"corrections: {counted}", body)
        # Same week, pending-import board: the week's roster and
        # hours files imported clean, so no upload is waiting at
        # 2027-01-11: kinds 2, uploads 0, held 0, settled 0, held
        # share undefined.
        status, _h, body = self.c.request("GET", "/pending-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("kinds: 2", body)
        self.assertIn("uploads: 0", body)
        self.assertIn("held: 0", body)
        self.assertIn("settled: 0", body)
        self.assertIn("held share: undefined", body)
        # Same week, evidence board: one site, its one closed
        # action was closed with a note and no evidence file,
        # so at 2027-01-11 closed actions 1, with evidence
        # file 0, evidence share 0.00%.
        status, _h, body = self.c.request("GET", "/evidence-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("sites: 1", body)
        self.assertIn("closed actions: 1", body)
        self.assertIn("with evidence file: 0", body)
        self.assertIn("evidence share: 0.00%", body)
        # Same week, committee decisions board: the week's one
        # decision (owner Nadia1629, due 2027-01-12) was
        # converted and is open at 2027-01-11, not overdue,
        # closed share 0.00%.
        status, _h, body = self.c.request(
            "GET", "/committee-decisions-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("owners: 1", body)
        self.assertIn("decisions: 1", body)
        self.assertIn("converted: 1", body)
        self.assertIn("open: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("closed share: 0.00%", body)
        self.assertIn("Nadia1629", body)
        # Same week, ITA board for 2027: the one site has no
        # 2027 summary yet, so ready 0, not ready 1, ready
        # share 0.00%, summaries present 0.
        status, _h, body = self.c.request("GET", "/ita-board?year=2027")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("ITA board", body)
        self.assertIn("ready: 0", body)
        self.assertIn("not ready: 1", body)
        self.assertIn("ready share: 0.00%", body)
        self.assertIn("summaries present: 0", body)
        # Same week, owner board at 2027-01-11: every owner the
        # week recorded by then is listed, so the board owner
        # count equals the distinct owners created by then.
        owners = self.sql(
            "SELECT COUNT(DISTINCT owner) FROM actions WHERE created_date<='2027-01-11'"
        )[0][0]
        status, _h, body = self.c.request("GET", "/owner-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Owner board", body)
        self.assertIn(f"owners: {owners}", body)
        # Same week, verifier board at 2027-01-11: Vera1629
        # verified Guard1629 closed that day, due 2027-01-15,
        # on time; verifier count equals the distinct recorded
        # verifiers of standing closures by then.
        verifiers = self.sql(
            "SELECT COUNT(DISTINCT verified_by) FROM actions "
            "WHERE verified_by!='' AND closed_date!='' "
            "AND closed_date<='2027-01-11' AND status='closed'"
        )[0][0]
        status, _h, body = self.c.request("GET", "/verifier-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Verifier board", body)
        self.assertIn(f"verifiers: {verifiers}", body)
        self.assertIn("Vera1629", body)
        self.assertIn("Guard1629", body)

        # Same week, readings board: CE-1629 recorded one oxygen
        # reading 20.9 at_least 19.5 % on 2027-01-08, margin 1.4,
        # so at 2027-01-11 substances 1, readings 1, entries
        # covered 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/readings-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("substances: 1", body)
        self.assertIn("readings: 1", body)
        self.assertIn("entries covered: 1", body)
        self.assertIn("100.00%", body)
        self.assertIn("smallest margin 1.4", body)

        # Same week, air tester board: Eve1629 tested the
        # week's one oxygen reading, so at 2027-01-11 air
        # testers 1, live readings 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/air-tester-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("air testers: 1", body)
        self.assertIn("live readings: 1", body)
        self.assertIn("Eve1629", body)
        self.assertIn("100.00%", body)

        # Same week, JHA history board: JHA-1629 created
        # 2027-01-04, two steps added (dated today 2027-01-11),
        # reviewed 2027-01-06, signed 2027-01-07, so at
        # 2027-01-11 event types 4, events 5, analyses
        # touched 1, step added share 40.00%.
        status, _h, body = self.c.request("GET", "/jha-history-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("event types: 4", body)
        self.assertIn("events: 5", body)
        self.assertIn("analyses touched: 1", body)
        self.assertIn("40.00%", body)

        # Same week, action history board: the week assigned,
        # closed and withdrew corrective actions, so at
        # 2027-01-11 those event types read recorded with a
        # share, never undefined.
        status, _h, body = self.c.request(
            "GET", "/action-history-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Action history board", body)
        self.assertIn("assigned", body)
        self.assertIn("closed", body)
        self.assertIn("withdrawn", body)
        self.assertIn("actions touched:", body)

        # Same week, permit events board: HW-1629 and CS-1629
        # are both still open, nobody closed or cancelled a
        # permit in the week, so at 2027-01-11 event types 0,
        # events 0, permits touched 0, share undefined.
        status, _h, body = self.c.request("GET", "/permit-events-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Permit events board", body)
        self.assertIn("event types: 0", body)
        self.assertIn("events: 0", body)
        self.assertIn("permits touched: 0", body)

        # Same week, decision board at 2027-01-11: the week's
        # round was not returned and reworked, so no spawned
        # action decision had been decided by then and the keep
        # share is undefined, never a made-up zero.
        status, _h, body = self.c.request("GET", "/decision-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Decision board", body)
        self.assertIn("decisions: 0", body)
        self.assertIn("keep share: undefined", body)
        # Same week, matrix board at 2027-01-11: the week's one
        # live topic and one worker with no record, so topics 1,
        # cells 1, current 0, expired 0, missing 1, coverage
        # 0.00%.
        status, _h, body = self.c.request("GET", "/matrix-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("topics: 1", body)
        self.assertIn("cells: 1", body)
        self.assertIn("current: 0", body)
        self.assertIn("expired: 0", body)
        self.assertIn("missing: 1", body)
        self.assertIn("coverage: 0.00%", body)
        # Same week, custody board at 2027-01-11: the harness
        # was assigned to W1629 and returned on 2027-01-05 and
        # the ladder assignment was refused, so started 1,
        # held 0, returned 1, returned share 100.00%.
        status, _h, body = self.c.request("GET", "/custody-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Custody board", body)
        self.assertIn("started: 1", body)
        self.assertIn("held: 0", body)
        self.assertIn("returned: 1", body)
        self.assertIn("returned share: 100.00%", body)
        # Same week, severity board at 2027-01-11: the week
        # recorded no observation, so labels 0, live 0, closed
        # share undefined.
        status, _h, body = self.c.request("GET", "/severity-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Severity board", body)
        self.assertIn("labels: 0", body)
        self.assertIn("live: 0", body)
        self.assertIn("closed share: undefined", body)
        # Same week, exposure history board at 2027-01-11: the
        # week's silica sample was converted once, so types 4,
        # events 1, samples touched 1, converted share 100.00%.
        status, _h, body = self.c.request(
            "GET", "/exposure-history-board?asof=2027-01-11"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Exposure history board", body)
        self.assertIn("types: 4", body)
        self.assertIn("events: 1", body)
        self.assertIn("samples touched: 1", body)
        self.assertIn("100.00%", body)
        # Same week, priority board at 2027-01-11: the week walk
        # recorded "this week1629" open due 2027-01-14 and
        # "today1629" closed 2027-01-08, so priorities 2, live
        # 2, open 1, closed 1, overdue 0, share 50.00%.
        status, _h, body = self.c.request("GET", "/priority-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Priority board", body)
        self.assertIn("priorities: 2", body)
        self.assertIn("live: 2", body)
        self.assertIn("open: 1", body)
        self.assertIn("closed share: 50.00%", body)
        # Same week, attendee board at 2027-01-11: the week's
        # committee listed W1629 and Nadia1629 present and
        # Vera1629 absent, so attendees 3, listed 3, present 2,
        # absent 1, attendance 66.67%.
        status, _h, body = self.c.request("GET", "/attendee-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Attendee board", body)
        self.assertIn("attendees: 3", body)
        self.assertIn("listed: 3", body)
        self.assertIn("present: 2", body)
        self.assertIn("absent: 1", body)
        self.assertIn("attendance: 66.67%", body)
        # Same week, chair board at 2027-01-11: Dina1629
        # chaired SC-1629 (2027-01-07) with W1629 and
        # Nadia1629 present and Vera1629 absent, and its one
        # decision was converted and open due 2027-01-12, so
        # chairs 1, live 1, listed 3, present 2, absent 1,
        # attendance 66.67%, decisions 1, converted 1,
        # open 1, overdue 0.
        status, _h, body = self.c.request("GET", "/chair-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Chair board", body)
        self.assertIn("chairs: 1", body)
        self.assertIn("live meetings: 1", body)
        self.assertIn("listed: 3", body)
        self.assertIn("present: 2", body)
        self.assertIn("absent: 1", body)
        self.assertIn("attendance: 66.67%", body)
        self.assertIn("decisions: 1", body)
        self.assertIn("converted: 1", body)
        self.assertIn("open: 1", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("SC-1629", body)
        # Same week, inspector board at 2027-01-11: Dina1629
        # inspected the harness (2027-01-05) and the ladder
        # (2027-01-04), both pass, so inspectors 1, live 2,
        # pass 2, fail 0, pass share 100.00%, latest H-1629.
        status, _h, body = self.c.request("GET", "/inspector-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Inspector board", body)
        self.assertIn("inspectors: 1", body)
        self.assertIn("live inspections: 2", body)
        self.assertIn("pass: 2", body)
        self.assertIn("fail: 0", body)
        self.assertIn("pass share: 100.00%", body)
        self.assertIn("H-1629", body)
        # Same week, observer board at 2027-01-11: the week
        # recorded no observation, so observers 0, live 0,
        # closed share undefined.
        status, _h, body = self.c.request("GET", "/observer-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Observer board", body)
        self.assertIn("observers: 0", body)
        self.assertIn("live: 0", body)
        self.assertIn("closed share: undefined", body)
        # Same week, location board at 2027-01-11: the week
        # recorded no observation, so locations 0, live 0,
        # closed share undefined.
        status, _h, body = self.c.request("GET", "/location-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Location board", body)
        self.assertIn("locations: 0", body)
        self.assertIn("live: 0", body)
        self.assertIn("closed share: undefined", body)
        # Same week, trainer board at 2027-01-11: the week
        # recorded no training record, so trainers 0, live 0,
        # in-date share undefined.
        status, _h, body = self.c.request(
            "GET", "/trainer-board?asof=2027-01-11&horizon_days=30"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Trainer board", body)
        self.assertIn("trainers: 0", body)
        self.assertIn("live: 0", body)
        self.assertIn("in-date share: undefined", body)
        # Same week, preparer board at 2027-01-11: Dina1629
        # prepared JHA-1629 (signed, due 2027-04-04, 2 steps),
        # so preparers 1, live 1, signed 1, overdue review 0,
        # signed share 100.00%.
        status, _h, body = self.c.request("GET", "/preparer-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Preparer board", body)
        self.assertIn("preparers: 1", body)
        self.assertIn("live: 1", body)
        self.assertIn("signed: 1", body)
        self.assertIn("overdue review: 0", body)
        self.assertIn("signed share: 100.00%", body)
        self.assertIn("Dina1629", body)


if __name__ == "__main__":
    unittest.main()
