"""Treatment facility board: incident cases per facility.

Hand calculation first, as of 2027-02-10. The treatment
facility is a Form 301 field as recorded (README, recording);
in-patient hospitalization is a severe event under 1904.39.
No facility quota or ER-share target is assumed, and no
employee name is shown, case numbers only.
- =Mona4034 Clinic: C-A1-4034 site 1 injury 2027-01-05
  treated in ER; C-A2-4034 site 2 illness 2027-01-20 ER and
  inpatient; C-A3-4034 site 1 injury 2027-02-01 neither.
  Live 3, ER 2, inpatient 1, neither 1, ER share 66.67%,
  sites 2, case types 2, latest C-A3-4034 9 days before.
- Karim4034 Hospital: C-B1-4034 2027-01-10 ER; C-B2-4034
  withdrawn; C-B3-4034 dated 2027-03-01, after as-of.
  Live 1, ER 1, share 100.00%, withdrawn 1, after 1.
- Sara4034 Clinic: one withdrawn case only. Live 0, share
  undefined, withdrawn 1.
- Empty facility: C-D1-4034 2027-01-25 neither, read as not
  recorded, never merged into a facility. Live 1, share
  0.00%.
Totals: facilities 4, live 5, ER 3, inpatient 1, neither 2,
withdrawn 2, after as-of 1, ER share 3/5 = 60.00%.
CSV: header + 4 rows, asof in every row, formula-leading
facility escaped, no employee name anywhere. Withdrawing
C-B1-4034 on the case screen moves the board: live 4, ER 2,
share 50.00%, withdrawn 3.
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


class TreatmentFacilityBoard4034Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A4034", "Site B4034"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        # number, site, date, facility, case_type, er, inpatient,
        # withdrawn
        cases = [
            ("C-A1-4034", 1, "2027-01-05", "=Mona4034 Clinic", "injury", 1, 0, 0),
            ("C-A2-4034", 2, "2027-01-20", "=Mona4034 Clinic", "illness", 1, 1, 0),
            ("C-A3-4034", 1, "2027-02-01", "=Mona4034 Clinic", "injury", 0, 0, 0),
            ("C-B1-4034", 1, "2027-01-10", "Karim4034 Hospital", "injury", 1, 0, 0),
            ("C-B2-4034", 1, "2027-01-12", "Karim4034 Hospital", "injury", 1, 0, 1),
            ("C-B3-4034", 1, "2027-03-01", "Karim4034 Hospital", "injury", 1, 0, 0),
            ("C-C1-4034", 2, "2027-01-15", "Sara4034 Clinic", "injury", 0, 0, 1),
            ("C-D1-4034", 2, "2027-01-25", "", "injury", 0, 0, 0),
        ]
        for number, site, when, facility, case_type, er, inpatient, wd in cases:
            conn.execute(
                "INSERT INTO incidents(case_number, employee_name, site_id,"
                " incident_date, description, case_type, treatment_facility,"
                " treated_in_er, inpatient, withdrawn)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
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
                    wd,
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self, query: str = QUERY) -> str:
        status, _h, body = self.c.request("GET", f"/treatment-facility-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return body

    def test_board_matches_hand_calculation(self) -> None:
        body = self.board()
        for text in (
            "facilities: 4",
            "live cases: 5",
            "treated in ER: 3",
            "inpatient: 1",
            "neither: 2",
            "withdrawn: 2",
            "after as-of: 1",
            "ER share: 60.00%",
            "=Mona4034 Clinic",
            "66.67%",
            "Karim4034 Hospital",
            "100.00%",
            "Sara4034 Clinic",
            "undefined",
            "not recorded",
            "0.00%",
            "C-A3-4034",
            "9 days before",
        ):
            self.assertIn(text, body)
        self.assertNotIn("Worker C-A1-4034", body)

    def test_csv_and_screen_move(self) -> None:
        status, _h, body = self.c.request(
            "GET", f"/treatment-facility-board.csv{QUERY}"
        )
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        self.assertIn("'=Mona4034 Clinic", body)
        self.assertNotIn("Worker", body)
        conn = sqlite3.connect(self.db)
        case_id = conn.execute(
            "SELECT id FROM incidents WHERE case_number='C-B1-4034'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/incidents/{case_id}/withdraw", {"reason": "Duplicate entry4034"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        moved = self.board()
        for text in (
            "live cases: 4",
            "treated in ER: 2",
            "ER share: 50.00%",
            "withdrawn: 3",
        ):
            self.assertIn(text, moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("ER share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("asof", bad)
        self.assertNotIn("live cases: 5", bad)
        _status, _h, body = self.c.request("GET", "/treatment-facility-board.csv")
        self.assertIn("asof", body)
        self.assertNotIn("Karim4034", body)


if __name__ == "__main__":
    unittest.main()
