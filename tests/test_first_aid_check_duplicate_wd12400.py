"""Identical live first-aid check resubmitted refused (wd12400).

Hand calculation first (today 2027-01-11): FA-12400 placed
2026-12-28, interval 7 days, complete check 2027-01-04 by
Mona12400: due 2027-01-11, live checks 1, complete 1.
Resubmitting the identical check (checker respelled) must be
refused naming the standing check and live stays 1. A different
checker the same day is accepted: live 2. After withdrawing
Mona12400's check, re-recording it is accepted because a
withdrawn check does not block: live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidCheckDuplicateWd12400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Aid Site12400",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-12400",
                "site_id": "1",
                "location": "Gate cabin12400",
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana12400",
                "placed_date": "2026-12-28",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM first_aid_kits WHERE kit_id='FA-12400'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def check(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "check",
            "checked_date": "2027-01-04",
            "checked_by": "Mona12400",
            "result": "complete",
            "missing_items": "",
            "notes": "sealed12400",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/first-aid/{self.pk}", fields)
        return str(status), str(body)

    def live(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM first_aid_checks WHERE kit_pk=? AND withdrawn=0",
                (self.pk,),
            )[0][0]
        )

    def test_identical_live_check_refused_counts_stand(self) -> None:
        status, _body = self.check()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, body = self.check(checked_by="  mona12400 ")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Mona12400", body)
        self.assertIn("2027-01-04", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.check(checked_by="Omar12400")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        mona_id = int(
            self.sql(
                "SELECT id FROM first_aid_checks WHERE kit_pk=? "
                "AND checked_by='Mona12400'",
                (self.pk,),
            )[0][0]
        )
        self.post_ok(
            f"/first-aid/{self.pk}",
            {
                "form": "withdraw_check",
                "check_id": str(mona_id),
                "reason": "entered twice12400",
                "actor": "Ana12400",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.live(), 1)
        status, _body = self.check()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
