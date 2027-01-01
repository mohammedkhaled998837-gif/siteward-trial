"""Plan event occurrence due outside its site's life refused.

Hand numbers first: today 2027-04-15. Riverside Tower opened
2027-01-01, plan item active 2027-02-01..2027-02-28, site closed
2027-02-10. An event due 2027-02-20 is refused naming Riverside
Tower and 2027-02-10 and stores nothing (occurrences 0); due
2027-02-10, the closure day itself, generates 1; due 2027-02-09
generates too, total 2. North Depot opened 2027-01-01 with an item
active 2026-12-01..2027-02-28: an event due 2026-12-15 is refused
naming North Depot and 2027-01-01, and due 2027-01-01, the opening
day itself, generates.
"""

from tests.test_inspection_plan import PlanBase


class PlanEventSiteLifeWatchdog1540s25Tests(PlanBase):
    def _item_id(self, site_id: int) -> int:
        return int(
            self.sql(
                "SELECT id FROM plan_items WHERE site_id=? ORDER BY id LIMIT 1",
                (site_id,),
            )[0][0]
        )

    def _event(self, item_id: int, due: str) -> str:
        _s, _h, body = self.c.post(
            f"/plan/items/{item_id}/event",
            {"due_date": due, "trigger": "rainstorm1540s25"},
        )
        return str(body)

    def test_event_due_outside_site_life_refused(self) -> None:
        self.assertTrue(self.item()[0].startswith("303"))
        self.assertTrue(
            self.item(
                site_id=str(self.north),
                title="North event inspection1540s25",
                active_from="2026-12-01",
            )[0].startswith("303")
        )
        status, _h, body = self.c.post(
            f"/sites/{self.riv}/close",
            {"closed_date": "2027-02-10", "closure_reason": "finished1540s25"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        riv_item = self._item_id(self.riv)

        body = self._event(riv_item, "2027-02-20")
        self.assertIn("Riverside Tower", body)
        self.assertIn("2027-02-10", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(0,)])

        self.assertIn("1 generated", self._event(riv_item, "2027-02-10"))
        self.assertIn("1 generated", self._event(riv_item, "2027-02-09"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(2,)])

        north_item = self._item_id(self.north)
        body = self._event(north_item, "2026-12-15")
        self.assertIn("North Depot", body)
        self.assertIn("2027-01-01", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(2,)])
        self.assertIn("1 generated", self._event(north_item, "2027-01-01"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(3,)])
