"""A training expiry in a wrong year must be refused at import.

Hand calc: training 2030-01-10 + 3660 days = 2040-01-18, so that
expiry imports and 2040-01-19 (3661 days) is refused. Expiry
2099-01-10 is 25202 days after training: it would read current for
decades and the expired/expiring alert would never fire, the same
silent defeat as the empty expiry already refused. Cited calendar
periods are shorter (crane 5 years, forklift 3, respirator annual);
3660 days is a typo guard, not an OSHA validity period.
"""

from datetime import date

from tests.test_training_permits import TrainingPermitsBase


def row(rid, exp, worker="W01"):
    return (
        f"{rid},{worker},Crane2132,1926.1427,2030-01-10,T2132,"
        f"osha_calendar,{exp},,,cert2132\n"
    )


class TrainingExpiryHorizonTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        # The training day itself: one after today is refused.
        self.c.app.today_fn = lambda: date(2030, 1, 10)

    def count(self):
        return self.sql("SELECT COUNT(*) FROM training_records")[0][0]

    def test_wrong_year_expiry_refused_named_nothing_imported(self):
        _s, _h, body = self.upload_training(row("TR2132", "2099-01-10"))
        self.assertIn("0 imported", body)
        self.assertIn("Line 2:", body)
        for needle in ("2099-01-10", "2030-01-10", "3660", "2040-01-18"):
            self.assertIn(needle, body)
        self.assertEqual(self.count(), 0)

    def test_boundary_expiry_imports_next_day_refused(self):
        _s, _h, body = self.upload_training(row("TR2132-MAX", "2040-01-18"))
        self.assertIn("1 imported", body)
        _s, _h, body = self.upload_training(
            row("TR2132-OVER", "2040-01-19", worker="W02")
        )
        self.assertIn("0 imported", body)
        self.assertIn("2040-01-19", body)
        self.assertEqual(self.count(), 1)
        # Ordinary crane period (5 years) still imports.
        _s, _h, body = self.upload_training(
            row("TR2132-OK", "2035-01-10", worker="W03")
        )
        self.assertIn("1 imported", body)
        self.assertEqual(self.count(), 2)
