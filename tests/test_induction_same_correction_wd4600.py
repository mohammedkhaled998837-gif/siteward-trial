"""Visitor induction correction with recorded values refused.

Hand calculation first (today 2027-01-11): VI-4600 Amal4600
induction 2027-01-05, validity 30 days -> valid through
2027-02-04, acknowledged 2027-01-05 signed, live 1,
acknowledged 1, pending 0, expired 0. Resubmitting the
correction form with every recorded value (validity written
030) must be refused by name and write no history. A real
correction of the inductor spelling Inductorr4600 ->
Inductor4600 writes one history line; resubmitting that form
is refused and the history stands at one line, dates unchanged.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InductionSameCorrectionWd4600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Induction Site4600",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": "VI-4600",
                "site_id": "1",
                "visitor_name": "Amal4600",
                "organisation": "Acme4600",
                "host_name": "Host4600",
                "inductor": "Inductorr4600",
                "induction_date": "2027-01-05",
                "topics": "assembly point, PPE",
                "escort": "escorted",
                "acknowledgement": "acknowledged",
                "ack_date": "2027-01-05",
                "ack_method": "signed sheet",
                "validity_days": "30",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM visitor_inductions WHERE induction_id='VI-4600'")[
                0
            ][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "visitor_name": "Amal4600",
            "organisation": "Acme4600",
            "host_name": "Host4600",
            "inductor": "Inductorr4600",
            "induction_date": "2027-01-05",
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-05",
            "ack_method": "signed sheet",
            "validity_days": "030",
            "notes": "",
            "reason": "inductor spelling4600",
            "actor": "Lead4600",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok(f"/visitor-inductions/{self.pk}", fields)

    def note(self) -> str:
        return str(
            self.sql(
                "SELECT correction_note FROM visitor_inductions WHERE id=?",
                (self.pk,),
            )[0][0]
        )

    def test_same_correction_refused_history_stands(self) -> None:
        body = self.get_ok(f"/visitor-inductions/{self.pk}")
        self.assertIn("2027-02-04", body)
        # Identical values: refused by name, no history written.
        body = self.correct()
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.note(), "")
        # Real correction: one history line, dates stand.
        self.correct(inductor="Inductor4600", validity_days="30")
        self.assertIn("inductor Inductorr4600 -> Inductor4600", self.note())
        self.assertEqual(self.note().count("Corrected"), 1)
        # Resubmit: refused, history stands at one line.
        body = self.correct(inductor="Inductor4600", validity_days="30")
        self.assertIn("already stands with these values", body)
        self.assertEqual(self.note().count("Corrected"), 1)
        self.assertNotIn("no field changed", self.note())
        body = self.get_ok(f"/visitor-inductions/{self.pk}")
        self.assertIn("Inductor4600", body)
        self.assertIn("2027-02-04", body)


if __name__ == "__main__":
    unittest.main()
