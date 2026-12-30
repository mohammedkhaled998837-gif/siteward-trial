"""Induction board reads only inductions held by the as-of date.

Hand calculation (asof 2027-03-10):
- IB-NOW induction and acknowledgement 2027-03-01, validity
  30 days -> valid through 2027-03-31, in date, 21 days left.
- IB-ACK induction 2027-03-08, acknowledgement 2027-03-15 ->
  pending acknowledgement at 2027-03-10, waiting 2 days.
- IB-FUTURE induction and acknowledgement 2027-03-20 ->
  after as-of, in no live count.
Live 2 = pending 1 + in date 1; in-date share 1/2 = 50.00%;
after as-of 1.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InductionBoardAfterAsofReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 20)))
        self.post_ok(
            "/sites",
            {
                "name": "NorthReader1",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def get_ok(self, path: str) -> str:
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, induction_id: str, induction_date: str, ack_date: str) -> None:
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": induction_id,
                "site_id": "1",
                "visitor_name": induction_id,
                "organisation": "OrgReader1",
                "host_name": "HostReader1",
                "inductor": "InductorReader1",
                "induction_date": induction_date,
                "topics": "assembly point, PPE",
                "escort": "escorted",
                "acknowledgement": "acknowledged",
                "ack_date": ack_date,
                "ack_method": "signed sheet",
                "validity_days": "30",
                "notes": "",
            },
        )

    def test_future_induction_and_acknowledgement_do_not_count_yet(self) -> None:
        self.add("IB-NOW", "2027-03-01", "2027-03-01")
        self.add("IB-ACK", "2027-03-08", "2027-03-15")
        self.add("IB-FUTURE", "2027-03-20", "2027-03-20")

        body = self.get_ok("/induction-board?asof=2027-03-10")
        for needle in (
            "live: 2",
            "pending acknowledgement: 1",
            "in date: 1",
            "in-date share: 50.00%",
            "after as-of: 1",
            "waiting 2 days",
            "21 days left",
            "after as-of (1)",
        ):
            self.assertIn(needle, body)

        rows = list(
            csv.DictReader(
                io.StringIO(self.get_ok("/induction-board.csv?asof=2027-03-10"))
            )
        )
        by_id = {row["induction_id"]: row for row in rows}
        self.assertEqual(by_id["IB-NOW"]["board_state"], "in date")
        self.assertEqual(by_id["IB-NOW"]["days_left"], "21")
        self.assertEqual(by_id["IB-ACK"]["board_state"], "pending acknowledgement")
        self.assertEqual(by_id["IB-ACK"]["days_pending"], "2")
        self.assertEqual(by_id["IB-FUTURE"]["board_state"], "after as-of")
        self.assertEqual(by_id["IB-FUTURE"]["days_left"], "0")
        self.assertEqual(by_id["IB-FUTURE"]["board_note"], "after as-of")


if __name__ == "__main__":
    unittest.main()
