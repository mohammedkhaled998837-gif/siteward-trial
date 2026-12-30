"""Inspection review text limits match the rest of the program."""

from tests.test_quarter_month import QuarterBase


class InspectionReviewTextLimitTests(QuarterBase):
    def _round(self):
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
        return insp

    def _state(self, insp):
        return self.sql(
            "SELECT review_status, length(submitted_by), "
            "length(return_reason), length(returned_by) "
            "FROM inspections WHERE id=?",
            (insp,),
        )[0]

    def test_submit_return_recall_limits(self):
        insp = self._round()
        audit = self.sql("SELECT COUNT(*) FROM audit_log")[0][0]
        _s, _h, body = self.c.post(
            f"/inspections/{insp}/submit", {"submitted_by": "S" * 301}
        )
        self.assertIn("Submitted by is too long: 301", body)
        self.assertIn("limit is 300", body)
        self.assertEqual(self._state(insp)[0], "")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM audit_log")[0][0], audit)

        status, _h, _b = self.c.post(
            f"/inspections/{insp}/submit", {"submitted_by": "S" * 300}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._state(insp), ("submitted", 300, 0, 0))

        for fields, label, length, limit in (
            (
                {"reason": "R" * 10001, "returned_by": "Layla"},
                "Return reason",
                10001,
                10000,
            ),
            ({"reason": "Vague", "returned_by": "L" * 301}, "Returned by", 301, 300),
        ):
            _s, _h, body = self.c.post(f"/inspections/{insp}/return", fields)
            self.assertIn(f"{label} is too long: {length}", body)
            self.assertIn(f"limit is {limit}", body)
            self.assertEqual(self._state(insp)[0], "submitted")

        status, _h, _b = self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "R" * 10000, "returned_by": "L" * 300},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._state(insp), ("returned", 300, 10000, 300))

        _s, _h, body = self.c.post(
            f"/inspections/{insp}/recall-return", {"reason": "C" * 10001}
        )
        self.assertIn("Recall reason is too long: 10001", body)
        self.assertEqual(self._state(insp)[0], "returned")

    def test_resubmit_withdraw_and_spawned_limits(self):
        insp = self._round()
        self.c.post(f"/inspections/{insp}/submit", {"submitted_by": "Sara"})
        self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Too vague", "returned_by": "Layla"},
        )
        _s, _h, body = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "S" * 301}
        )
        self.assertIn("Submitted by is too long: 301", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM inspections"), [(1,)])

        _s, headers, _b = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara"}
        )
        v2 = int(headers["Location"].rsplit("/", 1)[1])

        for fields, label in (
            (
                {
                    "action_choice_1": "amend",
                    "action_title_1": "T" * 301,
                    "action_owner_1": "Omar",
                    "action_due_1": "2027-02-12",
                },
                "Action title",
            ),
            (
                {
                    "action_choice_1": "amend",
                    "action_title_1": "Replace guardrail",
                    "action_owner_1": "O" * 301,
                    "action_due_1": "2027-02-12",
                },
                "Action owner",
            ),
            (
                {"action_choice_1": "withdraw", "action_reason_1": "W" * 10001},
                "Withdraw reason",
            ),
        ):
            _s, _h, body = self.c.post(f"/inspections/{v2}/spawned-actions", fields)
            self.assertIn(f"{label} is too long:", body)
            self.assertEqual(
                self.sql("SELECT title, owner, status FROM actions WHERE id=1"),
                [("Replace guardrail", "Omar", "open")],
            )
            self.assertEqual(
                self.sql("SELECT COUNT(*) FROM spawned_action_decisions"), [(0,)]
            )

        self.c.post(f"/inspections/{v2}/spawned-actions", {"action_choice_1": "keep"})
        _s, _h, body = self.c.post(
            f"/inspections/{v2}/spawned-actions",
            {
                "action_choice_1": "keep",
                "action_correction_reason_1": "C" * 10001,
            },
        )
        self.assertIn("Correction reason is too long: 10001", body)
        self.assertEqual(
            self.sql("SELECT choice FROM spawned_action_decisions"), [("keep",)]
        )

        _s, _h, body = self.c.post(
            f"/inspections/{v2}/withdraw-rework", {"reason": "W" * 10001}
        )
        self.assertIn("Withdraw reason is too long: 10001", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM inspections WHERE id=?", (v2,)), [(0,)]
        )
