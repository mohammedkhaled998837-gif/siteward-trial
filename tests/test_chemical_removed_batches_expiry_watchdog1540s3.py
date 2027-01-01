"""Removed chemical batches differing only in expiry/history import.

Hand calculation first (today 2027-01-11, site opened 2027-01-04):
two removed batches of Glue1540S3, same maker, hazard, store,
quantity 6 kg and SDS revision 2026-11-20, differing only in
container_expiry_date (2027-03-01 vs 2027-09-01) and removal
history (removed 2027-01-08 vs 2027-01-10). They are two distinct
batches, so the export re-import stands both: 2 removed rows,
6 + 6 = 12 kg of removed history, 0 present, each row keeping its
own expiry date. Control: the second batch repeated exactly (same
expiry, same note) is the same removed row twice, refused by line
with 0 imported and the standing 2 rows unchanged.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "site,product_identifier,manufacturer,hazard_wording,work_area,"
    "quantity,unit,sds_revision_date,sds_accessible_at,sds_on_file,"
    "sds_filename,status,container_expiry_date,correction_note\n"
)
ROW = (
    "Chem Site1540S3,Glue1540S3,Bond1540S3,Irritant,Store B,"
    "6,kg,2026-11-20,Cabinet,no,,removed,{expiry},"
    "removed {removed}: used up1540S3\n"
)


class ChemicalRemovedBatchesExpiryTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Chem Site1540S3",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def rows(self):
        conn = sqlite3.connect(self.db)
        out = conn.execute(
            "SELECT status, quantity, container_expiry_date "
            "FROM chemicals ORDER BY container_expiry_date"
        ).fetchall()
        conn.close()
        return out

    def import_file(self, text):
        return self.c.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={"file": ("chemicals1540s3.csv", text.encode())},
        )

    def test_distinct_removed_batches_stand_exact_repeat_refused(self):
        batch_a = ROW.format(expiry="2027-03-01", removed="2027-01-08")
        batch_b = ROW.format(expiry="2027-09-01", removed="2027-01-10")
        status, _h, body = self.import_file(HEADER + batch_a + batch_b)
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(
            self.rows(),
            [
                ("removed", "6", "2027-03-01"),
                ("removed", "6", "2027-09-01"),
            ],
        )

        status, _h, body = self.import_file(HEADER + batch_b)
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("0 imported", body)
        self.assertIn("Glue1540S3", body)
        self.assertEqual(len(self.rows()), 2)
