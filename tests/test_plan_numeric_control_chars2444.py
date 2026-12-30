"""Plan item numbers: a whitespace control character around a numeric
value is refused by name, not trimmed into a clean number."""

from tests.test_inspection_plan import PlanBase


class PlanNumericControlChars(PlanBase):
    def count(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM plan_items")[0][0])

    def test_poisoned_numbers_refused_named_nothing_saved(self) -> None:
        self.assertTrue(self.item()[0].startswith("303"))
        self.assertEqual(self.count(), 1)
        for kw, named, code in (
            ({"shifts_per_day": "2\x0b"}, "shifts_per_day", "U+000B"),
            ({"plan_version": "\x0c2"}, "plan_version", "U+000C"),
            ({"weekday": "1\x85"}, "weekday", "U+0085"),
            (
                {
                    "frequency_kind": "every_n",
                    "interval_days": "7\x0b",
                    "anchor_date": "2027-02-03",
                },
                "interval_days",
                "U+000B",
            ),
        ):
            _s, _h, body = self.item(**kw)
            self.assertIn(named, body, kw)
            self.assertIn(code, body, kw)
            self.assertEqual(self.count(), 1, kw)

    def test_spaces_and_tab_around_number_record(self) -> None:
        status, _h, _b = self.item(shifts_per_day=" 2\t")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT shifts_per_day FROM plan_items"), [(2,)])
