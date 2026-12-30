"""Observation doors refuse trailing whitespace control characters.

A VT, FF or NEL at either end of a typed observation value is a
control character like the internal NUL/BEL/ESC the doors already
refuse by name; stripping the value before the check removed it
silently and recorded the trimmed text as if typed clean. The guard
reads each value as typed on the add, edit, close and withdraw
doors, naming the field and the character code and saving nothing;
tab stays allowed, newlines stay allowed in the long texts, and
ordinary text records whole.

Clean English observer names record whole on add and edit.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationTrailingControlCharTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1))
        self.c = Client(self.app)
        self.c.request("GET", "/settings")  # creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay2400')")
        conn.execute(
            "INSERT INTO inspections(site_id, inspection_date, inspector,"
            " status, round_id) VALUES(1, '2046-02-03', 'Insp2400',"
            " 'done', 1)"
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def observations(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT description, observer, location, severity, status,"
            " closure_note, withdrawn FROM observations ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def add(self, **over):
        form = {
            "form": "observation",
            "observed_date": "2046-02-03",
            "observer": "Insp2400",
            "location": "Deck2400",
            "severity": "high2400",
            "description": "guardrail pin missing2400",
        }
        form.update(over)
        return self.c.post("/inspections/1", form)

    def test_add_trailing_control_chars_refused_nothing_saved(self):
        for over, field, code in (
            ({"observer": "Sara2400\x0b"}, "Observer", "U+000B"),
            (
                {"description": "\x85pin missing2400"},
                "Observation description",
                "U+0085",
            ),
            ({"location": "Deck2400\x0c"}, "Where", "U+000C"),
            ({"severity": "\x0bhigh2400"}, "Severity", "U+000B"),
        ):
            status, _h, body = self.add(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(field, body)
            self.assertIn(code, body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.observations(), [])

    def test_clean_add_edit_close_withdraw_record_whole(self):
        status, _h, _b = self.add(
            observer="Sara2400",
            location="Deck2400\twest",
            description="line one2400\nline two2400",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.observations(),
            [
                (
                    "line one2400\nline two2400",
                    "Sara2400",
                    "Deck2400\twest",
                    "high2400",
                    "open",
                    "",
                    0,
                )
            ],
        )
        # Edit door: trailing FF in the observer refused, old stays.
        edit = {
            "description": "guardrail pin missing2400",
            "observer": "Layla2400\x0c",
            "location": "Deck2400",
            "severity": "high2400",
            "observed_date": "2046-02-03",
        }
        status, _h, body = self.c.post("/observations/1/edit", edit)
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Observer", body)
        self.assertIn("U+000C", body)
        self.assertEqual(self.observations()[0][1], "Sara2400")
        edit["observer"] = "Layla2400"
        status, _h, _b = self.c.post("/observations/1/edit", edit)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.observations()[0][1], "Layla2400")
        # Close door: trailing VT in the note refused, still open;
        # a clean two-line note then closes whole.
        status, _h, body = self.c.post(
            "/observations/1/close", {"closure_note": "fixed2400\x0b"}
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("Closure note", body)
        self.assertIn("U+000B", body)
        self.assertEqual(self.observations()[0][4], "open")
        status, _h, _b = self.c.post(
            "/observations/1/close", {"closure_note": "fixed2400\nverified2400"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.observations()[0][4:6], ("closed", "fixed2400\nverified2400")
        )
        # Withdraw door: leading NEL in the reason refused, not
        # withdrawn; a clean reason then withdraws.
        status, _h, body = self.c.post(
            "/observations/1/withdraw", {"reason": "\x85duplicate2400"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Withdraw reason", body)
        self.assertIn("U+0085", body)
        self.assertEqual(self.observations()[0][6], 0)
        status, _h, _b = self.c.post(
            "/observations/1/withdraw", {"reason": "duplicate2400 entry"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.observations()[0][6], 1)


if __name__ == "__main__":
    unittest.main()
