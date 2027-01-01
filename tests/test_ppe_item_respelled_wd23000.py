"""Same live PPE item respelled with double space refused.

Hand expectation, written before running. Today 2027-01-11,
entered interval 7 days. Ana23000 gets PPE-23000 "hard
hat23000" issued 2027-01-04, due 2027-01-11, live 1, overdue
0. The same item typed "hard  hat23000" under PPE-23000B must
be refused naming PPE-23000, live stays 1. Gloves stand:
live 2. Withdraw PPE-23000: live 1. Record "hard  hat23000"
as PPE-23000C: live 2. Restore PPE-23000 refused naming
PPE-23000C, live stays 2. Omar23000 gets PPE-23000D "hard
hat23000": live 3. Correcting PPE-23000C to Omar refused
naming PPE-23000D, live stays 3, CSV keeps it Ana's.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PpeItemRespelledWd23000Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha23000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,1)",
            [("W23000-1", "Ana23000"), ("W23000-2", "Omar23000")],
        )
        conn.commit()
        conn.close()
        self.issue("PPE-23000", "W23000-1", "hard hat23000")

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def issue(self, issue_id, employee_id, item):
        return self.c.post(
            "/ppe",
            {
                "issue_id": issue_id,
                "employee_id": employee_id,
                "item": item,
                "specification": "white, size M",
                "issued_date": "2027-01-04",
                "issued_by": "Dana23000",
                "replacement_interval_days": "7",
                "notes": "",
            },
        )

    def pk(self, issue_id):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM ppe_issues WHERE issue_id=?", (issue_id,)
        ).fetchone()
        conn.close()
        return row[0]

    def live(self):
        _s, _h, body = self.c.request("GET", "/ppe")
        marker = "Live issues: "
        start = body.index(marker) + len(marker)
        return int(body[start : body.index(" ", start)])

    def act(self, issue_id, **fields):
        fields.setdefault("reason", "entered twice23000")
        fields.setdefault("actor", "Lead23000")
        fields.setdefault("event_date", "2027-01-11")
        return self.c.post(f"/ppe/{self.pk(issue_id)}", fields)

    def test_respelled_same_live_item_refused_all_doors(self):
        self.assertEqual(self.live(), 1)
        status, _h, body = self.issue("PPE-23000B", "W23000-1", "hard  hat23000")
        self.assertFalse(status.startswith("303"), (status, body[-300:]))
        self.assertIn("PPE-23000", body)
        self.assertEqual(self.live(), 1)

        status, _h, _b = self.issue("PPE-23000G", "W23000-1", "gloves23000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        status, _h, _b = self.act("PPE-23000", form="withdraw")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, _h, _b = self.issue("PPE-23000C", "W23000-1", "hard  hat23000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        status, _h, body = self.act(
            "PPE-23000", form="restore", reason="sheet confirmed23000"
        )
        self.assertFalse(status.startswith("303"), (status, body[-300:]))
        self.assertIn("PPE-23000C", body)
        self.assertEqual(self.live(), 2)

        status, _h, _b = self.issue("PPE-23000D", "W23000-2", "hard hat23000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 3)

        status, _h, body = self.act(
            "PPE-23000C",
            form="correct_worker",
            employee_id="W23000-2",
            reason="handed to Omar23000",
        )
        self.assertFalse(status.startswith("303"), (status, body[-300:]))
        self.assertIn("PPE-23000D", body)
        self.assertEqual(self.live(), 3)

        _s, _h, csv_body = self.c.request("GET", "/ppe.csv")
        self.assertNotIn("PPE-23000B", csv_body)
        row_c = [ln for ln in csv_body.splitlines() if "PPE-23000C" in ln]
        self.assertEqual(len(row_c), 1)
        self.assertIn("W23000-1", row_c[0])
