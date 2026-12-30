"""Whitespace control characters in manager names refused by name.

Vertical tab, form feed and NEL are Unicode category Cc but also
whitespace, so canonicalising the manager name collapsed them to
a space before the control-character guard saw the name: a pasted
VT/FF recorded silently instead of the named refusal every other
screen door gives. The guard reads the name as typed. Tab stays
allowed and collapses as before.

Hand calc: VT in the first manager name refused U+000B, settings
unset, tenure 0; clean save records, tenure 1; FF in the handover
new-manager name refused U+000C and NEL refused U+0085, current
manager unchanged, tenure 1; clean handover records, tenure 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_settings_control_chars2275 import BASE


class SettingsWhitespaceControlCharsTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[str, ...] = ()) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def setting(self, key: str) -> str:
        rows = self.sql("SELECT value FROM settings WHERE key=?", (key,))
        return str(rows[0][0]) if rows else ""

    def test_whitespace_control_characters_refused(self) -> None:
        status, _h, body = self.c.post(
            "/settings", dict(BASE, safety_manager_name="Layla\x0bMansour")
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Safety manager name", body)
        self.assertIn("U+000B", body)
        self.assertEqual(self.setting("safety_manager_name"), "")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(0,)])

        status, _h, _b = self.c.post("/settings", BASE)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(1,)])

        handover = {
            "form": "handover",
            "new_manager_name": "Omar Haddad",
            "effective_date": "2027-04-01",
            "reason": "Rotation",
            "reassign_open_actions": "no",
        }
        for value, code in (("Omar\x0cHaddad", "U+000C"), ("Omar\x85Haddad", "U+0085")):
            status, _h, body = self.c.post(
                "/settings", dict(handover, new_manager_name=value)
            )
            self.assertTrue(status.startswith("200"), (code, status))
            self.assertIn("New safety manager name", body)
            self.assertIn(code, body)
            self.assertEqual(self.setting("safety_manager_name"), "Layla Mansour")
            self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(1,)])

        status, _h, _b = self.c.post("/settings", handover)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("safety_manager_name"), "Omar Haddad")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM manager_tenure"), [(2,)])


if __name__ == "__main__":
    unittest.main()
