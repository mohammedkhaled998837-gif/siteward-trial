"""LOTO correction history named in CSV export (wd2542).

Hand calculation first (today 2027-01-11): LO-2542 lock on
Pump P-2542 applied by Sara2542 at 08:00, transferred to
Omar2542 at 09:00 for shift handover, released at 11:00
(180 minutes after applying) with the releaser written
"Oamr2542"; the lock tag says Omar2542. Still locked 0,
released 1. Correcting the releaser spelling with a written
reason must leave both times, the holder and the counts
standing, and the CSV correction_note column must name both
corrections old -> new with their reasons, so whoever
receives the file does not see the corrected names as if
first recorded. Blank name and no reason refused by name,
nothing stored.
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


class LotoCsvHistory2542Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Energy Site2542",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/loto",
            {
                "lock_id": "LO-2542",
                "site_id": "1",
                "equipment": "Pump P-2542",
                "energy_source": "electrical 480V as entered",
                "isolation_point": "MCC disconnect D2542",
                "device_kind": "lock",
                "applied_by": "Sara2542",
                "applied_at": "2027-01-11 08:00",
                "work_task": "Replace seal2542",
                "notes": "",
            },
        )
        self.pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO-2542'")[0][0]
        self.post_ok(
            f"/loto/{self.pk}",
            {
                "form": "transfer",
                "transferred_to": "Omar2542",
                "transferred_at": "2027-01-11 09:00",
                "reason": "Shift handover2542",
            },
        )
        self.post_ok(
            f"/loto/{self.pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 11:00",
                "released_by": "Oamr2542",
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
            "released_by": "Omar2542",
            "reason": "Lock tag2542 says Omar2542",
            "actor": "Layla2542",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_correction_history_named_in_csv(self) -> None:
        self.post_refused(self.correct(released_by=""), "released_by is empty")
        self.post_refused(self.correct(reason=""), "reason")
        self.assertEqual(
            self.sql("SELECT released_by FROM loto_entries"), [("Oamr2542",)]
        )

        self.post_ok(f"/loto/{self.pk}", self.correct())
        detail = self.get_ok(f"/loto/{self.pk}")
        self.assertIn("released by Omar2542", detail)
        self.assertIn("Oamr2542", detail)  # old name kept named
        self.assertIn("2027-01-11 08:00", detail)
        self.assertIn("2027-01-11 11:00", detail)

        check = self.post_ok("/loto", {"form": "check", "as_of": "2027-01-11 12:00"})
        self.assertIn("still locked: 0", check)
        self.assertIn("released: 1", check)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/loto.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["lock_id"], "LO-2542")
        self.assertEqual(row["applied_by"], "Omar2542")
        self.assertEqual(row["released_by"], "Omar2542")
        self.assertEqual(row["status"], "released")
        note = row["correction_note"]
        self.assertIn("Transferred from Sara2542 to Omar2542", note)
        self.assertIn("Shift handover2542", note)
        self.assertIn("Oamr2542 -> Omar2542", note)
        self.assertIn("Lock tag2542 says Omar2542", note)


if __name__ == "__main__":
    unittest.main()
