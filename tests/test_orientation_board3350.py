"""Orientation board over the subcontractor orientation records.

Hand calculation first (asof 2027-03-10, over 7):
- S1 North Steel3350 2027-03-01: A1 acknowledged 03-01; A2
  pending; A3 acknowledged dated 03-12, after the as-of date,
  so pending at as-of. Waiting A2/A3 = 9 days each.
- S2 South Concrete3350 2027-03-08: B1 acknowledged; B2
  pending, waiting 2 days.
- S3 North Steel3350 2027-03-15: C1, session not yet held.
- S4 South Concrete3350 2027-02-20: D1 acknowledged, attendee
  withdrawn.
- S5 North Empty3350 2027-03-05: no attendees, held session
  with an empty roster, named. S4 is also held with its only
  attendee withdrawn, so its live roster is empty too.
- S6 South Old3350 2027-02-01: E1 acknowledged, session
  withdrawn.
Live held attendees 5 = pending 3 + acknowledged 2;
acknowledged share 2/5 = 40.00%. Not yet held 1, withdrawn 2.
Sessions held 4 (S1, S2, S4, S5), empty roster 2 (S4, S5).
North/Steel3350: live 3, pending 2, acknowledged 1, 33.33%.
South/Concrete3350: live 2, pending 1, acknowledged 1, 50.00%.
Chase list waiting over the entered 7 days: A2, A3 = 2.
CSV days_waiting belongs to pending only, 0 otherwise, so an
acknowledged or withdrawn attendee never exports as waiting.
Empty board share undefined; bad asof/over named, no counts.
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


class OrientationBoard3350Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        for name in ("North3350", "South3350"):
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

    def session(
        self, session_id: str, site_id: str, company: str, session_date: str
    ) -> int:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": session_id,
                "site_id": site_id,
                "company_name": company,
                "session_date": session_date,
                "presenter": "Presenter3350",
                "topics": "site rules3350",
                "notes": "",
            },
        )
        return int(
            self.sql(
                "SELECT id FROM sub_orientation_sessions WHERE session_id=?",
                (session_id,),
            )[0][0]
        )

    def attendee(
        self,
        session_pk: int,
        attendee_id: str,
        person: str,
        ack: str,
        ack_date: str = "",
    ) -> None:
        self.post_ok(
            f"/subcontractor-orientation/{session_pk}",
            {
                "form": "add_attendee",
                "attendee_id": attendee_id,
                "person_name": person,
                "trade": "steel fixer",
                "acknowledgement": ack,
                "ack_date": ack_date,
                "ack_method": "signed sheet" if ack == "acknowledged" else "",
            },
        )

    def seed(self) -> None:
        s1 = self.session("SO-3350-1", "1", "Steel3350", "2027-03-01")
        self.attendee(s1, "AT-3350-A1", "Acked3350", "acknowledged", "2027-03-01")
        self.attendee(s1, "AT-3350-A2", "=Pending3350", "not_acknowledged")
        self.attendee(s1, "AT-3350-A3", "LateAck3350", "acknowledged", "2027-03-12")
        s2 = self.session("SO-3350-2", "2", "Concrete3350", "2027-03-08")
        self.attendee(s2, "AT-3350-B1", "AckedSouth3350", "acknowledged", "2027-03-08")
        self.attendee(s2, "AT-3350-B2", "PendingSouth3350", "not_acknowledged")
        s3 = self.session("SO-3350-3", "1", "Steel3350", "2027-03-15")
        self.attendee(s3, "AT-3350-C1", "Future3350", "not_acknowledged")
        s4 = self.session("SO-3350-4", "2", "Concrete3350", "2027-02-20")
        self.attendee(s4, "AT-3350-D1", "Gone3350", "acknowledged", "2027-02-20")
        d1 = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-3350-D1'"
        )[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{s4}/attendee/{d1}",
            {
                "form": "withdraw",
                "reason": "left site3350",
                "actor": "Manager3350",
                "event_date": "2027-03-09",
            },
        )
        self.session("SO-3350-5", "1", "Empty3350", "2027-03-05")
        s6 = self.session("SO-3350-6", "2", "Old3350", "2027-02-01")
        self.attendee(s6, "AT-3350-E1", "OldAck3350", "acknowledged", "2027-02-01")
        self.post_ok(
            f"/subcontractor-orientation/{s6}",
            {
                "form": "withdraw",
                "reason": "recorded twice3350",
                "actor": "Manager3350",
                "event_date": "2027-03-09",
            },
        )

    def test_board_states_companies_and_chase(self) -> None:
        body = self.get_ok("/orientation-board?asof=2027-03-10&over=7")
        self.assertIn("undefined", body)
        self.seed()
        body = self.get_ok("/orientation-board?asof=2027-03-10&over=7")
        for needle in (
            "live attendees: 5",
            "pending acknowledgement: 3",
            "acknowledged: 2",
            "acknowledged share: 40.00%",
            "session not yet held: 1",
            "withdrawn: 2",
            "sessions held: 4",
            "empty roster: 2",
            "SO-3350-5",
            "Steel3350",
            "33.33%",
            "Concrete3350",
            "50.00%",
            "waiting over 7 days: 2",
            "waiting 9 days",
            "waiting 2 days",
            "acknowledgement dated after the as-of date",
        ):
            self.assertIn(needle, body)
        heads = (
            "pending acknowledgement (3)",
            "acknowledged (2)",
            "session not yet held (1)",
            "withdrawn (2)",
        )
        order = [body.index(x) for x in heads]
        self.assertEqual(order, sorted(order))
        # Without an as-of date the board still names who is
        # pending on the live records, with no dated counts.
        body = self.get_ok("/orientation-board")
        self.assertIn("pending acknowledgement: 3", body)
        self.assertNotIn("acknowledged share: 40.00%", body)

    def test_csv_waiting_belongs_to_pending(self) -> None:
        self.seed()
        body = self.get_ok("/orientation-board.csv?asof=2027-03-10&over=7")
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 8)
        by_id = {r["attendee_id"]: r for r in rows}
        self.assertEqual(by_id["AT-3350-A1"]["board_state"], "acknowledged")
        self.assertEqual(by_id["AT-3350-A1"]["days_waiting"], "0")
        self.assertEqual(by_id["AT-3350-A2"]["board_state"], "pending acknowledgement")
        self.assertEqual(by_id["AT-3350-A2"]["days_waiting"], "9")
        self.assertEqual(by_id["AT-3350-A2"]["person_name"], "'=Pending3350")
        self.assertEqual(by_id["AT-3350-A3"]["board_state"], "pending acknowledgement")
        self.assertEqual(by_id["AT-3350-A3"]["days_waiting"], "9")
        self.assertEqual(by_id["AT-3350-B2"]["days_waiting"], "2")
        self.assertEqual(by_id["AT-3350-C1"]["board_state"], "session not yet held")
        self.assertEqual(by_id["AT-3350-C1"]["days_waiting"], "0")
        self.assertEqual(by_id["AT-3350-D1"]["board_state"], "withdrawn")
        self.assertEqual(by_id["AT-3350-E1"]["board_state"], "withdrawn")
        self.assertEqual(by_id["AT-3350-E1"]["days_waiting"], "0")
        self.assertTrue(all(r["asof"] == "2027-03-10" for r in rows))
        self.assertTrue(all(r["over_days"] == "7" for r in rows))

    def test_bad_inputs_named_no_counts(self) -> None:
        self.seed()
        for path, needle in (
            ("/orientation-board?asof=10-03-2027", "asof"),
            ("/orientation-board?asof=2027-03-10&over=-1", "over"),
            ("/orientation-board?asof=2027-03-10&over=soon", "over"),
            ("/orientation-board.csv", "asof"),
        ):
            body = self.get_ok(path)
            self.assertIn(needle, body)
            self.assertNotIn("acknowledged share: 40.00%", body)


if __name__ == "__main__":
    unittest.main()
