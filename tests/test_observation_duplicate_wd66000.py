"""Identical live observation resubmitted respelled: refused.

Hand calculation first (today 2027-01-11): one done round
2027-01-08; observation "Guardrail pin missing66000", observer
"Nadia 66000", location "Deck edge66000", severity high, observed
2027-01-08 -> live observations 1, open 1. Resubmitting it
respelled (lowercase, double spaces, same date) must be refused
naming the standing observation; live stays 1. A different
observation "Housekeeping66000" stands: live 2. Editing the
second into the respelled copy of the first must be refused; it
stands as recorded. Withdrawing the first leaves live 1;
re-recording the identical observation stands (withdrawn does
not block): live 2, withdrawn 1. Restoring the first must then
be refused naming the standing copy; live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class ObservationDuplicateWd66000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha Yard66000", **SITE})
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-08",
                "inspector": "Nadia 66000",
                "area": "Deck66000",
                "status": "done",
                "notes": "",
            },
        )
        self.post_ok("/inspections/1", self.obs_form())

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

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        self.assertIn(needle, body, (path, status, body[-600:]))

    def obs_form(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "observation",
            "observed_date": "2027-01-08",
            "observer": "Nadia 66000",
            "location": "Deck edge66000",
            "severity": "high",
            "description": "Guardrail pin missing66000",
        }
        fields.update(over)
        return fields

    def counts(self) -> tuple[int, int]:
        live = int(
            self.sql("SELECT COUNT(*) FROM observations WHERE withdrawn=0")[0][0]
        )
        gone = int(
            self.sql("SELECT COUNT(*) FROM observations WHERE withdrawn=1")[0][0]
        )
        return live, gone

    def test_identical_live_observation_refused(self) -> None:
        self.assertEqual(self.counts(), (1, 0))
        respelled = {
            "observer": "nadia  66000",
            "location": "deck  edge66000",
            "severity": "HIGH",
            "description": "guardrail  pin missing66000",
        }
        self.post_refused(
            "/inspections/1", self.obs_form(**respelled), "Guardrail pin missing66000"
        )
        self.assertEqual(self.counts(), (1, 0))

        self.post_ok(
            "/inspections/1",
            self.obs_form(description="Housekeeping66000"),
        )
        self.assertEqual(self.counts(), (2, 0))
        second = int(self.sql("SELECT MAX(id) FROM observations")[0][0])

        edit = {k: v for k, v in self.obs_form(**respelled).items() if k != "form"}
        self.post_refused(
            f"/observations/{second}/edit", edit, "Guardrail pin missing66000"
        )
        self.assertEqual(self.counts(), (2, 0))
        self.assertEqual(
            self.sql(f"SELECT description FROM observations WHERE id={second}")[0][0],
            "Housekeeping66000",
        )

        self.post_ok("/observations/1/withdraw", {"reason": "entered twice66000"})
        self.assertEqual(self.counts(), (1, 1))
        self.post_ok("/inspections/1", self.obs_form())
        self.assertEqual(self.counts(), (2, 1))
        self.post_refused(
            "/observations/1/restore",
            {"reason": "sheet confirmed66000"},
            "Guardrail pin missing66000",
        )
        self.assertEqual(self.counts(), (2, 1))


if __name__ == "__main__":
    unittest.main()
