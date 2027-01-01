"""Part 1 of 7 of the week1629 full-week scenario.

Move-only split of the former single tests/test_week1629.py:
the hand calculation stays in that module, and Week1629Tests
runs the parts in order on one database, as the single test
method did before the split.
"""

from datetime import date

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


class Week1629Part1Stage:
    def run_week1629_part1(self):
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
        # Reporter board: the week's near miss was not named and
        # converted, the hazard is Week Worker1629's and open;
        # live 2, converted share 50.00%. Read at the app day
        # 2027-04-15, since d5b245b2 counts a conversion from its
        # own day and the conversion is recorded today.
        status, _h, body = self.c.request("GET", "/reporter-board?asof=2027-04-15")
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

        # Issue January once it has ended (the issued report is a calendar month; the
        # week is its only data, so the snapshot carries the same
        # account: 40h, 1 case, 5000.00).
        self.today = date(2027, 2, 1)
        self.post_ok(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        self.today = date(2027, 1, 11)
        status, _h, body = self.c.request("GET", "/reports/issued/1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("5000.00", body)
        self.assertNotIn("4545.45", body)
        return incident_id
