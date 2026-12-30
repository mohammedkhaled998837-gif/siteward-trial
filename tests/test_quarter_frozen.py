"""Frozen round/issued tests, split from test_quarter_review_fixes (move-only)."""

import hashlib
import json
import re

from tests.test_quarter_month import QuarterBase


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
