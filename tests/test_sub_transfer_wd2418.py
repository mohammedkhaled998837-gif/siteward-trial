"""QUEUE job 29: subcontractor worker transferred between sites.

Hand calculation first (today 2027-01-11):
- Sara Nasser2418 (welder, Steel2418 Ltd) acknowledged the
  Alpha Yard session SO-2418-A on 2027-01-05 with Omar2418:
  Alpha live 2, acknowledged 2, not acknowledged 0, 100.00%.
- She transfers to Beta Yard. Beta session SO-2418-B held
  2027-01-09: Sara not yet acknowledged, Mona2418
  acknowledged 2027-01-09: Beta live 2, acknowledged 1,
  not acknowledged 1, 50.00%.
- 2027-01-11 minus 2027-01-09 = 2 days since the Beta
  session. Sara must be named pending at Beta on Today; her
  Alpha acknowledgement does not clear Beta, and the Beta
  pending row does not rewrite Alpha (still 100.00%).
- Sara acknowledges at Beta on 2027-01-11: Beta reads
  acknowledged 2, not acknowledged 0, 100.00%, the pending
  card clears, and Alpha is unchanged.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SubTransferWd2418Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha Yard", "Beta Yard"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 Yard Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "industry_description": "Construction",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "shared_log_with": "",
                    "is_establishment": "1",
                },
            )
        self.alpha_pk = self.session("SO-2418-A", "1", "2027-01-05")
        self.beta_pk = self.session("SO-2418-B", "2", "2027-01-09")
        self.attendee(
            self.alpha_pk,
            "AT-2418-AS",
            "Sara Nasser2418",
            "welder",
            "acknowledged",
            "2027-01-05",
            "signed sheet",
        )
        self.attendee(
            self.alpha_pk,
            "AT-2418-AO",
            "Omar Adel2418",
            "rigger",
            "acknowledged",
            "2027-01-05",
            "signed sheet",
        )
        self.attendee(
            self.beta_pk,
            "AT-2418-BS",
            "Sara Nasser2418",
            "welder",
            "not_acknowledged",
            "",
            "",
        )
        self.attendee(
            self.beta_pk,
            "AT-2418-BM",
            "Mona Adel2418",
            "fitter",
            "acknowledged",
            "2027-01-09",
            "signed sheet",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def session(self, session_id: str, site_id: str, session_date: str) -> int:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": session_id,
                "site_id": site_id,
                "company_name": "Steel2418 Ltd",
                "session_date": session_date,
                "presenter": "Layla Mansour",
                "topics": "site rules, emergency assembly",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM sub_orientation_sessions WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        conn.close()
        return int(pk)

    def attendee(
        self,
        session_pk: int,
        attendee_id: str,
        person_name: str,
        trade: str,
        acknowledgement: str,
        ack_date: str,
        ack_method: str,
    ) -> None:
        self.post_ok(
            f"/subcontractor-orientation/{session_pk}",
            {
                "form": "add_attendee",
                "attendee_id": attendee_id,
                "person_name": person_name,
                "trade": trade,
                "acknowledgement": acknowledgement,
                "ack_date": ack_date,
                "ack_method": ack_method,
            },
        )

    def test_transfer_pending_at_new_site_alpha_unchanged(self) -> None:
        alpha = self.get_ok(f"/subcontractor-orientation/{self.alpha_pk}")
        self.assertIn("acknowledged: 2", alpha)
        self.assertIn("not acknowledged: 0", alpha)
        self.assertIn("100.00%", alpha)
        beta = self.get_ok(f"/subcontractor-orientation/{self.beta_pk}")
        self.assertIn("acknowledged: 1", beta)
        self.assertIn("not acknowledged: 1", beta)
        self.assertIn("50.00%", beta)

        today = self.get_ok("/")
        self.assertIn("Subcontractor orientation pending", today)
        card = today.split("Subcontractor orientation pending", 1)[1].split(
            "</div>", 1
        )[0]
        self.assertIn("Sara Nasser2418", card)
        self.assertIn("Beta Yard", card)
        self.assertIn("2027-01-09", card)
        self.assertIn("2 days since the session", card)
        self.assertNotIn("Mona Adel2418", card)
        self.assertNotIn("Omar Adel2418", card)

        conn = sqlite3.connect(self.db)
        sara_beta_pk = conn.execute(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-2418-BS'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/subcontractor-orientation/{self.beta_pk}/attendee/{sara_beta_pk}",
            {
                "form": "correct",
                "person_name": "Sara Nasser2418",
                "trade": "welder",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-11",
                "ack_method": "signed sheet",
                "reason": "Signed at Beta gate after transfer",
                "actor": "Layla Mansour",
                "event_date": "2027-01-11",
            },
        )
        beta_after = self.get_ok(f"/subcontractor-orientation/{self.beta_pk}")
        self.assertIn("acknowledged: 2", beta_after)
        self.assertIn("not acknowledged: 0", beta_after)
        self.assertIn("100.00%", beta_after)
        alpha_after = self.get_ok(f"/subcontractor-orientation/{self.alpha_pk}")
        self.assertIn("acknowledged: 2", alpha_after)
        self.assertIn("100.00%", alpha_after)
        today_after = self.get_ok("/")
        self.assertNotIn("Sara Nasser2418", today_after)


if __name__ == "__main__":
    unittest.main()
