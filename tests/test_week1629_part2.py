"""Part 2 of 7 of the week1629 full-week scenario.

Move-only split of the former single tests/test_week1629.py:
the hand calculation stays in that module, and Week1629Tests
runs the parts in order on one database, as the single test
method did before the split.
"""


class Week1629Part2Stage:
    def run_week1629_part2(self, incident_id):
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
