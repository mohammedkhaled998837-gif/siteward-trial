"""Heat reading withdraw/restore history kept.

Hand calculation first (today 2027-07-11):
- Band B7000: WBGT >= 28 C -> 45 work / 15 rest.
- H-7000 measured 2027-07-11 11:00: WBGT 29.5 + clothing
  adjustment 0.5 = effective 30.0 -> 45/15, status recorded.
- Withdraw (entered-twice7000, Mona7000): status withdrawn.
- Restore (meter-log-confirmed7000, Omar7000): status
  recorded, effective 30.0 and 45/15 stand once, and the
  detail page and CSV correction_note name both events with
  reasons and actors.
- Second withdraw (wrong-area7000, Mona7000): withdrawn
  again, all three events stay named.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatWithdrawHistoryWd7000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Site7000",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/heat",
            {
                "form": "band",
                "band_id": "B7000",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water7000",
            },
        )
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": "H-7000",
                "site_id": "1",
                "area": "Deck7000",
                "measured_at": "2027-07-11 11:00",
                "wbgt": "29.5",
                "unit": "C",
                "workload": "heavy7000",
                "clothing_adjustment": "0.5",
                "measured_by": "Dina7000",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def transition(self, form: str, reason: str, actor: str) -> None:
        status, _h, body = self.c.post(
            "/heat/1",
            {
                "form": form,
                "reason": reason,
                "actor": actor,
                "event_date": "2027-07-11",
            },
        )
        self.assertTrue(status.startswith("303"), (form, status, body[-400:]))

    def test_withdraw_restore_history_kept(self) -> None:
        self.transition("withdraw", "entered-twice7000", "Mona7000")
        detail = self.get_ok("/heat/1")
        self.assertIn("Status <b>withdrawn</b>", detail)
        self.assertIn("entered-twice7000", detail)

        self.transition("restore", "meter-log-confirmed7000", "Omar7000")
        detail = self.get_ok("/heat/1")
        self.assertIn("Status <b>recorded</b>", detail)
        self.assertIn("effective WBGT 30.0", detail)
        self.assertIn("45 work / 15 rest", detail)
        for needle in (
            "entered-twice7000",
            "Mona7000",
            "meter-log-confirmed7000",
            "Omar7000",
        ):
            self.assertIn(needle, detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/heat.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "recorded")
        self.assertEqual(rows[0]["effective_wbgt"], "30.0")
        for needle in ("entered-twice7000", "meter-log-confirmed7000"):
            self.assertIn(needle, rows[0]["correction_note"])

        self.transition("withdraw", "wrong-area7000", "Mona7000")
        detail = self.get_ok("/heat/1")
        self.assertIn("Status <b>withdrawn</b>", detail)
        for needle in (
            "entered-twice7000",
            "meter-log-confirmed7000",
            "wrong-area7000",
        ):
            self.assertIn(needle, detail)


if __name__ == "__main__":
    unittest.main()
