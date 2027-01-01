"""Amending a spawned action due before its observation is refused.

Hand calculation: site North0854H1 opened 2027-01-01, round
inspected 2027-02-05, both observations observed 2027-02-05.
A "Replace guardrail0854H1" owner Omar0854H1 due 2027-02-12 open;
B "Fix gate0854H1" owner Sara0854H1 due 2027-02-20 open;
decisions 0. Amending A to due 2027-02-04 (after the site opened,
one day before its observation) with B kept is refused naming
2027-02-05, A/B unchanged, decisions still 0. Amending A to due
2027-02-05 (the observation day itself) stands: A due 2027-02-05
open, B unchanged, decisions 2 (amend + keep).
"""

from tests.test_quarter_month import QuarterBase


class SpawnedAmendDueBeforeObservationTests(QuarterBase):
    def test_amend_due_before_observation_refused(self):
        self.make_site("North0854H1")
        site = self.site_id("North0854H1")
        _s, headers, _b = self.c.post(
            "/inspections",
            {
                "site_id": str(site),
                "inspection_date": "2027-02-05",
                "inspector": "Sara0854H1",
                "area": "Slab0854H1",
                "status": "done",
            },
        )
        insp = int(headers["Location"].rsplit("/", 1)[1])
        for location, description in (
            ("C4", "Guardrail missing0854H1"),
            ("C5", "Gate broken0854H1"),
        ):
            self.c.post(
                f"/inspections/{insp}",
                {
                    "form": "observation",
                    "observed_date": "2027-02-05",
                    "observer": "Sara0854H1",
                    "location": location,
                    "description": description,
                },
            )
        for obs, title, owner, due in (
            ("1", "Replace guardrail0854H1", "Omar0854H1", "2027-02-12"),
            ("2", "Fix gate0854H1", "Sara0854H1", "2027-02-20"),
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
        self.c.post(f"/inspections/{insp}/submit", {"submitted_by": "Sara0854H1"})
        self.c.post(
            f"/inspections/{insp}/return",
            {"reason": "Vague0854H1", "returned_by": "Layla0854H1"},
        )
        _s, headers, _b = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Sara0854H1"}
        )
        v2 = int(headers["Location"].rsplit("/", 1)[1])

        def standing():
            return self.sql(
                "SELECT title, owner, due_date, status FROM actions ORDER BY id"
            )

        before = [
            ("Replace guardrail0854H1", "Omar0854H1", "2027-02-12", "open"),
            ("Fix gate0854H1", "Sara0854H1", "2027-02-20", "open"),
        ]
        self.assertEqual(standing(), before)

        def amend(due):
            return self.c.post(
                f"/inspections/{v2}/spawned-actions",
                {
                    "action_choice_1": "amend",
                    "action_title_1": "Replace guardrail0854H1",
                    "action_owner_1": "Omar0854H1",
                    "action_due_1": due,
                    "action_choice_2": "keep",
                },
            )

        status, _h, body = amend("2027-02-04")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2027-02-05", body)
        self.assertEqual(standing(), before)
        self.assertEqual(self.sql("SELECT choice FROM spawned_action_decisions"), [])

        status, _h, _b = amend("2027-02-05")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            standing(),
            [
                ("Replace guardrail0854H1", "Omar0854H1", "2027-02-05", "open"),
                ("Fix gate0854H1", "Sara0854H1", "2027-02-20", "open"),
            ],
        )
        self.assertEqual(
            self.sql("SELECT choice FROM spawned_action_decisions ORDER BY action_id"),
            [("amend",), ("keep",)],
        )
