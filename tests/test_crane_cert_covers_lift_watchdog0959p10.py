"""Crane certificate must cover the lift date (watchdog0959p10).

Hand calculation first (today pinned 2027-04-15): site Alpha0959P10
opened 2026-12-01. Worker W0959P10 held an operator certificate
trained 2021-12-31 expiring 2026-12-31, renewed trained 2027-02-01
expiring 2032-02-01. A lift on 2027-01-15 falls in the gap (15 days
after the old expiry, 17 days before the renewal), so 0 recorded
certificates cover it and the permit is refused naming both
intervals. A lift on 2026-12-15 is inside the old certificate and a
lift on 2027-03-01 inside the renewal: both issue. Worker
W0959P10B first trained 2027-03-01 expiring 2032-03-01; a lift on
2027-02-15 is 14 days before that training and is refused naming
2027-03-01. Stored permits at the end: exactly the 2 covered lifts.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "record_id,worker_id,topic,standard,training_date,"
    "trainer_or_evaluator,expiry_kind,expiry_or_review_date,"
    "trigger_event,trigger_date,evidence\n"
)


class CraneCertCoversLiftWatchdog0959p10Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0959P10",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/companies",
            {
                "name": "OWN0959P10",
                "kind": "own",
                "contact": "Office0959P10",
                "scope": "site work",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id, full_name, site_id, "
            "hire_date) VALUES(?,?,1,'2026-12-01')",
            [("W0959P10", "Mona0959P10"), ("W0959P10B", "Omar0959P10")],
        )
        conn.commit()
        conn.close()
        body = self.upload_training(
            "CERT-A0959P10,W0959P10,crane operator certification,"
            "1926.1427(d),2021-12-31,Org0959P10,osha_calendar,"
            "2026-12-31,,,cert\n"
        )
        self.assertIn("1 imported", body)
        body = self.upload_training(
            "CERT-B0959P10,W0959P10,crane operator certification,"
            "1926.1427(d),2027-02-01,Org0959P10,osha_calendar,"
            "2032-02-01,,,renewal cert\n"
            "CERT-C0959P10,W0959P10B,crane operator certification,"
            "1926.1427(d),2027-03-01,Org0959P10,osha_calendar,"
            "2032-03-01,,,cert\n"
        )
        self.assertIn("2 imported", body)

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

    def upload_training(self, rows: str) -> str:
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("t.csv", (HEADER + rows).encode())},
        )
        return str(body)

    def lift(self, permit_id: str, worker: str, day: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "lifting",
                "site": "Alpha0959P10",
                "location": "Crane pad0959P10",
                "company_id": "OWN0959P10",
                "issued_by": "Mina0959P10",
                "starts_at": f"{day}T08:00",
                "ends_at": f"{day}T12:00",
                "workers": worker,
                "controls": f"operator {worker}; slings ok",
            },
        )
        return status, str(body)

    def test_lift_in_certificate_gap_or_before_training_refused(self) -> None:
        # In the gap between expiry and renewal: refused, naming
        # both recorded intervals and the lift date.
        _s, body = self.lift("P-GAP0959P10", "W0959P10", "2027-01-15")
        self.assertIn("does not cover the lift date 2027-01-15", body)
        self.assertIn("2021-12-31", body)
        self.assertIn("2026-12-31", body)
        self.assertIn("2027-02-01", body)
        self.assertIn("2032-02-01", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P-GAP0959P10'"),
            [(0,)],
        )
        # Before the first certificate was taken: refused too.
        _s, body = self.lift("P-EARLY0959P10", "W0959P10B", "2027-02-15")
        self.assertIn("does not cover the lift date 2027-02-15", body)
        self.assertIn("2027-03-01", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P-EARLY0959P10'"),
            [(0,)],
        )
        # Inside the superseded old certificate: covered then.
        status, body = self.lift("P-OLD0959P10", "W0959P10", "2026-12-15")
        self.assertTrue(status.startswith("303"), body)
        # Inside the renewal: covered.
        status, body = self.lift("P-NEW0959P10", "W0959P10", "2027-03-01")
        self.assertTrue(status.startswith("303"), body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM permits"), [(2,)])
