"""Hot-work work_ended_at must not be a wrong year.

Today is 2027-04-15 (QuarterBase). Hand calc: today + 366 days =
2028-04-15 (leap February 2028 inside the span). A work_ended_at in
2099 is beyond that horizon and must be refused by name, saving
nothing: stored, it would make the fire-watch closure check
unsatisfiable (closed_at itself is refused more than 366 days
ahead), so the permit could never close. Work ending on the horizon
date itself, and an ordinary same-day end, still record.
"""

from tests.test_training_permits import TrainingPermitsBase


class WorkEndedHorizonTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

    def _company(self):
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

    def _issue(self, permit_id, work_ended_at, location="Yard"):
        return self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "hot_work",
                "site": "Riverside Tower",
                "location": location,
                "company_id": "OWN",
                "issued_by": "Layla",
                "starts_at": "2027-04-15T08:00",
                "ends_at": "2027-04-15T17:00",
                "workers": "W03",
                "controls": "fire watch W01",
                "work_ended_at": work_ended_at,
            },
        )

    def test_work_ended_wrong_year_refused_by_name(self):
        self._company()
        _s, _h, body = self._issue("P2137A", "2099-05-02T16:05")
        self.assertIn("work_ended_at", body)
        self.assertIn("2099-05-02", body)
        self.assertIn("366", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM permits"), [(0,)])
        _s, _h, body = self._issue("P2137B", "2028-04-16T16:05")
        self.assertIn("work_ended_at", body)
        self.assertIn("366", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM permits"), [(0,)])

    def test_work_ended_on_horizon_and_ordinary_record(self):
        self._company()
        status, _h, body = self._issue("P2137C", "2028-04-15T16:05")
        self.assertTrue(status.startswith("303"), body)
        # A different location: 61b339de refuses an identical
        # standing permit under a new id.
        status, _h, body = self._issue("P2137D", "2027-04-15T16:05", location="Yard B")
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT permit_id, work_ended_at FROM permits ORDER BY permit_id"),
            [
                ("P2137C", "2028-04-15T16:05"),
                ("P2137D", "2027-04-15T16:05"),
            ],
        )
