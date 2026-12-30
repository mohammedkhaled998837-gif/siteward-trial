"""Printable scaffold tag cards over the tag register.

Hand calculation first (today 2027-03-10, interval 7 days
entered for each scaffold):
- TG-A erected 2027-03-01, pass 2027-03-05 by Ana3208 ->
  due 2027-03-12, in service, 2 days remaining.
- TG-B erected 2027-02-20, pass 2027-02-27 -> due
  2027-03-06, overdue by 4 days.
- TG-C erected 2027-03-01, fail 2027-03-09 "guardrail
  missing3208" -> do not use.
- TG-D erected 2027-03-08, no inspection -> due 2027-03-15,
  never inspected.
- TG-E erected 2027-03-01, withdrawn -> named withdrawn.
- TG-F erected 2027-03-03, pass 2027-03-03 -> due
  2027-03-10, due today.
- Live 5: in service 1, due today 1, overdue 1, do not use
  1, never inspected 1; withdrawn 1; share 1/5 = 20.00%.
- Pass TG-C on 2027-03-10 -> in service 2, do not use 0,
  share 40.00%, TG-C due 2027-03-17. Withdrawing that pass
  brings DO NOT USE back.
- CSV header + 6 rows; a location starting with "=" is
  escaped. Unknown card -> 404.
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


class ScaffoldTags3208Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.post_ok(
            "/sites",
            {
                "name": "Tag Site3208",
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

    def add(self, tag_id: str, erected: str, location: str) -> None:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": "1",
                "location": location,
                "description": "Tube and coupler3208",
                "erected_date": erected,
                "competent_person": "Ana3208",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )

    def pk(self, tag_id: str) -> int:
        return int(self.sql("SELECT id FROM scaffolds WHERE tag_id=?", (tag_id,))[0][0])

    def inspect(self, tag_id: str, when: str, result: str, findings: str) -> None:
        self.post_ok(
            f"/scaffolds/{self.pk(tag_id)}",
            {
                "form": "inspect",
                "inspected_date": when,
                "competent_person": "Ana3208",
                "result": result,
                "findings": findings,
            },
        )

    def test_tag_board_cards_and_csv(self) -> None:
        self.add("TG-A", "2027-03-01", "North elevation3208")
        self.add("TG-B", "2027-02-20", "South elevation3208")
        self.add("TG-C", "2027-03-01", "=East elevation3208")
        self.add("TG-D", "2027-03-08", "West elevation3208")
        self.add("TG-E", "2027-03-01", "Roof3208")
        self.add("TG-F", "2027-03-03", "Stair tower3208")
        self.inspect("TG-A", "2027-03-05", "pass", "Complete3208")
        self.inspect("TG-B", "2027-02-27", "pass", "Complete3208")
        self.inspect("TG-C", "2027-03-09", "fail", "guardrail missing3208")
        self.inspect("TG-F", "2027-03-03", "pass", "Complete3208")
        self.post_ok(
            f"/scaffolds/{self.pk('TG-E')}",
            {
                "form": "withdraw",
                "reason": "Dismantled3208",
                "actor": "Ana3208",
                "event_date": "2027-03-09",
            },
        )

        board = self.get_ok("/scaffold-tags")
        self.assertIn("Live tags: 5", board)
        self.assertIn("in service: 1", board)
        self.assertIn("due today: 1", board)
        self.assertIn("overdue: 1", board)
        self.assertIn("do not use: 1", board)
        self.assertIn("never inspected: 1", board)
        self.assertIn("withdrawn: 1", board)
        self.assertIn("20.00%", board)
        # Do-not-use card comes before the in-service card.
        self.assertLess(board.index("TG-C"), board.index("TG-A"))
        self.assertIn("DO NOT USE", board)
        self.assertIn("guardrail missing3208", board)

        card_a = self.get_ok(f"/scaffolds/{self.pk('TG-A')}/tag")
        self.assertIn("IN SERVICE", card_a)
        self.assertIn("2027-03-12", card_a)
        self.assertIn("2 days remaining", card_a)
        self.assertIn("Ana3208", card_a)
        self.assertIn("before each work shift", card_a)

        card_b = self.get_ok(f"/scaffolds/{self.pk('TG-B')}/tag")
        self.assertIn("INSPECTION OVERDUE", card_b)
        self.assertIn("overdue by 4 days", card_b)
        self.assertIn("2027-03-06", card_b)

        card_d = self.get_ok(f"/scaffolds/{self.pk('TG-D')}/tag")
        self.assertIn("NOT YET INSPECTED", card_d)
        self.assertIn("2027-03-15", card_d)

        card_e = self.get_ok(f"/scaffolds/{self.pk('TG-E')}/tag")
        self.assertIn("WITHDRAWN", card_e)
        self.assertIn("Dismantled3208", card_e)

        card_f = self.get_ok(f"/scaffolds/{self.pk('TG-F')}/tag")
        self.assertIn("INSPECTION DUE TODAY", card_f)

        status, _h, _body = self.c.request("GET", "/scaffolds/9999/tag")
        self.assertTrue(status.startswith("404"), status)

        rows = list(csv.reader(io.StringIO(self.get_ok("/scaffold-tags.csv"))))
        self.assertEqual(len(rows), 7)  # header + 6
        by_tag = {r[0]: r for r in rows[1:]}
        self.assertEqual(by_tag["TG-A"][5], "in service")
        self.assertEqual(by_tag["TG-A"][6], "IN SERVICE")
        self.assertEqual(by_tag["TG-C"][6], "DO NOT USE")
        self.assertEqual(by_tag["TG-C"][2], "'=East elevation3208")
        self.assertEqual(by_tag["TG-E"][5], "withdrawn")

        # A later pass clears TG-C; withdrawing it restores
        # do-not-use on the card.
        self.inspect("TG-C", "2027-03-10", "pass", "Guardrail refitted3208")
        board = self.get_ok("/scaffold-tags")
        self.assertIn("in service: 2", board)
        self.assertIn("do not use: 0", board)
        self.assertIn("40.00%", board)
        card_c = self.get_ok(f"/scaffolds/{self.pk('TG-C')}/tag")
        self.assertIn("IN SERVICE", card_c)
        self.assertIn("2027-03-17", card_c)
        insp_pk = int(
            self.sql(
                "SELECT id FROM scaffold_inspections WHERE findings=?",
                ("Guardrail refitted3208",),
            )[0][0]
        )
        self.post_ok(
            f"/scaffolds/{self.pk('TG-C')}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(insp_pk),
                "reason": "Wrong scaffold3208",
                "actor": "Ana3208",
                "event_date": "2027-03-10",
            },
        )
        card_c = self.get_ok(f"/scaffolds/{self.pk('TG-C')}/tag")
        self.assertIn("DO NOT USE", card_c)

    def test_empty_board_share_undefined(self) -> None:
        board = self.get_ok("/scaffold-tags")
        self.assertIn("Live tags: 0", board)
        self.assertIn("undefined", board)
