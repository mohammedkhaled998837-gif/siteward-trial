"""Mistyped visitor name correctable on its screen.

Hand expectation, written before running. Today 2027-01-11, sites
Alpha2310S30 and Beta2310S30 opened 2026-12-01. V-2310S30 at
Alpha typed Nadiaa2310S30 (real Nadia2310S30), in 08:30, expected
16:00, still on site. Control V-2310S30B Omar2310S30 at Beta, in
09:00, expected 12:00, still on site. On site now 2, departed 0.
Blank name, correcting onto respelled Omar (overlaps the Beta
visit from 09:00), and unchanged values are refused, nothing
stored. Correcting to Nadia2310S30 stands, old -> new named,
entry/host/expected/induction confirmer unchanged, on site still 2.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorNameTypoMain2310s30Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha2310S30", "Beta2310S30"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def enter(
        self, entry_id: str, site_id: str, person: str, entry_at: str, expected: str
    ) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": site_id,
                "person_name": person,
                "kind": "visitor",
                "company": "Acme2310S30",
                "host": "Host2310S30",
                "purpose": "Delivery2310S30",
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Dina2310S30",
                "notes": "",
            },
        )

    def test_name_corrected_entry_stands(self) -> None:
        self.enter(
            "V-2310S30", "1", "Nadiaa2310S30", "2027-01-11 08:30", "2027-01-11 16:00"
        )
        self.enter(
            "V-2310S30B", "2", "Omar2310S30", "2027-01-11 09:00", "2027-01-11 12:00"
        )
        listing = self.get("/visitors")
        self.assertIn("2", listing)
        detail = self.get("/visitors/1")
        self.assertIn("name='person_name'", detail)
        self.assertIn("value='Nadiaa2310S30'", detail)

        base = {
            "form": "correct",
            "entry_at": "2027-01-11 08:30",
            "host": "Host2310S30",
            "expected_departure": "2027-01-11 16:00",
            "induction_by": "Dina2310S30",
            "reason": "badge checked2310S30",
            "actor": "Gate2310S30",
            "event_date": "2027-01-11",
        }
        body = self.post_ok("/visitors/1", {**base, "person_name": ""})
        self.assertIn("person_name is empty", body)
        self.assertIn("Nadiaa2310S30", self.get("/visitors/1"))

        body = self.post_ok("/visitors/1", {**base, "person_name": "OMAR2310S30"})
        self.assertIn("V-2310S30B", body)
        self.assertIn("Beta2310S30", body)
        self.assertIn("Nadiaa2310S30", self.get("/visitors/1"))

        body = self.post_ok("/visitors/1", {**base, "person_name": "Nadiaa2310S30"})
        self.assertIn("nothing changed", body)

        self.post_ok("/visitors/1", {**base, "person_name": "Nadia2310S30"})
        detail = self.get("/visitors/1")
        self.assertIn("V-2310S30 — Nadia2310S30", detail)
        self.assertIn("person_name Nadiaa2310S30 -&gt; Nadia2310S30", detail)
        self.assertIn("badge checked2310S30", detail)
        self.assertIn("In: 2027-01-11 08:30", detail)
        self.assertIn("Host: Host2310S30", detail)
        self.assertIn("expected out: 2027-01-11 16:00", detail)
        self.assertIn("Induction confirmed by Dina2310S30", detail)
        self.assertIn("on site", detail)
        self.assertIn("Omar2310S30", self.get("/visitors/2"))
        csv_body = self.get("/visitors.csv")
        self.assertIn("Nadia2310S30", csv_body)
        self.assertIn("person_name Nadiaa2310S30 -> Nadia2310S30", csv_body)

        # Old form without person_name keeps the recorded name.
        self.post_ok("/visitors/1", {**base, "host": "Host2310S30B"})
        detail = self.get("/visitors/1")
        self.assertIn("V-2310S30 — Nadia2310S30", detail)
        self.assertIn("Host: Host2310S30B", detail)
