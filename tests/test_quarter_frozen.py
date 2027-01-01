"""Frozen round/issued tests, split from test_quarter_review_fixes (move-only)."""

import calendar
import hashlib
import json
import re
import sqlite3

from tests.test_quarter_month import QuarterBase, without_tokens


class RoundImmutabilityTests(QuarterBase):
    def _round_v2(self):
        self.make_site("Riverside Tower")
        riv = self.site_id("Riverside Tower")
        _s, headers, _b = self.c.post(
            "/inspections",
            {
                "site_id": str(riv),
                "inspection_date": "2027-02-05",
                "inspector": "Sara",
                "area": "Slab",
                "status": "done",
            },
        )
        insp = int(headers["Location"].rsplit("/", 1)[1])
        self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2027-02-05",
                "observer": "Sara",
                "location": "C4",
                "description": "Guardrail missing",
            },
        )
        self.c.post(
            "/actions/new?observation_id=1",
            {
                "title": "Replace guardrail",
                "site_id": str(riv),
                "owner": "Omar",
                "due_date": "2027-02-12",
                "observation_id": "1",
            },
        )
        self.c.post(f"/inspections/{insp}/submit", {"submitted_by": "Sara"})
        return insp

    def test_b2_submitted_and_superseded_versions_read_only(self):
        insp = self._round_v2()
        # Submitted version is already preserved.
        _s, _h, body = self.c.post(
            "/observations/1/edit",
            {"description": "Rewritten", "observed_date": "2027-02-05"},
        )
        self.assertIn("Nothing was saved", body)
        self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Too vague", "returned_by": "Layla"},
        )
        # Recall needs a reason (minor).
        _s, _h, body = self.c.post(f"/inspections/{insp}/recall-return", {"reason": ""})
        self.assertIn("reason", body.lower())
        self.assertEqual(
            self.sql("SELECT review_status FROM inspections WHERE id=?", (insp,)),
            [("returned",)],
        )
        self.c.post(
            "/observations/1/edit",
            {"description": "Guardrail missing at C4", "observed_date": "2027-02-06"},
        )
        _s, headers, _b = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara"}
        )
        v2 = int(headers["Location"].rsplit("/", 1)[1])
        for path, fields in (
            (
                "/observations/1/edit",
                {"description": "Lied", "observed_date": "2027-02-07"},
            ),
            ("/observations/1/withdraw", {"reason": "x"}),
            ("/observations/1/close", {"closure_note": "x"}),
            (
                f"/inspections/{insp}/edit",
                {
                    "site_id": "1",
                    "inspection_date": "2027-02-09",
                    "inspector": "Eve",
                    "status": "done",
                },
            ),
            (f"/inspections/{insp}/withdraw", {"reason": "x"}),
        ):
            _s, _h, body = self.c.post(path, fields)
            self.assertIn("Nothing was saved", body, path)
        _s, _h, body = self.c.post(
            f"/inspections/{insp}",
            {
                "form": "observation",
                "observed_date": "2027-02-07",
                "description": "Added later",
            },
        )
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT description FROM observations WHERE id=1"),
            [("Guardrail missing",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM observations WHERE inspection_id=?", (insp,)
            ),
            [(1,)],
        )
        _s, _h, body = self.c.request("GET", f"/inspections/{insp}")
        self.assertNotIn("Correct / withdraw observation", body)
        self.assertNotIn("Add observation", body)
        return v2

    def test_b2_spawned_decision_once_and_terminal_consistent(self):
        insp = self._round_v2()
        self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Too vague", "returned_by": "Layla"},
        )
        _s, headers, _b = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara"}
        )
        v2 = int(headers["Location"].rsplit("/", 1)[1])
        self.c.post(
            f"/inspections/{v2}/spawned-actions",
            {"action_choice_1": "withdraw", "action_reason_1": "No longer needed"},
        )
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=1"), [("withdrawn",)]
        )
        # Second decision without correction reason: refused, consistent.
        _s, _h, body = self.c.post(
            f"/inspections/{v2}/spawned-actions", {"action_choice_1": "keep"}
        )
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=1"), [("withdrawn",)]
        )
        _s, _h, body = self.c.post(
            f"/inspections/{v2}/spawned-actions",
            {
                "action_choice_1": "amend",
                "action_title_1": "Sneaky",
                "action_owner_1": "Eve",
                "action_due_1": "2027-03-01",
            },
        )
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT title FROM actions WHERE id=1"), [("Replace guardrail",)]
        )
        # Explicit correction: keep restores, old -> new recorded.
        self.c.post(
            f"/inspections/{v2}/spawned-actions",
            {
                "action_choice_1": "keep",
                "action_correction_reason_1": "Withdrawn in error",
            },
        )
        self.assertEqual(self.sql("SELECT status FROM actions WHERE id=1"), [("open",)])
        _s, _h, body = self.c.request("GET", "/actions/1")
        self.assertIn("withdraw", body.lower())
        self.assertIn("keep", body.lower())
        self.assertIn("Withdrawn in error", body)


class IssuedFrozenTests(QuarterBase):
    def _january_death(self):
        for name in ("Riverside Tower", "North Depot", "Quarry Ridge"):
            self.make_site(name)
        self.import_fixture("roster", "roster-january.csv")
        self.import_fixture("hours", "hours-january.csv")
        self.case(
            "Riverside Tower",
            "R002",
            "2027-01-08",
            "Fatal fall",
            death="1",
            date_of_death="2027-01-08",
        )

    def test_b3_issued_fully_frozen_hash_and_both_trir(self):
        self._january_death()
        _s, headers, _b = self.issue_month("2027-01-01", "2027-01-31")
        report_id = int(headers["Location"].rsplit("/", 1)[1])
        _s, _h, before = self.c.request("GET", f"/reports/issued/{report_id}")
        payload, payload_hash = self.sql(
            "SELECT payload, payload_hash FROM issued_reports WHERE id=?", (report_id,)
        )[0]
        self.assertEqual(payload_hash, hashlib.sha256(payload.encode()).hexdigest())
        self.assertIn(payload_hash, before)
        data = json.loads(payload)
        self.assertIn("trir_count", data["sites"][0])
        self.assertEqual(
            data["sites"][0]["trir_label"], "H + I + J (forms-package worksheet)"
        )
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Quarter Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "GHIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        _s, _h, after = self.c.request("GET", f"/reports/issued/{report_id}")
        # The frozen document is the payload and its figures. The
        # withdraw form on the page carries a fresh one-time submit
        # token on every rendering (resubmitting a page is refused
        # instead of recording twice), so that token alone differs
        # between two GETs and is normalized out of the comparison.
        token = r'(name="submit_token" value=")[0-9a-f]{32}(")'
        self.assertRegex(before, token)
        self.assertRegex(after, token)
        self.assertEqual(
            re.sub(token, r"\g<1>TOKEN\g<2>", before),
            re.sub(token, r"\g<1>TOKEN\g<2>", after),
        )
        self.assertEqual(
            self.sql(
                "SELECT payload, payload_hash FROM issued_reports WHERE id=?",
                (report_id,),
            ),
            [(payload, payload_hash)],
        )

    def test_b3_withdraw_reissue_version_identity(self):
        self._january_death()
        _s, headers, _b = self.issue_month("2027-01-01", "2027-01-31")
        rid = int(headers["Location"].rsplit("/", 1)[1])
        self.c.post(f"/reports/issued/{rid}/withdraw", {"reason": "Wrong hours"})
        _s, _h, body = self.c.post(
            f"/reports/issued/{rid}/withdraw", {"reason": "Second reason"}
        )
        self.assertIn("Wrong hours", body)
        self.assertEqual(
            self.sql("SELECT withdraw_reason FROM issued_reports WHERE id=?", (rid,)),
            [("Wrong hours",)],
        )
        audits_before = self.sql(
            "SELECT COUNT(*) FROM audit_log WHERE entity='issued report'"
        )[0][0]
        status, _h, _b = self.c.post(
            "/reports/issued/9999/withdraw", {"reason": "Ghost"}
        )
        self.assertTrue(status.startswith("404"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM audit_log WHERE entity='issued report'")[0][
                0
            ],
            audits_before,
        )
        # Reissue after withdraw needs reason, becomes version 2.
        _s, _h, body = self.issue_month("2027-01-01", "2027-01-31")
        self.assertIn("reason", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM issued_reports"), [(1,)])
        _s, headers, _b = self.c.post(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": "Corrected hours"},
        )
        rid2 = int(headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(
            self.sql(
                "SELECT version, supersedes_id FROM issued_reports WHERE id=?", (rid2,)
            ),
            [(2, rid)],
        )

    def test_minor_quarter_issue_missing_and_arbitrary_month_refused(self):
        self._january_death()
        _s, _h, body = self.c.post(
            "/reports/quarter/issue", {"year": "2027", "quarter": "1", "reason": ""}
        )
        self.assertIn("No issued monthly", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM issued_reports"), [(0,)])
        _s, _h, body = self.c.post(
            "/reports/issue", {"start": "2027-01-15", "end": "2027-02-14", "reason": ""}
        )
        self.assertIn("calendar month", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM issued_reports"), [(0,)])

    def test_minor_both_trir_when_unchosen_and_per_site_recon(self):
        self.january()
        self.case(
            "Riverside Tower",
            "R003",
            "2027-01-20",
            "Fatal fall",
            death="1",
            date_of_death="2027-01-20",
        )
        # Unchoose numerator (settings form, manager unchanged).
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Quarter Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        _s, _h, body = self.c.request("GET", "/reports/quarter?year=2027&quarter=1")
        self.assertIn("H + I + J", body)
        self.assertIn("G + H + I + J", body)
        self.assertNotIn("not chosen — see Settings", body)
        self.assertNotIn('computed "', body)


class SiteReconciliationTests(QuarterBase):
    def test_same_number_moves_and_hours_in_live_and_frozen_reports(self):
        for name in ("Alpha", "Beta"):
            self.make_site(name, opened_date="2026-01-01")
        alpha, beta = self.site_id("Alpha"), self.site_id("Beta")
        conn = sqlite3.connect(self.db)
        for site, description, employee, hours in (
            (alpha, "Cut", "W1", 100),
            (beta, "Sprain", "W2", 200),
        ):
            conn.execute(
                "INSERT INTO incidents(site_id,case_number,employee_name,"
                "incident_date,description,recordable,outcome) "
                "VALUES(?,'2026-01',?,'2026-01-10',?,1,'J')",
                (site, employee, description),
            )
            conn.execute(
                "INSERT INTO hours_entries(site_id,employee_id,period_start,"
                "period_end,hours) VALUES(?,?,'2026-01-01','2026-01-31',?)",
                (site, employee, hours),
            )
        conn.execute(
            "INSERT INTO incidents(site_id,case_number,employee_name,"
            "incident_date,description,recordable,outcome) "
            "VALUES(?,'2026-02','W3','2026-01-12','Moved',1,'J')",
            (alpha,),
        )
        conn.commit()
        conn.close()
        for month in range(1, 13):
            prefix = f"2026-{month:02d}"
            end = calendar.monthrange(2026, month)[1]
            self.assertEqual(
                self.issue_month(prefix + "-01", f"{prefix}-{end}")[0][:3], "303"
            )
        quarter = "/reports/quarter"
        annual = "/reports/annual"
        for number in range(1, 5):
            self.assertEqual(
                self.c.post(
                    quarter + "/issue", {"year": "2026", "quarter": str(number)}
                )[0][:3],
                "303",
            )
        original = self.c.request("GET", "/reports/issued/13")[2]
        conn = sqlite3.connect(self.db)
        conn.execute(
            "UPDATE incidents SET outcome='H', days_away=2 WHERE case_number='2026-01'"
        )
        conn.execute(
            "UPDATE incidents SET site_id=? WHERE description='Moved'", (beta,)
        )
        conn.execute("UPDATE hours_entries SET hours='110' WHERE employee_id='W1'")
        conn.execute("UPDATE hours_entries SET hours='190' WHERE employee_id='W2'")
        conn.commit()
        conn.close()

        def check(body):
            tables = re.findall(r"<h2>Reconciliation [^<]*</h2>(.*?)</table>", body)
            self.assertEqual(len(tables), 3)
            combined, first, second = tables
            for table, name, other, description, worker, change, movement in (
                (first, "Alpha", "Beta", "Cut", "W1", "100 -&gt; 110", "left"),
                (second, "Beta", "Alpha", "Sprain", "W2", "200 -&gt; 190", "entered"),
            ):
                self.assertNotIn(other, table)
                for phrase in (
                    f"{name}: case 2026-01 ({description},",
                    f"{name}: case 2026-02 (Moved, incident 2026-01-12) {movement}",
                    f"{name}: hours entry",
                    f"{worker}, 2026-01-01 to 2026-01-31): {change} hours",
                ):
                    self.assertIn(phrase, table)
                    self.assertIn(phrase, combined)

        check(self.c.request("GET", quarter + "?year=2026&quarter=1")[2])
        check(self.c.request("GET", annual + "?year=2026")[2])
        saved = {}
        for path, fields in (
            (annual, {}),
            (quarter, {"quarter": "1", "reason": "Correction"}),
        ):
            status, headers, _ = self.c.post(
                path + "/issue", {"year": "2026", **fields}
            )
            self.assertEqual(status[:3], "303")
            url = headers["Location"]
            body = self.c.request("GET", url)[2]
            check(body)
            saved[url] = body
        self.assertEqual(self.c.post("/hours/1/delete", {})[0][:3], "303")
        live = self.c.request("GET", quarter + "?year=2026&quarter=1")[2]
        self.assertIn("W1, 2026-01-01 to 2026-01-31): 100 -&gt; 0 hours", live)
        saved["/reports/issued/13"] = original
        for url, body in saved.items():
            self.assertEqual(
                without_tokens(body), without_tokens(self.c.request("GET", url)[2])
            )

    def test_legacy_month_retains_precision_after_a_reversal(self):
        self.make_site("Alpha")
        site = self.site_id("Alpha")
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        entry = {
            "id": 5,
            "site_id": site,
            "employee_id": "A5",
            "hours": "7.125",
            "period_start": "2027-01-04",
            "period_end": "2027-01-10",
        }
        # A pre-0.2.1 snapshot has no per-entry worker or dates.
        app = self.c.app
        payload = app._period_payload(conn, "2027-01-01", "2027-01-31")
        payload.pop("hours_display")
        old_site = payload["sites"][0]
        old_site.pop("hours_details")
        old_site["hours_entries"] = {"5": "7.125"}
        old_site["figures"]["hours"] = payload["combined"]["hours"] = "7.125"
        frozen = json.dumps(payload)
        conn.execute(
            "INSERT INTO applied_files(kind,content_hash,applied_date,"
            "rows_imported,reversal,reversed_date) "
            "VALUES('hours','test','2027-01-11',1,?,'2027-02-05')",
            (json.dumps({"hours_entries": [entry]}),),
        )
        conn.execute(
            "INSERT INTO issued_reports(kind, period_start, period_end, "
            "issued_by,issued_date,version,payload) VALUES('monthly',"
            "'2027-01-01','2027-01-31','Lead','2027-02-01',1,?)",
            (frozen,),
        )
        conn.commit()
        conn.close()
        self.issue_month("2027-02-01", "2027-02-28")
        self.issue_month("2027-03-01", "2027-03-31")
        live = self.c.request("GET", "/reports/quarter?year=2027&quarter=1")[2]
        self.assertIn("A5, 2027-01-04 to 2027-01-10): 7.13 -&gt; 0 hours", live)
        self.assertNotIn("7.125", live)
        self.assertIn(">7.125</td>", self.c.request("GET", "/reports/issued/1")[2])
        self.assertEqual(
            self.sql("SELECT payload FROM issued_reports WHERE id=1"), [(frozen,)]
        )
