"""Respelled visitor name is the same person (wd47000).

Hand calculation first (today 2027-01-11):
- Induction VI-47000 for "Amal 47000", induction 2027-01-05,
  validity 30 -> valid through 2027-02-04, acknowledged
  2027-01-05 signed sheet. Live inductions 1.
- Resubmitting "amal  47000" (lowercase, double space) under
  VI-47000B must be refused naming VI-47000; live stays 1.
- Omar47000 accepted: live 2. Correcting Omar's name to the
  respelled "amal  47000" refused; Omar stands.
- Withdraw VI-47000: live 1. Re-recording "amal  47000" as
  VI-47000C accepted (withdrawn does not block): live 2.
  Restoring VI-47000 refused naming VI-47000C; live 2.
- Gate entry V-47000 "Amal 47000" in 2027-01-11 08:00, expected
  out 12:00: on site 1. Second entry V-47000B for "amal  47000"
  (different company/host/purpose, in 09:00, expected 13:00)
  refused as already on site; on site stays 1.
- Omar47000 entry accepted: on site 2. Sign Amal out 11:00,
  re-enter respelled 11:30 expected 12:30 accepted: on site 2,
  departed 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorNameRespelledWd47000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Visitor Site47000",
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

    def induction(self, **over: str) -> tuple[str, str]:
        fields = {
            "induction_id": "VI-47000",
            "site_id": "1",
            "visitor_name": "Amal 47000",
            "organisation": "Acme47000",
            "host_name": "Host47000",
            "inductor": "Inductor47000",
            "induction_date": "2027-01-05",
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-05",
            "ack_method": "signed sheet",
            "validity_days": "30",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/visitor-inductions", fields)
        return str(status), str(body)

    def entry(self, **over: str) -> tuple[str, str]:
        fields = {
            "entry_id": "V-47000",
            "site_id": "1",
            "person_name": "Amal 47000",
            "kind": "visitor",
            "company": "Acme47000",
            "host": "Host47000",
            "purpose": "Gate47000",
            "entry_at": "2027-01-11 08:00",
            "expected_departure": "2027-01-11 12:00",
            "induction_confirmed": "yes",
            "induction_by": "Inductor47000",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/visitors", fields)
        return str(status), str(body)

    def pk(self, table: str, column: str, value: str) -> int:
        return int(self.sql(f"SELECT id FROM {table} WHERE {column}='{value}'")[0][0])

    def live_inductions(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM visitor_inductions WHERE withdrawn=0")[0][0]
        )

    def gate_counts(self) -> tuple[int, int]:
        row = self.sql(
            "SELECT SUM(withdrawn=0 AND departed_at=''), "
            "SUM(withdrawn=0 AND departed_at<>'') FROM visitor_entries"
        )[0]
        return int(row[0]), int(row[1])

    def test_respelled_visitor_refused_counts_stand(self) -> None:
        status, _body = self.induction()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_inductions(), 1)

        status, body = self.induction(
            induction_id="VI-47000B", visitor_name="amal  47000"
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("VI-47000", body)
        self.assertEqual(self.live_inductions(), 1)

        status, _body = self.induction(
            induction_id="VI-47000D", visitor_name="Omar47000"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_inductions(), 2)

        omar_pk = self.pk("visitor_inductions", "induction_id", "VI-47000D")
        status, _h, body = self.c.post(
            f"/visitor-inductions/{omar_pk}",
            {
                "form": "correct",
                "visitor_name": "amal  47000",
                "organisation": "Acme47000",
                "host_name": "Host47000",
                "inductor": "Inductor47000",
                "induction_date": "2027-01-05",
                "topics": "assembly point, PPE",
                "escort": "escorted",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-05",
                "ack_method": "signed sheet",
                "validity_days": "30",
                "notes": "",
                "reason": "name47000",
                "actor": "Manager47000",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(str(status).startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT visitor_name FROM visitor_inductions "
                "WHERE induction_id='VI-47000D'"
            ),
            [("Omar47000",)],
        )

        amal_pk = self.pk("visitor_inductions", "induction_id", "VI-47000")
        self.post_ok(
            f"/visitor-inductions/{amal_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice47000",
                "actor": "Manager47000",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live_inductions(), 1)
        status, _body = self.induction(
            induction_id="VI-47000C", visitor_name="amal  47000"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_inductions(), 2)

        status, _h, body = self.c.post(
            f"/visitor-inductions/{amal_pk}",
            {
                "form": "restore",
                "reason": "sheet confirmed47000",
                "actor": "Manager47000",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(str(status).startswith("303"), (status, body[-400:]))
        self.assertIn("VI-47000C", body)
        self.assertEqual(self.live_inductions(), 2)

        status, _body = self.entry()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.gate_counts(), (1, 0))

        status, body = self.entry(
            entry_id="V-47000B",
            person_name="amal  47000",
            company="Beta47000",
            host="Other47000",
            purpose="Yard47000",
            entry_at="2027-01-11 09:00",
            expected_departure="2027-01-11 13:00",
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already on site", body)
        self.assertEqual(self.gate_counts(), (1, 0))

        status, _body = self.entry(entry_id="V-47000C", person_name="Omar47000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.gate_counts(), (2, 0))

        self.post_ok(
            f"/visitors/{self.pk('visitor_entries', 'entry_id', 'V-47000')}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 11:00",
                "actor": "Host47000",
            },
        )
        status, _body = self.entry(
            entry_id="V-47000D",
            person_name="amal  47000",
            company="Beta47000",
            host="Other47000",
            purpose="Yard47000",
            entry_at="2027-01-11 11:30",
            expected_departure="2027-01-11 12:30",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.gate_counts(), (2, 1))
