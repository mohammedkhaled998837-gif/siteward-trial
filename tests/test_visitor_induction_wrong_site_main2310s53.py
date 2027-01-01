"""Visitor induction recorded at the wrong site is correctable.

Hand numbers first (today 2027-01-11): Alpha2310S53 (site 1, wrong
pick) and Beta2310S53 (site 2, real site) opened 2026-12-01;
Delta2310S53 (site 3) opened 2027-01-07. VI-2310S53A Nadia2310S53
on Alpha, induction 2027-01-05, validity 30 days, so valid through
2027-02-04, acknowledged 2027-01-05. VI-2310S53B Nadia2310S53 live
at Beta, not acknowledged: live 2, acknowledged 1, pending 1.
Blank/unknown/late-opening/unchanged/no-reason site corrections and
correcting onto Beta while B stands there are refused storing
nothing; after withdrawing B the correction to Beta stands with
2027-02-04 unchanged, and an old form without site_id keeps Beta.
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


class VisitorInductionWrongSiteMain2310s53Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha2310S53", "2026-12-01"),
            ("Beta2310S53", "2026-12-01"),
            ("Delta2310S53", "2027-01-07"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.record("VI-2310S53A", "1", "2027-01-05", "acknowledged")
        self.record("VI-2310S53B", "2", "2027-01-06", "not_acknowledged")
        self.pk_a = self.pk("VI-2310S53A")
        self.pk_b = self.pk("VI-2310S53B")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def record(
        self, induction_id: str, site_id: str, day: str, acknowledgement: str
    ) -> None:
        acked = acknowledgement == "acknowledged"
        self.post_ok(
            "/visitor-inductions",
            {
                "induction_id": induction_id,
                "site_id": site_id,
                "visitor_name": "Nadia2310S53",
                "organisation": "Acme2310S53",
                "host_name": "Host2310S53",
                "inductor": "Inductor2310S53",
                "induction_date": day,
                "topics": "assembly point, PPE",
                "escort": "escorted",
                "acknowledgement": acknowledgement,
                "ack_date": day if acked else "",
                "ack_method": "signed sheet" if acked else "",
                "validity_days": "30",
                "notes": "",
            },
        )

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def pk(self, induction_id: str) -> int:
        return int(
            self.sql(
                "SELECT id FROM visitor_inductions WHERE induction_id=?",
                (induction_id,),
            )[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct_a(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "site_id": "1",
            "visitor_name": "Nadia2310S53",
            "organisation": "Acme2310S53",
            "host_name": "Host2310S53",
            "inductor": "Inductor2310S53",
            "induction_date": "2027-01-05",
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-05",
            "ack_method": "signed sheet",
            "validity_days": "30",
            "notes": "",
            "reason": "picked the wrong site2310S53",
            "actor": "Lead2310S53",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok(f"/visitor-inductions/{self.pk_a}", fields)

    def site_of_a(self) -> int:
        return int(
            self.sql("SELECT site_id FROM visitor_inductions WHERE id=?", (self.pk_a,))[
                0
            ][0]
        )

    def note_a(self) -> str:
        return str(
            self.sql(
                "SELECT correction_note FROM visitor_inductions WHERE id=?",
                (self.pk_a,),
            )[0][0]
        )

    def test_wrong_site_correction(self) -> None:
        body = self.get_ok(f"/visitor-inductions/{self.pk_a}")
        self.assertIn("name='site_id'", body)
        self.assertIn("Alpha2310S53", body)
        self.assertIn("2027-02-04", body)
        listing = self.get_ok("/visitor-inductions")
        self.assertIn("Live visitor inductions: 2", listing)
        self.assertIn("acknowledged: 1", listing)
        self.assertIn("pending acknowledgement: 1", listing)

        # Refused, nothing stored: blank, unknown, a site that opened
        # after the induction, the recorded site unchanged, no reason,
        # and Beta while the same visitor stands live there.
        for over, named in (
            ({"site_id": ""}, "site_id is empty"),
            ({"site_id": "999"}, "999"),
            ({"site_id": "3"}, "Delta2310S53"),
            ({"site_id": "1"}, "already stands with these values"),
            ({"site_id": "2", "reason": ""}, "reason"),
            ({"site_id": "2"}, "VI-2310S53B"),
        ):
            body = self.correct_a(**over)
            self.assertIn(named, body, over)
            self.assertEqual(self.site_of_a(), 1, over)
            self.assertEqual(self.note_a(), "", over)

        # Withdraw the Beta record, then the correction stands.
        self.post_ok(
            f"/visitor-inductions/{self.pk_b}",
            {
                "form": "withdraw",
                "reason": "recorded twice2310S53",
                "actor": "Lead2310S53",
                "event_date": "2027-01-11",
            },
        )
        listing = self.get_ok("/visitor-inductions")
        self.assertIn("Live visitor inductions: 1", listing)
        self.assertIn("pending acknowledgement: 0", listing)
        self.correct_a(site_id="2")
        self.assertEqual(self.site_of_a(), 2)
        self.assertIn("site Alpha2310S53 -> Beta2310S53", self.note_a())
        body = self.get_ok(f"/visitor-inductions/{self.pk_a}")
        self.assertIn("site: Beta2310S53", body)
        self.assertIn("2027-02-04", body)
        self.assertIn("acknowledged", body)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/visitor-inductions.csv"))))
        row_a = next(r for r in rows if r["induction_id"] == "VI-2310S53A")
        self.assertEqual(row_a["site"], "Beta2310S53")
        self.assertEqual(row_a["valid_through"], "2027-02-04")

        # Old form without site_id keeps the recorded site.
        fields = {
            "form": "correct",
            "visitor_name": "Nadia2310S53",
            "organisation": "Acme2310S53",
            "host_name": "Host Lead2310S53",
            "inductor": "Inductor2310S53",
            "induction_date": "2027-01-05",
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": "2027-01-05",
            "ack_method": "signed sheet",
            "validity_days": "30",
            "notes": "",
            "reason": "host spelling2310S53",
            "actor": "Lead2310S53",
            "event_date": "2027-01-11",
        }
        self.post_ok(f"/visitor-inductions/{self.pk_a}", fields)
        self.assertEqual(self.site_of_a(), 2)
        self.assertIn(
            "Host Lead2310S53", self.get_ok(f"/visitor-inductions/{self.pk_a}")
        )


if __name__ == "__main__":
    unittest.main()
