"""A register ID respelled with a double space is the same ID
(wd48000).

Hand calculation first (today 2027-01-11):
- Kit "FA 48000" placed 2027-01-04, interval 7 days, location
  North48000: kits 1, next check due 2027-01-11 (placed + 7).
- Registering "FA  48000" (double space) at South48000 must
  refuse naming "FA 48000"; kits stay 1.
- A different kit "FA 48001" at South48000 stands: kits 2.
- Same shared door, second register: excavation "EX 48000"
  opened 2027-01-09 stands (live 1); "EX  48000" respelled
  must refuse naming "EX 48000"; live stays 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class RespelledRegisterIdWd48000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Aid Site48000",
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

    def kit(self, kit_id: str, location: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": "1",
                "location": location,
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana48000",
                "placed_date": "2027-01-04",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        return str(status), str(body)

    def excavation(self, excavation_id: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/excavations",
            {
                "excavation_id": excavation_id,
                "site_id": "1",
                "location": "North trench48000",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores48000",
                "opened_date": "2027-01-09",
                "notes": "morning48000",
            },
        )
        return str(status), str(body)

    def test_respelled_register_id_refused(self) -> None:
        status, _body = self.kit("FA 48000", "North48000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_kits")[0][0], 1)

        status, body = self.kit("FA  48000", "South48000")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("FA 48000", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_kits")[0][0], 1)

        status, _body = self.kit("FA 48001", "South48000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_kits")[0][0], 2)

        status, _body = self.excavation("EX 48000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavations WHERE withdrawn=0")[0][0], 1
        )

        status, body = self.excavation("EX  48000")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("EX 48000", body)
        self.assertIn("already recorded", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavations WHERE withdrawn=0")[0][0], 1
        )


if __name__ == "__main__":
    unittest.main()
