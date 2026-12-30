"""Breaker 268: plan poisoning, ghost inspection, report params.

A bogus plan item must be refused by name at creation (nothing
saved), generation must name a bad month instead of 500, a ghost
inspection site must be refused by name, and report parameters
must name what is wrong instead of silent empty figures / 500.
"""

from tests.test_inspection_plan import PlanBase


class PlanPoisoning279(PlanBase):
    def setUp(self):
        super().setUp()
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

    def count(self):
        return self.sql("SELECT COUNT(*) FROM plan_items")[0][0]

    def test_bogus_enums_refused_named_nothing_saved(self):
        for kw, named in (
            ({"frequency_kind": "bogus279"}, "frequency_kind"),
            ({"item_type": "bogus279"}, "item_type"),
            ({"calendar": "bogus279"}, "calendar"),
            ({"competence_recorded": "bogus279"}, "competence_recorded"),
            ({"shift_duty_cover": "bogus279"}, "shift_duty_cover"),
        ):
            _s, _h, body = self.item(**kw)
            self.assertIn(named, body, kw)
            self.assertIn("Nothing was saved", body, kw)
        self.assertEqual(self.count(), 0)

    def test_bogus_numbers_refused_named_nothing_saved(self):
        for kw, named in (
            (
                {
                    "frequency_kind": "every_n",
                    "interval_days": "0",
                    "anchor_date": "2027-02-03",
                },
                "interval_days",
            ),
            ({"weekday": "99"}, "weekday"),
            ({"shifts_per_day": "999"}, "shifts_per_day"),
            ({"shifts_per_day": "xyz279"}, "shifts_per_day"),
            ({"plan_version": "-3"}, "plan_version"),
            ({"plan_version": "xyz279"}, "plan_version"),
            ({"frequency_kind": "monthly", "anchor_date": "2099-01-01"}, "anchor_date"),
        ):
            _s, _h, body = self.item(**kw)
            self.assertIn(named, body, kw)
            self.assertIn("Nothing was saved", body, kw)
        self.assertEqual(self.count(), 0)

    def test_generate_bad_month_named_and_valid_still_works(self):
        # Weekly Mondays, Feb 2027: 1, 8, 15, 22 -> 4 by hand.
        self.assertTrue(self.item()[0].startswith("303"))
        for month in ("2027-13", "2027-00", "0000-01"):
            _s, _h, body = self.c.post("/plan/generate", {"month": month})
            self.assertIn("month", body, month)
            self.assertNotIn("Server error", body, month)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(0,)])
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("4 generated", body)


class InspectionReport279(PlanBase):
    def setUp(self):
        super().setUp()
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

    def test_ghost_site_and_far_future_done_refused(self):
        _s, _h, body = self.c.post(
            "/inspections",
            {
                "site_id": "99999",
                "inspection_date": "2027-02-05",
                "inspector": "Sara279",
                "area": "Steel",
                "status": "done",
            },
        )
        self.assertIn("99999", body)
        self.assertIn("does not exist", body)
        _s, _h, body = self.c.post(
            "/inspections",
            {
                "site_id": str(self.riv),
                "inspection_date": "2099-01-01",
                "inspector": "Sara279",
                "area": "Steel",
                "status": "done",
            },
        )
        self.assertIn("2099-01-01", body)
        self.assertIn("future", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM inspections"), [(0,)])
        # Planned far future and a normal done round still work.
        status, _h, _b = self.c.post(
            "/inspections",
            {
                "site_id": str(self.riv),
                "inspection_date": "2027-02-05",
                "inspector": "Sara279",
                "area": "Steel",
                "status": "done",
            },
        )
        self.assertTrue(status.startswith("303"))

    def test_report_params_named_not_silent(self):
        for path, named in (
            ("/reports?site=1%20OR%201=1", "site"),
            ("/reports?site=99999", "99999"),
            ("/reports?start=xyz279&end=2027-05-31", "start"),
            ("/reports?start=2027-05-31&end=2027-01-01", "start"),
            ("/reports.csv?site=99999", "99999"),
        ):
            _s, _h, body = self.c.request("GET", path)
            self.assertIn(named, body, path)
            self.assertNotIn("Server error", body, path)
            self.assertNotIn("Total hours worked", body, path)
        _s, _h, body = self.c.request(
            "GET", "/reports?site=all&start=2027-02-01&end=2027-02-28"
        )
        self.assertIn("Total hours worked", body)
