"""Finishing a planned round re-checks the done-date guard.

Creating or editing a round as already done refuses a date more than
366 days ahead. Planning that far-future round and pressing Finish
must not bypass the same check at the final step.
"""

from tests.test_inspection_plan import PlanBase


class InspectionFinish2082Tests(PlanBase):
    def setUp(self):
        super().setUp()
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

    def planned(self, when: str) -> int:
        status, _headers, _body = self.c.post(
            "/inspections",
            {
                "site_id": str(self.riv),
                "inspection_date": when,
                "inspector": "Sara2082",
                "area": "Steel2082",
                "status": "planned",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        return int(
            self.sql("SELECT id FROM inspections WHERE inspection_date=?", (when,))[0][
                0
            ]
        )

    def test_finish_far_future_planned_round_refused_named(self):
        # Today is 2027-04-15 in PlanBase; +366 days is 2028-04-15.
        far = self.planned("2099-01-01")
        _status, _headers, body = self.c.post(f"/inspections/{far}", {"form": "finish"})
        self.assertIn("2099-01-01", body)
        self.assertIn("future", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT status FROM inspections WHERE id=?", (far,)),
            [("planned",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='inspection' "
                "AND event='finished'"
            ),
            [(0,)],
        )

        near = self.planned("2027-04-16")
        status, _headers, _body = self.c.post(
            f"/inspections/{near}", {"form": "finish"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT status FROM inspections WHERE id=?", (near,)),
            [("done",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='inspection' "
                "AND event='finished'"
            ),
            [(1,)],
        )
