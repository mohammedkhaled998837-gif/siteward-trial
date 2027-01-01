"""An orientation acknowledgement dated after its site closed.

Hand calculation first (today 2027-01-11): Alpha1540S11 opened
2026-12-01, session SO-1540S11 held 2027-01-07, Amal1540S11
acknowledged 2027-01-09: live attendees 1, acknowledged 1.
Closing Alpha1540S11 on 2027-01-08 would strand that
acknowledgement, so it is refused naming it and 2027-01-09;
closing on 2027-01-09, the acknowledgement day itself, stands.
Adding Omar1540S11 acknowledged 2027-01-10 and correcting
Amal1540S11's acknowledgement to 2027-01-10 are then refused
naming Alpha1540S11 and its closure 2027-01-09; counts stand
1 live, 1 acknowledged, ack_date 2027-01-09.
Beta1540S11: session 2027-01-07, Bea1540S11 acknowledged
2027-01-10 then withdrawn; Beta1540S11 closes 2027-01-08 (a
withdrawn acknowledgement blocks nothing) and restoring
Bea1540S11 is refused naming Beta1540S11 and 2027-01-08, she
stays withdrawn. Gamma1540S11: session 2027-01-07 with
Cid1540S11 acknowledged 2027-01-10 standing, session
withdrawn, Gamma1540S11 closes 2027-01-08; restoring the
session is refused naming the acknowledgement, it stays
withdrawn.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OrientationAckSiteLife1540S11Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1540S11", "Beta1540S11", "Gamma1540S11"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 Way1540S11",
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

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def session_with_ack(
        self, site_id: str, session_id: str, attendee_id: str, name: str, ack: str
    ) -> int:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": session_id,
                "site_id": site_id,
                "company_name": "Steel1540S11",
                "session_date": "2027-01-07",
                "presenter": "Nadia1540S11",
                "topics": "site rules1540s11",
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

    def test_ack_after_closure_refused_at_every_door(self) -> None:
        pk = self.session_with_ack(
            "1", "SO-1540S11", "AT-1540S11-A", "Amal1540S11", "2027-01-09"
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM sub_orientation_attendees "
                "WHERE withdrawn=0 AND acknowledgement='acknowledged'"
            ),
            [(1,)],
        )

        _s, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1540s11"},
        )
        self.assertIn("orientation acknowledgement", body, body[-600:])
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])

        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-09", "closure_reason": "work finished1540s11"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"), [("2027-01-09",)]
        )

        _s, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "add_attendee",
                "attendee_id": "AT-1540S11-O",
                "person_name": "Omar1540S11",
                "trade": "welder",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-10",
                "ack_method": "signed sheet",
            },
        )
        self.assertIn("Alpha1540S11", body, body[-600:])
        self.assertIn("2027-01-09", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sub_orientation_attendees"), [(1,)]
        )

        amal_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-1540S11-A'"
        )[0][0]
        _s, _h, body = self.c.post(
            f"/subcontractor-orientation/{pk}/attendee/{amal_pk}",
            {
                "form": "correct",
                "person_name": "Amal1540S11",
                "trade": "steel fixer",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-10",
                "ack_method": "signed sheet",
                "reason": "sheet date1540s11",
                "actor": "Nadia1540S11",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("Alpha1540S11", body, body[-600:])
        self.assertEqual(
            self.sql(
                "SELECT ack_date FROM sub_orientation_attendees "
                "WHERE attendee_id='AT-1540S11-A'"
            ),
            [("2027-01-09",)],
        )

        event = {
            "reason": "sheet1540s11",
            "actor": "Nadia1540S11",
            "event_date": "2027-01-11",
        }
        beta_pk = self.session_with_ack(
            "2", "SO-1540S11B", "AT-1540S11-B", "Bea1540S11", "2027-01-10"
        )
        bea_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-1540S11-B'"
        )[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{beta_pk}/attendee/{bea_pk}",
            {"form": "withdraw", **event},
        )
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1540s11"},
        )
        _s, _h, body = self.c.post(
            f"/subcontractor-orientation/{beta_pk}/attendee/{bea_pk}",
            {"form": "restore", **event},
        )
        self.assertIn("Beta1540S11", body, body[-600:])
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM sub_orientation_attendees "
                "WHERE attendee_id='AT-1540S11-B'"
            ),
            [(1,)],
        )

        gamma_pk = self.session_with_ack(
            "3", "SO-1540S11G", "AT-1540S11-G", "Cid1540S11", "2027-01-10"
        )
        self.post_ok(
            f"/subcontractor-orientation/{gamma_pk}", {"form": "withdraw", **event}
        )
        self.post_ok(
            "/sites/3/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1540s11"},
        )
        _s, _h, body = self.c.post(
            f"/subcontractor-orientation/{gamma_pk}", {"form": "restore", **event}
        )
        self.assertIn("Gamma1540S11", body, body[-600:])
        self.assertIn("orientation acknowledgement", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM sub_orientation_sessions "
                "WHERE session_id='SO-1540S11G'"
            ),
            [(1,)],
        )
