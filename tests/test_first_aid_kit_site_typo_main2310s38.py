"""First-aid kit recorded against the wrong site.

Hand calculation first (today 2027-01-11): Alpha2310S38 opened
2026-12-01, Beta2310S38 opened 2026-12-20, Late2310S38 opened
2027-01-05. Kit FA-2310S38 placed 2026-12-28, interval 7 days,
checked complete 2027-01-04, so next due 2027-01-11 by hand.
Recorded against Alpha by mistake; it stands at Beta. Correcting
the site on the kit screen must move the kit and its CSV row to
Beta, keep the due date, and name old -> new site in history.
Blank, unknown, identical and outside-site-life corrections are
refused changing nothing; an absent site_id keeps the site.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidKitSiteTypoMain2310S38Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha2310S38", "2026-12-01"),
            ("Beta2310S38", "2026-12-20"),
            ("Late2310S38", "2027-01-05"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-2310S38",
                "site_id": "1",
                "location": "Gate cabin",
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana2310S38",
                "placed_date": "2026-12-28",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM first_aid_kits")[0][0])
        self.post_ok(
            f"/first-aid/{self.pk}",
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Nadia2310S38",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "site_id": "2",
            "location": "Gate cabin",
            "contents": "bandages; gauze; gloves",
            "responsible": "Ana2310S38",
            "placed_date": "2026-12-28",
            "check_interval_days": "7",
            "reason": "kit stands at Beta2310S38",
            "actor": "Ana2310S38",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok(f"/first-aid/{self.pk}", fields)

    def standing(self) -> list[tuple[Any, ...]]:
        return self.sql("SELECT site_id, correction_note FROM first_aid_kits")

    def test_kit_wrong_site_corrected(self) -> None:
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("Site: Alpha2310S38", page)
        self.assertIn("next check due 2027-01-11", page)
        self.assertIn("name='site_id'", page)
        for over, needle in (
            ({"site_id": ""}, "site_id"),
            ({"site_id": "999"}, "not a recorded site"),
            ({"site_id": "1"}, "nothing to correct"),
            ({"site_id": "3"}, "Late2310S38"),
        ):
            body = self.correct(**over)
            self.assertIn(needle, body, over)
            self.assertEqual(self.standing(), [(1, "")], over)
        self.correct()
        site_id, note = self.standing()[0]
        self.assertEqual(site_id, 2)
        self.assertIn("Alpha2310S38 -> Beta2310S38", note)
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("Site: Beta2310S38", page)
        self.assertIn("next check due 2027-01-11", page)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["site"], "Beta2310S38")
        self.assertEqual(rows[0]["next_due"], "2027-01-11")

    def test_absent_site_keeps_recorded_site(self) -> None:
        fields = {
            "form": "correct",
            "location": "Store cabin",
            "contents": "bandages; gauze; gloves",
            "responsible": "Ana2310S38",
            "placed_date": "2026-12-28",
            "check_interval_days": "7",
            "reason": "location typed wrong2310S38",
            "actor": "Ana2310S38",
            "event_date": "2027-01-11",
        }
        self.post_ok(f"/first-aid/{self.pk}", fields)
        self.assertEqual(
            self.sql("SELECT site_id, location FROM first_aid_kits"),
            [(1, "Store cabin")],
        )


if __name__ == "__main__":
    unittest.main()
