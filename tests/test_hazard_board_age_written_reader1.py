"""Hazard board open-age days are read as the number written.

Hand expectation: 5000 zeros before 30 is the number 30, so the
board read at 2026-12-30 counts open reports older than 30 days;
Arabic-Indic 30 is also 30. 5000 nines is past every report age,
so the board still reads (nothing is older) instead of crashing.
Superscript two is not a decimal number and is refused by name.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HazardBoardAgeWrittenReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_age_days_read_by_value(self) -> None:
        for written in ("0" * 5000 + "30", "٣٠"):
            status, _h, body = self.c.request(
                "GET", f"/hazard-board?asof=2026-12-30&age_days={written}"
            )
            self.assertTrue(status.startswith("200"), (status, body[-400:]))
            self.assertIn("open older than 30 days: 0", body)
        status, _h, body = self.c.request(
            "GET", "/hazard-board?asof=2026-12-30&age_days=" + "9" * 5000
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("older than 1000000000000000000 days: 0", body)
        status, _h, body = self.c.request(
            "GET", "/hazard-board?asof=2026-12-30&age_days=²"
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("is not a whole number of days", body)
        self.assertIn("No counts are shown", body)
