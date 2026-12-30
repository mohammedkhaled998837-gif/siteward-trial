"""Determination choices read as typed at site save (1904.30).

Hand calc: own-establishment (1/0), expected duration
(one_year_or_longer/short_term) and 300 Log arrangement
(own_log/shared_log) are closed selects. A VT/FF/NEL around a valid
duration/log value must be refused naming the field and U+XXXX,
never trimmed into a determination never typed cleanly; a typed
banana/yes/<script> must be refused naming the field and the typed
value (escaped), with zero sites saved. Clean 1/one_year_or_longer/
own_log saves one site stored as typed; editing it to banana is
refused and the row stays; a short-term shared-log site naming the
clean site saves as before. Empty stays required.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "name": "Yard2612",
    "opened_date": "2028-01-01",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
    "size_code": "21",
    "establishment_type": "1",
}


class SiteDeterminationTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sites(self) -> list[tuple[str, int, str, str]]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(
                "SELECT name, is_establishment, expected_duration, "
                "log_arrangement FROM sites ORDER BY id"
            ).fetchall()
        finally:
            conn.close()

    def test_poisoned_choices_refused_named_nothing_saved(self) -> None:
        cases = [
            (
                {"expected_duration": "\x0bone_year_or_longer"},
                "Expected duration",
                "U+000B",
            ),
            ({"log_arrangement": "own_log\x85"}, "300 Log arrangement", "U+0085"),
            ({"is_establishment": "\x0c1"}, "own establishment", "U+000C"),
            ({"expected_duration": "banana"}, "Expected duration", "banana"),
            ({"log_arrangement": "yes"}, "300 Log arrangement", "yes"),
            ({"is_establishment": "yes"}, "own establishment", "yes"),
            (
                {"expected_duration": "<script>2612"},
                "Expected duration",
                "&lt;script&gt;2612",
            ),
        ]
        for patch, field, named in cases:
            status, _h, body = self.c.post("/sites", dict(SITE, **patch))
            self.assertTrue(status.startswith("200"), (patch, status))
            self.assertIn(field, body, patch)
            self.assertIn(named, body, patch)
            self.assertIn("Nothing was saved", body, patch)
            self.assertEqual(self.sites(), [], patch)
        # Empty stays required, still nothing saved.
        status, _h, body = self.c.post("/sites", dict(SITE, expected_duration=""))
        self.assertTrue(status.startswith("200"), status)
        self.assertEqual(self.sites(), [])

    def test_clean_saves_edit_refuses_shared_saves(self) -> None:
        status, _h, body = self.c.post("/sites", SITE)
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sites(), [("Yard2612", 1, "one_year_or_longer", "own_log")]
        )
        status, _h, body = self.c.post("/sites/1", dict(SITE, log_arrangement="banana"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("banana", body)
        self.assertEqual(
            self.sites(), [("Yard2612", 1, "one_year_or_longer", "own_log")]
        )
        # Short-term + shared log naming the clean site, as before.
        status, _h, body = self.c.post(
            "/sites",
            dict(
                SITE,
                name="Annex2612",
                is_establishment="0",
                expected_duration="short_term",
                log_arrangement="shared_log",
                shared_log_with="Yard2612",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sites(),
            [
                ("Yard2612", 1, "one_year_or_longer", "own_log"),
                ("Annex2612", 0, "short_term", "shared_log"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
