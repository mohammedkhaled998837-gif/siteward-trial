"""Permit close/cancel actual time must not be a wrong year.

Today is 2027-04-15 (QuarterBase). Hand calc: today + 366 days =
2028-04-15 (leap February 2028 inside the span). A closed_at or
cancelled_at in 2099 is beyond that horizon and must be refused by
name, changing nothing — for hot work the far-future time would
otherwise pass the fire-watch comparison trivially. Closing on the
horizon date itself still records.
"""

from tests.test_training_permits import TrainingPermitsBase


class PermitFinishHorizonTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

    def _issue_hot_work(self):
        self.c.post("/settings", {"hot_work_fire_watch_minutes": "30"})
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
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": "P2109",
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
        self.assertTrue(status.startswith("303"), body)
        return self.sql("SELECT id FROM permits WHERE permit_id='P2109'")[0][0]

    def test_close_and_cancel_wrong_year_refused_by_name(self):
        pid = self._issue_hot_work()
        _s, _h, body = self.c.post(
            f"/permits/{pid}/close",
            {"reason": "done", "closed_at": "2099-05-02T16:40"},
        )
        self.assertIn("closed_at", body)
        self.assertIn("2099-05-02", body)
        self.assertIn("366", body)
        self.assertEqual(
            self.sql("SELECT state, closed_at FROM permits WHERE id=?", (pid,)),
            [("open", "")],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE permit_id=?", (pid,)),
            [(0,)],
        )
        _s, _h, body = self.c.post(
            f"/permits/{pid}/cancel",
            {"reason": "rain", "cancelled_at": "2099-05-02T09:00"},
        )
        self.assertIn("cancelled_at", body)
        self.assertIn("2099-05-02", body)
        self.assertIn("366", body)
        self.assertEqual(
            self.sql("SELECT state, closed_at FROM permits WHERE id=?", (pid,)),
            [("open", "")],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE permit_id=?", (pid,)),
            [(0,)],
        )

    def test_close_on_horizon_still_records(self):
        pid = self._issue_hot_work()
        # 2028-04-15 = today (2027-04-15) + 366 days, and after the
        # fire-watch end 2027-05-02T16:35.
        status, _h, body = self.c.post(
            f"/permits/{pid}/close",
            {"reason": "done", "closed_at": "2028-04-15T16:40"},
        )
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT state, closed_at FROM permits WHERE id=?", (pid,)),
            [("closed", "2028-04-15T16:40")],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE permit_id=?", (pid,)),
            [(1,)],
        )
