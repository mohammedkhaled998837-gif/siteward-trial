"""A mistyped scaffold inspection result is correctable on its screen.

Hand numbers first (today 2027-01-11): SC-2310S16 erected
2027-01-04, interval 7, inspection 2027-01-10 typed pass ->
due 2027-01-17, in service, do-not-use 0. The competent
person failed it (missing guardrail), so correcting result
and findings makes it do not use, due still 2027-01-17,
one standing inspection, old -> new named with the reason.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldInspectionCorrectionTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S16",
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
        self.add("SC-2310S16", "North2310S16")
        self.inspect("SC-2310S16")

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

    def post_refused(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, tag_id: str, location: str) -> None:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": "1",
                "location": location,
                "description": "Tube2310S16",
                "erected_date": "2027-01-04",
                "competent_person": "Mona2310S16",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )

    def pk(self, tag_id: str) -> int:
        return int(self.sql("SELECT id FROM scaffolds WHERE tag_id=?", (tag_id,))[0][0])

    def inspect(self, tag_id: str, **over: str) -> None:
        fields = {
            "form": "inspect",
            "inspected_date": "2027-01-10",
            "competent_person": "Mona2310S16",
            "result": "pass",
            "findings": "ties in place2310S16",
        }
        fields.update(over)
        self.post_ok(f"/scaffolds/{self.pk(tag_id)}", fields)

    def inspection_id(self, tag_id: str) -> int:
        return int(
            self.sql(
                "SELECT i.id FROM scaffold_inspections i "
                "JOIN scaffolds s ON s.id=i.scaffold_pk "
                "WHERE s.tag_id=? ORDER BY i.id",
                (tag_id,),
            )[0][0]
        )

    def correct(self, tag_id: str, **over: str) -> dict[str, str]:
        fields = {
            "form": "correct_inspection",
            "inspection_id": str(self.inspection_id(tag_id)),
            "result": "fail",
            "findings": "missing guardrail2310S16",
            "reason": "sheet2310S16",
            "actor": "Omar2310S16",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_pass_typed_for_fail_corrected_to_do_not_use(self) -> None:
        body = self.get_ok("/scaffolds")
        self.assertIn("Live scaffolds: 1", body)
        self.assertIn("do not use: 0", body)
        detail = self.get_ok(f"/scaffolds/{self.pk('SC-2310S16')}")
        self.assertIn("correct_inspection", detail)
        self.assertIn("2027-01-17", detail)

        path = f"/scaffolds/{self.pk('SC-2310S16')}"
        # Refused, nothing saved: identical, fail without
        # findings, unknown result, no reason.
        self.post_refused(
            path,
            self.correct("SC-2310S16", result="pass", findings="ties in place2310S16"),
        )
        self.post_refused(path, self.correct("SC-2310S16", findings=""))
        self.post_refused(path, self.correct("SC-2310S16", result="ok"))
        self.post_refused(path, self.correct("SC-2310S16", reason=""))
        rows = self.sql("SELECT result, findings FROM scaffold_inspections")
        self.assertEqual(rows, [("pass", "ties in place2310S16")])

        self.post_ok(path, self.correct("SC-2310S16"))
        rows = self.sql("SELECT result, findings, withdrawn FROM scaffold_inspections")
        self.assertEqual(rows, [("fail", "missing guardrail2310S16", 0)])
        body = self.get_ok("/scaffolds")
        self.assertIn("Live scaffolds: 1", body)
        self.assertIn("do not use: 1", body)
        self.assertIn("overdue inspections: 0", body)
        detail = self.get_ok(path)
        self.assertIn("do not use", detail)
        self.assertIn("2027-01-17", detail)
        self.assertIn("pass", detail)
        self.assertIn("sheet2310S16", detail)
        csv_body = self.get_ok("/scaffolds.csv")
        self.assertIn("do not use", csv_body)
        self.assertIn("sheet2310S16", csv_body)

    def test_findings_only_and_withdrawn_refused(self) -> None:
        self.add("SC-2310S16B", "South2310S16")
        self.inspect("SC-2310S16B", findings="complete2310S16")
        path_b = f"/scaffolds/{self.pk('SC-2310S16B')}"
        self.post_ok(
            path_b,
            self.correct(
                "SC-2310S16B", result="pass", findings="complete, ties2310S16"
            ),
        )
        detail = self.get_ok(path_b)
        self.assertIn("in service", detail)
        self.assertIn("2027-01-17", detail)

        # A withdrawn inspection is not corrected; restore first.
        self.post_ok(
            path_b,
            {
                "form": "withdraw_inspection",
                "inspection_id": str(self.inspection_id("SC-2310S16B")),
                "reason": "entered twice2310S16",
                "actor": "Omar2310S16",
                "event_date": "2027-01-11",
            },
        )
        body = self.post_refused(
            path_b,
            self.correct("SC-2310S16B", result="fail", findings="bad2310S16"),
        )
        self.assertIn("withdrawn", body)
        rows = self.sql(
            "SELECT result FROM scaffold_inspections WHERE scaffold_pk=?",
            (self.pk("SC-2310S16B"),),
        )
        self.assertEqual(rows, [("pass",)])


if __name__ == "__main__":
    unittest.main()
