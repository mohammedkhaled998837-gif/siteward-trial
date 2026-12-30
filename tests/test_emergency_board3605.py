"""Emergency-card board: live card per site at an entered date.

Hand calculation first (1926.35(b)(5)/(6); no review interval is
assumed, each card carries the manager-entered interval), as of
2027-02-10:
- Site A3605: EC-A3605 verified 2027-01-01 + 30 days, due
  2027-01-31, overdue 10 days; 3 live contacts, 1 withdrawn.
  Not-overdue share 0.00%.
- Site B3605: EC-B3605 verified 2027-01-11 + 30, due 2027-02-10,
  due today; 2 live contacts. Share 100.00%.
- Site C3605: only EC-C3605 verified 2027-02-15, after as-of,
  enters no count; no live card, share undefined.
- Site =D3605: EC-D3605 verified 2027-02-01 + 30, due 2027-03-03,
  in date; 1 live contact; one withdrawn card apart. Share 100%.
Totals: sites 4, with live card 3, without 1, live 3, overdue 1,
due today 1, in date 1, not-overdue share 66.67%, live contacts 6,
withdrawn contacts 1, withdrawn cards 1, verified after as-of 1.
CSV header + 4 rows, asof every row, formula site escaped.
Adding a contact on the card screen moves live contacts to 7.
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


class EmergencyBoard3605Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3605", "Site B3605", "Site C3605", "=D3605"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.card("EC-A3605", "1", "2027-01-01")
        self.card("EC-B3605", "2", "2027-01-11")
        self.card("EC-C3605", "3", "2027-02-15")
        self.card("EC-DW3605", "4", "2026-12-01")
        self.post_ok(
            f"/emergency-card/{self.pk('EC-DW3605')}",
            {
                "form": "withdraw",
                "reason": "Replaced3605",
                "actor": "Nadia3605",
                "event_date": "2027-01-20",
            },
        )
        self.card("EC-D3605", "4", "2027-02-01")
        for i in range(4):
            self.contact("EC-A3605", f"CT-A{i}-3605", f"Person A{i}3605")
        for i in range(2):
            self.contact("EC-B3605", f"CT-B{i}-3605", f"Person B{i}3605")
        self.contact("EC-D3605", "CT-D0-3605", "Person D03605")
        conn = sqlite3.connect(self.db)
        contact_pk = conn.execute(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-A3-3605'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/emergency-card/{self.pk('EC-A3605')}/contact/{contact_pk}",
            {
                "form": "withdraw",
                "reason": "On leave3605",
                "actor": "Nadia3605",
                "event_date": "2027-02-01",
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
                "assembly_point": "Gate3605",
                "reporting_means": "radio3605",
                "verified_date": verified,
                "verified_by": "Nadia3605",
                "review_interval_days": "30",
                "notes": "",
            },
        )

    def contact(self, card_id: str, contact_id: str, person: str) -> None:
        self.post_ok(
            f"/emergency-card/{self.pk(card_id)}",
            {
                "form": "add_contact",
                "contact_id": contact_id,
                "person_name": person,
                "role": "warden3605",
                "phone": "0100-3605",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/emergency-board?asof={ASOF}")
        for needle in (
            "Emergency board",
            "sites: 4",
            "with live card: 3",
            "without live card: 1",
            "live: 3",
            "overdue: 1",
            "due today: 1",
            "in date: 1",
            "not-overdue share: 66.67%",
            "live contacts: 6",
            "withdrawn contacts: 1",
            "withdrawn cards: 1",
            "verified after as-of: 1",
            "EC-A3605",
            "2027-01-31",
            "10 days overdue",
            "0.00%",
            "100.00%",
            "undefined",
            "no live card",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/emergency-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=D3605", text)
        self.contact("EC-A3605", "CT-A9-3605", "Person A93605")
        self.assertIn("live contacts: 7", self.get_ok(f"/emergency-board?asof={ASOF}"))

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/emergency-board")
        self.assertIn("live: 4", body)
        self.assertIn("undefined", body)
        bad = self.get_ok("/emergency-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("not-overdue share:", bad)
        refused = self.get_ok("/emergency-board.csv")
        self.assertIn("asof is empty", refused)
