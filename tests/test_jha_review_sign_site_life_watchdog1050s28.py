"""JHA review/sign-off outside site life (watchdog1050s28).

Hand calculation first (today 2027-01-11): Alpha1050S28 opened
2026-12-01; JHA-1050S28-A prepared 2027-01-05, one step, reviewed
2027-01-07, signed 2027-01-09: live 1, signed. Closing Alpha1050S28
on 2027-01-08 is refused naming the stranded sign-off 2027-01-09;
closed_date stays empty. Withdraw A (live 0), closure 2027-01-08
stands, restore refused naming Alpha1050S28 and 2027-01-08, A stays
withdrawn. Beta1050S28: JHA-1050S28-B prepared 2027-01-05, one step,
live 1 draft; Beta1050S28 closes 2027-01-08. Review dated 2027-01-09
refused, B stays draft with empty review_date; review 2027-01-08
stands. Sign dated 2027-01-09 refused, B stays reviewed with empty
sign_date; sign 2027-01-08 stands, signed, live 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaReviewSignSiteLifeWatchdog1050s28Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1050S28", "Beta1050S28"):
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

    def jha(self, jha_id: str, site_id: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": site_id,
                "task": "Deck1050S28",
                "location": "Level1050S28",
                "prepared_by": "Mona1050S28",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-05",
            },
        )
        pk = int(
            self.sql(
                "SELECT id FROM job_hazard_analyses WHERE jha_id='" + jha_id + "'"
            )[0][0]
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "add_step",
                "step": "Lift1050S28",
                "hazard": "Fall1050S28",
                "control_kind": "engineering",
                "controls": "Guardrail1050S28",
                "responsible": "Mona1050S28",
            },
        )
        return pk

    def state(self, pk: int) -> tuple[Any, ...]:
        return self.sql(
            "SELECT status, review_date, sign_date FROM job_hazard_analyses "
            f"WHERE id={pk}"
        )[0]

    def live(self, site_id: int) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM job_hazard_analyses "
                f"WHERE site_id={site_id} AND status != 'withdrawn'"
            )[0][0]
        )

    def close(self, site_id: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S28"},
        )
        return str(status), str(body)

    def test_review_and_sign_off_bind_to_site_life(self) -> None:
        pk = self.jha("JHA-1050S28-A", "1")
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Omar1050S28",
                "review_date": "2027-01-07",
                "review_notes": "checked1050S28",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Dana1050S28", "sign_date": "2027-01-09"},
        )
        self.assertEqual(self.state(pk), ("signed", "2027-01-07", "2027-01-09"))
        self.assertEqual(self.live(1), 1)
        status, body = self.close(1)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice1050S28",
                "actor": "Dana1050S28",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.live(1), 0)
        status, body = self.close(1)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            f"/jha/{pk}",
            {
                "form": "restore",
                "reason": "sheet confirmed1050S28",
                "actor": "Dana1050S28",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(str(status).startswith("303"), (status, str(body)[-400:]))
        self.assertIn("Alpha1050S28", str(body))
        self.assertIn("2027-01-08", str(body))
        self.assertEqual(self.state(pk)[0], "withdrawn")
        self.assertEqual(self.live(1), 0)

        pk_b = self.jha("JHA-1050S28-B", "2")
        self.assertEqual(self.live(2), 1)
        status, body = self.close(2)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            f"/jha/{pk_b}",
            {
                "form": "review",
                "reviewer": "Omar1050S28",
                "review_date": "2027-01-09",
                "review_notes": "checked1050S28",
            },
        )
        self.assertFalse(str(status).startswith("303"), (status, str(body)[-400:]))
        self.assertIn("Beta1050S28", str(body))
        self.assertIn("2027-01-08", str(body))
        self.assertEqual(self.state(pk_b), ("draft", "", ""))
        self.post_ok(
            f"/jha/{pk_b}",
            {
                "form": "review",
                "reviewer": "Omar1050S28",
                "review_date": "2027-01-08",
                "review_notes": "checked1050S28",
            },
        )
        status, _h, body = self.c.post(
            f"/jha/{pk_b}",
            {"form": "sign", "signer": "Dana1050S28", "sign_date": "2027-01-09"},
        )
        self.assertFalse(str(status).startswith("303"), (status, str(body)[-400:]))
        self.assertIn("Beta1050S28", str(body))
        self.assertEqual(self.state(pk_b), ("reviewed", "2027-01-08", ""))
        self.post_ok(
            f"/jha/{pk_b}",
            {"form": "sign", "signer": "Dana1050S28", "sign_date": "2027-01-08"},
        )
        self.assertEqual(self.state(pk_b), ("signed", "2027-01-08", "2027-01-08"))
        self.assertEqual(self.live(2), 1)


if __name__ == "__main__":
    unittest.main()
