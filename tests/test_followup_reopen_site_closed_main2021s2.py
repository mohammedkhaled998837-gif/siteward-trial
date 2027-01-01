"""Done incident follow-up reopened after its site closed (main2021s2).

Hand calculation first (today 2027-01-11): Alpha2021S2 opened
2026-12-01, incident 2027-01-05, item due 2027-01-20 done
2027-01-07 (live 1, open 0, done 1). Closing Alpha2021S2 on
2027-01-08 stands. Reopening with event_date 2027-01-09 is refused
naming Alpha2021S2 and 2027-01-08; the item stays done (open 0,
done 1) with its done date kept. Control Beta2021S2 closed
2027-01-09, the closure day itself: reopening dated 2027-01-09
stands (open 1, done 0) and completing again done 2027-01-09
stands (open 0, done 1). Control Gamma2021S2, an open site:
reopening stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupReopenSiteClosedMain2021S2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def done_followup(self, site: str, followup_id: str) -> tuple[int, int]:
        self.post_ok(
            "/sites",
            {
                "name": site,
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        site_id = int(self.sql("SELECT MAX(id) FROM sites")[0][0])
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            ("Worker2021S2", site_id, "2027-01-05", "Fell2021S2", followup_id),
        )
        conn.commit()
        conn.close()
        incident_id = int(self.sql("SELECT MAX(id) FROM incidents")[0][0])
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": followup_id,
                "incident_id": str(incident_id),
                "item": "Witness statements2021S2",
                "owner": "Owner2021S2",
                "due_date": "2027-01-20",
                "status": "done",
                "done_date": "2027-01-07",
                "done_by": "Owner2021S2",
                "evidence_note": "Statements filed2021S2",
                "notes": "",
            },
        )
        item_id = int(self.sql("SELECT MAX(id) FROM incident_followups")[0][0])
        return site_id, item_id

    def counts(self, item_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT SUM(status='open'), SUM(status='done'), MAX(done_date) "
            f"FROM incident_followups WHERE id={item_id} AND withdrawn=0"
        )

    def reopen(self, item_id: int, event_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/incident-followups/{item_id}",
            {
                "form": "reopen",
                "reason": "statement withdrawn2021S2",
                "actor": "Mona2021S2",
                "event_date": event_date,
            },
        )
        return str(status), str(body)

    def test_reopen_after_site_closed_refused_closure_day_stands(self) -> None:
        alpha_site, alpha = self.done_followup("Alpha2021S2", "FU-A2021S2")
        self.assertEqual(self.counts(alpha), [(0, 1, "2027-01-07")])
        self.post_ok(
            f"/sites/{alpha_site}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished2021S2"},
        )
        status, body = self.reopen(alpha, "2027-01-09")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha2021S2", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(alpha), [(0, 1, "2027-01-07")])

        beta_site, beta = self.done_followup("Beta2021S2", "FU-B2021S2")
        self.post_ok(
            f"/sites/{beta_site}/close",
            {"closed_date": "2027-01-09", "closure_reason": "work finished2021S2"},
        )
        status, body = self.reopen(beta, "2027-01-09")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(beta), [(1, 0, "")])
        self.post_ok(
            f"/incident-followups/{beta}",
            {
                "form": "complete",
                "done_date": "2027-01-09",
                "done_by": "Owner2021S2",
                "evidence_note": "Statements refiled2021S2",
            },
        )
        self.assertEqual(self.counts(beta), [(0, 1, "2027-01-09")])

        _gamma_site, gamma = self.done_followup("Gamma2021S2", "FU-G2021S2")
        status, body = self.reopen(gamma, "2027-01-09")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(gamma), [(1, 0, "")])
