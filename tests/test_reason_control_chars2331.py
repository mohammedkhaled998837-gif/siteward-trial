"""Control characters in screen reasons are refused by name.

Hand calc: the permit close/cancel reason is stored whole (close
note + audit) on a permit that is never reopened, and printed on
its screen. A
reason carrying NUL/BEL/ESC/VT must be refused naming the field and
the character code, changing nothing. Tab, newline and Arabic are
ordinary text and record whole. The two permits differ by
location: an identical standing permit under a new id is
refused, so they are not the same permit recorded twice.
"""

from tests.test_training_permits import TrainingPermitsBase


class ReasonControlCharTests(TrainingPermitsBase):
    def _issue(self, permit_id):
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

    def test_permit_finish_reason_control_refused(self):
        status, _h, body = self.c.post(
            "/settings", {"hot_work_fire_watch_minutes": "30"}
        )
        self.assertTrue(status.startswith("303"), body)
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
        pid1 = self._issue("PRCA")
        pid2 = self._issue("PRCB")
        _s, _h, body = self.c.post(
            f"/permits/{pid1}/close",
            {"reason": "work done\x07", "closed_at": "2027-05-02T16:40"},
        )
        self.assertIn("close reason", body)
        self.assertIn("U+0007", body)
        self.assertEqual(
            self.sql("SELECT state, close_note FROM permits WHERE id=?", (pid1,)),
            [("open", "")],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE permit_id=?", (pid1,)),
            [(0,)],
        )
        _s, _h, body = self.c.post(
            f"/permits/{pid2}/cancel",
            {"reason": "rain\x0bstopped work", "cancelled_at": "2027-05-02T09:00"},
        )
        self.assertIn("cancel reason", body)
        self.assertIn("U+000B", body)
        self.assertEqual(
            self.sql("SELECT state, close_note FROM permits WHERE id=?", (pid2,)),
            [("open", "")],
        )
        reason = "الشغل خلص\tوالمراقبة كملت\nمفيش شرر"
        status, _h, body = self.c.post(
            f"/permits/{pid1}/close",
            {"reason": reason, "closed_at": "2027-05-02T16:40"},
        )
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT state, close_note FROM permits WHERE id=?", (pid1,)),
            [("closed", reason)],
        )
