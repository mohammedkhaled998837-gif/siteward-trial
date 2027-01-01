"""Plan event occurrence outside the item active window.

Hand calculation: one item active 2027-02-01..2027-02-28. An event
due 2027-01-15 (before) and one due 2027-03-15 (after) are refused
by name and store nothing; an event due 2027-02-09 (inside)
generates 1. Total occurrences after all three: exactly 1. The
boundary dates 2027-02-01 and 2027-02-28 are inside and generate.
"""

from tests.test_inspection_plan import PlanBase


class PlanEventActiveWindowTests(PlanBase):
    def _item_id(self):
        return self.sql("SELECT id FROM plan_items ORDER BY id LIMIT 1")[0][0]

    def test_event_outside_active_window_refused_nothing_stored(self):
        self.assertTrue(self.item()[0].startswith("303"))
        item_id = self._item_id()
        for due in ("2027-01-15", "2027-03-15"):
            _s, _h, body = self.c.post(
                f"/plan/items/{item_id}/event",
                {"due_date": due, "trigger": "rainstorm"},
            )
            self.assertIn(due, body)
            self.assertIn("2027-02-01", body)
            self.assertIn("2027-02-28", body)
            self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(0,)])
        _s, _h, body = self.c.post(
            f"/plan/items/{item_id}/event",
            {"due_date": "2027-02-09", "trigger": "rainstorm"},
        )
        self.assertIn("1 generated", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(1,)])
        for due in ("2027-02-01", "2027-02-28"):
            _s, _h, body = self.c.post(
                f"/plan/items/{item_id}/event",
                {"due_date": due, "trigger": "rainstorm"},
            )
            self.assertIn("1 generated", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(3,)])
