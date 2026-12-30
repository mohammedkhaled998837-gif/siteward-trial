"""Observation doors refuse control characters by name.

The length caps guard size, but a pasted binary column shift froze
NUL/escape bytes into the description, observer, where and severity
printed on the round page and carried into corrective actions. A
control character (Unicode category Cc) in any of those fields, in
the closure note, or in the withdraw reason is refused naming the
field and the character code, saving nothing — on the add door and
on the edit, close and withdraw doors alike; tab stays allowed,
newline stays allowed in the long texts, and ordinary text records
as before.

A clean Arabic observer name records whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationControlCharTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1))
        self.c = Client(self.app)
        self.c.request("GET", "/settings")  # creates the schema
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO sites(name) VALUES('Quay')")
        conn.execute(
            "INSERT INTO inspections(site_id, inspection_date, inspector,"
            " status, round_id) VALUES(1, '2046-02-03', 'Insp', 'done', 1)"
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
            "observer": "Insp",
            "location": "Deck",
            "severity": "high",
            "description": "guardrail pin missing",
        }
        form.update(over)
        return self.c.post("/inspections/1", form)

    def test_add_control_chars_refused_by_name_nothing_saved(self):
        for over, field, code in (
            ({"description": "pin\x00missing"}, "Observation description", "U+0000"),
            ({"observer": "Insp\x07x"}, "Observer", "U+0007"),
            ({"location": "Deck\x1bx"}, "Where", "U+001B"),
            ({"severity": "high\x7fx"}, "Severity", "U+007F"),
        ):
            status, _h, body = self.add(**over)
            # This form re-renders with its error block (200), the
            # same refusal shape as its length caps; it must not
            # redirect as if the observation had recorded.
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(field, body)
            self.assertIn(code, body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.observations(), [])

    def test_clean_observation_records_whole(self):
        status, _h, _b = self.add(
            observer="سارة",
            location="Deck\twest",
            description="line one\nline two",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.observations(),
            [("line one\nline two", "سارة", "Deck\twest", "high", "open", "", 0)],
        )

    def test_edit_close_withdraw_control_chars_refused(self):
        status, _h, _b = self.add()
        self.assertTrue(status.startswith("303"), status)
        # Edit door: poisoned description refused, old text stays.
        status, _h, body = self.c.post(
            "/observations/1/edit",
            {
                "description": "pin\x01missing",
                "observer": "Insp",
                "location": "Deck",
                "severity": "high",
                "observed_date": "2046-02-03",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Observation description", body)
        self.assertIn("U+0001", body)
        self.assertEqual(self.observations()[0][0], "guardrail pin missing")
        # Close door: poisoned note refused, still open; a clean
        # two-line note then closes whole.
        status, _h, body = self.c.post(
            "/observations/1/close", {"closure_note": "fixed\x08now"}
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertIn("Closure note", body)
        self.assertIn("U+0008", body)
        self.assertEqual(self.observations()[0][4], "open")
        status, _h, _b = self.c.post(
            "/observations/1/close", {"closure_note": "fixed\nverified"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.observations()[0][4:6], ("closed", "fixed\nverified"))
        # Withdraw door: poisoned reason refused, not withdrawn;
        # a clean reason then withdraws.
        status, _h, body = self.c.post(
            "/observations/1/withdraw", {"reason": "dup\x0bentry"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Withdraw reason", body)
        self.assertIn("U+000B", body)
        self.assertEqual(self.observations()[0][6], 0)
        status, _h, _b = self.c.post(
            "/observations/1/withdraw", {"reason": "duplicate entry"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.observations()[0][6], 1)


if __name__ == "__main__":
    unittest.main()
