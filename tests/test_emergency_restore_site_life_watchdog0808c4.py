"""Emergency card restored outside site life (watchdog0808c4).

Hand calculation first (today 2027-01-11): Alpha0808 opened
2026-12-01, card EC-A0808 verified 2027-01-09 by Mona0808,
review interval 30 days. The card is withdrawn, then Alpha0808
closes 2027-01-08 (a withdrawn card does not block closure).
Restoring it is refused naming Alpha0808 and 2027-01-08; it
stays withdrawn and live cards at Alpha0808 stay 0. Control:
Beta0808 opened 2026-12-01, card EC-B0808 verified 2027-01-07
by Omar0808; withdrawn, Beta0808 closes 2027-01-08, restore
stands (inside site life): live cards at Beta0808 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EmergencyRestoreSiteLifeWatchdog0808c4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0808", "Beta0808"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def card(
        self, card_id: str, site_id: str, verified_date: str, verified_by: str
    ) -> int:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": card_id,
                "site_id": site_id,
                "assembly_point": "Gate0808",
                "reporting_means": "radio0808",
                "verified_date": verified_date,
                "verified_by": verified_by,
                "review_interval_days": "30",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM emergency_cards WHERE card_id='" + card_id + "'")[
                0
            ][0]
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/emergency-card/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0808",
                "actor": "Dana0808",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0808"},
        )

    def restore(self, pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/emergency-card/{pk}",
            {
                "form": "restore",
                "reason": "roster confirmed0808",
                "actor": "Dana0808",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.card("EC-A0808", "1", "2027-01-09", "Mona0808")
        self.withdraw(pk)
        self.close(1)
        status, body = self.restore(pk)
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0808", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM emergency_cards WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )
        pk2 = self.card("EC-B0808", "2", "2027-01-07", "Omar0808")
        self.withdraw(pk2)
        self.close(2)
        status, body = self.restore(pk2)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM emergency_cards WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
