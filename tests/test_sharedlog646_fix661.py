"""A shared-log holder cannot stop keeping the log, or be deleted,
while short-term establishments keep their records with it
(1904.30): turning the holder itself into a shared-log site would
chain the dependents to an establishment that prints no log, so
their cases would vanish from every 300 Log and ITA file, and
deleting the holder would leave the dependents naming a ghost.
Both are refused by name, naming the dependents, and save/delete
nothing; repointing the dependents first makes either change
possible again."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


def site_fields(
    name, duration="one_year_or_longer", arrangement="own_log", shared_with=""
):
    return {
        "name": name,
        # Relative: an opening date more than 366 days ahead is refused
        # as a likely wrong year, so a fixed future year rots.
        "opened_date": (date.today() - timedelta(days=30)).isoformat(),
        "expected_duration": duration,
        "log_arrangement": arrangement,
        "shared_log_with": shared_with,
        "is_establishment": "1",
    }


class SharedLogHolder661Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.request("GET", "/")
        for fields in (
            site_fields("Yard661"),
            site_fields("Pier661"),
            site_fields("Annex661", "short_term", "shared_log", "Pier661"),
            site_fields("Depot661"),
            site_fields("Shed661", "short_term", "shared_log", "Depot661"),
        ):
            status, _h, body = self.c.post("/sites", fields)
            self.assertTrue(status.startswith("303"), (status, body))
        self.ids = {name: sid for sid, name in self.sql("SELECT id, name FROM sites")}

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, args=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, args).fetchall()
        conn.close()
        return rows

    def arrangement(self, name):
        return self.sql(
            "SELECT log_arrangement, shared_log_with FROM sites WHERE name=?", (name,)
        )[0]

    def test_holder_cannot_become_shared_log(self):
        status, _h, body = self.c.post(
            f"/sites/{self.ids['Pier661']}",
            site_fields("Pier661", "short_term", "shared_log", "Yard661"),
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Annex661", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.arrangement("Pier661"), ("own_log", ""))
        self.assertEqual(self.arrangement("Annex661"), ("shared_log", "Pier661"))

    def test_holder_rename_and_shared_in_one_edit_refused(self):
        status, _h, body = self.c.post(
            f"/sites/{self.ids['Pier661']}",
            site_fields("Pier661 West", "short_term", "shared_log", "Yard661"),
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Annex661", body)
        self.assertEqual(
            self.sql("SELECT name FROM sites WHERE id=?", (self.ids["Pier661"],))[0][0],
            "Pier661",
        )

    def test_holder_edit_keeping_own_log_still_works(self):
        fields = site_fields("Pier661")
        fields["city"] = "Docktown661"
        status, _h, _b = self.c.post(f"/sites/{self.ids['Pier661']}", fields)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT city FROM sites WHERE name='Pier661'")[0][0], "Docktown661"
        )

    def test_after_repointing_dependent_holder_can_share(self):
        status, _h, _b = self.c.post(
            f"/sites/{self.ids['Annex661']}",
            site_fields("Annex661", "short_term", "shared_log", "Yard661"),
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.c.post(
            f"/sites/{self.ids['Pier661']}",
            site_fields("Pier661", "short_term", "shared_log", "Yard661"),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.arrangement("Pier661"), ("shared_log", "Yard661"))

    def test_holder_cannot_be_deleted(self):
        status, _h, body = self.c.post(f"/sites/{self.ids['Depot661']}/delete", {})
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Shed661", body)
        self.assertIn("nothing was deleted", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sites WHERE name IN ('Depot661','Shed661')")[
                0
            ][0],
            2,
        )
        self.assertEqual(self.arrangement("Shed661"), ("shared_log", "Depot661"))

    def test_site_without_dependents_still_deletes(self):
        status, _h, _b = self.c.post(f"/sites/{self.ids['Yard661']}/delete", {})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sites WHERE name='Yard661'")[0][0], 0
        )


if __name__ == "__main__":
    unittest.main()
