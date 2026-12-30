"""Fall protection board over work-at-height areas.

Hand calculation first (today 2027-03-10, interval entered per
area, next due = last ready check + interval):
- FB-A opened 03-01, interval 7, ready 03-08 -> ready,
  next due 2027-03-15.
- FB-B opened 03-01, interval 7, ready 03-03 -> check due
  today (03-03 + 7 = 03-10), not ready.
- FB-C opened 02-20, interval 7, ready 02-27 -> overdue,
  due 03-06, 4 days past.
- FB-D opened 03-06, never checked -> never checked, waited
  4 days (today minus opened).
- FB-E opened 03-01, not-ready 03-09 "guardrail missing at
  edge" -> not ready only, named.
- FB-F opened 03-12 -> not yet opened, outside the share.
- FB-G opened 03-01, ready 03-09, withdrawn -> withdrawn.
Live 5 = ready 1 + due today 1 + overdue 1 + never 1 +
not ready 1; not yet opened 1, withdrawn 1, ready share
1/5 = 20.00%.
Inline ready check of FB-C on 03-10 from the board ->
ready 2, overdue 0, share 40.00%, next due 2027-03-17.
Refusals store nothing: not-ready without findings, duplicate
area ID (any case), duplicate live location on the site, blank
protection system, blank/zero interval, check before opened,
future check, check on withdrawn area, unknown area 404.
Correcting FB-B interval 7 -> 14 with a reason makes it ready
(due 03-17) and keeps old -> new; withdrawing that check
returns FB-B to never checked; restoring it makes it ready
again. CSV header + 7 rows in board order, formula escaped.
Empty board: ready share undefined.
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


class FallBoard3252Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.post_ok(
            "/sites",
            {
                "name": "Fall Site3252",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-02-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("400"), (path, status, body[-400:]))
        self.assertIn(needle, body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, **over: str) -> None:
        fields = {
            "area_id": "FB-A",
            "site_id": "1",
            "location": "Roof edge A",
            "protection_system": "guardrail system",
            "competent_person": "Dana",
            "check_interval_days": "7",
            "opened_date": "2027-03-01",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/fall-board", fields)

    def pk(self, area_id: str) -> int:
        return int(
            self.sql("SELECT id FROM fall_areas WHERE area_id=?", (area_id,))[0][0]
        )

    def check(self, area_id: str, **over: str) -> None:
        fields = {
            "check_id": f"FC-{area_id}",
            "checked_date": "2027-03-08",
            "checked_by": "Dana",
            "result": "ready",
            "findings": "",
        }
        fields.update(over)
        self.post_ok(f"/fall-board/{self.pk(area_id)}/check", fields)

    def seed(self) -> None:
        self.add()  # FB-A
        self.check("FB-A")
        self.add(area_id="FB-B", location="Roof edge B")
        self.check("FB-B", checked_date="2027-03-03")
        self.add(area_id="FB-C", location="=Roof edge C", opened_date="2027-02-20")
        self.check("FB-C", checked_date="2027-02-27")
        self.add(area_id="FB-D", location="Roof edge D", opened_date="2027-03-06")
        self.add(area_id="FB-E", location="Roof edge E")
        self.check(
            "FB-E",
            checked_date="2027-03-09",
            result="not_ready",
            findings="guardrail missing at edge",
        )
        self.add(area_id="FB-F", location="Roof edge F", opened_date="2027-03-12")
        self.add(area_id="FB-G", location="Roof edge G")
        self.check("FB-G", checked_date="2027-03-09")
        self.post_ok(
            f"/fall-board/{self.pk('FB-G')}",
            {
                "form": "withdraw",
                "reason": "area closed",
                "actor": "Dana",
                "event_date": "2027-03-10",
            },
        )

    def test_board_counts_inline_check_and_csv(self) -> None:
        self.seed()
        body = self.get_ok("/fall-board")
        for needle in (
            "Live fall-protection areas: 5",
            "ready: 1",
            "check due today: 1",
            "overdue: 1",
            "never checked: 1",
            "not ready: 1",
            "not yet opened: 1",
            "withdrawn: 1",
            "ready share: 20.00%",
            "2027-03-15",
            "guardrail missing at edge",
            "Fall protection board",
        ):
            self.assertIn(needle, body)
        # Inline ready check of the overdue area from the board.
        self.check("FB-C", check_id="FC-C2", checked_date="2027-03-10")
        body = self.get_ok("/fall-board")
        self.assertIn("ready: 2", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("ready share: 40.00%", body)
        self.assertIn("2027-03-17", body)
        # CSV: header + 7 rows, formula location escaped.
        status, _h, text = self.c.request("GET", "/fall-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows[0][0], "area_id")
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Roof edge C", flat)
        self.assertNotIn("=Roof edge C", flat)

    def test_refusals_store_nothing_and_corrections(self) -> None:
        self.seed()
        areas = self.sql("SELECT COUNT(*) FROM fall_areas")[0][0]
        checks = self.sql("SELECT COUNT(*) FROM fall_area_checks")[0][0]
        base = {
            "area_id": "FB-X",
            "site_id": "1",
            "location": "Roof edge X",
            "protection_system": "safety net",
            "competent_person": "Dana",
            "check_interval_days": "7",
            "opened_date": "2027-03-01",
            "notes": "",
        }
        self.post_refused(
            "/fall-board", {**base, "area_id": "fb-a"}, "already on the board"
        )
        self.post_refused(
            "/fall-board",
            {**base, "location": "roof edge a"},
            "already has a live fall-protection area",
        )
        self.post_refused(
            "/fall-board", {**base, "protection_system": ""}, "protection_system"
        )
        self.post_refused(
            "/fall-board", {**base, "check_interval_days": ""}, "check_interval_days"
        )
        self.post_refused(
            "/fall-board", {**base, "check_interval_days": "0"}, "check_interval_days"
        )
        check = {
            "check_id": "FC-X",
            "checked_date": "2027-03-10",
            "checked_by": "Dana",
            "result": "not_ready",
            "findings": "",
        }
        self.post_refused(f"/fall-board/{self.pk('FB-A')}/check", check, "findings")
        self.post_refused(
            f"/fall-board/{self.pk('FB-A')}/check",
            {**check, "result": "ready", "checked_date": "2027-02-01"},
            "before the area opened",
        )
        self.post_refused(
            f"/fall-board/{self.pk('FB-A')}/check",
            {**check, "result": "ready", "checked_date": "2027-03-11"},
            "future",
        )
        self.post_refused(
            f"/fall-board/{self.pk('FB-G')}/check",
            {**check, "result": "ready"},
            "withdrawn",
        )
        status, _h, _b = self.c.request("GET", "/fall-board/9999")
        self.assertTrue(status.startswith("404"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fall_areas")[0][0], areas)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_area_checks")[0][0], checks
        )
        # Correct FB-B interval 7 -> 14: ready again, old -> new kept.
        self.post_ok(
            f"/fall-board/{self.pk('FB-B')}",
            {
                "form": "correct",
                "location": "Roof edge B",
                "protection_system": "guardrail system",
                "competent_person": "Dana",
                "check_interval_days": "14",
                "opened_date": "2027-03-01",
                "notes": "",
                "reason": "company rule changed",
                "actor": "Dana",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/fall-board")
        self.assertIn("ready: 2", body)
        self.assertIn("check due today: 0", body)
        detail = self.get_ok(f"/fall-board/{self.pk('FB-B')}")
        self.assertIn("check_interval_days 7 -&gt; 14", detail)
        # Withdraw FB-B's only check -> never checked; restore -> ready.
        check_pk = self.sql("SELECT id FROM fall_area_checks WHERE check_id='FC-FB-B'")[
            0
        ][0]
        self.post_ok(
            f"/fall-board/{self.pk('FB-B')}",
            {
                "form": "check_withdraw",
                "check_pk": str(check_pk),
                "reason": "wrong area",
                "actor": "Dana",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/fall-board")
        self.assertIn("never checked: 2", body)
        self.post_ok(
            f"/fall-board/{self.pk('FB-B')}",
            {
                "form": "check_restore",
                "check_pk": str(check_pk),
                "reason": "it was right",
                "actor": "Dana",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/fall-board")
        self.assertIn("ready: 2", body)
        self.assertIn("never checked: 1", body)

    def test_empty_board_share_undefined(self) -> None:
        body = self.get_ok("/fall-board")
        self.assertIn("Live fall-protection areas: 0", body)
        self.assertIn("ready share: undefined", body)


if __name__ == "__main__":
    unittest.main()
