"""Part 3 of 7 of the week1629 full-week scenario.

Move-only split of the former single tests/test_week1629.py:
the hand calculation stays in that module, and Week1629Tests
runs the parts in order on one database, as the single test
method did before the split.
"""


class Week1629Part3Stage:
    def run_week1629_part3(self, incident_id):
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
