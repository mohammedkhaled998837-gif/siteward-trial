"""Amending a spawned action obeys the corrective-action guards.

Hand calculation: site North5000 opened 2027-01-01, round
inspected 2027-02-05. Two spawned open actions: A "Replace
guardrail5000" owner Omar5000 due 2027-02-12, B "Fix gate5000"
owner Sara5000 due 2027-02-20. Open actions 2, decisions 0.
Amending A onto B's exact title/owner/due, clearing any amended
field, an invalid due date, a due date before the site opened,
and a far-future due date are each refused by name with nothing
saved. A valid amend of A (wider title, due 2027-02-19) with B
kept saves exactly two decisions and open actions stay 2.
"""

from tests.test_quarter_month import QuarterBase


class SpawnedAmendGuardsTests(QuarterBase):
    def _resubmitted_round(self):
        self.make_site("North5000")
        site = self.site_id("North5000")
        _s, headers, _b = self.c.post(
            "/inspections",
            {
                "site_id": str(site),
                "inspection_date": "2027-02-05",
                "inspector": "Sara5000",
                "area": "Slab5000",
                "status": "done",
            },
        )
        insp = int(headers["Location"].rsplit("/", 1)[1])
        for location, description in (
            ("C4", "Guardrail missing5000"),
            ("C5", "Gate broken5000"),
        ):
            self.c.post(
                f"/inspections/{insp}",
                {
                    "form": "observation",
                    "observed_date": "2027-02-05",
                    "observer": "Sara5000",
                    "location": location,
                    "description": description,
                },
            )
        for obs, title, owner, due in (
            ("1", "Replace guardrail5000", "Omar5000", "2027-02-12"),
            ("2", "Fix gate5000", "Sara5000", "2027-02-20"),
        ):
            self.c.post(
                f"/actions/new?observation_id={obs}",
                {
                    "title": title,
                    "site_id": str(site),
                    "owner": owner,
                    "due_date": due,
                    "observation_id": obs,
                },
            )
        self.c.post(f"/inspections/{insp}/submit", {"submitted_by": "Sara5000"})
        self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Vague5000", "returned_by": "Layla5000"},
        )
        _s, headers, _b = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara5000"}
        )
        return int(headers["Location"].rsplit("/", 1)[1])

    def _standing(self):
        return self.sql(
            "SELECT title, owner, due_date, status FROM actions ORDER BY id"
        )

    def test_amend_obeys_action_guards(self):
        v2 = self._resubmitted_round()
        standing = [
            ("Replace guardrail5000", "Omar5000", "2027-02-12", "open"),
            ("Fix gate5000", "Sara5000", "2027-02-20", "open"),
        ]
        self.assertEqual(self._standing(), standing)

        def amend(title, owner, due):
            return self.c.post(
                f"/inspections/{v2}/spawned-actions",
                {
                    "action_choice_1": "amend",
                    "action_title_1": title,
                    "action_owner_1": owner,
                    "action_due_1": due,
                    "action_choice_2": "keep",
                },
            )

        refusals = (
            # Onto B's exact identity: two identical open actions.
            ("Fix gate5000", "Sara5000", "2027-02-20", "identical"),
            # Cleared fields are never filled back from the record.
            ("", "Omar5000", "2027-02-12", "title"),
            ("Replace guardrail5000", "", "2027-02-12", "owner"),
            ("Replace guardrail5000", "Omar5000", "", "due"),
            # Invalid, before the site opened, far future.
            ("Replace guardrail5000", "Omar5000", "2027-02-30", "2027-02-30"),
            ("Replace guardrail5000", "Omar5000", "2026-12-31", "2026-12-31"),
            ("Replace guardrail5000", "Omar5000", "2040-01-01", "2040-01-01"),
        )
        for title, owner, due, named in refusals:
            _s, _h, body = amend(title, owner, due)
            self.assertIn(named, body, (title, owner, due))
            self.assertEqual(self._standing(), standing)
            self.assertEqual(
                self.sql("SELECT choice FROM spawned_action_decisions"), []
            )

        status, _h, _b = amend("Replace guardrail5000 wider", "Omar5000", "2027-02-19")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self._standing(),
            [
                ("Replace guardrail5000 wider", "Omar5000", "2027-02-19", "open"),
                ("Fix gate5000", "Sara5000", "2027-02-20", "open"),
            ],
        )
        self.assertEqual(
            self.sql("SELECT choice FROM spawned_action_decisions ORDER BY action_id"),
            [("amend",), ("keep",)],
        )
