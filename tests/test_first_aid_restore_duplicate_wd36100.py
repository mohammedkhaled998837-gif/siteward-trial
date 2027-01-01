"""Restoring a withdrawn first-aid check identical to a standing
one refused (wd36100).

Hand calculation first (today 2027-01-11): FA-36100 placed
2027-01-04, interval 7 days. Complete check 2027-01-04 by
Mona36100, notes sealed36100: standing 1, due 2027-01-11.
Withdraw it: standing 0. Record the identical check again:
accepted, standing 1. Restoring the withdrawn original must be
refused naming the standing identical check; standing stays 1.
Withdraw the standing copy, then restore the original: accepted,
standing 1, due 2027-01-11.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidRestoreDuplicateWd36100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Aid Site36100",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-36100",
                "site_id": "1",
                "location": "Gate cabin36100",
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana36100",
                "placed_date": "2027-01-04",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM first_aid_kits WHERE kit_id='FA-36100'")[0][0]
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

    def post(self, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(f"/first-aid/{self.pk}", fields)
        return str(status), str(body)

    def record_check(self) -> tuple[str, str]:
        return self.post(
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Mona36100",
                "result": "complete",
                "missing_items": "",
                "notes": "sealed36100",
            }
        )

    def withdraw_restore(self, form: str, check_id: int) -> tuple[str, str]:
        return self.post(
            {
                "form": form,
                "check_id": str(check_id),
                "reason": "entered twice36100",
                "actor": "Ana36100",
                "event_date": "2027-01-10",
            }
        )

    def standing(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM first_aid_checks WHERE kit_pk=? AND withdrawn=0",
                (self.pk,),
            )[0][0]
        )

    def test_restore_identical_standing_check_refused(self) -> None:
        status, _body = self.record_check()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 1)
        original_id = int(self.sql("SELECT id FROM first_aid_checks")[0][0])

        status, _body = self.withdraw_restore("withdraw_check", original_id)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 0)

        status, _body = self.record_check()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 1)
        copy_id = int(
            self.sql("SELECT id FROM first_aid_checks WHERE withdrawn=0")[0][0]
        )

        status, body = self.withdraw_restore("restore_check", original_id)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Mona36100", body)
        self.assertIn("2027-01-04", body)
        self.assertEqual(self.standing(), 1)

        # A different checker the same day stands beside it (2);
        # correcting that checker into Mona36100 would make the
        # identical check stand twice, so it is refused by name.
        status, _body = self.post(
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Omar36100",
                "result": "complete",
                "missing_items": "",
                "notes": "sealed36100",
            }
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 2)
        omar_id = int(
            self.sql("SELECT id FROM first_aid_checks WHERE checked_by='Omar36100'")[0][
                0
            ]
        )
        status, body = self.post(
            {
                "form": "correct_check",
                "check_id": str(omar_id),
                "checked_by": "Mona36100",
                "reason": "wrong name36100",
            }
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Mona36100", body)
        self.assertEqual(self.standing(), 2)
        status, _body = self.withdraw_restore("withdraw_check", omar_id)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 1)

        status, _body = self.withdraw_restore("withdraw_check", copy_id)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 0)
        status, _body = self.withdraw_restore("restore_check", original_id)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 1)
        _status, _h, body = self.c.request("GET", f"/first-aid/{self.pk}")
        self.assertIn("2027-01-11", body)


if __name__ == "__main__":
    unittest.main()
