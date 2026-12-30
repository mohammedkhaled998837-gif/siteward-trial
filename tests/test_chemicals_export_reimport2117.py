"""The program's own chemicals export re-imports into an empty DB.

Hand calculation first, site "Reimport Site2117":
- Solvent2117 25.50 L present, =Paint2117 10 L present:
  present litres 25.50 + 10 = 35.50 L.
- Glue2117 6 kg registered, removed, then registered again at 2 kg:
  export holds 4 rows; present 3 (35.50 L + 2 kg), removed 1 (6 kg,
  counted in no present total).
- Solvent2117 has an SDS file attached, so its export row says
  sds_on_file yes with the filename. A CSV cannot carry the file
  itself, so after re-import every present row is SDS missing
  (3 missing, 0 on file) and the filename is kept only as the name
  of the file to re-attach, never as coverage.
- Importing that exported file into a database holding only the
  site must give exactly those 4 rows and totals. Importing it a
  second time is refused by name and changes nothing: still
  4 rows, present 35.50 L + 2 kg, never doubled.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "site,product_identifier,manufacturer,hazard_wording,work_area,"
    "quantity,unit,sds_revision_date,sds_accessible_at\n"
)
IMPORT = HEADER + (
    "Reimport Site2117,Solvent2117,Acme2117,Flammable liquid,Store A,"
    "25.50,L,2025-03-01,Site office shelf\n"
    "Reimport Site2117,=Paint2117,Acme2117,May cause drowsiness,Store A,"
    "10,L,2025-05-02,Site office shelf\n"
    "Reimport Site2117,Glue2117,Bond2117,Causes skin irritation,Store B,"
    "6,kg,2024-11-20,Store B cabinet\n"
)
SDS = b"%PDF-1.4 fake sds bytes2117"


def make_client(db):
    client = Client(SitewardApp(db, today_fn=lambda: date(2027, 1, 11)))
    status, _headers, body = client.post(
        "/sites",
        {
            "name": "Reimport Site2117",
            "street_address": "1 Dock Rd",
            "city": "Springfield",
            "state": "IL",
            "zip": "62701",
            "naics_code": "236220",
            "ein_number": "123456789",
            "size_code": "21",
            "establishment_type": "1",
            "opened_date": "2027-01-04",
            "expected_duration": "one_year_or_longer",
            "log_arrangement": "own_log",
            "is_establishment": "1",
        },
    )
    assert status.startswith(("200", "303")), (status, body[-300:])
    return client


def sql(db, query, params=()):
    conn = sqlite3.connect(db)
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return rows


def totals(db):
    rows = sql(
        db,
        "SELECT status, unit, quantity FROM chemicals ORDER BY id",
    )
    present = {}
    for status, unit, quantity in rows:
        if status == "present":
            present[unit] = present.get(unit, Decimal("0")) + Decimal(quantity)
    return rows, present


class ChemicalsExportReimport2117Tests(unittest.TestCase):
    def setUp(self):
        self.dbs = []
        for _ in range(2):
            fd, db = tempfile.mkstemp(suffix=".db")
            os.close(fd)
            self.dbs.append(db)
        self.source_db, self.empty_db = self.dbs

    def tearDown(self):
        for db in self.dbs:
            os.unlink(db)

    def test_own_export_reimports_and_duplicate_is_refused(self):
        source = make_client(self.source_db)
        status, _headers, body = source.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={"file": ("chemicals2117.csv", IMPORT.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

        solvent_id = sql(
            self.source_db,
            "SELECT id FROM chemicals WHERE product_identifier='Solvent2117'",
        )[0][0]
        status, _headers, body = source.post(
            f"/chemicals/{solvent_id}/sds",
            {"sds_revision_date": "2025-03-01"},
            files={"sds_file": ("solvent2117-sds.pdf", SDS)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

        glue_id = sql(
            self.source_db,
            "SELECT id FROM chemicals WHERE product_identifier='Glue2117'",
        )[0][0]
        status, _headers, body = source.post(
            f"/chemicals/{glue_id}/remove",
            {"removed_date": "2027-01-09", "reason": "Used up2117"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _headers, body = source.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Glue2117",
                "manufacturer": "Bond2117",
                "hazard_wording": "Causes skin irritation",
                "work_area": "Store B",
                "quantity": "2",
                "unit": "kg",
                "sds_revision_date": "2024-11-20",
                "sds_accessible_at": "Store B cabinet",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

        status, _headers, exported = source.request("GET", "/chemicals.csv")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("sds_on_file,sds_filename,status", exported.splitlines()[0])

        empty = make_client(self.empty_db)
        status, _headers, body = empty.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={"file": ("chemicals.csv", exported.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

        rows, present = totals(self.empty_db)
        self.assertEqual(len(rows), 4)
        self.assertEqual(present, {"L": Decimal("35.50"), "kg": Decimal("2")})
        self.assertEqual(
            sql(
                self.empty_db,
                "SELECT product_identifier, status, quantity, unit"
                " FROM chemicals ORDER BY product_identifier, status",
            ),
            [
                ("=Paint2117", "present", "10", "L"),
                ("Glue2117", "present", "2", "kg"),
                ("Glue2117", "removed", "6", "kg"),
                ("Solvent2117", "present", "25.50", "L"),
            ],
        )
        # The CSV carried no SDS bytes: missing, not faked as on file.
        self.assertEqual(
            sql(
                self.empty_db,
                "SELECT COUNT(*), SUM(sds_data IS NOT NULL)"
                " FROM chemicals WHERE status='present'",
            )[0],
            (3, 0),
        )
        self.assertEqual(
            sql(
                self.empty_db,
                "SELECT sds_filename FROM chemicals"
                " WHERE product_identifier='Solvent2117'",
            )[0][0],
            "solvent2117-sds.pdf",
        )

        # Same exported file again: refused by name, nothing doubles.
        status, _headers, body = empty.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={"file": ("chemicals.csv", exported.encode())},
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("already present", body)
        self.assertIn("0 imported", body)
        rows, present = totals(self.empty_db)
        self.assertEqual(len(rows), 4)
        self.assertEqual(present, {"L": Decimal("35.50"), "kg": Decimal("2")})


if __name__ == "__main__":
    unittest.main()
