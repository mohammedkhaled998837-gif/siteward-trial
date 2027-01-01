"""Mistyped visitor purpose/area correctable on its screen.

Hand expectation, written before running. Today 2027-01-11, site
Alpha2310S39 opened 2026-12-01. V-2310S39 Nadia2310S39 in
2027-01-11 08:30, expected 16:00, purpose typed North gate2310S39
(real South gate2310S39), still on site. Control V-2310S39B
Omar2310S39 in 09:00, expected 12:00, purpose Stores2310S39.
On site now 2, departed 0. Blank purpose and unchanged values
are refused, nothing stored. Correcting the purpose stands,
old -> new named, entry/host/expected/induction confirmer
unchanged, on site still 2, control untouched.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorPurposeTypoMain2310s39Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S39",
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
        self, entry_id: str, person: str, purpose: str, entry_at: str, expected: str
    ) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": "1",
                "person_name": person,
                "kind": "visitor",
                "company": "Acme2310S39",
                "host": "Host2310S39",
                "purpose": purpose,
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Dina2310S39",
                "notes": "",
            },
        )

    def test_purpose_corrected_entry_stands(self) -> None:
        self.enter(
            "V-2310S39",
            "Nadia2310S39",
            "North gate2310S39",
            "2027-01-11 08:30",
            "2027-01-11 16:00",
        )
        self.enter(
            "V-2310S39B",
            "Omar2310S39",
            "Stores2310S39",
            "2027-01-11 09:00",
            "2027-01-11 12:00",
        )
        detail = self.get("/visitors/1")
        self.assertIn("name='purpose'", detail)
        self.assertIn("value='North gate2310S39'", detail)

        base = {
            "form": "correct",
            "person_name": "Nadia2310S39",
            "entry_at": "2027-01-11 08:30",
            "host": "Host2310S39",
            "expected_departure": "2027-01-11 16:00",
            "induction_by": "Dina2310S39",
            "reason": "badge checked2310S39",
            "actor": "Gate2310S39",
            "event_date": "2027-01-11",
        }
        body = self.post_ok("/visitors/1", {**base, "purpose": ""})
        self.assertIn("purpose is empty", body)
        self.assertIn("North gate2310S39", self.get("/visitors/1"))

        body = self.post_ok("/visitors/1", {**base, "purpose": "North gate2310S39"})
        self.assertIn("nothing changed", body)

        self.post_ok("/visitors/1", {**base, "purpose": "South gate2310S39"})
        detail = self.get("/visitors/1")
        self.assertIn("Purpose / area: South gate2310S39", detail)
        self.assertIn("purpose North gate2310S39 -&gt; South gate2310S39", detail)
        self.assertIn("badge checked2310S39", detail)
        self.assertIn("In: 2027-01-11 08:30", detail)
        self.assertIn("Host: Host2310S39", detail)
        self.assertIn("expected out: 2027-01-11 16:00", detail)
        self.assertIn("Induction confirmed by Dina2310S39", detail)
        self.assertIn("on site", detail)
        self.assertIn("Stores2310S39", self.get("/visitors/2"))
        csv_body = self.get("/visitors.csv")
        self.assertIn("South gate2310S39", csv_body)
        self.assertIn("purpose North gate2310S39 -> South gate2310S39", csv_body)

        # Old form without purpose keeps the recorded purpose.
        self.post_ok("/visitors/1", {**base, "host": "Host2310S39B"})
        detail = self.get("/visitors/1")
        self.assertIn("Purpose / area: South gate2310S39", detail)
        self.assertIn("Host: Host2310S39B", detail)
