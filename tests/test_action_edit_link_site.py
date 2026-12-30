"""Editing a corrective action cannot move it off the site of the
observation or injury case it is linked to: the linked record
happened at its own site, so the action moved elsewhere would count
and be effectiveness-checked where it never happened. Creating such
a cross-site link is already refused by name; the edit door must
recheck the same constraint. Editing without moving, and moving an
unlinked action, still work."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionEditLinkSiteTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Riverside2526", "North2526"):
            status, _h, body = self.c.post(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 River Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": "2028-01-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
            self.assertTrue(status.startswith("303"), (status, body))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO observations(id,site_id,observed_date,description)"
            " VALUES(1,1,'2028-06-10','Guardrail gap2526')"
        )
        conn.execute(
            "INSERT INTO incidents(id,employee_name,site_id,incident_date,"
            "description,withdrawn,decided,recordable) VALUES"
            "(1,'Worker2526',1,'2028-06-11','Fell2526',0,1,1)"
        )
        conn.execute(
            "INSERT INTO actions(id,title,site_id,owner,due_date,"
            "observation_id,created_date) VALUES"
            "(1,'Fix rail2526',1,'Nadia2526','2028-06-20',1,'2028-06-12')"
        )
        conn.execute(
            "INSERT INTO actions(id,title,site_id,owner,due_date,"
            "incident_id,created_date) VALUES"
            "(2,'Fix ladder2526',1,'Nadia2526','2028-06-21',1,'2028-06-12')"
        )
        conn.execute(
            "INSERT INTO actions(id,title,site_id,owner,due_date,"
            "created_date) VALUES"
            "(3,'Paint gate2526',1,'Nadia2526','2028-06-22','2028-06-12')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def action(self, action_id: int) -> tuple[str, int]:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT title, site_id FROM actions WHERE id=?", (action_id,)
        ).fetchone()
        conn.close()
        return (str(row[0]), int(row[1]))

    def edit(self, action_id: int, title: str, site_id: int):
        return self.c.post(
            f"/actions/{action_id}/edit",
            {
                "title": title,
                "owner": "Nadia2526",
                "due_date": "2028-06-20",
                "site_id": str(site_id),
            },
        )

    def test_move_linked_action_refused_by_name_nothing_saved(self) -> None:
        for action_id, title in ((1, "Fix rail2526"), (2, "Fix ladder2526")):
            status, _h, body = self.edit(action_id, title + " moved", 2)
            self.assertFalse(status.startswith("303"), (action_id, status, body))
            self.assertIn("Riverside2526", body)
            self.assertIn("North2526", body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.action(action_id), (title, 1))

    def test_edit_without_move_and_unlinked_move_still_work(self) -> None:
        status, _h, body = self.edit(1, "Fix rail2526 checked", 1)
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.action(1), ("Fix rail2526 checked", 1))
        status, _h, body = self.edit(3, "Paint gate2526", 2)
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.action(3), ("Paint gate2526", 2))
