"""Corrections board counts a respelled record id once.

Hand calculation first, as of 2027-03-10 (setup audits one
settings edit dated the setup day): case "C 193000" edited
2027-03-01, the same record spelled "c  193000" re-decided
2027-03-05, Omar193000 withdrawn 2027-03-10: corrections 3,
records 2 not 3, share 3/5 = 60.00%, latest Omar193000.
Permit P193000 closed 2027-02-20: corrections 1, records 1,
share 20.00%. Settings: corrections 1, records 0, share
20.00%. Board kinds 3, corrections 5, records 3 not 4.
CSV header + 3 rows, corrections sum 5, records sum 3.
Registering Solvent193000 on the chemicals screen audits a
chemical correction: kinds 4, corrections 6, case share
50.00%, chemical share 16.67%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SEED = [
    ("case", "C 193000", "edited", "2027-03-01"),
    ("case", "c  193000", "re-decided", "2027-03-05"),
    ("case", "Omar193000", "withdrawn", "2027-03-10"),
    ("permit", "P193000", "closed", "2027-02-20"),
]


class CorrectionsBoardRespelledWd193000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board193000 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina193000",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "North193000",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO audit_log(entity,entity_id,event,detail,event_date)"
            " VALUES(?,?,?,'seed193000',?)",
            SEED,
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_counts_respelled_record_once(self) -> None:
        body = self.get_ok("/corrections-board?asof=2027-03-10")
        for needle in (
            "kinds: 3",
            "corrections: 5",
            "records: 3",
            "3 corrections · 2 records",
            "60.00%",
            "20.00%",
            "Omar193000",
        ):
            self.assertIn(needle, body)

        text = self.get_ok("/corrections-board.csv?asof=2027-03-10")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4, rows)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 5)
        self.assertEqual(sum(int(r[3]) for r in rows[1:]), 3)
        by_kind = {r[1]: r for r in rows[1:]}
        self.assertEqual(by_kind["case"][2:5], ["3", "2", "60.00%"], rows)
        self.assertEqual(by_kind["permit"][2:5], ["1", "1", "20.00%"], rows)

        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Solvent193000",
                "manufacturer": "Acme193000",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store193000",
                "quantity": "2",
                "unit": "L",
                "sds_revision_date": "2026-06-01",
                "sds_accessible_at": "Site office193000",
            },
        )
        body = self.get_ok("/corrections-board?asof=2027-03-10")
        for needle in ("kinds: 4", "corrections: 6", "50.00%", "16.67%"):
            self.assertIn(needle, body)
