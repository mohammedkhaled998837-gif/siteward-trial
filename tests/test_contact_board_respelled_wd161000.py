"""Contact board counts a respelled role once.

Hand calculation first, as of 2027-02-10: "Site Manager 161000"
Mona161000 live on EC-A161000 verified 2027-01-20 at
Alpha161000; the same role respelled "site  manager 161000"
Omar161000 a withdrawn contact on EC-B161000 verified
2027-02-01 at Beta161000; "First Aider 161000" Sara161000 live
on EC-A161000. Expected: roles 2 not 3, live 2, withdrawn 1,
live share 66.67%, manager row live 1 withdrawn 1 share
50.00% sites 1 latest Mona161000 21 days before, CSV header +
2 rows with "Site Manager 161000" once. Adding "SITE MANAGER
161000" Hana161000 live on EC-D161000 verified 2027-02-05:
roles stay 2, live 3, withdrawn 1, share 75.00%, manager live
2 share 66.67% sites 2 latest Hana161000 5 days before.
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


class ContactBoardRespelledWd161000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Alpha161000", "Beta161000", "Delta161000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.card("EC-A161000", "1", "2027-01-20")
        self.card("EC-B161000", "2", "2027-02-01")
        self.card("EC-D161000", "3", "2027-02-05")
        self.contact("EC-A161000", "CT-1-161000", "Mona161000", "Site Manager 161000")
        self.contact("EC-B161000", "CT-2-161000", "Omar161000", "site  manager 161000")
        self.contact("EC-A161000", "CT-3-161000", "Sara161000", "First Aider 161000")
        conn = sqlite3.connect(self.db)
        contact_pk = conn.execute(
            "SELECT id FROM emergency_contacts WHERE contact_id='CT-2-161000'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/emergency-card/{self.pk('EC-B161000')}/contact/{contact_pk}",
            {
                "form": "withdraw",
                "reason": "On leave161000",
                "actor": "Nadia161000",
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
                "assembly_point": "Gate161000",
                "reporting_means": "radio161000",
                "verified_date": verified,
                "verified_by": "Nadia161000",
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
                "phone": "0100-161000",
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

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/contact-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_role_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "roles: 2",
            "live contacts: 2",
            "withdrawn contacts: 1",
            "live share: 66.67%",
            "50.00%",
            "Mona161000",
            "21 days",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Site Manager 161000"), 1)
        status, _h, text = self.c.request("GET", f"/contact-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 2)
        self.contact("EC-D161000", "CT-4-161000", "Hana161000", "SITE MANAGER 161000")
        moved = self.board()
        for needle in (
            "roles: 2",
            "live contacts: 3",
            "withdrawn contacts: 1",
            "live share: 75.00%",
            "66.67%",
            "Hana161000",
            "5 days",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
