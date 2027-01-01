"""Mistyped visitor kind/company correctable on its screen.

Hand expectation, written before running. Today 2027-01-11, site
Alpha2310S45 opened 2026-12-01. V-2310S45 Nadia2310S45 in
2027-01-11 08:30, expected 16:00, kind picked visitor (really a
contractor), company typed Acme2310S45X (real Acme2310S45),
still on site. Control V-2310S45B Omar2310S45 visitor of
Beta2310S45 in 09:00, expected 12:00. On site 2, departed 0.
Blank kind, unchosen kind, blank company and unchanged values
are refused, nothing stored. Correcting kind and company
stands, old -> new both named, entry/host/purpose/expected/
induction confirmer unchanged, control untouched.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorKindCompanyTypoMain2310s45Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S45",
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
        self,
        entry_id: str,
        person: str,
        kind: str,
        company: str,
        entry_at: str,
        expected: str,
    ) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": "1",
                "person_name": person,
                "kind": kind,
                "company": company,
                "host": "Host2310S45",
                "purpose": "Stores2310S45",
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Dina2310S45",
                "notes": "",
            },
        )

    def test_kind_and_company_corrected_entry_stands(self) -> None:
        self.enter(
            "V-2310S45",
            "Nadia2310S45",
            "visitor",
            "Acme2310S45X",
            "2027-01-11 08:30",
            "2027-01-11 16:00",
        )
        self.enter(
            "V-2310S45B",
            "Omar2310S45",
            "visitor",
            "Beta2310S45",
            "2027-01-11 09:00",
            "2027-01-11 12:00",
        )
        detail = self.get("/visitors/1")
        self.assertIn("name='kind'", detail)
        self.assertIn("name='company'", detail)
        self.assertIn("value='Acme2310S45X'", detail)

        base = {
            "form": "correct",
            "person_name": "Nadia2310S45",
            "entry_at": "2027-01-11 08:30",
            "host": "Host2310S45",
            "purpose": "Stores2310S45",
            "expected_departure": "2027-01-11 16:00",
            "induction_by": "Dina2310S45",
            "reason": "badge checked2310S45",
            "actor": "Gate2310S45",
            "event_date": "2027-01-11",
        }
        body = self.post_ok(
            "/visitors/1", {**base, "kind": "", "company": "Acme2310S45"}
        )
        self.assertIn("kind", body)
        self.assertIn("never assumed", body)
        self.assertIn("visitor", self.get("/visitors/1"))

        body = self.post_ok(
            "/visitors/1", {**base, "kind": "guest2310S45", "company": "Acme2310S45"}
        )
        self.assertIn("never assumed", body)
        self.assertIn("Acme2310S45X", self.get("/visitors/1"))

        body = self.post_ok(
            "/visitors/1", {**base, "kind": "contractor", "company": ""}
        )
        self.assertIn("company is empty", body)
        self.assertIn("Acme2310S45X", self.get("/visitors/1"))

        body = self.post_ok(
            "/visitors/1", {**base, "kind": "visitor", "company": "Acme2310S45X"}
        )
        self.assertIn("nothing changed", body)

        self.post_ok(
            "/visitors/1", {**base, "kind": "contractor", "company": "Acme2310S45"}
        )
        detail = self.get("/visitors/1")
        self.assertIn("contractor", detail)
        self.assertIn("Acme2310S45", detail)
        self.assertIn("kind visitor -&gt; contractor", detail)
        self.assertIn("company Acme2310S45X -&gt; Acme2310S45", detail)
        self.assertIn("badge checked2310S45", detail)
        self.assertIn("In: 2027-01-11 08:30", detail)
        self.assertIn("Host: Host2310S45", detail)
        self.assertIn("Purpose / area: Stores2310S45", detail)
        self.assertIn("expected out: 2027-01-11 16:00", detail)
        self.assertIn("Induction confirmed by Dina2310S45", detail)
        self.assertIn("on site", detail)
        control = self.get("/visitors/2")
        self.assertIn("visitor", control)
        self.assertIn("Beta2310S45", control)
        csv_body = self.get("/visitors.csv")
        self.assertIn("contractor", csv_body)
        self.assertIn("kind visitor -> contractor", csv_body)
        self.assertIn("company Acme2310S45X -> Acme2310S45", csv_body)

        # Old form without kind/company keeps the recorded values.
        self.post_ok("/visitors/1", {**base, "host": "Host2310S45B"})
        detail = self.get("/visitors/1")
        self.assertIn("contractor", detail)
        self.assertIn("Acme2310S45", detail)
        self.assertIn("Host: Host2310S45B", detail)
