"""Part 6 of 7 of the week1629 full-week scenario.

Move-only split of the former single tests/test_week1629.py:
the hand calculation stays in that module, and Week1629Tests
runs the parts in order on one database, as the single test
method did before the split.
"""


class Week1629Part6Stage:
    def run_week1629_part6(self):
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
        # days in service 2027-01-04 (site opened), pass 2027-01-10, so next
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
                "in_service_date": "2027-01-04",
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
        # 30 days in service 2027-01-04 (site opened), pass 2027-01-10 guard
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
                "in_service_date": "2027-01-04",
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
