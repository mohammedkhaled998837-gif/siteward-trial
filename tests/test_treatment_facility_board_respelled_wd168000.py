"""Treatment facility board counts a respelled facility once.

Hand calculation first, as of 2027-02-10:
- "Mona 168000 Clinic": C-A168000 site 1 injury 2027-01-20,
  treated in ER.
- "mona  168000 clinic" (respelled): C-B168000 site 2 illness
  2027-02-01, inpatient, not ER.
- "Omar168000 Hospital": C-C168000 site 1 injury 2027-02-08,
  neither.
Expected: facilities 2 (not 3), live 3, ER 1, inpatient 1,
neither 1, ER share 33.33%; Mona row live 2, ER 1, inpatient 1,
share 50.00%, 2 sites, 2 case types, latest C-B168000,
9 days before. CSV header + 2 rows, live sums to 3,
"Mona 168000 Clinic" once. Withdrawing C-C168000 on the case
screen moves the board: live 2, ER 1, ER share 50.00%,
facilities still 2.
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


class TreatmentFacilityBoardRespelledWd168000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A168000", "Site B168000"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        cases = [
            ("C-A168000", 1, "2027-01-20", "Mona 168000 Clinic", "injury", 1, 0),
            ("C-B168000", 2, "2027-02-01", "mona  168000 clinic", "illness", 0, 1),
            ("C-C168000", 1, "2027-02-08", "Omar168000 Hospital", "injury", 0, 0),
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_facility_counted_once(self) -> None:
        body = self.get_ok(f"/treatment-facility-board{QUERY}")
        for needle in (
            "facilities: 2",
            "live cases: 3",
            "treated in ER: 1",
            "inpatient: 1",
            "neither: 1",
            "ER share: 33.33%",
            "2 live cases · 1 treated in ER · 1 inpatient",
            "50.00%",
            "2 sites · 2 case types",
            "C-B168000",
            "9 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 168000 Clinic"), 1)

        rows = list(
            csv.reader(
                io.StringIO(self.get_ok(f"/treatment-facility-board.csv{QUERY}"))
            )
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        by_name = {r[1]: r for r in rows[1:]}
        self.assertEqual(
            by_name["Mona 168000 Clinic"][2:12],
            ["2", "1", "1", "0", "0", "0", "0", "50.00%", "2", "2"],
        )

        conn = sqlite3.connect(self.db)
        case_id = conn.execute(
            "SELECT id FROM incidents WHERE case_number='C-C168000'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/incidents/{case_id}/withdraw", {"reason": "Duplicate entry168000"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        moved = self.get_ok(f"/treatment-facility-board{QUERY}")
        for needle in ("facilities: 2", "live cases: 2", "ER share: 50.00%"):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
