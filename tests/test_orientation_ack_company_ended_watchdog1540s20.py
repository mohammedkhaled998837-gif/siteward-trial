"""An orientation acknowledgement dated after the subcontractor's
engagement ended is refused at every door.

Hand calculation first (today 2027-01-11): Alpha1540S20 opened
2026-12-01, company Steel1540S20, session 2027-01-07,
Amal1540S20 acknowledged 2027-01-09: live attendees 1,
acknowledged 1. Ending Steel1540S20 on 2027-01-08 would strand
that acknowledgement, so it is refused naming it and 2027-01-09,
ended_date stays empty; ending on 2027-01-09, the acknowledgement
day itself, stands. Adding Omar1540S20 acknowledged 2027-01-10
and correcting Amal1540S20's acknowledgement to 2027-01-10 are
then refused naming Steel1540S20 and its end 2027-01-09; counts
stand 1 live, 1 acknowledged, ack_date 2027-01-09.
Beta1540S20: Iron1540S20 session 2027-01-07, Bea1540S20
acknowledged 2027-01-10 then withdrawn; Iron1540S20 ends
2027-01-08 (a withdrawn acknowledgement blocks nothing) and
restoring Bea1540S20 is refused naming Iron1540S20 and
2027-01-08, she stays withdrawn. Gamma1540S20: Copper1540S20
session 2027-01-07 with Cid1540S20 acknowledged 2027-01-10
standing, session withdrawn, Copper1540S20 ends 2027-01-08;
restoring the session is refused naming the acknowledgement and
Copper1540S20, it stays withdrawn.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OrientationAckCompanyEnded1540S20Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1540S20", "Beta1540S20", "Gamma1540S20"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 Way1540S20",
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
        for name in ("Steel1540S20", "Iron1540S20", "Copper1540S20"):
            self.post_ok(
                "/companies",
                {
                    "name": name,
                    "kind": "subcontractor",
                    "contact": "",
                    "scope": "steel1540s20",
                },
            )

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

    def company_id(self, name: str) -> int:
        return int(self.sql(f"SELECT id FROM companies WHERE name='{name}'")[0][0])

    def session_with_ack(
        self,
        site_id: str,
        company: str,
        session_id: str,
        attendee_id: str,
        name: str,
        ack: str,
    ) -> int:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": session_id,
                "site_id": site_id,
                "company_name": company,
                "session_date": "2027-01-07",
                "presenter": "Nadia1540S20",
                "topics": "site rules1540s20",
                "notes": "",
            },
        )
        pk = int(
            self.sql(
                "SELECT id FROM sub_orientation_sessions "
                f"WHERE session_id='{session_id}'"
            )[0][0]
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": attendee_id,
                "person_name": name,
                "trade": "steel fixer",
                "acknowledgement": "acknowledged",
                "ack_date": ack,
                "ack_method": "signed sheet",
            },
        )
        return pk

    def test_ack_after_company_ended_refused_at_every_door(self) -> None:
        pk = self.session_with_ack(
            "1",
            "Steel1540S20",
            "SO-1540S20",
            "AT-1540S20-A",
            "Amal1540S20",
            "2027-01-09",
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM sub_orientation_attendees "
                "WHERE withdrawn=0 AND acknowledgement='acknowledged'"
            ),
            [(1,)],
        )
        steel = self.company_id("Steel1540S20")

        _s, _h, body = self.c.post(
            f"/companies/{steel}/end",
            {"ended_date": "2027-01-08", "reason": "work done1540s20"},
        )
        self.assertIn("orientation acknowledgement", body, body[-600:])
        self.assertIn("2027-01-09", body)
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={steel}"), [("",)]
        )

        self.post_ok(
            f"/companies/{steel}/end",
            {"ended_date": "2027-01-09", "reason": "work done1540s20"},
        )
        self.assertEqual(
            self.sql(f"SELECT ended_date FROM companies WHERE id={steel}"),
            [("2027-01-09",)],
        )

        _s, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-1540S20-O",
                "person_name": "Omar1540S20",
                "trade": "welder",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-10",
                "ack_method": "signed sheet",
            },
        )
        self.assertIn("Steel1540S20", body, body[-600:])
        self.assertIn("2027-01-09", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_attendees"), [(1,)]
        )

        amal_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-1540S20-A'"
        )[0][0]
        _s, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk}/attendee/{amal_pk}",
            {
                "form": "correct",
                "person_name": "Amal1540S20",
                "trade": "steel fixer",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-10",
                "ack_method": "signed sheet",
                "reason": "sheet date1540s20",
                "actor": "Nadia1540S20",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Steel1540S20", body, body[-600:])
        self.assertEqual(
            self.sql(
                "SELECT ack_date FROM sub_orientation_attendees "
                "WHERE attendee_id='AT-1540S20-A'"
            ),
            [("2027-01-09",)],
        )

        event = {
            "reason": "sheet1540s20",
            "actor": "Nadia1540S20",
            "event_date": "2027-01-11",
        }
        beta_pk = self.session_with_ack(
            "2",
            "Iron1540S20",
            "SO-1540S20B",
            "AT-1540S20-B",
            "Bea1540S20",
            "2027-01-10",
        )
        bea_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-1540S20-B'"
        )[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{beta_pk}/attendee/{bea_pk}",
            {"form": "withdraw", **event},
        )
        self.post_ok(
            f"/companies/{self.company_id('Iron1540S20')}/end",
            {"ended_date": "2027-01-08", "reason": "work done1540s20"},
        )
        _s, _h, body = self.c.post(
            f"/subcontractor-orientation/{beta_pk}/attendee/{bea_pk}",
            {"form": "restore", **event},
        )
        self.assertIn("Iron1540S20", body, body[-600:])
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM sub_orientation_attendees "
                "WHERE attendee_id='AT-1540S20-B'"
            ),
            [(1,)],
        )

        gamma_pk = self.session_with_ack(
            "3",
            "Copper1540S20",
            "SO-1540S20G",
            "AT-1540S20-G",
            "Cid1540S20",
            "2027-01-10",
        )
        self.post_ok(
            f"/subcontractor-orientation/{gamma_pk}", {"form": "withdraw", **event}
        )
        self.post_ok(
            f"/companies/{self.company_id('Copper1540S20')}/end",
            {"ended_date": "2027-01-08", "reason": "work done1540s20"},
        )
        _s, _h, body = self.c.post(
            f"/subcontractor-orientation/{gamma_pk}", {"form": "restore", **event}
        )
        self.assertIn("Copper1540S20", body, body[-600:])
        self.assertIn("acknowledgement", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM sub_orientation_sessions "
                "WHERE session_id='SO-1540S20G'"
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
