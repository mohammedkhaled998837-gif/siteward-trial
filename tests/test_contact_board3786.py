"""Contact board: emergency contacts per role at a date.

Hand calculation first (README, Emergency contacts & assembly
point: 1926.35(b)(6) names or regular job titles of persons who
can be contacted; no role list, coverage quota or review
interval is prescribed, so none is assumed and the role wording
is read as recorded), as of 2027-02-10. Cards: EC-A3786 site A
verified 2027-01-20, EC-B3786 site B 2027-02-01, EC-C3786 site
C 2027-02-15 (after the date), EC-DW3786 site D 2026-12-01
withdrawn, EC-D3786 site D 2027-02-05.
- =site manager3786 <b>lead</b>: Mona3786 live on A, Omar3786
  live on B, Rana3786 withdrawn contact on B. Live 2, withdrawn
  1, live share 66.67%, sites 2, latest live Omar3786 on
  2027-02-01, 9 days before.
- first aider3786: Sara3786 live on A, Karim3786 live on D.
  Live 2, share 100.00%, sites 2, latest Karim3786 2027-02-05,
  5 days before.
- warden3786: Lina3786 on the withdrawn card (apart), Nadia3786
  on the after-date card (apart). Live 0, share undefined, no
  live contact by then.
Totals: roles 3, live contacts 4, withdrawn contacts 1, on
withdrawn cards 1, after as-of 1, live share 80.00% (4 of the
5 contacts on live cards verified by then). CSV header + 3
rows, asof in every row, formula role escaped. Adding a live
warden3786 contact on EC-D3786 on the card screen moves the
board: live 5, live share 83.33%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
MANAGER = "=site manager3786 <b>lead</b>"


class ContactBoard3786Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3786", "Site B3786", "Site C3786", "Site D3786"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.card("EC-A3786", "1", "2027-01-20")
        self.card("EC-B3786", "2", "2027-02-01")
        self.card("EC-C3786", "3", "2027-02-15")
        self.card("EC-DW3786", "4", "2026-12-01")
        self.contact("EC-DW3786", "CT-6-3786", "Lina3786", "warden3786")
        self.post_ok(
            f"/emergency-card/{self.pk('EC-DW3786')}",
            {
                "form": "withdraw",
                "reason": "Replaced3786",
                "actor": "Nadia3786",
                "event_date": "2027-01-15",
            },
        )
        self.card("EC-D3786", "4", "2027-02-05")
        self.contact("EC-A3786", "CT-1-3786", "Mona3786", MANAGER)
        self.contact("EC-B3786", "CT-2-3786", "Omar3786", MANAGER)
        self.contact("EC-B3786", "CT-3-3786", "Rana3786", MANAGER)
        self.contact("EC-A3786", "CT-4-3786", "Sara3786", "first aider3786")
        self.contact("EC-D3786", "CT-5-3786", "Karim3786", "first aider3786")
        self.contact("EC-C3786", "CT-7-3786", "Nadia3786", "warden3786")
        conn = sqlite3.connect(self.db)
        contact_pk = conn.execute(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-3-3786'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/emergency-card/{self.pk('EC-B3786')}/contact/{contact_pk}",
            {
                "form": "withdraw",
                "reason": "On leave3786",
                "actor": "Nadia3786",
                "event_date": "2027-02-03",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def card(self, card_id: str, site_id: str, verified: str) -> None:
        self.post_ok(
            "/emergency-card",
            {
                "card_id": card_id,
                "site_id": site_id,
                "assembly_point": "Gate3786",
                "reporting_means": "radio3786",
                "verified_date": verified,
                "verified_by": "Nadia3786",
                "review_interval_days": "30",
                "notes": "",
            },
        )

    def contact(self, card_id: str, contact_id: str, person: str, role: str) -> None:
        self.post_ok(
            f"/emergency-card/{self.pk(card_id)}",
            {
                "form": "add_contact",
                "contact_id": contact_id,
                "person_name": person,
                "role": role,
                "phone": "0100-3786",
                "duty_note": "",
            },
        )

    def pk(self, card_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM emergency_cards WHERE card_id=?", (card_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/contact-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Contact board",
            "roles: 3",
            "live contacts: 4",
            "withdrawn contacts: 1",
            "on withdrawn cards: 1",
            "after as-of: 1",
            "live share: 80.00%",
            "66.67%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "Omar3786",
            "9 days",
            "Karim3786",
            "5 days",
            "no live contact by then",
            "/contact-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/contact-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=site manager3786", text)
        self.contact("EC-D3786", "CT-8-3786", "Hana3786", "warden3786")
        moved = self.board()
        self.assertIn("live contacts: 5", moved)
        self.assertIn("live share: 83.33%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("live share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live contacts:", bad)
        _status, _h, text = self.c.request("GET", "/contact-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
