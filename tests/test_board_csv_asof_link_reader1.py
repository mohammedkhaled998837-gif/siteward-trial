"""Board CSV link carries the reading date the board shows.

Hand expectation first (today 2027-02-10, month closing): permit
PB-JAN open 2027-01-05 to 2027-01-31 reads active on the permit
board as of 2027-01-31, and expired-unclosed as of today. The
board's CSV link must carry asof=2027-01-31 so the downloaded
rows match the board on screen (active), not today's reading.
The confined-space board link carries its asof the same way, as
the exposure, gate, muster and walk boards already do.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class BoardCsvAsofLinkReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.c.request("GET", "/")  # create the schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO permits(permit_id,type,site,location,starts_at,"
            "ends_at,state) VALUES(?,?,?,?,?,?,?)",
            (
                "PB-JAN",
                "hot_work",
                "Board Site",
                "Bay 1",
                "2027-01-05T08:00",
                "2027-01-31T17:00",
                "open",
            ),
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_csv_links_carry_board_asof(self) -> None:
        status, _h, body = self.c.request("GET", "/permit-board?asof=2027-01-31")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Active today: 1", body)
        self.assertIn("/permit-board.csv?asof=2027-01-31", body)

        status, _h, body = self.c.request("GET", "/permit-board.csv?asof=2027-01-31")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("PB-JAN", body)
        self.assertIn("active", body)
        self.assertNotIn("expired-unclosed", body)

        status, _h, body = self.c.request("GET", "/confined-board?asof=2027-01-31")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("/confined-board.csv?asof=2027-01-31", body)


if __name__ == "__main__":
    unittest.main()
