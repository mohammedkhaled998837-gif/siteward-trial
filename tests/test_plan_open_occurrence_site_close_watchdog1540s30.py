"""Open plan occurrence due after closure strands at site close.

Hand numbers first: today 2027-04-15. Riverside Tower and North
Depot opened 2027-01-01. Each has one weekly (Monday) plan item
active 2027-02-01..2027-02-28; February 2027 Mondays are
01, 08, 15, 22, so generating February makes 4 open occurrences
per site, 8 in all.

Riverside: cancel the occurrences due 08, 15 and 22 (open 1,
cancelled 3); closing the site 2027-02-10 stands, because a
cancelled occurrence authorizes nothing. Restoring the cancelled
occurrence due 2027-02-15 is refused naming Riverside Tower and
2027-02-10 and it stays cancelled; restoring the one due
2027-02-08, inside the site's life, stands (open 2).

North: closing 2027-02-10 with occurrences due 15 and 22 still
open is refused naming 2 records, latest plan occurrence
due 2027-02-22, and
the site stays open. Cancelling those two first, the same
closure stands.
"""

from tests.test_inspection_plan import PlanBase


class PlanOpenOccurrenceSiteCloseWatchdog1540s30Tests(PlanBase):
    def _occurrence_id(self, site_id: int, due: str) -> int:
        return int(
            self.sql(
                "SELECT o.id FROM plan_occurrences o "
                "JOIN plan_items i ON i.id=o.item_id "
                "WHERE i.site_id=? AND o.due_date=?",
                (site_id, due),
            )[0][0]
        )

    def _statuses(self, site_id: int) -> list[tuple[str, str]]:
        return [
            (str(due), str(status))
            for due, status in self.sql(
                "SELECT o.due_date,o.status FROM plan_occurrences o "
                "JOIN plan_items i ON i.id=o.item_id "
                "WHERE i.site_id=? ORDER BY o.due_date",
                (site_id,),
            )
        ]

    def _close(self, site_id: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-02-10", "closure_reason": "finished1540s30"},
        )
        return str(status), str(body)

    def test_open_occurrence_due_after_closure(self) -> None:
        self.assertTrue(self.item()[0].startswith("303"))
        self.assertTrue(
            self.item(site_id=str(self.north), title="North weekly inspection1540s30")[
                0
            ].startswith("303")
        )
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("8 generated", body)
        self.assertEqual(
            self._statuses(self.riv),
            [
                ("2027-02-01", "open"),
                ("2027-02-08", "open"),
                ("2027-02-15", "open"),
                ("2027-02-22", "open"),
            ],
        )

        for due in ("2027-02-08", "2027-02-15", "2027-02-22"):
            occ = self._occurrence_id(self.riv, due)
            status, _h, body = self.c.post(
                f"/plan/occurrences/{occ}/cancel", {"reason": "called off1540s30"}
            )
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self._close(self.riv)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        occ15 = self._occurrence_id(self.riv, "2027-02-15")
        _s, _h, body = self.c.post(
            f"/plan/occurrences/{occ15}/restore", {"reason": "needed1540s30"}
        )
        self.assertIn("Riverside Tower", body)
        self.assertIn("2027-02-10", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self._statuses(self.riv),
            [
                ("2027-02-01", "open"),
                ("2027-02-08", "cancelled"),
                ("2027-02-15", "cancelled"),
                ("2027-02-22", "cancelled"),
            ],
        )
        occ08 = self._occurrence_id(self.riv, "2027-02-08")
        status, _h, body = self.c.post(
            f"/plan/occurrences/{occ08}/restore", {"reason": "needed1540s30"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

        status, body = self._close(self.north)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("plan occurrence due", body)
        self.assertIn("2 existing record(s)", body)
        self.assertIn("2027-02-22", body)
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=?", (self.north,)),
            [("",)],
        )
        for due in ("2027-02-15", "2027-02-22"):
            occ = self._occurrence_id(self.north, due)
            status, _h, body = self.c.post(
                f"/plan/occurrences/{occ}/cancel", {"reason": "called off1540s30"}
            )
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self._close(self.north)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
