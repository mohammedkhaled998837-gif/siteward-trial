"""Corrections board: audit-log corrections per record kind.

Hand calculation first (as-of 2027-03-10). Setup itself audits
one settings edit dated the real setup day (on/before as-of).
Seeded past screen corrections (audit_log fixture rows):
- case: C-1 edited 2027-03-01, C-1 re-decided 2027-03-05,
  =C3673 withdrawn 2027-03-10. Counted 3, records 2,
  share 3/5 = 60.00%, latest 2027-03-10 =C3673 withdrawn.
- permit: <P3673> closed 2027-02-20 counted; P-2 cancelled
  2027-03-11 is after as-of, in no counted figure.
  Counted 1, records 1, share 20.00%, after 1.
- settings: the setup edit. Counted 1, records 0 (no record
  id recorded), share 20.00%.
- training: T-1 corrected with no date recorded (undated,
  named apart), T-2 corrected 2027-03-12 (after).
  Counted 0, share 0.00%, none by then, after 1, undated 1.
Board: kinds 4, corrections 5, records 3, after as-of 2,
undated 1. At 2026-01-01 nothing is counted yet, so the
share is undefined, never 0. CSV: header + 4 rows, as-of in
every row, formula record escaped, markup record escaped on
screen. Registering a chemical on the chemicals screen at
2027-03-10 audits a chemical correction: kinds 5,
corrections 6, case share 50.00%, chemical share 16.67%.
No as-of: kind/entry counts only, share undefined, CSV
refused naming asof. Bad as-of named, no counts.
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
    ("case", "C-1", "edited", "2027-03-01"),
    ("case", "C-1", "re-decided", "2027-03-05"),
    ("case", "=C3673", "withdrawn", "2027-03-10"),
    ("permit", "<P3673>", "closed", "2027-02-20"),
    ("permit", "P-2", "cancelled", "2027-03-11"),
    ("training", "T-1", "corrected", ""),
    ("training", "T-2", "corrected", "2027-03-12"),
]


class CorrectionsBoard3673Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3673 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina3673",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "North3673",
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
            " VALUES(?,?,?,'seed3673',?)",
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

    def test_board_hand_calc_csv_and_screen_move(self) -> None:
        body = self.get_ok("/corrections-board?asof=2027-03-10")
        for needle in (
            "Corrections board",
            "kinds: 4",
            "corrections: 5",
            "records: 3",
            "after as-of: 2",
            "undated: 1",
            "60.00%",
            "20.00%",
            "0.00%",
            "2027-03-10",
            "=C3673",
            "withdrawn",
            "&lt;P3673&gt;",
            "none by then",
            "/corrections",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<P3673>", body)

        status, _h, text = self.c.request(
            "GET", "/corrections-board.csv?asof=2027-03-10"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == "2027-03-10" for r in rows[1:]))
        by_kind: dict[str, list[str]] = {r[1]: r for r in rows[1:]}
        self.assertEqual(
            by_kind["case"],
            [
                "2027-03-10",
                "case",
                "3",
                "2",
                "60.00%",
                "2027-03-10",
                "'=C3673",
                "withdrawn",
                "0",
                "0",
            ],
        )
        self.assertEqual(by_kind["permit"][2:5], ["1", "1", "20.00%"])
        self.assertEqual(by_kind["permit"][8:], ["1", "0"])
        self.assertEqual(by_kind["training"][2:5], ["0", "0", "0.00%"])
        self.assertEqual(by_kind["training"][8:], ["1", "1"])
        self.assertEqual(by_kind["settings"][2:5], ["1", "0", "20.00%"])

        # Nothing counted yet at an early date: share undefined.
        body = self.get_ok("/corrections-board?asof=2026-01-01")
        self.assertIn("corrections: 0", body)
        self.assertIn("undefined", body)

        # A correction made on a screen moves the board.
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Solvent3673",
                "manufacturer": "Acme3673",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store3673",
                "quantity": "2",
                "unit": "L",
                "sds_revision_date": "2026-06-01",
                "sds_accessible_at": "Site office3673",
            },
        )
        body = self.get_ok("/corrections-board?asof=2027-03-10")
        self.assertIn("kinds: 5", body)
        self.assertIn("corrections: 6", body)
        self.assertIn("50.00%", body)
        self.assertIn("16.67%", body)
        self.assertIn("chemical", body)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/corrections-board")
        self.assertIn("Corrections board", body)
        self.assertIn("kinds: 4", body)
        self.assertIn("entries: 8", body)
        self.assertIn("undefined", body)
        _status, _h, text = self.c.request("GET", "/corrections-board.csv")
        self.assertIn("asof", str(text))
        self.assertNotIn("2027-03-10,case", str(text))
        body = self.get_ok("/corrections-board?asof=10-03-2027")
        self.assertIn("10-03-2027", body)
        self.assertNotIn("corrections: 5", body)


if __name__ == "__main__":
    unittest.main()
