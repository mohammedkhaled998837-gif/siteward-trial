"""Breaker B1-B5: each test fails before its fix."""

from pathlib import Path

from tests.test_quarter_month import QuarterBase

ROOT = Path(__file__).resolve().parent.parent


class BreakerBase(QuarterBase):
    def setUp(self):
        super().setUp()
        self.make_site("Riverside Tower")
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\nR001,River Worker,Hand,Riverside Tower,"
            "2027-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r.csv", roster.encode())},
        )
        self.riv = self.site_id("Riverside Tower")

    def injury(self, **extra):
        fields = {
            "worker_employee_id": "R001",
            "site_id": str(self.riv),
            "incident_date": "2027-01-10",
            "learned_date": "2027-01-10",
            "location": "Slab",
            "description": "Cut requiring sutures",
            "body_part": "arm",
            "object_substance": "tool",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "2",
            "restriction_days": "0",
            "medical_beyond_first_aid": "1",
        }
        fields.update(extra)
        return self.c.post("/incidents/new", fields)


class DuplicateCaseTests(BreakerBase):
    def test_b1_identical_case_refused_named_confirm_with_reason(self):
        status, _h, _b = self.injury()
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self.injury()
        self.assertIn("Nothing was saved", body)
        self.assertIn("already recorded", body)
        self.assertIn("2027-01", body)  # existing case number named
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(1,)])
        # Confirm without reason still refused.
        _s, _h, body = self.injury(confirm_separate_case="1")
        self.assertIn("reason", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(1,)])
        # Genuinely separate case with reason: saved, reason audited.
        status, _h, _b = self.injury(
            confirm_separate_case="1",
            separate_case_reason="Second cut, other arm, same day",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(2,)])
        _s, _h, body = self.c.request("GET", "/corrections")
        self.assertIn("Second cut, other arm", body)


class OversizedTests(BreakerBase):
    def test_b2_huge_csv_field_named_refusal_zero_imported(self):
        data = (ROOT / "fixtures" / "breaker" / "huge-field.csv").read_bytes()
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("huge-field.csv", data)},
        )
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("0 imported", body)
        self.assertIn("field", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(1,)])

    def test_b2_oversized_upload_named_refusal(self):
        data = b"x" * (21 * 1024 * 1024)
        status, _h, body = self.c.post(
            "/import/roster", {"encoding": "utf-8"}, files={"file": ("big.csv", data)}
        )
        self.assertTrue(status.startswith("413"), status)
        self.assertIn("0 imported", body)
        self.assertIn("20", body)  # limit named
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(1,)])


class ActionRaceTests(BreakerBase):
    def _action(self, **extra):
        fields = {
            "title": "Replace guardrail",
            "site_id": str(self.riv),
            "owner": "Omar",
            "due_date": "2027-01-20",
        }
        fields.update(extra)
        return self.c.post("/actions/new", fields)

    def test_b3_double_action_and_second_close_refused(self):
        status, _h, _b = self._action()
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self._action()
        self.assertIn("Nothing was saved", body)
        self.assertIn("already", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        status, _h, _b = self._action(
            confirm_duplicate_action="1",
            duplicate_action_reason="Second bay, same work",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(2,)])
        self.c.post(
            "/actions/1",
            {
                "form": "close",
                "evidence_note": "Photo of new rail",
                "verified_by": "Layla",
            },
        )
        _s, _h, body = self.c.post(
            "/actions/1",
            {
                "form": "close",
                "evidence_note": "Overwritten evidence",
                "verified_by": "Eve",
            },
        )
        self.assertIn("already closed", body.lower())
        self.assertEqual(
            self.sql("SELECT evidence_note, verified_by FROM actions WHERE id=1"),
            [("Photo of new rail", "Layla")],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM action_history WHERE action_id=1 "
                "AND event='closed'"
            ),
            [(1,)],
        )

    def test_b4_huge_title_refused_named_limit(self):
        _s, _h, body = self._action(title="x" * 5000)
        self.assertIn("Nothing was saved", body)
        self.assertIn("300", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])


class PendingCleanupTests(BreakerBase):
    def test_b5_pending_imports_do_not_accumulate(self):
        dirty = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\nR002,,Hand,Riverside Tower,"
            "2027-01-01,employee\nR003,Ok Worker,Hand,Riverside Tower,"
            "2027-01-01,employee\n"
        )
        for _ in range(3):
            self.c.post(
                "/import/roster",
                {"encoding": "utf-8"},
                files={"file": ("d.csv", dirty.encode())},
            )
        self.assertLessEqual(self.sql("SELECT COUNT(*) FROM pending_imports")[0][0], 1)

    def test_pending_reuse_respects_chosen_encoding(self):
        # Same bytes, two explicit encodings, two different decodings:
        # the second upload must not reuse the first decoding's held
        # pending row, or confirming imports text never chosen.
        dirty = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\nR002,,Hand,Riverside Tower,"
            "2027-01-01,employee\nR003,أحمد سمير,Hand,Riverside Tower,"
            "2027-01-01,employee\n"
        )
        data = dirty.encode("utf-8")
        for encoding in ("utf-8", "windows-1256"):
            self.c.post(
                "/import/roster",
                {"encoding": encoding},
                files={"file": ("d.csv", data)},
            )
        held = self.sql(
            "SELECT id, content FROM pending_imports WHERE content<>'' ORDER BY id"
        )
        self.assertEqual(len(held), 2)
        self.assertIn("أحمد سمير", held[0][1])
        self.assertIn(data.decode("cp1256").splitlines()[2].split(",")[1], held[1][1])
        # Confirming the second (windows-1256) pending imports the
        # second decoding, not the first.
        self.c.post(f"/import/confirm/{held[1][0]}", {})
        names = self.sql("SELECT full_name FROM workers WHERE employee_id='R003'")
        self.assertEqual(
            names, [(data.decode("cp1256").splitlines()[2].split(",")[1],)]
        )
