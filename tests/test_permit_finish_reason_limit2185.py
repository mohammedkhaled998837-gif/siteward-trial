"""Permit close/cancel reason from the screen has the close-note limit.

Hand calc: the close note stored from issue/import is capped at
10000 characters. A screen close or cancel reason of 10001 must be
refused naming the field, its length and the limit, changing
nothing; exactly 10000 records whole.
"""

from tests.test_training_permits import TrainingPermitsBase


class PermitFinishReasonLimitTests(TrainingPermitsBase):
    def _issue(self, permit_id):
        self.c.post(
            "/companies",
            {
                "name": "OWN",
                "kind": "own",
                "contact": "OWN contact",
                "scope": "site work",
            },
        )
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "hot_work",
                "site": "Riverside Tower",
                "location": f"Yard {permit_id}",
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
        return self.sql("SELECT id FROM permits WHERE permit_id=?", (permit_id,))[0][0]

    def test_close_and_cancel_reason_over_limit_refused_by_name(self):
        self.c.post("/settings", {"hot_work_fire_watch_minutes": "30"})
        pid1 = self._issue("PFINA")
        pid2 = self._issue("PFINB")
        _s, _h, body = self.c.post(
            f"/permits/{pid1}/close",
            {"reason": "x" * 10001, "closed_at": "2027-05-02T16:40"},
        )
        self.assertIn("close reason", body)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(
            self.sql("SELECT state, close_note FROM permits WHERE id=?", (pid1,)),
            [("open", "")],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM permit_events WHERE permit_id=?",
                (pid1,),
            ),
            [(0,)],
        )
        _s, _h, body = self.c.post(
            f"/permits/{pid2}/cancel",
            {"reason": "y" * 10001, "cancelled_at": "2027-05-02T09:00"},
        )
        self.assertIn("cancel reason", body)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(
            self.sql("SELECT state, close_note FROM permits WHERE id=?", (pid2,)),
            [("open", "")],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM permit_events WHERE permit_id=?",
                (pid2,),
            ),
            [(0,)],
        )

    def test_reason_at_limit_records_whole(self):
        self.c.post("/settings", {"hot_work_fire_watch_minutes": "30"})
        pid1 = self._issue("PFINA")
        pid2 = self._issue("PFINB")
        status, _h, body = self.c.post(
            f"/permits/{pid1}/close",
            {"reason": "x" * 10000, "closed_at": "2027-05-02T16:40"},
        )
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql(
                "SELECT state, LENGTH(close_note) FROM permits WHERE id=?",
                (pid1,),
            ),
            [("closed", 10000)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM permit_events WHERE permit_id=?",
                (pid1,),
            ),
            [(1,)],
        )
        status, _h, body = self.c.post(
            f"/permits/{pid2}/cancel",
            {"reason": "rain", "cancelled_at": "2027-05-02T09:00"},
        )
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (pid2,)),
            [("cancelled",)],
        )
