"""Lock releaser name typo corrected, release stands (wd2501).

Hand calculation first (today 2027-01-11): LO-2501 lock on
Pump P-2501 applied by Sara2501 at 08:00, released at 10:00
(120 minutes) with the releaser written "Sraa2501"; the lock
tag says Sara2501. Still locked 0, released 1. Correcting the
name with a written reason must leave the release, both times
and the counts standing, name old and new with the reason on
the entry page, put Sara2501 in the CSV, and drop the
"not the person who applied it" warning. The only path today
is reopening the release, which would show the pump still
locked again for a spelling mistake.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoReleaserTypo2501Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Energy Site2501",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/loto",
            {
                "lock_id": "LO-2501",
                "site_id": "1",
                "equipment": "Pump P-2501",
                "energy_source": "electrical 480V as entered",
                "isolation_point": "MCC disconnect D2501",
                "device_kind": "lock",
                "applied_by": "Sara2501",
                "applied_at": "2027-01-11 08:00",
                "work_task": "Replace seal2501",
                "notes": "",
            },
        )
        self.pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO-2501'")[0][0]
        self.post_ok(
            f"/loto/{self.pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 10:00",
                "released_by": "Sraa2501",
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def post_refused(self, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(f"/loto/{self.pk}", fields)
        self.assertIn(needle, body, (status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def correct(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "correct_released_by",
            "released_by": "Sara2501",
            "reason": "Lock tag2501 says Sara2501",
            "actor": "Layla2501",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_releaser_typo_corrected_release_stands(self) -> None:
        detail = self.get_ok(f"/loto/{self.pk}")
        self.assertIn("released by Sraa2501", detail)
        self.assertIn("not the person who applied", detail)

        self.post_refused(self.correct(released_by=""), "released_by is empty")
        self.post_refused(self.correct(released_by="Sraa2501"), "already")
        self.post_refused(self.correct(reason=""), "reason")
        self.assertEqual(
            self.sql("SELECT released_by FROM loto_entries"), [("Sraa2501",)]
        )

        self.post_ok(f"/loto/{self.pk}", self.correct())
        detail = self.get_ok(f"/loto/{self.pk}")
        self.assertIn("released by Sara2501", detail)
        self.assertNotIn("not the person who applied", detail)
        self.assertIn("Sraa2501", detail)  # old name kept named
        self.assertIn("Lock tag2501 says Sara2501", detail)
        self.assertIn("2027-01-11 08:00", detail)
        self.assertIn("2027-01-11 10:00", detail)
        self.assertIn("released", detail)

        check = self.post_ok("/loto", {"form": "check", "as_of": "2027-01-11 12:00"})
        self.assertIn("still locked: 0", check)
        self.assertIn("released: 1", check)
        csv_body = self.get_ok("/loto.csv")
        self.assertIn("Sara2501", csv_body)
        # wd2542: the old spelling is now named in the CSV
        # correction_note history column with its reason, so it
        # must appear there; the released_by column itself holds
        # only the corrected name (asserted on the page above).
        self.assertIn("Sraa2501 -> Sara2501", csv_body)


if __name__ == "__main__":
    unittest.main()
