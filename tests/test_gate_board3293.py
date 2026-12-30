"""Gate log board: one day's gate movements over the entry log.

Hand calculation first (board day 2027-03-10):
- G1-3293 North visitor Amal3293 (Acme3293) in 03-10 08:00,
  out 12:00.
- G2-3293 North contractor Omar3293 (BuildCo3293) in 03-10 08:30,
  no sign-out.
- G3-3293 North contractor Sara3293 (BuildCo3293) in 03-09 09:00,
  out 03-10 10:00: carried in, departed that day.
- G4-3293 South visitor Liam3293 (=FormulaCo3293) in 03-10 09:15,
  out 09:45; G5-3293 same Liam3293 in again 13:00, out 14:00:
  two entries, one person.
- G6-3293 South contractor Noor3293 (NoorCo3293) in 03-08 07:00,
  no sign-out: carried in, still on site at end of day.
- G7-3293 North visitor Eve3293 in 03-11: not that day, uncounted.
- G8-3293 North visitor Walt3293 in 03-10 06:00 then withdrawn:
  excluded from every count, named apart.
Board: entries 4 (G1,G2,G4,G5), departures 4 (G1,G3,G4,G5),
carried in 2 (G3,G6), present that day 6, still on site at end
of day 2 (G2,G6) = 33.33%, distinct people 5, companies 4,
withdrawn 1. North: entries 2, departures 2, carried 1, still 1.
South: entries 2, departures 2, carried 1, still 1.
CSV movements chronological: 08:00 in G1, 08:30 in G2, 09:15 in
G4, 09:45 out G4, 10:00 out G3, 12:00 out G1, 13:00 in G5,
14:00 out G5, then labelled rows carried in G6/G3, still on
site G6/G2, withdrawn G8 = header + 13, so entries/departures/
carried/still/withdrawn each count their labelled rows and the
in/out movement sums stay 4 and 4; formula company escaped,
asof named in every row.
Signing G2 out at 15:00 on the visitors screen: departures 5,
still on site 1, share 16.67%. A day with nobody present
(2027-03-01): share undefined, never 0. A bad asof is refused
by name with no counts.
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

SITE = {
    "street_address": "1 Gate Rd",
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
}


class GateBoard3293Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        for name in ("North3293", "South3293"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.entry(
            "G1-3293",
            "1",
            "Amal3293",
            "visitor",
            "Acme3293",
            "2027-03-10 08:00",
            "2027-03-10 12:00",
        )
        self.entry(
            "G2-3293",
            "1",
            "Omar3293",
            "contractor",
            "BuildCo3293",
            "2027-03-10 08:30",
            "2027-03-10 16:00",
        )
        self.entry(
            "G3-3293",
            "1",
            "Sara3293",
            "contractor",
            "BuildCo3293",
            "2027-03-09 09:00",
            "2027-03-10 16:00",
        )
        self.entry(
            "G4-3293",
            "2",
            "Liam3293",
            "visitor",
            "=FormulaCo3293",
            "2027-03-10 09:15",
            "2027-03-10 12:00",
        )
        self.post_ok(
            f"/visitors/{self.pk('G4-3293')}",
            {
                "form": "sign_out",
                "departed_at": "2027-03-10 09:45",
                "actor": "Gate3293",
            },
        )
        self.entry(
            "G5-3293",
            "2",
            "Liam3293",
            "visitor",
            "=FormulaCo3293",
            "2027-03-10 13:00",
            "2027-03-10 15:00",
        )
        self.entry(
            "G6-3293",
            "2",
            "Noor3293",
            "contractor",
            "NoorCo3293",
            "2027-03-08 07:00",
            "2027-03-10 16:00",
        )
        self.entry(
            "G7-3293",
            "1",
            "Eve3293",
            "visitor",
            "Acme3293",
            "2027-03-11 08:00",
            "2027-03-11 12:00",
        )
        self.entry(
            "G8-3293",
            "1",
            "Walt3293",
            "visitor",
            "Acme3293",
            "2027-03-10 06:00",
            "2027-03-10 12:00",
        )
        for entry_id, out in (
            ("G1-3293", "2027-03-10 12:00"),
            ("G3-3293", "2027-03-10 10:00"),
            ("G5-3293", "2027-03-10 14:00"),
        ):
            self.post_ok(
                f"/visitors/{self.pk(entry_id)}",
                {"form": "sign_out", "departed_at": out, "actor": "Gate3293"},
            )
        self.post_ok(
            f"/visitors/{self.pk('G8-3293')}",
            {
                "form": "withdraw",
                "reason": "wrong gate3293",
                "actor": "Gate3293",
                "event_date": "2027-03-10",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def pk(self, entry_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM visitor_entries WHERE entry_id=?", (entry_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(
        self,
        entry_id: str,
        site: str,
        person: str,
        kind: str,
        company: str,
        entry_at: str,
        expected: str,
    ) -> None:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": site,
                "person_name": person,
                "kind": kind,
                "company": company,
                "host": "Host3293",
                "purpose": "Gate work3293",
                "entry_at": entry_at,
                "expected_departure": expected,
                "induction_confirmed": "yes",
                "induction_by": "Dina3293",
                "notes": "",
            },
        )

    def test_board_day_counts(self) -> None:
        body = self.get_ok("/gate-board?asof=2027-03-10")
        for needle in (
            "Gate log board",
            "2027-03-10",
            "entries: 4",
            "departures: 4",
            "carried in: 2",
            "present that day: 6",
            "still on site at end of day: 2",
            "still-on-site share: 33.33%",
            "distinct people: 5",
            "distinct companies: 4",
            "withdrawn: 1",
            "North3293",
            "South3293",
            "G2-3293",
            "G6-3293",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("Eve3293", body)
        # Chronological movement list: G1 in before G5 in.
        self.assertLess(body.index("08:00"), body.index("13:00"))

    def test_csv_and_signout_moves_board(self) -> None:
        body = self.get_ok("/gate-board.csv?asof=2027-03-10")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 14, rows)
        self.assertEqual(
            [r[2] for r in rows[1:]],
            [
                "in",
                "in",
                "in",
                "out",
                "out",
                "out",
                "in",
                "out",
                "carried in",
                "carried in",
                "still on site",
                "still on site",
                "withdrawn",
            ],
        )
        self.assertEqual(
            [r[1] for r in rows[9:]],
            ["G6-3293", "G3-3293", "G6-3293", "G2-3293", "G8-3293"],
        )
        self.assertTrue(all(r[-1] == "2027-03-10" for r in rows[1:]))
        self.assertIn("'=FormulaCo3293", body)
        self.post_ok(
            f"/visitors/{self.pk('G2-3293')}",
            {
                "form": "sign_out",
                "departed_at": "2027-03-10 15:00",
                "actor": "Gate3293",
            },
        )
        body = self.get_ok("/gate-board?asof=2027-03-10")
        self.assertIn("departures: 5", body)
        self.assertIn("still on site at end of day: 1", body)
        self.assertIn("still-on-site share: 16.67%", body)

    def test_empty_day_and_bad_asof(self) -> None:
        body = self.get_ok("/gate-board?asof=2027-03-01")
        self.assertIn("present that day: 0", body)
        self.assertIn("still-on-site share: undefined", body)
        _status, _h, body = self.c.request("GET", "/gate-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("entries:", body)


if __name__ == "__main__":
    unittest.main()
