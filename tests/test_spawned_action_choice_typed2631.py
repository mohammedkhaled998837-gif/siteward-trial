"""Spawned-action decision choice is read as typed, refused by name."""

from tests.test_quarter_month import QuarterBase


class SpawnedActionChoiceTypedTests(QuarterBase):
    def _resubmitted_round(self):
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
        self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Vague", "returned_by": "Layla"},
        )
        _s, headers, _b = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara"}
        )
        return int(headers["Location"].rsplit("/", 1)[1])

    def _decisions(self):
        return self.sql("SELECT choice FROM spawned_action_decisions")

    def test_typed_choice_refused_by_name_nothing_saved(self):
        v2 = self._resubmitted_round()
        for typed, named in (
            ("banana", "banana"),
            ("KEEP", "KEEP"),
            ("\x0bkeep", "U+000B"),
            ("keep\x85", "U+0085"),
            ("\x0camend", "U+000C"),
            ("<script>2631", "&lt;script&gt;2631"),
        ):
            _s, _h, body = self.c.post(
                f"/inspections/{v2}/spawned-actions",
                {"action_choice_1": typed},
            )
            self.assertIn("Replace guardrail", body)
            self.assertIn(named, body)
            self.assertEqual(self._decisions(), [])
            self.assertEqual(
                self.sql("SELECT status FROM actions WHERE id=1"),
                [("open",)],
            )

        _s, _h, body = self.c.post(
            f"/inspections/{v2}/spawned-actions", {"action_choice_1": ""}
        )
        self.assertIn("Choose keep, amend, or withdraw", body)
        self.assertEqual(self._decisions(), [])

        status, _h, _b = self.c.post(
            f"/inspections/{v2}/spawned-actions", {"action_choice_1": "keep"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._decisions(), [("keep",)])

        # Changing the decision still needs a correction reason.
        _s, _h, body = self.c.post(
            f"/inspections/{v2}/spawned-actions",
            {
                "action_choice_1": "withdraw",
                "action_reason_1": "Bay closed",
            },
        )
        self.assertIn("correction", body)
        self.assertEqual(self._decisions(), [("keep",)])

        status, _h, _b = self.c.post(
            f"/inspections/{v2}/spawned-actions",
            {
                "action_choice_1": "withdraw",
                "action_reason_1": "Bay closed",
                "action_correction_reason_1": "keep -> withdraw: bay closed",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self._decisions(), [("withdraw",)])
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=1"),
            [("withdrawn",)],
        )
