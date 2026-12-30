"""Huge written equipment inspection interval.

Expected by hand (today 2027-03-10): 5000 zeros before 30 is
the number 30, so an installation in service 2027-01-01 is
stored with interval 30 and, never inspected, is due
2027-01-31 (2027-01-01 plus 30 days). 5000 nines, a
superscript two, an Arabic-Indic zero and 99999999 days
(2027-01-01 plus that many days is past 9999-12-31) are each
refused by name, nothing stored, never a 500 page. A record
already stored with interval 99999999 (accepted before this
fix) still reads on the board with next due after 9999-12-31
instead of crashing it, so it can be corrected.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentIntervalHugeReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        status, _h, _b = self.c.post(
            "/sites",
            {
                "name": "Equipment Interval Site",
                "street_address": "9 Dock Rd",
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
        self.assertTrue(status.startswith(("200", "303")), status)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def install(self, interval: str, ident: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/electrical-board",
            {
                "installation_id": ident,
                "site_id": "1",
                "kind": "distribution_panel",
                "location": f"Block {ident}",
                "interval_days": interval,
                "interval_basis": "site electrical plan",
                "decided_by": "Mona",
                "in_service_date": "2027-01-01",
                "notes": "",
            },
        )
        return status, body

    def stored(self) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT installation_id, interval_days "
            "FROM electrical_installations ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def test_huge_written_interval_refused_or_read_as_written(self) -> None:
        status, _body = self.install("0" * 5000 + "30", "EB-padded")
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertEqual(self.stored(), [("EB-padded", 30)])
        status, _h, body = self.c.request("GET", "/electrical-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-01-31", body)
        for ident, interval, wording in (
            ("EB-huge", "9" * 5000, "past any date"),
            ("EB-super", "²", "at least 1"),
            ("EB-zero", "٠", "at least 1"),
            ("EB-overflow", "99999999", "past any date"),
        ):
            with self.subTest(ident=ident):
                status, body = self.install(interval, ident)
                self.assertTrue(status.startswith("200"), status)
                self.assertIn("interval_days", body)
                self.assertIn(wording, body)
                self.assertIn("nothing was stored", body)
                self.assertEqual(self.stored(), [("EB-padded", 30)])
        # A record stored before the fix must not brick the board.
        conn = sqlite3.connect(self.db)
        conn.execute("UPDATE electrical_installations SET interval_days=99999999")
        conn.commit()
        conn.close()
        status, _h, body = self.c.request("GET", "/electrical-board")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("after 9999-12-31", body)


if __name__ == "__main__":
    unittest.main()
