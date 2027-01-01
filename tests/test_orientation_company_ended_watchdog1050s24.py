"""An orientation session dated after its named subcontractor's
engagement ended is refused at create, correct and restore, and a
company cannot end before a standing session naming it.

Hand calculation first (today 2027-01-11): site Alpha1050S24 opened
2026-12-01; company Steel1050S24. Session SO-1050S24-A dated
2027-01-07 stands, live 1. Ending Steel1050S24 on 2027-01-05 is
refused naming 1 orientation session(s) latest 2027-01-07;
ended_date stays empty. Withdraw A (live 0), ending on 2027-01-05
stands. Creating SO-1050S24-B dated 2027-01-07 and restoring A are
both refused naming Steel1050S24, 2027-01-05 and 2027-01-07; total
sessions 1, live 0, A withdrawn. SO-1050S24-C dated 2027-01-05, the
end date itself, stands: live 1, total 2. Correcting C to
2027-01-06 is refused, C stays 2027-01-05. Correcting C to the
unregistered Other1050S24 on 2027-01-06 stands; back to
Steel1050S24 on 2027-01-05 stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OrientationCompanyEnded1050S24Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S24",
                "street_address": "1 Way1050S24",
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
        self.post_ok(
            "/companies",
            {
                "name": "Steel1050S24",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel1050s24",
            },
        )
        self.cid = self.sql("SELECT id FROM companies WHERE name='Steel1050S24'")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def session(self, session_id: str, company: str, day: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/subcontractor-orientation",
            {
                "session_id": session_id,
                "site_id": "1",
                "company_name": company,
                "session_date": day,
                "presenter": "Nadia1050S24",
                "topics": "site rules1050s24",
                "notes": "",
            },
        )
        return status, str(body)

    def live(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM sub_orientation_sessions WHERE withdrawn=0"
        )

    def test_session_after_company_ended_refused_every_door(self) -> None:
        status, body = self.session("SO-1050S24-A", "Steel1050S24", "2027-01-07")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), [(1,)])
        pk_a = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]

        # Ending the company before its standing session strands it.
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-05", "reason": "work done1050s24"},
        )
        self.assertIn("1 orientation session(s)", body, (status, body[-600:]))
        self.assertIn("2027-01-07", body)
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=" + str(self.cid)),
            [("",)],
        )
        self.assertEqual(self.live(), [(1,)])

        event = {
            "reason": "entered twice1050s24",
            "actor": "Nadia1050S24",
            "event_date": "2027-01-11",
        }
        self.post_ok(
            f"/subcontractor-orientation/{pk_a}", {"form": "withdraw", **event}
        )
        self.assertEqual(self.live(), [(0,)])
        self.post_ok(
            f"/companies/{self.cid}/end",
            {"ended_date": "2027-01-05", "reason": "work done1050s24"},
        )
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=" + str(self.cid)),
            [("2027-01-05",)],
        )

        # Create after the end: refused, nothing stored.
        status, body = self.session("SO-1050S24-B", "Steel1050S24", "2027-01-07")
        self.assertIn("Steel1050S24", body, (status, body[-600:]))
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-07", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_sessions"), [(1,)]
        )
        self.assertEqual(self.live(), [(0,)])

        # Restore after the end: refused, A stays withdrawn.
        status, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk_a}", {"form": "restore", **event}
        )
        self.assertIn("Steel1050S24", body, (status, body[-600:]))
        self.assertIn("2027-01-05", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM sub_orientation_sessions "
                "WHERE session_id='SO-1050S24-A'"
            ),
            [(1,)],
        )
        self.assertEqual(self.live(), [(0,)])

        # The end date itself stands.
        status, body = self.session("SO-1050S24-C", "Steel1050S24", "2027-01-05")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), [(1,)])
        pk_c = self.sql(
            "SELECT id FROM sub_orientation_sessions WHERE session_id='SO-1050S24-C'"
        )[0][0]

        def correct(company: str, day: str) -> tuple[str, str]:
            status, _h, body = self.c.post(
                f"/subcontractor-orientation/{pk_c}",
                {
                    "form": "correct",
                    "company_name": company,
                    "session_date": day,
                    "presenter": "Nadia1050S24",
                    "topics": "site rules1050s24",
                    "notes": "",
                    **event,
                },
            )
            return status, str(body)

        # Correcting past the end: refused, C unchanged.
        status, body = correct("Steel1050S24", "2027-01-06")
        self.assertIn("Steel1050S24", body, (status, body[-600:]))
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-06", body)
        self.assertEqual(
            self.sql(
                "SELECT session_date FROM sub_orientation_sessions "
                "WHERE session_id='SO-1050S24-C'"
            ),
            [("2027-01-05",)],
        )

        # An unregistered company name is free text and stands.
        status, body = correct("Other1050S24", "2027-01-06")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = correct("Steel1050S24", "2027-01-05")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live(), [(1,)])


if __name__ == "__main__":
    unittest.main()
