"""Corrections page: a permit's current closed_at is not history.

Hand expectation: permit P-OLD was closed once before the
audit detail carried closed_at (legacy row, detail "first
close"), reopened, and closed again at 2026-06-01 (detail
already "closed_at: 2026-06-01 — second close"). The current
closed_at 2026-06-01 belongs to the second close only, so it
appears exactly twice on the page (that row's date and its
detail) and the first close keeps its own detail with no
date borrowed from the second.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CorrectionsPermitClosedAtReader1Tests(unittest.TestCase):
    def test_current_closed_at_not_borrowed_by_earlier_close(self) -> None:
        fd, db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            client = Client(SitewardApp(db, today_fn=lambda: date(2026, 12, 30)))
            status, _h, body = client.request("GET", "/")
            self.assertTrue(status.startswith("200"), (status, body[-400:]))
            conn = sqlite3.connect(db)
            conn.execute(
                "INSERT INTO permits(permit_id,type,starts_at,ends_at,"
                "state,closed_at) VALUES('P-OLD','hot work',"
                "'2026-05-01','2026-06-02','closed','2026-06-01')"
            )
            conn.executemany(
                "INSERT INTO audit_log(entity,entity_id,event,detail,"
                "event_date) VALUES('permit','P-OLD','closed',?,?)",
                [
                    ("first close", "2026-01-10"),
                    ("closed_at: 2026-06-01 — second close", "2026-06-01"),
                ],
            )
            conn.commit()
            conn.close()
            status, _h, body = client.request("GET", "/corrections")
            self.assertTrue(status.startswith("200"), (status, body[-400:]))
            text = str(body)
            self.assertEqual(text.count("2026-06-01"), 2)
            self.assertIn("first close", text)
            self.assertNotIn("closed_at: 2026-06-01 — first close", text)
        finally:
            os.unlink(db)


if __name__ == "__main__":
    unittest.main()
