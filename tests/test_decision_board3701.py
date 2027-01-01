"""Decision board: spawned-action decisions per site at a date.

Hand calculation first (as-of 2027-03-10):
- North3701 round reworked, three spawned actions decided
  2027-02-01: keep 1, amend 1, withdraw 1.
- =South3701 round reworked, one spawned action decided keep
  2027-03-01 (title carries markup, site name a formula).
- North3701 second round decided withdraw 2027-04-01, after
  the as-of, counted apart.
- Empty3701 has no decisions.
Board: sites 3, with decisions 2, without 1, decisions by
then 4, keep 2, amend 1, withdraw 1, keep share 50.00%,
latest decision the =South3701 keep of 2027-03-01, decided
after 1. North3701: 3 decisions, keep share 33.33%.
=South3701: 1 decision, 100.00%. Empty3701: undefined.
Correcting the North3701 withdraw to keep on the spawned
actions screen (correction reason, 2027-03-05) moves the
board at the same as-of: keep 3, withdraw 0, share 75.00%.
CSV header + 3 site rows, as-of in every row, formula site
escaped. No as-of: recorded counts only, share undefined,
CSV refused naming asof. Bad as-of named, no counts.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class DecisionBoard3701Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client_on(date(2027, 1, 15))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3701 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Lead3701",
                "safety_manager_since": "2027-01-01",
            },
        )
        for name in ("North3701", "=South3701", "Empty3701"):
            self.post_ok("/sites", dict(SITE_ANSWERS, name=name))
        self.north_ids = self.decided_round(
            "North3701",
            [
                ("Keep rail3701", {"choice": "keep"}),
                (
                    "Amend rail3701",
                    {
                        "choice": "amend",
                        "title": "Amend rail3701 wider",
                        "owner": "Owner3701",
                        "due": "2027-02-20",
                    },
                ),
                (
                    "Drop rail3701",
                    {"choice": "withdraw", "reason": "gone3701"},
                ),
            ],
            date(2027, 2, 1),
        )
        self.north_withdrawn = self.north_ids["Drop rail3701"]
        self.decided_round(
            "=South3701",
            [("Fix <b>gate3701</b>", {"choice": "keep"})],
            date(2027, 3, 1),
            area="Area3701S",
        )
        self.decided_round(
            "North3701",
            [("Late rail3701", {"choice": "withdraw", "reason": "late"})],
            date(2027, 4, 1),
            area="Area3701B",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM spawned_action_decisions"),
            [(5,)],
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def client_on(self, day: date) -> Client:
        return Client(SitewardApp(self.db, today_fn=lambda: day))

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(
        self,
        path: str,
        fields: dict[str, str] | None = None,
        client: Client | None = None,
    ) -> str:
        status, _h, body = (client or self.c).post(path, fields or {})
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def decided_round(
        self,
        site: str,
        actions: list[tuple[str, dict[str, str]]],
        decided: date,
        area: str = "Area3701",
    ) -> dict[str, int]:
        site_id = self.sql("SELECT id FROM sites WHERE name=?", (site,))[0][0]
        status, headers, body = self.c.post(
            "/inspections",
            {
                "site_id": str(site_id),
                "inspection_date": "2027-01-20",
                "inspector": "Insp3701",
                "area": area,
                "status": "done",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        insp = int(headers["Location"].rsplit("/", 1)[1])
        ids: dict[str, int] = {}
        for title, _decision in actions:
            self.post_ok(
                f"/inspections/{insp}",
                {
                    "form": "observation",
                    "observed_date": "2027-01-20",
                    "observer": "Insp3701",
                    "location": "L3701",
                    "description": f"Seen {title}",
                },
            )
            obs = self.sql("SELECT MAX(id) FROM observations")[0][0]
            self.post_ok(
                f"/actions/new?observation_id={obs}",
                {
                    "title": title,
                    "site_id": str(site_id),
                    "owner": "Owner3701",
                    "due_date": "2027-02-10",
                    "observation_id": str(obs),
                },
            )
            ids[title] = int(self.sql("SELECT MAX(id) FROM actions")[0][0])
        self.post_ok(f"/inspections/{insp}/submit", {"submitted_by": "Insp3701"})
        self.post_ok(
            f"/inspections/{insp}/return",
            {"reason": "rework3701", "returned_by": "Lead3701"},
        )
        status, headers, body = self.c.post(
            f"/inspections/{insp}/resubmit", {"submitted_by": "Insp3701"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        v2 = int(headers["Location"].rsplit("/", 1)[1])
        fields: dict[str, str] = {}
        for title, decision in actions:
            action_id = ids[title]
            fields[f"action_choice_{action_id}"] = decision["choice"]
            if decision["choice"] == "amend":
                fields[f"action_title_{action_id}"] = decision["title"]
                fields[f"action_owner_{action_id}"] = decision["owner"]
                fields[f"action_due_{action_id}"] = decision["due"]
            if decision["choice"] == "withdraw":
                fields[f"action_reason_{action_id}"] = decision["reason"]
        self.post_ok(
            f"/inspections/{v2}/spawned-actions",
            fields,
            client=self.client_on(decided),
        )
        self.last_v2 = v2
        return ids

    def test_board_matches_hand_calc(self) -> None:
        body = self.get_ok("/decision-board?asof=2027-03-10")
        self.assertIn("Decision board", body)
        self.assertIn("sites: 3", body)
        self.assertIn("with decisions: 2", body)
        self.assertIn("without decisions: 1", body)
        self.assertIn("decisions: 4", body)
        self.assertIn("keep: 2", body)
        self.assertIn("amend: 1", body)
        self.assertIn("withdraw: 1", body)
        self.assertIn("keep share: 50.00%", body)
        self.assertIn("decided after: 1", body)
        self.assertIn("Fix &lt;b&gt;gate3701&lt;/b&gt;", body)
        self.assertNotIn("Fix <b>gate3701</b>", body)
        self.assertIn("33.33%", body)
        self.assertIn("100.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("/decision-board.csv?asof=2027-03-10", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok("/decision-board.csv?asof=2027-03-10")))
        )
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row[0] == "2027-03-10" for row in rows[1:]))
        by_site = {row[1]: row for row in rows[1:]}
        self.assertEqual(by_site["North3701"][2:7], ["3", "1", "1", "1", "33.33%"])
        self.assertEqual(by_site["'=South3701"][2:7], ["1", "1", "0", "0", "100.00%"])
        self.assertEqual(by_site["Empty3701"][2:7], ["0", "0", "0", "0", "undefined"])

    def test_screen_correction_moves_board_and_asof_rules(self) -> None:
        north_v2 = self.sql(
            "SELECT inspection_id FROM spawned_action_decisions WHERE action_id=?",
            (self.north_withdrawn,),
        )[0][0]
        keep_id = self.north_ids["Keep rail3701"]
        amend_id = self.north_ids["Amend rail3701"]
        fields = {
            f"action_choice_{keep_id}": "keep",
            f"action_correction_reason_{keep_id}": "unchanged3701",
            f"action_choice_{amend_id}": "amend",
            f"action_title_{amend_id}": "Amend rail3701 wider",
            f"action_owner_{amend_id}": "Owner3701",
            f"action_due_{amend_id}": "2027-02-20",
            f"action_correction_reason_{amend_id}": "unchanged3701",
            f"action_choice_{self.north_withdrawn}": "keep",
            f"action_correction_reason_{self.north_withdrawn}": ("still needed3701"),
        }
        self.post_ok(
            f"/inspections/{north_v2}/spawned-actions",
            fields,
            client=self.client_on(date(2027, 3, 5)),
        )
        body = self.get_ok("/decision-board?asof=2027-03-10")
        self.assertIn("keep: 3", body)
        self.assertIn("withdraw: 0", body)
        self.assertIn("keep share: 75.00%", body)

        body = self.get_ok("/decision-board")
        self.assertIn("decisions: 5", body)
        self.assertIn("keep share: undefined", body)
        _status, _h, body = self.c.request("GET", "/decision-board.csv")
        self.assertIn("asof", body)
        self.assertNotIn("keep share", body)
        body = self.get_ok("/decision-board?asof=10-03-2027")
        self.assertIn("10-03-2027", body)
        self.assertNotIn("keep share", body)


if __name__ == "__main__":
    unittest.main()
