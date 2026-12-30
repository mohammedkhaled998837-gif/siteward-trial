"""Site identity is one establishment, not one spelling.

Quay523 and Quay+ZWSP+523 were created as two sites, as were the
NFC and NFD spellings of one accented name, splitting the
establishment log and its rates (1904.30 keeps records per
establishment). Case, zero-width and NFC/NFD variants are the same
site on create, on correction, in the roster and hours site
columns, and when naming the establishment a shared log is kept
with; the stored spelling is canonical (NFC, no zero-width).
"""

import os
import sqlite3
import tempfile
import unicodedata
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

ZW = "\u200b"


class Site523Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Cedar535",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def create(self, name, **overrides):
        fields = dict(SITE_ANSWERS, name=name)
        fields.update(overrides)
        return self.c.post("/sites", fields)

    def test_variant_create_refused_named_stored(self):
        status, _h, _b = self.create("Quay535")
        self.assertTrue(status.startswith("303"), status)
        for variant in ("quay535", "Quay" + ZW + "535", " QUAY535 "):
            status, _h, body = self.create(variant)
            self.assertTrue(status.startswith("200"), (variant, status))
            self.assertIn("Quay535", body)
            self.assertIn("already exists", body)
        self.assertEqual(self.sql("SELECT name FROM sites"), [("Quay535",)])

    def test_nfd_variant_refused_and_stored_canonical(self):
        nfc = unicodedata.normalize("NFC", "Café535")
        nfd = unicodedata.normalize("NFD", "Café535")
        status, _h, _b = self.create("Café" + ZW + "535")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT name FROM sites"), [(nfc,)])
        status, _h, body = self.create(nfd)
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already exists", body)
        self.assertEqual(len(self.sql("SELECT id FROM sites")), 1)

    def test_edit_to_variant_refused_unchanged(self):
        self.create("Quay535")
        self.create("Depot535")
        depot = self.sql("SELECT id FROM sites WHERE name='Depot535'")[0][0]
        fields = dict(SITE_ANSWERS, name="Quay" + ZW + "535")
        status, _h, body = self.c.post(f"/sites/{depot}", fields)
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already exists", body)
        self.assertEqual(
            self.sql("SELECT name FROM sites ORDER BY name"),
            [("Depot535",), ("Quay535",)],
        )

    def test_roster_and_hours_site_variant_resolve_to_stored(self):
        self.create("Quay535")
        quay = self.sql("SELECT id FROM sites")[0][0]
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\n"
            f"W535-1,Worker One,Carpenter,Quay{ZW}535,"
            "2027-01-01,employee\n"
        ).encode()
        _s, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster535.csv", roster)},
        )
        self.assertIn("1 added", body)
        self.assertEqual(self.sql("SELECT site_id FROM workers"), [(quay,)])
        hours = (
            "employee_id,site,period_start,period_end,"
            "hours_worked\n"
            f"W535-1,quay{ZW}535,2027-01-01,2027-01-31,100\n"
        ).encode()
        _s, _h, body = self.c.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("hours535.csv", hours)},
        )
        self.assertIn("Hours imported: 1 row(s)", body)
        self.assertEqual(
            self.sql("SELECT site_id, hours FROM hours_entries"), [(quay, "100")]
        )

    def test_shared_log_holder_variant_stores_stored_name(self):
        self.create("Quay535")
        status, _h, body = self.create(
            "Annex535",
            is_establishment="0",
            expected_duration="short_term",
            log_arrangement="shared_log",
            shared_log_with="Quay" + ZW + "535",
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT shared_log_with FROM sites WHERE name='Annex535'"),
            [("Quay535",)],
        )
