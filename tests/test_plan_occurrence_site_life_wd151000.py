"""Plan occurrence completed outside its site's life is refused.

Hand calculation first (today 2027-01-11): Alpha151000 opened
2026-12-01, Beta151000 opened 2027-01-05. Alpha151000 has a
weekly Monday plan item and Beta151000 a weekly Tuesday one,
both active 2027-01-04 to 2027-01-31; January 2027 Mondays
are 4, 11, 18, 25 and Tuesdays 5, 12, 19, 26, so generating
2027-01 makes 4 occurrences per item, 8 in total (generation
clips due dates outside a site's life, so no occurrence is
due before Beta151000 opened). Completing Beta151000's
2027-01-05 occurrence on 2027-01-04, before Beta151000
opened 2027-01-05, is refused naming Beta151000 and
2027-01-05; completing it on 2027-01-05 stands (completed
1). Alpha151000's later occurrences (2027-01-11, 18, 25)
are cancelled as the site is closing, so closing
Alpha151000 on 2027-01-08 stands (an open occurrence due
after closure would block it); completing Alpha151000's
still-open 2027-01-04 occurrence on 2027-01-11, after
closure, is refused naming Alpha151000 and 2027-01-08; it
stays open and completed stays 1. Completing Beta151000's
2027-01-12 occurrence on 2027-01-11 stands (completed 2).
Cancelling Beta151000's 2027-01-19 and 2027-01-26
occurrences leaves the 2027-01-11 completion the record a
2027-01-08 closure would strand, so closing Beta151000 at
2027-01-08 is refused naming the plan occurrence and
2027-01-11 and Beta151000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanOccurrenceSiteLifeWd151000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha151000", "2026-12-01"),
            ("Beta151000", "2027-01-05"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        for site_id, title, weekday in (
            ("1", "Weekly guardrail check151000", "0"),
            ("2", "Weekly scaffold check151000", "1"),
        ):
            self.post_ok(
                "/plan/items",
                {
                    "site_id": site_id,
                    "area": "Bay151000",
                    "title": title,
                    "item_type": "general",
                    "basis": "owner",
                    "frequency_kind": "weekly",
                    "weekday": weekday,
                    "interval_days": "",
                    "anchor_date": "",
                    "shifts_per_day": "1",
                    "calendar": "working",
                    "owner": "Nadia151000",
                    "competence_recorded": "yes",
                    "active_from": "2027-01-04",
                    "active_to": "2027-01-31",
                    "plan_version": "1",
                    "shift_duty_cover": "",
                },
            )
        status, _h, body = self.c.post("/plan/generate", {"month": "2027-01"})
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("8 generated", body)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def completed(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM plan_occurrences WHERE status='completed'"
        )

    def occurrence(self, site_id: int, due: str) -> int:
        rows = self.sql(
            "SELECT o.id FROM plan_occurrences o "
            "JOIN plan_items i ON i.id=o.item_id "
            f"WHERE i.site_id={site_id} AND o.due_date='{due}'"
        )
        self.assertEqual(len(rows), 1, rows)
        return int(rows[0][0])

    def complete(self, occ_id: int, day: str) -> dict[str, str]:
        return {"completed_date": day, "completed_by": "Nadia151000"}

    def test_completion_outside_site_life_refused(self) -> None:
        beta_first = self.occurrence(2, "2027-01-05")
        self.refused(
            f"/plan/occurrences/{beta_first}/complete",
            self.complete(beta_first, "2027-01-04"),
            "Beta151000",
            "2027-01-05",
        )
        self.assertEqual(self.completed(), [(0,)])
        self.post_ok(
            f"/plan/occurrences/{beta_first}/complete",
            self.complete(beta_first, "2027-01-05"),
        )
        self.assertEqual(self.completed(), [(1,)])

        for due in ("2027-01-11", "2027-01-18", "2027-01-25"):
            occ = self.occurrence(1, due)
            self.post_ok(
                f"/plan/occurrences/{occ}/cancel",
                {"reason": "site closing151000"},
            )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished151000"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-08",)],
        )
        alpha_first = self.occurrence(1, "2027-01-04")
        self.refused(
            f"/plan/occurrences/{alpha_first}/complete",
            self.complete(alpha_first, "2027-01-11"),
            "Alpha151000",
            "2027-01-08",
        )
        self.assertEqual(self.completed(), [(1,)])
        self.assertEqual(
            self.sql(f"SELECT status FROM plan_occurrences WHERE id={alpha_first}"),
            [("open",)],
        )

        beta_second = self.occurrence(2, "2027-01-12")
        self.post_ok(
            f"/plan/occurrences/{beta_second}/complete",
            self.complete(beta_second, "2027-01-11"),
        )
        self.assertEqual(self.completed(), [(2,)])
        for due in ("2027-01-19", "2027-01-26"):
            occ = self.occurrence(2, due)
            self.post_ok(
                f"/plan/occurrences/{occ}/cancel",
                {"reason": "work finished151000"},
            )
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished151000"},
            "plan occurrence",
            "2027-01-11",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
