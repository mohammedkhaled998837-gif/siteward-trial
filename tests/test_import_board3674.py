"""Import board: applied batches per kind at an entered date.

Hand calculation first (README Import: numbered batch by content
hash, same file again rejected, reversible from Import screen;
no date assumed), as-of 2027-02-10:
- roster a3674.csv applied 2027-02-01, 3 rows, standing.
- roster =b3674.csv applied 2027-02-05, 2 rows, reversed
  2027-02-08 (by the as-of).
- hours <c3674>.csv applied 2027-02-09, 10 rows, standing.
- hours d3674.csv applied 2027-02-12, 4 rows: after, apart.
- incidents =e3674.csv applied 2027-01-20, 1 row, reversed
  2027-02-15: after the as-of, so standing then.
Totals: kinds 3, applied 4, standing 3, reversed 1, standing
rows 3+10+1 = 14, standing share 3/4 = 75.00%, after 1.
CSV header + 3 rows, as-of in every row, latest standing file
formula-escaped; markup filename escaped on screen.
Importing a 1-row roster file from the Import screen (applied
2027-02-10) moves the board: applied 5, standing 4, standing
rows 15, share 80.00%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

BATCHES = [
    ("roster", "a3674.csv", "2027-02-01", 3, ""),
    ("roster", "=b3674.csv", "2027-02-05", 2, "2027-02-08"),
    ("hours", "<c3674>.csv", "2027-02-09", 10, ""),
    ("hours", "d3674.csv", "2027-02-12", 4, ""),
    ("incidents", "=e3674.csv", "2027-01-20", 1, "2027-02-15"),
]

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
    "W3674,Board Worker3674,Fitter,Site3674,2027-02-01,"
    "2001-07-08,F,employee,yes\n"
)


class ImportBoard3674Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.c.request("GET", "/import")
        conn = sqlite3.connect(self.db)
        for i, (kind, name, applied, rows, reversed_on) in enumerate(BATCHES):
            conn.execute(
                "INSERT INTO applied_files(kind, filename, content_hash,"
                " applied_date, rows_imported, reversal, reversed_date)"
                " VALUES (?, ?, ?, ?, ?, '', ?)",
                (kind, name, f"hash3674-{i}", applied, rows, reversed_on),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str], files=None) -> None:
        status, _h, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def test_board_matches_hand_calc_and_moves(self) -> None:
        body = self.get_ok("/import-board?asof=2027-02-10")
        for text in (
            "kinds: 3",
            "applied: 4",
            "standing: 3",
            "reversed: 1",
            "standing rows: 14",
            "standing share: 75.00%",
            "applied after: 1",
            "roster",
            "hours",
            "incidents",
            "a3674.csv",
            "&lt;c3674&gt;.csv",
            "=e3674.csv",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<c3674>", body)

        status, _h, csv_body = self.c.request(
            "GET", "/import-board.csv?asof=2027-02-10"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(csv_body))))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == "2027-02-10" for r in rows[1:]))
        self.assertIn("'=e3674.csv", str(csv_body))

        # No date: counts only, share undefined; CSV refused by name.
        body = self.get_ok("/import-board")
        self.assertIn("batches: 5", body)
        self.assertIn("standing share: undefined", body)
        body = self.get_ok("/import-board.csv")
        self.assertIn("asof", body)
        # Bad date named, no counts.
        body = self.get_ok("/import-board?asof=10-02-2027")
        self.assertIn("10-02-2027", body)
        self.assertNotIn("standing share: 75.00%", body)

        # Importing from the screen moves the board.
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3674 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina3674",
                "safety_manager_since": "2027-02-01",
            },
        )
        self.post_ok("/sites", {"name": "Site3674", **SITE})
        self.post_ok(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster3674.csv", ROSTER.encode())},
        )
        body = self.get_ok("/import-board?asof=2027-02-10")
        for text in (
            "applied: 5",
            "standing: 4",
            "standing rows: 15",
            "standing share: 80.00%",
        ):
            self.assertIn(text, body)


if __name__ == "__main__":
    unittest.main()
