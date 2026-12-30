"""Breaker500 defect 1: company identity split by spelling variant.

Steel500 created, steel500 refused, but Steel+ZWSP+500 was created as a
second company. One company, one identity: case, zero-width and
NFC/NFD variants are the same company on create, on edit, and in the
roster company column; the stored spelling is canonical (NFC, no
zero-width characters).
"""

import os
import sqlite3
import tempfile
import unicodedata
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

ZW = "\u200b"


class Company500Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def create(self, name, kind="subcontractor"):
        return self.c.post(
            "/companies",
            {"name": name, "kind": kind, "contact": "Sam", "scope": "steel"},
        )

    def test_variant_create_refused_named_stored(self):
        status, _h, _b = self.create("Steel510")
        self.assertTrue(status.startswith("303"), status)
        for variant in ("steel510", "Steel" + ZW + "510", " STEEL510 "):
            status, _h, body = self.create(variant)
            self.assertTrue(status.startswith("200"), (variant, status))
            self.assertIn("Steel510", body)
            self.assertIn("already exists", body)
            self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT name FROM companies"), [("Steel510",)])

    def test_nfd_variant_refused_and_stored_canonical(self):
        nfc = unicodedata.normalize("NFC", "Café510 Steel")
        nfd = unicodedata.normalize("NFD", "Café510 Steel")
        status, _h, _b = self.create("Café" + ZW + "510 Steel")
        self.assertTrue(status.startswith("303"), status)
        # Stored spelling carries no zero-width character.
        self.assertEqual(self.sql("SELECT name FROM companies"), [(nfc,)])
        status, _h, body = self.create(nfd)
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already exists", body)
        self.assertEqual(len(self.sql("SELECT id FROM companies")), 1)

    def test_edit_to_variant_refused_unchanged(self):
        self.create("Steel510")
        self.create("Volt510")
        volt = self.sql("SELECT id FROM companies WHERE name='Volt510'")[0][0]
        status, _h, body = self.c.post(
            f"/companies/{volt}/edit",
            {
                "name": "Steel" + ZW + "510",
                "kind": "subcontractor",
                "contact": "Sam",
                "scope": "steel",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already exists", body)
        self.assertEqual(
            self.sql("SELECT name FROM companies ORDER BY name"),
            [("Steel510",), ("Volt510",)],
        )

    def test_roster_company_variant_resolves_to_stored(self):
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Cedar510",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Rana510",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Depot510", opened_date="2027-01-01")
        )
        self.create("Steel510")
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type,company,day_to_day_supervised\n"
            "W510,Sami510,Welder,Depot510,2026-06-01,subcontractor,"
            "steel" + ZW + "510,yes\n"
        )
        _s, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster510.csv", roster.encode())},
        )
        self.assertIn("1 added", body)
        steel = self.sql("SELECT id FROM companies WHERE name='Steel510'")[0][0]
        self.assertEqual(
            self.sql("SELECT company_id FROM workers WHERE employee_id='W510'"),
            [(steel,)],
        )


if __name__ == "__main__":
    unittest.main()
