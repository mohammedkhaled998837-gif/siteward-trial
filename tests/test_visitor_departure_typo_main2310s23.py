"""Mistyped visitor sign-out correctable on its screen.

Hand expectation, written before running. Today 2027-01-11, site
opened 2026-12-01. Nadia2310S23 in 2027-01-10 08:30, expected
16:00; sign-out typed 2027-01-11 15:00 by Gtae2310S23, real
2027-01-10 15:00 by Gate2310S23 (typed stay 30.5 h, real 6.5 h).
As-of 2027-01-10 16:30: typed on site 1, 30 minutes overdue,
departed 0; corrected on site 0, overdue 0, departed 1.
Second visit in 2027-01-11 16:00 still on site is the control.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorDepartureTypoMain2310s23Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2310S23",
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

    def enter(self, entry_id: str, entry_at: str, expected: str) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": "1",
                "person_name": "Nadia2310S23",
                "kind": "visitor",
                "company": "Acme2310S23",
                "host": "Host2310S23",
                "purpose": "Delivery2310S23",
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Dina2310S23",
                "notes": "",
            },
        )

    def test_departure_corrected_entry_stands(self) -> None:
        self.enter("V-2310S23", "2027-01-10 08:30", "2027-01-10 16:00")
        self.post_ok(
            "/visitors/1",
            {
                "form": "sign_out",
                "departed_at": "2027-01-11 15:00",
                "actor": "Gtae2310S23",
            },
        )
        self.enter("V-2310S23B", "2027-01-11 16:00", "2027-01-11 18:00")
        check = self.post_ok(
            "/visitors", {"form": "check", "as_of": "2027-01-10 16:30"}
        )
        self.assertIn("on site: 1", check)
        self.assertIn("30 minutes", check)
        self.assertIn("departed: 0", check)
        detail = self.get("/visitors/1")
        self.assertIn("name='departed_at'", detail)
        self.assertIn("name='departed_by'", detail)
        self.assertNotIn("name='departed_by'", self.get("/visitors/2"))

        base = {
            "form": "correct",
            "entry_at": "2027-01-10 08:30",
            "host": "Host2310S23",
            "expected_departure": "2027-01-10 16:00",
            "induction_by": "Dina2310S23",
            "departed_by": "Gate2310S23",
            "reason": "gate log checked2310S23",
            "actor": "Gate2310S23",
            "event_date": "2027-01-11",
        }
        refused = [
            ("", "departed_at is empty"),
            ("2027-01-10 08:00", "2027-01-10 08:30"),
            ("2027-01-12 15:00", "2027-01-12"),
            ("2027-01-11 17:00", "V-2310S23B"),
        ]
        for departed_at, named in refused:
            body = self.post_ok("/visitors/1", {**base, "departed_at": departed_at})
            self.assertIn(named, body, departed_at)
            self.assertIn("out: 2027-01-11 15:00", self.get("/visitors/1"))
        body = self.post_ok(
            "/visitors/1",
            {**base, "departed_at": "2027-01-10 15:00", "departed_by": ""},
        )
        self.assertIn("departed_by is empty", body)
        self.assertIn("out: 2027-01-11 15:00", self.get("/visitors/1"))

        self.post_ok("/visitors/1", {**base, "departed_at": "2027-01-10 15:00"})
        detail = self.get("/visitors/1")
        self.assertIn("out: 2027-01-10 15:00", detail)
        self.assertIn("departed_at 2027-01-11 15:00 -&gt; 2027-01-10 15:00", detail)
        self.assertIn("departed_by Gtae2310S23 -&gt; Gate2310S23", detail)
        self.assertIn("gate log checked2310S23", detail)
        self.assertIn("In: 2027-01-10 08:30", detail)
        check = self.post_ok(
            "/visitors", {"form": "check", "as_of": "2027-01-10 16:30"}
        )
        self.assertIn("on site: 0", check)
        self.assertIn("overdue on site: 0", check)
        self.assertIn("departed: 1", check)
        csv_body = self.get("/visitors.csv")
        self.assertIn("2027-01-10 15:00,Gate2310S23", csv_body)
        self.assertIn("2027-01-11 15:00", csv_body)

        body = self.post_ok("/visitors/1", {**base, "departed_at": "2027-01-10 15:00"})
        self.assertIn("nothing changed", body)
        self.assertEqual(self.get("/visitors/1").count("departed_at 2027-01-11"), 1)

        # Old form without departed fields keeps the departure.
        old = {k: v for k, v in base.items() if k != "departed_by"}
        self.post_ok("/visitors/1", {**old, "host": "Host2310S23B"})
        detail = self.get("/visitors/1")
        self.assertIn("out: 2027-01-10 15:00", detail)
        self.assertIn("Host: Host2310S23B", detail)

        # Control: correcting a departure onto an on-site entry
        # is refused; it is not a back-door sign-out.
        body = self.post_ok(
            "/visitors/2",
            {
                **base,
                "entry_at": "2027-01-11 16:00",
                "expected_departure": "2027-01-11 18:00",
                "departed_at": "2027-01-11 17:00",
            },
        )
        self.assertIn("not signed out", body)
        self.assertIn("on site", self.get("/visitors/2"))
