"""Training certificates + hazardous permits (task 24).

Fixture: fixtures/training-permits, hand counts in its README.
Spec: docs/training-permits-subcontractors.md.
"""

from datetime import date
from pathlib import Path

from tests.test_quarter_month import QuarterBase

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "fixtures" / "training-permits"


class TrainingPermitsBase(QuarterBase):
    def setUp(self):
        super().setUp()
        # Fixture slash dates are month-first (settings.csv import_date_format).
        self.c.post("/settings", {"import_date_format": "MDY"})
        self.make_site("Riverside Tower")
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\n"
            + "".join(
                f"W0{i},Worker {i},Hand,Riverside Tower,2026-01-05,employee\n"
                for i in range(1, 10)
            )
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r.csv", roster.encode())},
        )

    def upload(self, path, filename):
        data = (FIX / filename).read_bytes()
        return self.c.post(
            path, {"encoding": "utf-8"}, files={"file": (filename, data)}
        )

    def upload_training(self, *rows):
        header = (
            "record_id,worker_id,topic,standard,training_date,"
            "trainer_or_evaluator,expiry_kind,"
            "expiry_or_review_date,trigger_event,trigger_date,"
            "evidence\n"
        )
        return self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t.csv", (header + "".join(rows)).encode())},
        )


class TrainingTests(TrainingPermitsBase):
    def test_import_counts_and_alerts_exact(self):
        _s, _h, body = self.upload("/training/import", "training.csv")
        self.assertIn("10 imported", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records"), [(10,)])
        # Horizon unset: asked by name, never a default 30.
        _s, _h, body = self.c.request("GET", "/training?asof=2027-04-01")
        self.assertIn("alert horizon", body.lower())
        self.assertIn("not set", body.lower())
        self.c.post("/settings", {"training_alert_horizon_days": "30"})
        _s, _h, body = self.c.request("GET", "/training?asof=2027-04-01")
        self.assertIn("expired: 1", body)
        self.assertIn("expiring: 3", body)
        self.assertIn("trigger-due: 2", body)
        self.assertIn("current: 4", body)
        self.assertIn("T03", body)
        self.assertIn("owner review", body.lower())  # T01 never OSHA expiry

    def test_dirty_six_errors_zero_imported(self):
        self.upload("/training/import", "training.csv")
        _s, _h, body = self.upload("/training/import", "training-dirty.csv")
        self.assertIn("0 imported", body)
        for line in range(2, 8):
            self.assertIn(f"Line {line}:", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records"), [(10,)])

    def test_same_file_twice_rejected_totals_unchanged(self):
        self.upload("/training/import", "training.csv")
        _s, _h, body = self.upload("/training/import", "training.csv")
        self.assertIn("0 imported", body)
        self.assertIn("already", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records"), [(10,)])

    def test_withdraw_with_reason_keeps_history(self):
        self.upload("/training/import", "training.csv")
        rid = self.sql("SELECT id FROM training_records WHERE record_id='T03'")[0][0]
        _s, _h, body = self.c.post(f"/training/{rid}/withdraw", {"reason": ""})
        self.assertIn("reason", body.lower())
        status, _h, _b = self.c.post(
            f"/training/{rid}/withdraw", {"reason": "entered twice"}
        )
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self.c.request("GET", "/training?asof=2027-04-01")
        self.assertIn("withdrawn", body.lower())
        self.assertIn("entered twice", body)

    def test_retraining_supersedes_expired_old_stays_visible(self):
        # Task 72 defect / docs:53: renewal expiry 2029-06-15 must
        # clear the expired alert; old row stays, marked superseded.
        self.c.post("/settings", {"training_alert_horizon_days": "30"})
        _s, _h, body = self.upload_training(
            "R-BEFORE,W01,crane operator certification,1926.1427(d),"
            "2022-06-14,Org,osha_calendar,2027-06-14,,,cert\n",
            "R-OTHER-COURSE,W01,forklift evaluation,1910.178(l),"
            "2024-06-14,Org,osha_calendar,2027-06-14,,,cert\n",
            "R-OTHER-WORKER,W02,crane operator certification,"
            "1926.1427(d),2022-06-14,Org,osha_calendar,2027-06-14,,,"
            "cert\n",
        )
        self.assertIn("3 imported", body)
        _s, _h, body = self.c.request("GET", "/training?asof=2027-06-15")
        self.assertIn("expired: 3", body)
        self.c.app.today_fn = lambda: date(2027, 6, 15)
        _s, _h, body = self.upload_training(
            "R-BEFORE-RENEW,W01,crane operator certification,"
            "1926.1427(d),2027-06-10,Org,osha_calendar,2029-06-15,,,"
            "renewal cert\n"
        )
        self.assertIn("1 imported", body)
        _s, _h, body = self.c.request("GET", "/training?asof=2027-06-15")
        # Only the other course + other worker stay expired.
        self.assertIn("expired: 2", body)
        self.assertIn("current: 1", body)
        self.assertIn("R-BEFORE", body)  # history visible
        self.assertIn("superseded by R-BEFORE-RENEW", body)
        # An older record imported late must not resurrect the alert.
        self.upload_training(
            "R-OLD-LATE,W01,crane operator certification,1926.1427(d),"
            "2020-01-01,Org,osha_calendar,2025-01-01,,,old cert\n"
        )
        _s, _h, body = self.c.request("GET", "/training?asof=2027-06-15")
        self.assertIn("expired: 2", body)
        self.assertIn("superseded by R-BEFORE-RENEW", body)
        # Undo from the screen: withdrawing the renewal restores the
        # record it superseded (the late old one stays superseded by
        # R-BEFORE, the next-later record for the same course).
        rid = self.sql(
            "SELECT id FROM training_records WHERE record_id='R-BEFORE-RENEW'"
        )[0][0]
        status, _h, _b = self.c.post(
            f"/training/{rid}/withdraw", {"reason": "renewal entered in error"}
        )
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self.c.request("GET", "/training?asof=2027-06-15")
        self.assertIn("expired: 3", body)
        self.assertIn("current: 0", body)

    def test_same_file_retraining_supersedes(self):
        self.c.app.today_fn = lambda: date(2027, 6, 15)
        self.c.post("/settings", {"training_alert_horizon_days": "30"})
        _s, _h, body = self.upload_training(
            "R-OLD,W03,first aid,1926.50,2025-06-14,Org,card_expiry,"
            "2027-06-14,,,card\n",
            "R-NEW,W03,first aid,1926.50,2027-06-10,Org,card_expiry,"
            "2029-06-15,,,card\n",
        )
        self.assertIn("2 imported", body)
        _s, _h, body = self.c.request("GET", "/training?asof=2027-06-15")
        self.assertIn("expired: 0", body)
        self.assertIn("current: 1", body)
        self.assertIn("superseded by R-NEW", body)

    def test_horizon_end_inclusive_and_stated_in_readme(self):
        # asof 2027-06-15 + 30 days = 2027-07-15: expiring that day
        # counts expiring; 2027-07-16 is current. README must say so.
        self.c.post("/settings", {"training_alert_horizon_days": "30"})
        self.upload_training(
            "R-HORIZON,W04,first aid,1926.50,2025-07-15,Org,card_expiry,"
            "2027-07-15,,,card\n",
            "R-AFTER,W05,first aid,1926.50,2025-07-16,Org,card_expiry,"
            "2027-07-16,,,card\n",
        )
        _s, _h, body = self.c.request("GET", "/training?asof=2027-06-15")
        self.assertIn("expiring: 1", body)
        self.assertIn("current: 1", body)
        readme = (ROOT / "docs/training-and-hazardous-permits.md").read_text()
        self.assertIn("including the horizon end date", readme)


class PermitTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # Permits name companies that must already exist
        # (breaker377); the fixture companies are created first,
        # as the user does on the Companies screen.
        for name, kind in (
            ("OWN", "own"),
            ("SUB-A", "subcontractor"),
            ("SUB-B", "subcontractor"),
        ):
            status, _h, body = self.c.post(
                "/companies",
                {
                    "name": name,
                    "kind": kind,
                    "contact": name + " contact",
                    "scope": "site work",
                },
            )
            self.assertTrue(status.startswith("303"), body)
        self.upload("/training/import", "training.csv")

    def test_import_counts_states_expired_unclosed_named(self):
        _s, _h, body = self.upload("/permits/import", "permits.csv")
        self.assertIn("9 imported", body)
        _s, _h, body = self.c.request("GET", "/permits?asof=2027-04-30")
        self.assertIn("closed: 4", body)
        self.assertIn("cancelled_retained: 1", body)
        self.assertIn("cancelled: 1", body)
        self.assertIn("terminated: 1", body)
        self.assertIn("expired-unclosed: 1", body)
        self.assertIn("open: 1", body)
        self.assertIn("P-HW2", body)
        self.assertIn("retain until", body.lower())  # P-CS1 +1 year

    def test_dirty_six_errors_zero_imported(self):
        self.upload("/permits/import", "permits.csv")
        _s, _h, body = self.upload("/permits/import", "permits-dirty.csv")
        self.assertIn("0 imported", body)
        for line in range(2, 8):
            self.assertIn(f"Line {line}:", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM permits"), [(9,)])

    def test_close_confined_becomes_cancelled_retained(self):
        self.c.post(
            "/permits",
            {
                "permit_id": "P-CS9",
                "type": "confined_space",
                "site": "Riverside Tower",
                "location": "Tank",
                "company_id": "OWN",
                "issued_by": "Sup H",
                "starts_at": "2027-05-02T09:00",
                "ends_at": "2027-05-02T13:00",
                "workers": "W09",
                "controls": "attendant W04; rescue plan RP-1",
            },
        )
        pid = self.sql("SELECT id FROM permits WHERE permit_id='P-CS9'")[0][0]
        status, _h, _b = self.c.post(
            f"/permits/{pid}/close",
            {"reason": "all entrants out", "closed_at": "2027-05-02T12:00"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (pid,)),
            [("cancelled_retained",)],
        )
        # Reopen/close again refused.
        _s, _h, body = self.c.post(
            f"/permits/{pid}/close",
            {"reason": "again", "closed_at": "2027-05-02T12:30"},
        )
        self.assertIn("Nothing was saved", body)

    def test_hot_work_close_before_fire_watch_refused(self):
        self.c.post("/settings", {"hot_work_fire_watch_minutes": "30"})
        self.c.post(
            "/permits",
            {
                "permit_id": "P-HW9",
                "type": "hot_work",
                "site": "Riverside Tower",
                "location": "Yard",
                "company_id": "OWN",
                "issued_by": "Layla",
                "starts_at": "2027-05-02T08:00",
                "ends_at": "2027-05-02T16:00",
                "workers": "W03",
                "controls": "fire watch W01",
                "work_ended_at": "2027-05-02T16:05",
            },
        )
        pid = self.sql("SELECT id FROM permits WHERE permit_id='P-HW9'")[0][0]
        _s, _h, body = self.c.post(
            f"/permits/{pid}/close", {"reason": "done", "closed_at": "2027-05-02T16:10"}
        )
        self.assertIn("fire watch", body.lower())
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (pid,)), [("open",)]
        )

    def _issue(self, permit_id, type_="electrical", **over):
        form = {
            "permit_id": permit_id,
            "type": type_,
            "site": "Riverside Tower",
            "location": "Panel DB-9",
            "company_id": "OWN",
            "issued_by": "Mina",
            "starts_at": "2027-05-03T08:00",
            "ends_at": "2027-05-03T16:00",
            "workers": "W08",
            "controls": "lock L-9 applied",
        }
        form.update(over)
        return self.c.post("/permits", form)

    def test_empty_required_fields_refused_by_name_nothing_stored(self):
        # SW-PERMIT-EMPTY-FIELDS: every empty required field is named.
        _s, _h, body = self._issue(
            "P-EMPTY",
            "hot_work",
            site="",
            location="",
            company_id="",
            issued_by="",
            workers="",
            controls="",
        )
        for field in (
            "site",
            "location",
            "company_id",
            "issued_by",
            "workers",
            "controls",
        ):
            self.assertIn(field, body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P-EMPTY'"), [(0,)]
        )

    def test_generic_cancel_with_reason_state_cancelled_retained(self):
        # SW-PERMIT-NO-CANCEL: non-confined permits cancel (not close).
        self._issue("P-EL9")
        pid = self.sql("SELECT id FROM permits WHERE permit_id='P-EL9'")[0][0]
        _s, _h, body = self.c.request("GET", "/permits?asof=2027-05-03")
        self.assertIn(f"/permits/{pid}/cancel", body)
        _s, _h, body = self.c.post(
            f"/permits/{pid}/cancel", {"reason": "", "cancelled_at": ""}
        )
        self.assertIn("reason", body.lower())
        self.assertIn("cancelled_at", body)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (pid,)), [("open",)]
        )
        status, _h, _b = self.c.post(
            f"/permits/{pid}/cancel",
            {
                "reason": "cancelled before start, rain",
                "cancelled_at": "2027-05-03T07:30",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT state,closed_at,close_note FROM permits WHERE id=?", (pid,)
            ),
            [("cancelled", "2027-05-03T07:30", "cancelled before start, rain")],
        )  # row retained
        _s, _h, body = self.c.request("GET", "/permits?asof=2027-05-03")
        self.assertIn("cancelled: 1", body)
        self.assertIn("2027-05-03T07:30", body)
        self.assertIn("cancelled before start, rain", body)
        _s, _h, body = self.c.request("GET", "/corrections")
        self.assertIn("2027-05-03T07:30", body)
        self.assertIn("cancelled before start, rain", body)
        # A cancelled permit cannot be cancelled/closed again.
        _s, _h, body = self.c.post(
            f"/permits/{pid}/cancel",
            {"reason": "again", "cancelled_at": "2027-05-03T08:00"},
        )
        self.assertIn("already cancelled", body)
        self.assertEqual(
            self.sql("SELECT closed_at FROM permits WHERE id=?", (pid,)),
            [("2027-05-03T07:30",)],
        )
        # Confined-space cancel keeps the retained-for-a-year state.
        self._issue(
            "P-CS10",
            "confined_space",
            location="Tank",
            controls="attendant W04; rescue plan RP-1",
        )
        pid = self.sql("SELECT id FROM permits WHERE permit_id='P-CS10'")[0][0]
        status, _h, _b = self.c.post(
            f"/permits/{pid}/cancel",
            {"reason": "entry called off", "cancelled_at": "2027-05-03T09:00"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (pid,)),
            [("cancelled_retained",)],
        )

    def test_closed_at_shown_on_permits_and_corrections(self):
        # SW-PERMIT-CLOSEDAT-HIDDEN.
        self._issue("P-EL10")
        pid = self.sql("SELECT id FROM permits WHERE permit_id='P-EL10'")[0][0]
        status, _h, _b = self.c.post(
            f"/permits/{pid}/close",
            {"reason": "work done", "closed_at": "2027-05-03T15:45"},
        )
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self.c.request("GET", "/permits?asof=2027-05-03")
        self.assertIn("2027-05-03T15:45", body)
        _s, _h, body = self.c.request("GET", "/corrections")
        self.assertIn("2027-05-03T15:45", body)
        self.assertIn("work done", body)


class CraneCertificateIdentityTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        status, _h, body = self.c.post(
            "/companies",
            {
                "name": "OWN",
                "kind": "own",
                "contact": "OWN contact",
                "scope": "site work",
            },
        )
        self.assertTrue(status.startswith("303"), body)

    def _issue(self, permit_id, type_="lifting", **over):
        form = {
            "permit_id": permit_id,
            "type": type_,
            "site": "Riverside Tower",
            "location": "Crane pad",
            "company_id": "OWN",
            "issued_by": "Mina",
            "starts_at": "2027-05-03T08:00",
            "ends_at": "2027-05-03T12:00",
            "workers": "W01",
            "controls": "operator W01; slings ok",
        }
        form.update(over)
        return self.c.post("/permits", form)

    """Only the operator certificate (1926.1427) gates a lift.

    Another crane topic for the same worker — awareness with an
    owner review date — neither covers an expired operator
    certificate nor refuses a lift under a current one.
    """

    def _lift(self, permit_id, worker):
        return self._issue(
            permit_id,
            "lifting",
            location="Crane pad",
            starts_at="2027-05-03T08:00",
            ends_at="2027-05-03T12:00",
            workers=worker,
            controls=f"operator {worker}; slings ok",
        )

    def test_awareness_review_neither_covers_nor_refuses(self):
        _s, _h, body = self.upload_training(
            # W01: operator certificate expired 2027-04-20, then a
            # crane awareness owner review far in the future.
            "C-EXP,W01,crane operator certification,1926.1427(d),"
            "2022-04-20,Org,osha_calendar,2027-04-20,,,cert\n",
            "C-AWARE-LATE,W01,crane awareness,owner standard,"
            "2027-04-01,Org,owner_review,2030-01-01,,,talk\n",
            # W02: operator certificate current to 2030, then a
            # crane awareness owner review already past.
            "C-CUR,W02,crane operator certification,1926.1427(d),"
            "2025-04-20,Org,osha_calendar,2030-04-20,,,cert\n",
            "C-AWARE-PAST,W02,crane awareness,owner standard,"
            "2026-04-01,Org,owner_review,2027-01-01,,,talk\n",
        )
        self.assertIn("4 imported", body)
        # Expired certificate still refuses, naming its own expiry.
        _s, _h, body = self._lift("P-LIFT-EXP", "W01")
        self.assertIn("operator crane certificate expired 2027-04-20", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P-LIFT-EXP'"),
            [(0,)],
        )
        # Current certificate issues despite the past review date.
        status, _h, body = self._lift("P-LIFT-CUR", "W02")
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE permit_id='P-LIFT-CUR'"),
            [("open",)],
        )
