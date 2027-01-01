"""GFCI item/test withdraw and restore stay in history.

Hand calculation first (today 2027-01-11):
- GF-8400 in service 2027-01-04, interval 1 month, pass test
  2027-01-04 -> next due 2027-02-04, live 1, overdue 0, never 0.
- Withdraw that test: never tested 1 again, due still 2027-02-04
  (in service + interval). Restore it: never 0, due 2027-02-04,
  counted once, and both events stay named on the detail screen.
- Withdraw the item: live 0. Restore it: live 1, due unchanged,
  both events named on the detail screen and in the CSV
  correction_note. A second withdrawal leaves three item events.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciWithdrawHistoryWd8400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "North8400",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-8400",
                "site_id": "1",
                "location": "Gate cabin8400",
                "description": "GFCI receptacle8400",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Nadia8400",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM gfci_items")[0][0])
        self.post_ok(
            f"/gfci/{self.pk}",
            {
                "form": "test",
                "tested_date": "2027-01-04",
                "tested_by": "Nadia8400",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        self.test_pk = int(self.sql("SELECT id FROM gfci_tests")[0][0])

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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def act(self, form: str, reason: str, actor: str, **extra: str) -> None:
        fields = {
            "form": form,
            "reason": reason,
            "actor": actor,
            "event_date": "2027-01-11",
        }
        fields.update(extra)
        self.post_ok(f"/gfci/{self.pk}", fields)

    def test_withdraw_restore_history_kept(self) -> None:
        body = self.get_ok("/gfci")
        self.assertIn("Live items: 1", body)
        self.assertIn("never tested: 0", body)
        self.assertIn("2027-02-04", body)

        # Test withdraw/restore: counts move once, history stays.
        self.act(
            "withdraw_test",
            "entered twice8400",
            "Mona8400",
            test_id=str(self.test_pk),
        )
        body = self.get_ok("/gfci")
        self.assertIn("never tested: 1", body)
        self.assertIn("2027-02-04", body)
        self.act(
            "restore_test",
            "meter log confirmed8400",
            "Omar8400",
            test_id=str(self.test_pk),
        )
        body = self.get_ok("/gfci")
        self.assertIn("never tested: 0", body)
        detail = self.get_ok(f"/gfci/{self.pk}")
        self.assertIn("entered twice8400", detail)
        self.assertIn("Mona8400", detail)
        self.assertIn("meter log confirmed8400", detail)
        self.assertIn("Omar8400", detail)
        self.assertIn("[standing]", detail)

        # Item withdraw/restore: live moves once, history stays.
        self.act("withdraw", "removed twice8400", "Mona8400")
        body = self.get_ok("/gfci")
        self.assertIn("Live items: 0", body)
        self.act("restore", "tag confirmed8400", "Omar8400")
        body = self.get_ok("/gfci")
        self.assertIn("Live items: 1", body)
        self.assertIn("2027-02-04", body)
        detail = self.get_ok(f"/gfci/{self.pk}")
        self.assertIn("removed twice8400", detail)
        self.assertIn("tag confirmed8400", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/gfci.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "live")
        self.assertIn("removed twice8400", rows[0]["correction_note"])
        self.assertIn("Mona8400", rows[0]["correction_note"])
        self.assertIn("tag confirmed8400", rows[0]["correction_note"])
        self.assertIn("Omar8400", rows[0]["correction_note"])

        # Second withdrawal: three item events named in order in the
        # history (the status line also names the standing reason).
        self.act("withdraw", "wrong area8400", "Mona8400")
        detail = self.get_ok(f"/gfci/{self.pk}")
        for text in ("removed twice8400", "tag confirmed8400", "wrong area8400"):
            self.assertIn(text, detail)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/gfci.csv"))))
        note = rows[0]["correction_note"]
        self.assertLess(
            note.index("removed twice8400"), note.index("tag confirmed8400")
        )
        self.assertLess(note.index("tag confirmed8400"), note.index("wrong area8400"))


if __name__ == "__main__":
    unittest.main()
