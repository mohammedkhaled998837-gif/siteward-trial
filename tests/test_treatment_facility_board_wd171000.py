"""Treatment facility board counts a respelled facility once.

Hand calculation first, as of 2027-02-10:
- "Mona 171000 Clinic": C-A171000 site A 2027-01-20 injury,
  treated in ER, not inpatient.
- Same facility respelled "mona  171000 clinic" (double
  space): C-B171000 site B 2027-02-01 illness, inpatient,
  not ER.
- "Karim171000 Hospital": C-C171000 site A 2027-02-08
  injury, ER and inpatient.
Expected: facilities 2 not 3, live 3, ER 2, inpatient 2,
both 1, neither 0, ER share 66.67%. Mona row: live 2,
ER 1, inpatient 1, both 0, neither 0, share 50.00%,
2 sites, 2 case types, latest C-B171000 2027-02-01
(9 days before). CSV header + 2 rows, live sums to 3,
"Mona 171000 Clinic" once. Withdrawing C-C171000 on the
case screen moves the board: live 2, ER 1, share 50.00%,
withdrawn 1, facilities still 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_gfci_board3529 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
QUERY = f"?asof={ASOF}"


class TreatmentFacilityBoardWd171000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A171000", "Site B171000"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        cases = [
            ("C-A171000", 1, "2027-01-20", "Mona 171000 Clinic", "injury", 1, 0),
            ("C-B171000", 2, "2027-02-01", "mona  171000 clinic", "illness", 0, 1),
            ("C-C171000", 1, "2027-02-08", "Karim171000 Hospital", "injury", 1, 1),
        ]
        for number, site, when, facility, case_type, er, inpatient in cases:
            conn.execute(
                "INSERT INTO incidents(case_number, employee_name, site_id,"
                " incident_date, description, case_type, treatment_facility,"
                " treated_in_er, inpatient, withdrawn)"
                " VALUES(?,?,?,?,?,?,?,?,?,0)",
                (
                    number,
                    f"Worker {number}",
                    site,
                    when,
                    f"Case {number}",
                    case_type,
                    facility,
                    er,
                    inpatient,
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/treatment-facility-board{QUERY}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return body

    def test_respelled_facility_counted_once(self) -> None:
        body = self.board()
        for text in (
            "facilities: 2",
            "live cases: 3",
            "treated in ER: 2",
            "inpatient: 2",
            "both ER and inpatient: 1",
            "neither: 0",
            "ER share: 66.67%",
            "Mona 171000 Clinic",
            "2 live cases",
            "50.00%",
            "2 sites",
            "2 case types",
            "C-B171000",
            "9 days before",
        ):
            self.assertIn(text, body)
        self.assertEqual(body.count("Mona 171000 Clinic"), 1)
        status, _h, text = self.c.request(
            "GET", f"/treatment-facility-board.csv{QUERY}"
        )
        self.assertTrue(status.startswith("200"), (status, text[-300:]))
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(row[2]) for row in rows[1:]), 3)
        self.assertEqual(text.count("Mona 171000 Clinic"), 1)
        conn = sqlite3.connect(self.db)
        case_id = conn.execute(
            "SELECT id FROM incidents WHERE case_number='C-C171000'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/incidents/{case_id}/withdraw", {"reason": "Duplicate entry171000"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        moved = self.board()
        for text in (
            "facilities: 2",
            "live cases: 2",
            "treated in ER: 1",
            "ER share: 50.00%",
            "withdrawn: 1",
        ):
            self.assertIn(text, moved)


if __name__ == "__main__":
    unittest.main()
