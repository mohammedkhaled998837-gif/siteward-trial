"""Visitor board over the entry log, at a manager-entered moment.

Hand calculation first (asof 2027-03-10 13:00, sites North/South):
- VB-1 North visitor in 08:00 expected 12:00 host Hana company
  Acme = overdue on site, 60 minutes.
- VB-2 North contractor in 09:00 expected 16:00 host Hana company
  BuildCo = on site, 180 minutes left.
- VB-3 South contractor in 07:00 expected 11:30 host Omar company
  BuildCo, signed out 14:00 (after asof) = overdue 90 minutes then.
- VB-4 South visitor in 06:00 expected 10:00 out 09:45 = departed.
- VB-5 North visitor in 15:00 expected 17:00 = not yet entered.
- VB-6 South withdrawn.
Totals: on site 3, overdue 2, overdue share 66.67%, departed 1,
not yet entered 1, withdrawn 1. North: on site 2, overdue 1,
hosts 1, companies 2. South: on site 1, overdue 1, hosts 1,
companies 1. Overdue order VB-3 (90) before VB-1 (60).
As of 10:00: on site 3, overdue 0, share 0.00%.
Sign VB-1 out at 12:30: board 13:00 on site 2, overdue 1,
share 50.00%, departed 2. Empty board share undefined.
CSV minutes belong to the board state only, 0 otherwise:
VB-1 departed 0/0, VB-2 on site 0/180, VB-3 overdue 90/0,
VB-4 departed early 0/0, VB-5 not yet entered 0/0,
VB-6 withdrawn 0/0 (overdue/left).
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorBoard3271Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        for name in ("North3271", "South3271"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 Gate Way",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": "2027-01-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "VB-1",
            "site_id": "1",
            "person_name": "Amal3271",
            "kind": "visitor",
            "company": "Acme3271",
            "host": "Hana3271",
            "purpose": "Delivery3271",
            "entry_at": "2027-03-10 08:00",
            "expected_departure": "2027-03-10 12:00",
            "induction_confirmed": "yes",
            "induction_by": "Dina3271",
            "notes": "",
        }
        fields.update(over)
        return fields

    def board(self, asof: str) -> str:
        return self.get_ok("/visitor-board?asof=" + quote(asof))

    def seed(self) -> None:
        self.post_ok("/visitors", self.entry())
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="VB-2",
                person_name="Omar3271",
                kind="contractor",
                company="BuildCo3271",
                entry_at="2027-03-10 09:00",
                expected_departure="2027-03-10 16:00",
            ),
        )
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="VB-3",
                site_id="2",
                person_name="Sara3271",
                kind="contractor",
                company="=SUM(A1)",
                host="OmarHost3271",
                entry_at="2027-03-10 07:00",
                expected_departure="2027-03-10 11:30",
            ),
        )
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="VB-4",
                site_id="2",
                person_name="Lina3271",
                host="OmarHost3271",
                entry_at="2027-03-10 06:00",
                expected_departure="2027-03-10 10:00",
            ),
        )
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="VB-5",
                person_name="Karim3271",
                entry_at="2027-03-10 15:00",
                expected_departure="2027-03-10 17:00",
            ),
        )
        self.post_ok(
            "/visitors",
            self.entry(
                entry_id="VB-6",
                site_id="2",
                person_name="Mona3271",
                host="OmarHost3271",
                entry_at="2027-03-10 06:30",
                expected_departure="2027-03-10 09:00",
            ),
        )
        pk = {r[1]: r[0] for r in self.sql("SELECT id, entry_id FROM visitor_entries")}
        self.post_ok(
            f"/visitors/{pk['VB-3']}",
            {"form": "sign_out", "departed_at": "2027-03-10 14:00", "actor": "Gate"},
        )
        self.post_ok(
            f"/visitors/{pk['VB-4']}",
            {"form": "sign_out", "departed_at": "2027-03-10 09:45", "actor": "Gate"},
        )
        self.post_ok(
            f"/visitors/{pk['VB-6']}",
            {
                "form": "withdraw",
                "reason": "Wrong badge3271",
                "actor": "Dina3271",
                "event_date": "2027-03-10",
            },
        )

    def test_board_states_sites_and_share(self) -> None:
        empty = self.board("2027-03-10 13:00")
        self.assertIn("on site: 0", empty)
        self.assertIn("overdue share: undefined", empty)
        self.seed()
        body = self.board("2027-03-10 13:00")
        self.assertIn("on site: 3", body)
        self.assertIn("overdue on site: 2", body)
        self.assertIn("overdue share: 66.67%", body)
        self.assertIn("departed: 1", body)
        self.assertIn("not yet entered: 1", body)
        self.assertIn("withdrawn: 1", body)
        self.assertIn("90 minutes overdue", body)
        self.assertIn("60 minutes overdue", body)
        self.assertIn("180 minutes left", body)
        self.assertLess(body.index("VB-3"), body.index("VB-1"))
        # Per-site summary rows.
        self.assertIn("North3271", body)
        self.assertIn("South3271", body)
        north = body[body.index("North3271") : body.index("North3271") + 300]
        self.assertIn("<td>2</td>", north)
        self.assertIn("<td>1</td>", north)
        early = self.board("2027-03-10 10:00")
        self.assertIn("on site: 3", early)
        self.assertIn("overdue on site: 0", early)
        self.assertIn("overdue share: 0.00%", early)

    def test_sign_out_moves_board_and_csv(self) -> None:
        self.seed()
        pk1 = self.sql("SELECT id FROM visitor_entries WHERE entry_id='VB-1'")[0][0]
        self.post_ok(
            f"/visitors/{pk1}",
            {"form": "sign_out", "departed_at": "2027-03-10 12:30", "actor": "Gate"},
        )
        body = self.board("2027-03-10 13:00")
        self.assertIn("on site: 2", body)
        self.assertIn("overdue on site: 1", body)
        self.assertIn("overdue share: 50.00%", body)
        self.assertIn("departed: 2", body)
        text = self.get_ok("/visitor-board.csv?asof=" + quote("2027-03-10 13:00"))
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 7)
        header = rows[0]
        self.assertIn("board_state", header)
        self.assertIn("asof", header)
        by_id = {r[header.index("entry_id")]: r for r in rows[1:]}
        self.assertEqual(by_id["VB-3"][header.index("board_state")], "overdue on site")
        self.assertEqual(by_id["VB-3"][header.index("minutes_overdue")], "90")
        self.assertEqual(by_id["VB-3"][header.index("company")], "'=SUM(A1)")
        self.assertEqual(by_id["VB-5"][header.index("board_state")], "not yet entered")
        minutes = {
            entry_id: (
                row[header.index("minutes_overdue")],
                row[header.index("minutes_left")],
            )
            for entry_id, row in by_id.items()
        }
        self.assertEqual(
            minutes,
            {
                "VB-1": ("0", "0"),
                "VB-2": ("0", "180"),
                "VB-3": ("90", "0"),
                "VB-4": ("0", "0"),
                "VB-5": ("0", "0"),
                "VB-6": ("0", "0"),
            },
        )
        self.assertTrue(
            all(r[header.index("asof")] == "2027-03-10 13:00" for r in rows[1:])
        )

    def test_no_asof_and_bad_asof(self) -> None:
        self.seed()
        body = self.get_ok("/visitor-board")
        self.assertIn("not signed out: 3", body)
        self.assertIn("enter the as-of moment", body)
        _status, _h, bad = self.c.request(
            "GET", "/visitor-board?asof=" + quote("10/03/2027")
        )
        self.assertIn("asof", bad)
        self.assertIn("not a valid", bad)
        self.assertNotIn("on site:", bad)
        _status, _h, bad_csv = self.c.request(
            "GET", "/visitor-board.csv?asof=" + quote("soon")
        )
        self.assertIn("not a valid", bad_csv)


if __name__ == "__main__":
    unittest.main()
