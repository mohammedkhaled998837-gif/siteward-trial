"""Monthly plan never comes due before its anchor date.

Hand expectation: a monthly inspection first due (anchored)
2027-03-15, active 2027-02-01 to 2027-04-30, generates no
February occurrence, one due 2027-03-15 and one due
2027-04-15. A crane item anchored the same day likewise has
no February monthly occurrence and one on 2027-03-15.
"""

from tests.test_inspection_plan import PlanBase


class MonthlyBeforeAnchorTest(PlanBase):
    def test_no_due_before_anchor(self):
        status, _h, _b = self.item(
            title="Monthly anchored March1153",
            frequency_kind="monthly",
            anchor_date="2027-03-15",
            calendar="calendar",
            active_from="2027-02-01",
            active_to="2027-04-30",
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.item(
            title="Crane anchored March1153",
            item_type="crane",
            basis="29 CFR 1926.1412(e)",
            frequency_kind="crane",
            anchor_date="2027-03-15",
            calendar="calendar",
            active_from="2027-02-01",
            active_to="2027-04-30",
        )
        self.assertTrue(status.startswith("303"), status)
        self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM plan_occurrences o "
                "JOIN plan_items i ON i.id=o.item_id "
                "WHERE i.title='Monthly anchored March1153'"
            ),
            [(0,)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM plan_occurrences WHERE shift='monthly'"),
            [(0,)],
        )
        self.c.post("/plan/generate", {"month": "2027-03"})
        self.c.post("/plan/generate", {"month": "2027-04"})
        self.assertEqual(
            self.sql(
                "SELECT o.due_date FROM plan_occurrences o "
                "JOIN plan_items i ON i.id=o.item_id "
                "WHERE i.title='Monthly anchored March1153' "
                "ORDER BY o.due_date"
            ),
            [("2027-03-15",), ("2027-04-15",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT due_date FROM plan_occurrences "
                "WHERE shift='monthly' ORDER BY due_date"
            ),
            [("2027-03-15",), ("2027-04-15",)],
        )
