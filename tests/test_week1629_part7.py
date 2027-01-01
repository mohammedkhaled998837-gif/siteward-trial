"""Part 7 of 7 of the week1629 full-week scenario.

Move-only split of the former single tests/test_week1629.py:
the hand calculation stays in that module, and Week1629Tests
runs the parts in order on one database, as the single test
method did before the split.
"""


class Week1629Part7Stage:
    def run_week1629_part7(self):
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

        # Issued-reports board: January monthly issued 2027-02-01,
        # once January had ended, so at 2027-01-11 kinds 4,
        # issued 0, issued after as-of 1, share undefined; at
        # 2027-02-01 issued 1, standing 1, share 100.00%.
        status, _h, body = self.c.request("GET", "/issued-board?asof=2027-01-11")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("kinds: 4", body)
        self.assertIn("issued: 0", body)
        self.assertIn("issued after as-of: 1", body)
        self.assertIn("standing share: undefined", body)
        status, _h, body = self.c.request("GET", "/issued-board?asof=2027-02-01")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("issued: 1", body)
        self.assertIn("standing: 1", body)
        self.assertIn("standing share: 100.00%", body)

        # Issuer board: Dina1629 issued the January monthly on
        # 2027-02-01 and it stands, so at 2027-02-01 issuers 1,
        # issued 1, standing 1, standing share 100.00%.
        status, _h, body = self.c.request("GET", "/issuer-board?asof=2027-02-01")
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
