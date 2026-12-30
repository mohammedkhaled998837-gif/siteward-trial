"""Inspection review doors refuse trailing whitespace control chars.

A clean Arabic submitter name with a tab records whole.
"""

from tests.test_quarter_month import QuarterBase


class InspectionReviewTrailingControlCharTests(QuarterBase):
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
            "SELECT review_status, submitted_by, return_reason, "
            "returned_by, withdrawn FROM inspections WHERE id=?",
            (insp,),
        )[0]

    def test_review_doors_refuse_trailing_control_characters(self):
        insp = self._round()
        audit = self.sql("SELECT COUNT(*) FROM audit_log")[0][0]
        _s, _h, body = self.c.post(
            f"/inspections/{insp}/submit", {"submitted_by": "Sara2393\x0b"}
        )
        self.assertIn("Submitted by contains the control character U+000B", body)
        self.assertEqual(self._state(insp)[0], "")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM audit_log")[0][0], audit)

        status, _h, _b = self.c.post(
            f"/inspections/{insp}/submit", {"submitted_by": "سارة\tمنصور"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._state(insp)[:2], ("submitted", "سارة\tمنصور"))

        _s, _h, body = self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Vague2393\x0c", "returned_by": "\x85Layla2393"},
        )
        self.assertIn("Return reason contains the control character U+000C", body)
        self.assertIn("Returned by contains the control character U+0085", body)
        self.assertEqual(self._state(insp)[0], "submitted")

        status, _h, _b = self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Vague\nname the bay", "returned_by": "Layla"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._state(insp)[0:4:3], ("returned", "Layla"))
        self.assertEqual(self._state(insp)[2], "Vague\nname the bay")

        _s, _h, body = self.c.post(
            f"/inspections/{insp}/recall-return",
            {"reason": "Sent early2393\x0b"},
        )
        self.assertIn("Recall reason contains the control character U+000B", body)
        self.assertEqual(self._state(insp)[0], "returned")

        status, _h, _b = self.c.post(
            f"/inspections/{insp}/recall-return", {"reason": "Sent early"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._state(insp)[0], "submitted")

        self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Vague", "returned_by": "Layla"},
        )
        _s, _h, body = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara2393\x0c"}
        )
        self.assertIn("Submitted by contains the control character U+000C", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM inspections")[0][0], 1)

        status, headers, _b = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara"}
        )
        self.assertTrue(status.startswith("303"), status)
        v2 = int(headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(self._state(v2)[0], "submitted")

        _s, _h, body = self.c.post(
            f"/inspections/{v2}/spawned-actions",
            {
                "action_choice_1": "amend",
                "action_title_1": "Replace guardrail2393\x0b",
                "action_owner_1": "Omar",
            },
        )
        self.assertIn("Action title contains the control character U+000B", body)
        self.assertEqual(
            self.sql("SELECT title FROM actions WHERE id=1")[0][0],
            "Replace guardrail",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM spawned_action_decisions")[0][0], 0
        )

        status, _h, _b = self.c.post(
            f"/inspections/{v2}/spawned-actions", {"action_choice_1": "keep"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM spawned_action_decisions")[0][0], 1
        )

        _s, _h, body = self.c.post(
            f"/inspections/{v2}/withdraw-rework",
            {"reason": "\x85Wrong round2393"},
        )
        self.assertIn("Withdraw reason contains the control character U+0085", body)
        self.assertEqual(self._state(v2)[4], 0)

        status, _h, _b = self.c.post(
            f"/inspections/{v2}/withdraw-rework", {"reason": "Wrong round"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._state(v2)[4], 1)
        self.assertEqual(self._state(insp)[0], "returned")
