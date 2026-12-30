"""Part 5 of 7 of the week1629 full-week scenario.

Move-only split of the former single tests/test_week1629.py:
the hand calculation stays in that module, and Week1629Tests
runs the parts in order on one database, as the single test
method did before the split.
"""


class Week1629Part5Stage:
    def run_week1629_part5(self, incident_id):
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
