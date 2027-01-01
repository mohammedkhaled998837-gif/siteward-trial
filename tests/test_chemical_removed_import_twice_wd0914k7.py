"""Same removed chemical row twice in one import file.

Hand calculation first (today 2027-01-11, site opened 2027-01-04):
line 2 and line 3 are the identical removed Glue0914K7 row, 6 kg.
One removed batch is one history record, so the import refuses
everything: 0 imported, line 3 named, 0 chemical rows (never two
removed rows totalling 12 kg of history). Control: line 3 at 2 kg
is a distinct removed batch, so both rows import: 2 removed rows,
6 + 2 = 8 kg of history, 0 present.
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
    "Chem Site0914K7,Glue0914K7,Bond0914K7,Irritant,Store B,"
    "{qty},kg,2026-11-20,Cabinet,no,,removed,,"
    "removed 2027-01-09: used up0914K7\n"
)


class ChemicalRemovedImportTwiceTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Chem Site0914K7",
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
            "SELECT status, quantity FROM chemicals ORDER BY id"
        ).fetchall()
        conn.close()
        return out

    def import_file(self, text):
        return self.c.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={"file": ("chemicals0914k7.csv", text.encode())},
        )

    def test_identical_removed_row_twice_refused_distinct_stands(self):
        status, _h, body = self.import_file(
            HEADER + ROW.format(qty="6") + ROW.format(qty="6")
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("0 imported", body)
        self.assertIn("Line 3", body)
        self.assertIn("Glue0914K7", body)
        self.assertEqual(self.rows(), [])

        status, _h, body = self.import_file(
            HEADER + ROW.format(qty="6") + ROW.format(qty="2")
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.rows(), [("removed", "6"), ("removed", "2")])
