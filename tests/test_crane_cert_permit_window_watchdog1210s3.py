"""A crane-operator certificate must cover the whole lifting
permit window, not only its start day (1926.1427).

Hand expectation: W01's certificate expires 2027-05-04, so a
lifting permit 2027-05-03 to 2027-05-06 has two covered days
(05-03, 05-04) and two uncovered days (05-05, 05-06) and is
refused naming the expiry and the permit end; ending on the
expiry day itself stands, a renewal interval covering the
later days stands, and extending past the expiry is refused
with the stored end unchanged.
"""

from datetime import date

from tests.test_training_permits import TrainingPermitsBase


class CraneCertPermitWindowTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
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
        _s, _h, body = self.upload_training(
            "C-W01,W01,crane operator certification,1926.1427(d),"
            "2022-05-04,Org,osha_calendar,2027-05-04,,,cert\n",
            "C-W02,W02,crane operator certification,1926.1427(d),"
            "2025-04-20,Org,osha_calendar,2030-04-20,,,cert\n",
        )
        self.assertIn("2 imported", body)

    def _lift(self, permit_id, worker="W01", ends="2027-05-06T12:00"):
        return self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "lifting",
                "site": "Riverside Tower",
                "location": "Crane pad",
                "company_id": "OWN",
                "issued_by": "Mina",
                "starts_at": "2027-05-03T08:00",
                "ends_at": ends,
                "workers": worker,
                "controls": f"operator {worker}; slings ok",
            },
        )

    def test_permit_ending_after_certificate_expiry_refused(self):
        _s, _h, body = self._lift("P-1210S3-LONG")
        self.assertIn("2027-05-04", body)
        self.assertIn("2027-05-06", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P-1210S3-LONG'"),
            [(0,)],
        )
        # Ending on the expiry day itself is covered.
        status, _h, body = self._lift("P-1210S3-OK", ends="2027-05-04T12:00")
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE permit_id='P-1210S3-OK'"),
            [("open",)],
        )
        # A certificate running past the whole window stands.
        status, _h, body = self._lift("P-1210S3-W02", worker="W02")
        self.assertTrue(status.startswith("303"), body)

    def test_renewal_interval_covering_later_days_stands(self):
        # The renewal is recorded on the day it was earned.
        self.c.app.today_fn = lambda: date(2027, 5, 5)
        _s, _h, body = self.upload_training(
            "C-W01-R,W01,crane operator certification,1926.1427(d),"
            "2027-05-05,Org,osha_calendar,2032-05-05,,,cert\n"
        )
        self.assertIn("1 imported", body)
        status, _h, body = self._lift("P-1210S3-RENEW")
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P-1210S3-RENEW'"),
            [(1,)],
        )

    def test_extend_past_certificate_expiry_refused(self):
        status, _h, body = self._lift("P-1210S3-EXT", ends="2027-05-04T12:00")
        self.assertTrue(status.startswith("303"), body)
        pk = self.sql("SELECT id FROM permits WHERE permit_id='P-1210S3-EXT'")[0][0]
        _s, _h, body = self.c.post(
            f"/permits/{pk}/extend",
            {"ends_at": "2027-05-06T12:00", "reason": "work slipped"},
        )
        self.assertIn("2027-05-04", body)
        self.assertEqual(
            self.sql("SELECT ends_at FROM permits WHERE id=?", (pk,)),
            [("2027-05-04T12:00",)],
        )
        # Extending within the expiry day stands.
        status, _h, body = self.c.post(
            f"/permits/{pk}/extend",
            {"ends_at": "2027-05-04T16:00", "reason": "longer day"},
        )
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(
            self.sql("SELECT ends_at FROM permits WHERE id=?", (pk,)),
            [("2027-05-04T16:00",)],
        )
