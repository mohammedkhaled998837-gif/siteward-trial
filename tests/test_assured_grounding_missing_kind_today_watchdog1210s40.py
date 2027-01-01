"""Assured-grounding item missing a required test kind on Today.

Hand first, today 2027-01-11, site opened 2026-12-01, every
item interval 3 months:
- AG-1210S40 assured grounding, in service 2027-01-06,
  continuity pass 2027-01-10, correct attachment never
  recorded: due min(2027-04-10, 2027-04-06) = 2027-04-06, yet
  named on Today, correct attachment never tested (due before
  first use, 1926.404(b)(1)(iii)(E)).
- AG2-1210S40 assured, in service 2027-01-11, no tests: named
  from its in-service day, both kinds never tested.
- AG3-1210S40 assured, in service 2027-01-06, both kinds pass
  2027-01-10: due 2027-04-10, absent.
- AG4-1210S40 assured, in service 2027-01-06, both pass
  2027-01-08, correct-attachment test then withdrawn: named
  again.
- AG5-1210S40 assured, in service 2027-01-06, no tests, item
  withdrawn: absent.
- GF-1210S40 GFCI route, in service 2027-01-06, no test: due
  2027-04-06 by its entered interval, absent.
- Correct-attachment pass AG-1210S40 on 2027-01-11: it leaves;
  AG2/AG4 remain.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class AssuredGroundingMissingKindTodayWatchdog1210s40Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S40",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def pk(self, item_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM gfci_items WHERE item_id=?", (item_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def add(self, item_id: str, route: str, in_service: str, location: str) -> None:
        self.post_ok(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": "1",
                "location": location,
                "description": "Cord set1210S40",
                "protection_kind": route,
                "fixed_not_exposed": "no",
                "competent_person": "Ana1210S40",
                "in_service_date": in_service,
                "test_interval_months": "3",
                "notes": "",
            },
        )

    def record(self, item_id: str, kind: str, when: str) -> int:
        self.post_ok(
            f"/gfci/{self.pk(item_id)}",
            {
                "form": "test",
                "tested_date": when,
                "tested_by": "Ana1210S40",
                "test_kind": kind,
                "trigger": "first_use",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT MAX(id) FROM gfci_tests WHERE item_pk=?",
            (self.pk(item_id),),
        ).fetchone()
        conn.close()
        return int(row[0])

    def today_card(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        start = body.find("GFCI tests overdue or do not use")
        self.assertNotEqual(start, -1, body[-2000:])
        return body[start : body.find("</div>", start)]

    def test_missing_required_kind_named_until_recorded(self) -> None:
        self.add("AG-1210S40", "assured_grounding", "2027-01-06", "Gate cabin")
        self.add("AG2-1210S40", "assured_grounding", "2027-01-11", "North cabin")
        self.add("AG3-1210S40", "assured_grounding", "2027-01-06", "East cabin")
        self.add("AG4-1210S40", "assured_grounding", "2027-01-06", "West cabin")
        self.add("AG5-1210S40", "assured_grounding", "2027-01-06", "Roof cabin")
        self.add("GF-1210S40", "gfci", "2027-01-06", "South cabin")
        self.record("AG-1210S40", "continuity", "2027-01-10")
        self.record("AG3-1210S40", "continuity", "2027-01-10")
        self.record("AG3-1210S40", "correct_attachment", "2027-01-10")
        self.record("AG4-1210S40", "continuity", "2027-01-08")
        gone = self.record("AG4-1210S40", "correct_attachment", "2027-01-08")
        self.post_ok(
            f"/gfci/{self.pk('AG4-1210S40')}",
            {
                "form": "withdraw_test",
                "test_id": str(gone),
                "reason": "wrong cord set1210S40",
                "actor": "Ana1210S40",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/gfci/{self.pk('AG5-1210S40')}",
            {
                "form": "withdraw",
                "reason": "removed1210S40",
                "actor": "Ana1210S40",
                "event_date": "2027-01-11",
            },
        )

        card = self.today_card()
        self.assertIn("AG-1210S40", card)
        self.assertIn("correct attachment never tested", card)
        self.assertIn("in service 2027-01-06", card)
        self.assertIn("AG2-1210S40", card)
        self.assertIn("continuity never tested", card)
        self.assertIn("AG4-1210S40", card)
        self.assertNotIn("AG3-1210S40", card)
        self.assertNotIn("AG5-1210S40", card)
        self.assertNotIn("GF-1210S40", card)

        self.record("AG-1210S40", "correct_attachment", "2027-01-11")
        card = self.today_card()
        self.assertNotIn("AG-1210S40", card)
        self.assertIn("AG2-1210S40", card)
        self.assertIn("AG4-1210S40", card)


if __name__ == "__main__":
    unittest.main()
