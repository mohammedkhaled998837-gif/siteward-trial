"""GFCI / assured grounding test log.

Hand calculation first (today 2027-03-15):
- GF-1 gfci, interval 1 month, in service 2027-02-15,
  trip test pass 2027-02-15 -> due 2027-03-15, due today,
  not overdue.
- AG-1 assured grounding, not fixed, interval 3 months,
  in service 2026-12-01, continuity pass 2026-12-10 ->
  continuity due 2027-03-10; correct attachment never
  recorded, due from in-service 2027-03-01, so the item is
  due 2027-03-01, overdue by 14 days.
- AG-2 assured grounding, fixed not exposed, interval 6,
  in service 2026-09-20, never tested -> due 2027-03-20,
  never tested, interval within the 6-month cap.
- AG-3 assured grounding, not fixed, interval 4 months
  (flagged: over the 3-month cap in 1926.404(b)(1)(iii)
  (E)(4)), in service 2027-03-01, fail 2027-03-02 with
  defect named -> do not use, due 2027-07-01.
- Live 4, overdue 1, do-not-use 1, never tested 1.
- Retest AG-1 both kinds pass 2027-03-15 -> due
  2027-06-15, overdue 0; withdraw the continuity retest ->
  continuity due 2027-03-10 again, overdue 1; restore -> 0.
- Correct GF-1 interval 1 -> 2 -> due 2027-04-15.
- Withdraw AG-2 -> live 3, never tested 0; restore ->
  live 4, never tested 1.
- Export header + 4 rows, formula cell escaped.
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


class Gfci3031Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 15)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site3031",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                # Opened before AG-2 entered service (2026-09-20);
                # an item dated before opening is now refused.
                "opened_date": "2026-09-01",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, **over: str) -> None:
        fields = {
            "item_id": "GF-1",
            "site_id": "1",
            "location": "Gate cabin",
            "description": "GFCI receptacle, temp power",
            "protection_kind": "gfci",
            "fixed_not_exposed": "no",
            "competent_person": "Ana3031",
            "in_service_date": "2027-02-15",
            "test_interval_months": "1",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/gfci", fields)

    def pk(self, item_id: str) -> int:
        return int(
            self.sql("SELECT id FROM gfci_items WHERE item_id=?", (item_id,))[0][0]
        )

    def record_test(self, item_id: str, **over: str) -> None:
        fields = {
            "form": "test",
            "tested_date": "2027-02-15",
            "tested_by": "Ana3031",
            "test_kind": "gfci_trip",
            "trigger": "periodic",
            "result": "pass",
            "defect": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok(f"/gfci/{self.pk(item_id)}", fields)

    def test_log_overdue_do_not_use_never_tested_export(self) -> None:
        self.add()
        self.record_test("GF-1")
        self.add(
            item_id="AG-1",
            location="=SUM(A1) store",
            description="cord set 50 ft",
            protection_kind="assured_grounding",
            in_service_date="2026-12-01",
            test_interval_months="3",
        )
        self.record_test(
            "AG-1",
            tested_date="2026-12-10",
            test_kind="continuity",
            trigger="first_use",
        )
        self.add(
            item_id="AG-2",
            location="Tower base",
            description="fixed receptacle",
            protection_kind="assured_grounding",
            fixed_not_exposed="yes",
            in_service_date="2026-09-20",
            test_interval_months="6",
        )
        self.add(
            item_id="AG-3",
            location="Deck 2",
            description="cord set 25 ft",
            protection_kind="assured_grounding",
            in_service_date="2027-03-01",
            test_interval_months="4",
        )
        self.record_test(
            "AG-3",
            tested_date="2027-03-02",
            test_kind="continuity",
            trigger="first_use",
            result="fail",
            defect="ground pin missing",
        )

        body = self.get_ok("/gfci")
        self.assertIn("Live items: 4", body)
        self.assertIn("overdue tests: 1", body)
        self.assertIn("do not use: 1", body)
        self.assertIn("never tested: 1", body)
        self.assertIn("2027-03-15", body)
        self.assertIn("due today", body)
        self.assertIn("overdue by 14 days", body)
        self.assertIn("2027-03-20", body)
        self.assertIn("ground pin missing", body)
        self.assertIn("1926.404", body)
        self.assertIn("longer than the 3-month", body)

        # Retest AG-1 both required kinds: overdue clears;
        # withdraw the continuity retest brings it back.
        self.record_test("AG-1", tested_date="2027-03-15", test_kind="continuity")
        self.record_test(
            "AG-1", tested_date="2027-03-15", test_kind="correct_attachment"
        )
        body = self.get_ok("/gfci")
        self.assertIn("overdue tests: 0", body)
        self.assertIn("2027-06-15", body)
        test_pk = self.sql(
            "SELECT MAX(id) FROM gfci_tests WHERE item_pk=? AND test_kind='continuity'",
            (self.pk("AG-1"),),
        )[0][0]
        self.post_ok(
            f"/gfci/{self.pk('AG-1')}",
            {
                "form": "withdraw_test",
                "test_id": str(test_pk),
                "reason": "wrong cord set",
                "actor": "Ana3031",
                "event_date": "2027-03-15",
            },
        )
        body = self.get_ok("/gfci")
        self.assertIn("overdue tests: 1", body)
        self.post_ok(
            f"/gfci/{self.pk('AG-1')}",
            {
                "form": "restore_test",
                "test_id": str(test_pk),
                "reason": "it was the right cord set",
                "actor": "Ana3031",
                "event_date": "2027-03-15",
            },
        )
        body = self.get_ok("/gfci")
        self.assertIn("overdue tests: 0", body)

        # Correct GF-1 interval 1 -> 2: due moves, old -> new kept.
        self.post_ok(
            f"/gfci/{self.pk('GF-1')}",
            {
                "form": "correct",
                "location": "Gate cabin",
                "description": "GFCI receptacle, temp power",
                "test_interval_months": "2",
                "reason": "site program revised",
                "actor": "Ana3031",
                "event_date": "2027-03-15",
            },
        )
        body = self.get_ok(f"/gfci/{self.pk('GF-1')}")
        self.assertIn("2027-04-15", body)
        self.assertIn("test_interval_months 1 -&gt; 2", body)

        # Withdraw AG-2, then restore.
        self.post_ok(
            f"/gfci/{self.pk('AG-2')}",
            {
                "form": "withdraw",
                "reason": "removed from service",
                "actor": "Ana3031",
                "event_date": "2027-03-15",
            },
        )
        body = self.get_ok("/gfci")
        self.assertIn("Live items: 3", body)
        self.assertIn("never tested: 0", body)
        self.post_ok(
            f"/gfci/{self.pk('AG-2')}",
            {
                "form": "restore",
                "reason": "back in service",
                "actor": "Ana3031",
                "event_date": "2027-03-15",
            },
        )
        body = self.get_ok("/gfci")
        self.assertIn("Live items: 4", body)
        self.assertIn("never tested: 1", body)

        # Export: header + 4, formula cell escaped.
        body = self.get_ok("/gfci.csv")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=SUM(A1) store", flat)
        self.assertNotIn("=SUM(A1) store", flat)

    def test_refusals_store_nothing(self) -> None:
        self.add()
        cases: list[dict[str, str]] = [
            {"item_id": "gf-1"},  # duplicate, case variant
            {"item_id": "GF-9", "test_interval_months": ""},
            {"item_id": "GF-9", "test_interval_months": "0"},
            {"item_id": "GF-9", "test_interval_months": "three"},
            {"item_id": "GF-9", "protection_kind": ""},
            {"item_id": "GF-9", "protection_kind": "magic"},
            {"item_id": "GF-9", "fixed_not_exposed": ""},
            {"item_id": "GF-9", "competent_person": ""},
            {"item_id": "GF-9", "site_id": "999"},
            {"item_id": "GF-9", "in_service_date": "15/02/2027"},
        ]
        for over in cases:
            fields = {
                "item_id": "GF-1",
                "site_id": "1",
                "location": "Gate cabin",
                "description": "GFCI receptacle",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Ana3031",
                "in_service_date": "2027-02-15",
                "test_interval_months": "1",
                "notes": "",
            }
            fields.update(over)
            body = self.post_ok("/gfci", fields)
            self.assertIn("err", body, over)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM gfci_items"), [(1,)])

        # Test refusals on GF-1 store nothing either.
        bad_tests: list[dict[str, str]] = [
            {"result": "fail", "defect": ""},
            {"result": "pass", "defect": "cracked case"},
            {"result": ""},
            {"test_kind": "visual"},
            {"trigger": "whenever"},
            {"tested_date": "2027-02-14"},  # before in service
            {"tested_by": ""},
        ]
        for over in bad_tests:
            fields = {
                "form": "test",
                "tested_date": "2027-02-15",
                "tested_by": "Ana3031",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "",
            }
            fields.update(over)
            body = self.post_ok(f"/gfci/{self.pk('GF-1')}", fields)
            self.assertIn("err", body, over)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM gfci_tests"), [(0,)])


if __name__ == "__main__":
    unittest.main()
