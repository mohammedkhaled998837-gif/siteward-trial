"""Scaffold tag/inspection register, competent person named.

Hand calculation first (today 2027-01-11):
- SC-1 erected 2027-01-04, manager-entered interval 7 days,
  pass inspection 2027-01-04 -> next due 2027-01-11, due
  today, not overdue.
- SC-2 erected 2026-12-28, interval 7, pass 2026-12-28 ->
  due 2027-01-04, overdue by 7 days.
- SC-3 erected 2027-01-08, interval 7, no inspection ->
  due 2027-01-15, never inspected.
- Live 3, overdue 1, do-not-use 0, never inspected 1.
- SC-2 fails 2027-01-11 -> do-not-use 1, overdue 0; a pass
  the same day by another competent person returns it to
  service, due 2027-01-18. Withdrawing that pass returns
  do-not-use; restoring it returns in service.
- Correct SC-1 interval 7 -> 14 -> due 2027-01-18.
- Withdraw SC-3 -> live 2; restore -> live 3.
- Export header + 3 rows.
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


class Scaffolds3007Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Scaffold Site3007",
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
            "tag_id": "SC-1",
            "site_id": "1",
            "location": "North elevation",
            "description": "Tube and coupler, 3 lifts",
            "erected_date": "2027-01-04",
            "competent_person": "Dana3007",
            "inspection_interval_days": "7",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/scaffolds", fields)
        # post_ok also accepts the 200 refusal page, so check
        # the scaffold actually saved.
        self.assertEqual(
            self.sql(
                "SELECT count(*) FROM scaffolds WHERE tag_id=?",
                (fields["tag_id"],),
            )[0][0],
            1,
            fields,
        )

    def pk(self, tag_id: str) -> int:
        return int(self.sql("SELECT id FROM scaffolds WHERE tag_id=?", (tag_id,))[0][0])

    def inspect(self, tag_id: str, **over: str) -> None:
        fields = {
            "form": "inspect",
            "inspected_date": "2027-01-04",
            "competent_person": "Dana3007",
            "result": "pass",
            "findings": "Complete, ties in place",
        }
        fields.update(over)
        self.post_ok(f"/scaffolds/{self.pk(tag_id)}", fields)

    def test_tag_inspect_fail_reinspect_withdraw_export(self) -> None:
        self.add()
        self.add(
            tag_id="SC-2",
            location="South elevation",
            erected_date="2026-12-28",
        )
        self.add(
            tag_id="SC-3",
            location="=SUM(A1)",
            erected_date="2027-01-08",
        )
        self.inspect("SC-1")
        self.inspect("SC-2", inspected_date="2026-12-28")
        body = self.get_ok("/scaffolds")
        self.assertIn("Live scaffolds: 3", body)
        self.assertIn("overdue inspections: 1", body)
        self.assertIn("do not use: 0", body)
        self.assertIn("never inspected: 1", body)
        self.assertIn("2027-01-11", body)  # SC-1 due today
        self.assertIn("due today", body)
        self.assertIn("overdue by 7 days", body)  # SC-2
        # SC-2 fails: do-not-use, no longer counted overdue.
        self.inspect(
            "SC-2",
            inspected_date="2027-01-11",
            result="fail",
            findings="Guardrail missing at lift 2",
        )
        body = self.get_ok("/scaffolds")
        self.assertIn("do not use: 1", body)
        self.assertIn("overdue inspections: 0", body)
        self.assertIn("Guardrail missing", self.get_ok(f"/scaffolds/{self.pk('SC-2')}"))
        # Re-inspection pass by another competent person.
        self.inspect(
            "SC-2",
            inspected_date="2027-01-11",
            competent_person="Eli3007",
            findings="Guardrail refitted",
        )
        body = self.get_ok("/scaffolds")
        self.assertIn("do not use: 0", body)
        self.assertIn("2027-01-18", body)
        # Withdrawing that pass returns do-not-use; restore it.
        insp_pk = int(
            self.sql(
                "SELECT id FROM scaffold_inspections WHERE competent_person='Eli3007'"
            )[0][0]
        )
        self.post_ok(
            f"/scaffolds/{self.pk('SC-2')}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(insp_pk),
                "reason": "Wrong scaffold3007",
                "actor": "Dana3007",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("do not use: 1", self.get_ok("/scaffolds"))
        self.post_ok(
            f"/scaffolds/{self.pk('SC-2')}",
            {
                "form": "restore_inspection",
                "inspection_id": str(insp_pk),
                "reason": "Right scaffold3007",
                "actor": "Dana3007",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("do not use: 0", self.get_ok("/scaffolds"))
        # Correct SC-1 interval 7 -> 14: due 2027-01-18.
        self.post_ok(
            f"/scaffolds/{self.pk('SC-1')}",
            {
                "form": "correct",
                "inspection_interval_days": "14",
                "reason": "Weekly tag3007",
                "actor": "Dana3007",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/scaffolds/{self.pk('SC-1')}")
        self.assertIn("7 -&gt; 14", detail)
        self.assertIn("2027-01-18", detail)
        # Withdraw / restore SC-3.
        self.post_ok(
            f"/scaffolds/{self.pk('SC-3')}",
            {
                "form": "withdraw",
                "reason": "Struck3007",
                "actor": "Dana3007",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live scaffolds: 2", self.get_ok("/scaffolds"))
        self.post_ok(
            f"/scaffolds/{self.pk('SC-3')}",
            {
                "form": "restore",
                "reason": "Re-erected3007",
                "actor": "Dana3007",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Live scaffolds: 3", self.get_ok("/scaffolds"))
        # Refusals: named, nothing stored.
        before = self.sql("SELECT count(*) FROM scaffolds")[0][0]
        insp_before = self.sql("SELECT count(*) FROM scaffold_inspections")[0][0]
        for fields, needle in (
            ({"tag_id": "sc-1"}, "already recorded"),
            ({"tag_id": "SC-9", "competent_person": ""}, "competent_person"),
            ({"tag_id": "SC-9", "inspection_interval_days": ""}, "interval"),
            ({"tag_id": "SC-9", "inspection_interval_days": "0"}, "interval"),
            (
                {"tag_id": "SC-9", "inspection_interval_days": "999999999"},
                "interval",
            ),
            ({"tag_id": "SC-9", "site_id": "99"}, "site"),
        ):
            body = self.post_ok("/scaffolds", {**self._base(), **fields})
            self.assertIn(needle, body, fields)
        for fields, needle in (
            ({"result": ""}, "result"),
            ({"result": "maybe"}, "result"),
            ({"result": "fail", "findings": ""}, "findings"),
            ({"inspected_date": "2027-01-03"}, "before"),
            # Duplicate: exact resubmit of the recorded inspection
            # (same scaffold, date, competent person, result and
            # findings). Different findings the same day would be a
            # reinspection after a fix, not a duplicate.
            ({"findings": "Complete, ties in place"}, "already recorded"),
        ):
            body = self.post_ok(
                f"/scaffolds/{self.pk('SC-1')}",
                {
                    "form": "inspect",
                    "inspected_date": "2027-01-04",
                    "competent_person": "Dana3007",
                    "result": "pass",
                    "findings": "Again3007",
                    **fields,
                },
            )
            self.assertIn(needle, body, fields)
        self.assertEqual(self.sql("SELECT count(*) FROM scaffolds")[0][0], before)
        self.assertEqual(
            self.sql("SELECT count(*) FROM scaffold_inspections")[0][0], insp_before
        )
        # Export: header + 3, formula location escaped.
        rows = list(csv.reader(io.StringIO(self.get_ok("/scaffolds.csv"))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "tag_id")
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=SUM(A1)", flat)
        self.assertIn("in service", flat)

    def test_far_inspection_due_named_not_500(self) -> None:
        # An inspection at the last showable date plus the entered
        # interval puts the next due date past 9999-12-31; the list,
        # detail, and CSV name that instead of failing. An interval
        # written with thousands of leading zeros is still 7 days.
        self.add()
        status, _h, body = self.c.post(
            f"/scaffolds/{self.pk('SC-1')}",
            {
                "form": "inspect",
                "inspected_date": "9999-12-31",
                "competent_person": "Dana3007",
                "result": "pass",
                "findings": "Far future",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("inspected_date 9999-12-31 is after today", body)
        for path in ("/scaffolds", f"/scaffolds/{self.pk('SC-1')}", "/scaffolds.csv"):
            self.get_ok(path)
        # Distinct location: an identical live scaffold under a
        # new tag is refused as the same scaffold twice.
        self.add(
            tag_id="SC-2",
            location="South elevation",
            inspection_interval_days="0" * 5000 + "7",
        )
        self.assertEqual(
            self.sql(
                "SELECT inspection_interval_days FROM scaffolds WHERE tag_id='SC-2'"
            )[0][0],
            7,
        )

    def _base(self) -> dict[str, str]:
        return {
            "tag_id": "SC-1",
            "site_id": "1",
            "location": "North elevation",
            "description": "Tube and coupler, 3 lifts",
            "erected_date": "2027-01-04",
            "competent_person": "Dana3007",
            "inspection_interval_days": "7",
            "notes": "",
        }


if __name__ == "__main__":
    unittest.main()
