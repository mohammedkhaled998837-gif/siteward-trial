"""Induction board over the visitor induction records.

Hand calculation first (asof 2027-03-10, within 7, North/South):
- IB-1 North acknowledged, induction 2027-03-01, validity 30 days
  entered by the manager -> valid through 2027-03-31, in date,
  21 days left.
- IB-2 North not acknowledged, induction 2027-03-08 -> pending
  acknowledgement, waiting 2 days.
- IB-3 South acknowledged, induction 2027-02-01, validity 30 ->
  through 2027-03-03, expired 7 days ago.
- IB-4 South acknowledged, induction 2027-02-08, validity 30 ->
  through 2027-03-10, expires today.
- IB-5 North acknowledged, induction 2027-02-15, validity 30 ->
  through 2027-03-17, in date, 7 days left.
- IB-6 South withdrawn.
Live 5 = pending 1 + expired 1 + expires today 1 + in date 2;
in date including expires-today 3 of 5 = 60.00%.
North: live 3, pending 1, expired 0, in date 2, share 66.67%.
South: live 2, pending 0, expired 1, in date 1, share 50.00%.
Expiring within the entered 7 days: IB-4 and IB-5 = 2.
CSV day columns belong to their state only, 0 otherwise, so a
pending or withdrawn record never exports as expired.
Empty board share undefined; bad asof/within named, no counts.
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


class InductionBoard3323Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        for name in ("North3323", "South3323"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 Gate Way",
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

    def add(
        self,
        induction_id: str,
        site_id: str,
        visitor: str,
        induction_date: str,
        ack: str,
    ) -> None:
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": induction_id,
                "site_id": site_id,
                "visitor_name": visitor,
                "organisation": "Org3323",
                "host_name": "Host3323",
                "inductor": "Inductor3323",
                "induction_date": induction_date,
                "topics": "assembly point, PPE",
                "escort": "escorted",
                "acknowledgement": ack,
                "ack_date": induction_date if ack == "acknowledged" else "",
                "ack_method": "signed sheet" if ack == "acknowledged" else "",
                "validity_days": "30",
                "notes": "",
            },
        )

    def seed(self) -> None:
        self.add("IB-1", "1", "In Date3323", "2027-03-01", "acknowledged")
        self.add("IB-2", "1", "=Pending3323", "2027-03-08", "not_acknowledged")
        self.add("IB-3", "2", "Expired3323", "2027-02-01", "acknowledged")
        self.add("IB-4", "2", "Today3323", "2027-02-08", "acknowledged")
        self.add("IB-5", "1", "Soon3323", "2027-02-15", "acknowledged")
        self.add("IB-6", "2", "Withdrawn3323", "2027-03-01", "acknowledged")
        pk = self.sql("SELECT id FROM visitor_inductions WHERE induction_id='IB-6'")[0][
            0
        ]
        self.post_ok(
            f"/visitor-inductions/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice3323",
                "actor": "Manager3323",
                "event_date": "2027-03-09",
            },
        )

    def test_board_states_sites_and_expiring(self) -> None:
        body = self.get_ok("/induction-board?asof=2027-03-10&within=7")
        self.assertIn("undefined", body)
        self.seed()
        body = self.get_ok("/induction-board?asof=2027-03-10&within=7")
        for needle in (
            "live: 5",
            "pending acknowledgement: 1",
            "expired: 1",
            "expires today: 1",
            "in date: 2",
            "in-date share: 60.00%",
            "withdrawn: 1",
            "North3323",
            "66.67%",
            "South3323",
            "50.00%",
            "expiring within 7 days: 2",
            "waiting 2 days",
            "expired 7 days ago",
            "21 days left",
            "7 days left",
        ):
            self.assertIn(needle, body)
        # Pending group first, then expired, expires today, in
        # date (the expiring list above names IB-4/IB-5 earlier).
        heads = (
            "pending acknowledgement (1)",
            "expired (1)",
            "expires today (1)",
            "in date (2)",
        )
        order = [body.index(x) for x in heads]
        self.assertEqual(order, sorted(order))

    def test_csv_days_belong_to_state(self) -> None:
        self.seed()
        body = self.get_ok("/induction-board.csv?asof=2027-03-10&within=7")
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 6)
        by_id = {r["induction_id"]: r for r in rows}
        self.assertEqual(by_id["IB-1"]["board_state"], "in date")
        self.assertEqual(by_id["IB-1"]["days_left"], "21")
        self.assertEqual(by_id["IB-2"]["board_state"], "pending acknowledgement")
        self.assertEqual(by_id["IB-2"]["days_pending"], "2")
        self.assertEqual(by_id["IB-2"]["days_expired"], "0")
        self.assertEqual(by_id["IB-2"]["visitor_name"], "'=Pending3323")
        self.assertEqual(by_id["IB-3"]["board_state"], "expired")
        self.assertEqual(by_id["IB-3"]["days_expired"], "7")
        self.assertEqual(by_id["IB-3"]["days_left"], "0")
        self.assertEqual(by_id["IB-4"]["board_state"], "expires today")
        self.assertEqual(by_id["IB-4"]["days_left"], "0")
        self.assertEqual(by_id["IB-5"]["days_left"], "7")
        self.assertEqual(by_id["IB-6"]["board_state"], "withdrawn")
        self.assertEqual(by_id["IB-6"]["days_expired"], "0")
        self.assertTrue(all(r["asof"] == "2027-03-10" for r in rows))
        self.assertTrue(all(r["within_days"] == "7" for r in rows))

    def test_bad_inputs_named_no_counts(self) -> None:
        self.seed()
        for path, needle in (
            ("/induction-board?asof=10-03-2027", "asof"),
            ("/induction-board?asof=2027-03-10&within=0", "within"),
            ("/induction-board?asof=2027-03-10&within=soon", "within"),
            ("/induction-board.csv", "asof"),
        ):
            body = self.get_ok(path)
            self.assertIn(needle, body)
            self.assertNotIn("in-date share: 60.00%", body)


if __name__ == "__main__":
    unittest.main()
