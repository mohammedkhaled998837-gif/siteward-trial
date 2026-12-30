"""Plan item numbers: a spelling the form never offered (1_0, +1)
is refused by name, never read by raw int() into another plan."""

from tests.test_inspection_plan import PlanBase


class PlanNumericTyped(PlanBase):
    def count(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM plan_items")[0][0])

    def test_spellings_refused_named_nothing_saved(self) -> None:
        self.assertTrue(self.item()[0].startswith("303"))
        self.assertEqual(self.count(), 1)
        for kw, named, typed in (
            ({"shifts_per_day": "1_0"}, "shifts_per_day", "1_0"),
            ({"plan_version": "+2"}, "plan_version", "+2"),
            ({"weekday": "+1"}, "weekday", "+1"),
            (
                {
                    "frequency_kind": "every_n",
                    "interval_days": "1_0",
                    "anchor_date": "2027-02-03",
                },
                "interval_days",
                "1_0",
            ),
            ({"shifts_per_day": "2.0"}, "shifts_per_day", "2.0"),
        ):
            _s, _h, body = self.item(**kw)
            self.assertIn(named, body, kw)
            self.assertIn(typed, body, kw)
            self.assertEqual(self.count(), 1, kw)

    def test_arabic_indic_and_tab_space_record_canonically(self) -> None:
        status, _h, _b = self.item(shifts_per_day="٢", weekday="١")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT shifts_per_day, weekday FROM plan_items"),
            [(2, "1")],
        )
        status, _h, _b = self.item(shifts_per_day=" 2\t")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count(), 2)
