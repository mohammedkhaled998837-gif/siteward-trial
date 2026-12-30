"""Visitor induction validity written as a huge number.

Hand calculation first (today 2026-12-30):
- Induction 2026-12-01 with validity written as 5000 zeros before
  30 is the number 30, so it records 30 and is valid through
  2026-12-01 + 30 days = 2026-12-31, acknowledged, not expired.
- A superscript two, an Arabic-Indic zero, 5000 nines and
  99999999 days are not a usable validity: each is refused naming
  validity_days, and no record is saved for any of them.
- A record stored before the fix with validity 99999999 from
  2026-12-01 still reads everywhere: valid through is past the
  calendar, shown as after 9999-12-31, acknowledged on the list,
  detail and CSV, and in date on the induction board at
  2026-12-30 with 99999999 - 29 = 99999970 days left, instead of
  crashing the pages that would correct it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorValidityWrittenReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Validity Site",
                "street_address": "1 Validity Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-11-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post(self, validity: str, suffix: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/visitor-inductions",
            {
                "induction_id": f"VI-{suffix}",
                "site_id": "1",
                "visitor_name": f"Visitor {suffix}",
                "organisation": "Org",
                "host_name": "Host",
                "inductor": "Inductor",
                "induction_date": "2026-12-01",
                "topics": "assembly point, PPE",
                "escort": "escorted",
                "acknowledgement": "acknowledged",
                "ack_date": "2026-12-01",
                "ack_method": "signed sheet",
                "validity_days": validity,
                "notes": "",
            },
        )
        return str(status), str(body)

    def get(self, path: str) -> tuple[str, str]:
        status, _h, body = self.c.request("GET", path)
        return str(status), str(body)

    def test_written_validity_reads_or_refuses_by_name(self) -> None:
        status, _body = self.post("0" * 5000 + "30", "PADDED")
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertEqual(
            self.sql("SELECT validity_days FROM visitor_inductions"), [(30,)]
        )
        status, body = self.get("/visitor-inductions")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2026-12-31", body)
        for suffix, validity in (
            ("SUPER", "²"),
            ("ZERO", "٠"),
            ("NINES", "9" * 5000),
            ("HUGE", "99999999"),
        ):
            status, body = self.post(validity, suffix)
            self.assertFalse(status.startswith("500"), (suffix, status))
            self.assertIn("validity_days", body, suffix)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM visitor_inductions"), [(1,)])
        # Stored before the fix: every reading page must still open.
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO visitor_inductions(induction_id, site_id,"
            " visitor_name, organisation, host_name, inductor,"
            " induction_date, topics, escort, acknowledgement,"
            " ack_date, ack_method, validity_days, notes)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "VI-LEGACY",
                1,
                "Visitor Legacy",
                "Org",
                "Host",
                "Inductor",
                "2026-12-01",
                "assembly point, PPE",
                "escorted",
                "acknowledged",
                "2026-12-01",
                "signed sheet",
                99999999,
                "",
            ),
        )
        conn.commit()
        conn.close()
        legacy_id = self.sql(
            "SELECT id FROM visitor_inductions WHERE induction_id='VI-LEGACY'"
        )[0][0]
        for path in (
            "/visitor-inductions",
            f"/visitor-inductions/{legacy_id}",
            "/visitor-inductions.csv",
        ):
            status, body = self.get(path)
            self.assertTrue(status.startswith("200"), (path, status))
            self.assertIn("after 9999-12-31", body, path)
        status, body = self.get("/induction-board?asof=2026-12-30")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("after 9999-12-31", body)
        self.assertIn("99999970 days left", body)


if __name__ == "__main__":
    unittest.main()
