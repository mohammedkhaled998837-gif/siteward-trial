"""A pass of one test kind does not clear a fail of another kind.

Hand calculation first (today pinned 2027-01-11): site
Alpha0945P3 opened 2026-12-01. AG0945P3 assured grounding, in
service 2027-01-04, interval 3 months: continuity fail
2027-01-08 (open ground) -> do not use 1. Correct-attachment
pass 2027-01-09 is the latest test overall, but the latest
continuity test still stands failed, so do not use stays 1 on
the register, the board at 2027-01-11, and the CSV status.
Continuity pass after repair 2027-01-10 -> every kind's latest
standing test is a pass, do not use 0, due 2027-04-09
(attachment 2027-01-09 + 3 months; continuity 2027-01-10
+ 3 months is 2027-04-10, and the item takes the
earliest). Control GF0945P3 gfci, interval
1 month: gfci_trip fail 2027-01-08 -> do not use 1; gfci_trip
pass 2027-01-10, same kind -> do not use 0.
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


class GfciOtherKindPassTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0945P3",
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

    def add_item(self, **over: str) -> None:
        fields = {
            "item_id": "AG0945P3",
            "site_id": "1",
            "location": "Gate cabin",
            "description": "cord set 50 ft",
            "protection_kind": "assured_grounding",
            "fixed_not_exposed": "no",
            "competent_person": "Ana0945P3",
            "in_service_date": "2027-01-04",
            "test_interval_months": "3",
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
            "tested_date": "2027-01-08",
            "tested_by": "Ana0945P3",
            "test_kind": "continuity",
            "trigger": "periodic",
            "result": "fail",
            "defect": "open ground0945P3",
            "notes": "",
        }
        fields.update(over)
        self.post_ok(f"/gfci/{self.pk(item_id)}", fields)

    def csv_status(self, item_id: str) -> str:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/gfci.csv"))))
        return next(r["status"] for r in rows if r["item_id"] == item_id)

    def test_other_kind_pass_keeps_do_not_use(self) -> None:
        self.add_item()
        self.record_test("AG0945P3")
        self.assertIn("do not use: 1", self.get_ok("/gfci"))
        # A different kind passing is not a retest of the failed
        # continuity test: the cord stays out of use everywhere.
        self.record_test(
            "AG0945P3",
            tested_date="2027-01-09",
            test_kind="correct_attachment",
            result="pass",
            defect="",
        )
        self.assertIn("do not use: 1", self.get_ok("/gfci"))
        self.assertIn("do not use: 1", self.get_ok("/gfci-board?asof=2027-01-11"))
        self.assertEqual("do not use", self.csv_status("AG0945P3"))
        # The failed kind itself passing after repair clears it.
        self.record_test(
            "AG0945P3",
            tested_date="2027-01-10",
            trigger="after_repair",
            result="pass",
            defect="",
        )
        self.assertIn("do not use: 0", self.get_ok("/gfci"))
        self.assertIn("do not use: 0", self.get_ok("/gfci-board?asof=2027-01-11"))
        self.assertEqual("live", self.csv_status("AG0945P3"))
        self.assertIn("2027-04-09", self.get_ok("/gfci"))

    def test_same_kind_pass_clears_do_not_use(self) -> None:
        self.add_item(
            item_id="GF0945P3",
            description="GFCI receptacle, temp power",
            protection_kind="gfci",
            test_interval_months="1",
        )
        self.record_test(
            "GF0945P3",
            test_kind="gfci_trip",
            defect="will not trip0945P3",
        )
        self.assertIn("do not use: 1", self.get_ok("/gfci"))
        self.record_test(
            "GF0945P3",
            tested_date="2027-01-10",
            test_kind="gfci_trip",
            trigger="after_repair",
            result="pass",
            defect="",
        )
        self.assertIn("do not use: 0", self.get_ok("/gfci"))
        self.assertEqual("live", self.csv_status("GF0945P3"))


if __name__ == "__main__":
    unittest.main()
