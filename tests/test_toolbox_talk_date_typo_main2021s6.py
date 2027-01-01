"""Mistyped toolbox talk date corrected from the talk screen.

Hand expectation, written before running. Today 2027-01-11.
Site Alpha2021S6 opened 2026-12-01; Sara2021S6 hired
2026-12-01, Omar2021S6 hired 2027-01-05. Talk typed
2027-01-09, really held 2027-01-06, both present: present
2 of 2 (100.00%), missing 0. Correcting talk_date to
2027-01-06 stands and the correction history names
2027-01-09 -> 2027-01-06. Blank, future, identical, and
2027-01-04 (before present Omar's hire) corrections are
refused, nothing saved.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolboxTalkDateTypoMain2021S6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) "
            "VALUES(1,'Alpha2021S6','2026-12-01')"
        )
        conn.executemany(
            "INSERT INTO workers(id,employee_id,full_name,site_id,"
            "hire_date,company_id) VALUES(?,?,?,?,?,?)",
            [
                (1, "S2021S6", "Sara2021S6", 1, "2026-12-01", None),
                (2, "O2021S6", "Omar2021S6", 1, "2027-01-05", None),
            ],
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": "2027-01-09",
                "topic": "Ladder safety2021S6",
                "presenter": "Nadia2021S6",
                "notes": "",
                "attendee_1": "1",
                "attendee_2": "1",
            },
        )
        self.assertTrue(str(status).startswith("303"), (status, str(body)[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(str(status).startswith("200"), (path, status))
        return str(body)

    def correct(self, talk_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/toolbox/1/correct",
            {
                "talk_date": talk_date,
                "topic": "Ladder safety2021S6",
                "presenter": "Nadia2021S6",
                "notes": "",
                "attendee_1": "1",
                "attendee_2": "1",
                "reason": "talk held three days earlier2021S6",
            },
        )
        return str(status), str(body)

    def test_talk_date_typo_corrected(self) -> None:
        detail = self.get("/toolbox/1")
        self.assertIn("2027-01-09 at Alpha2021S6", detail)
        self.assertIn("Present 2 of 2 (100.00%)", detail)
        self.assertIn("name='talk_date'", detail)

        for bad in ("", "2027-01-12", "2027-01-09"):
            self.correct(bad)
            self.assertIn("2027-01-09 at Alpha2021S6", self.get("/toolbox/1"))

        status, _body = self.correct("2027-01-06")
        self.assertTrue(status.startswith("303"), status)
        detail = self.get("/toolbox/1")
        self.assertIn("2027-01-06 at Alpha2021S6", detail)
        self.assertIn("Present 2 of 2 (100.00%)", detail)
        self.assertIn("talk_date 2027-01-09 -&gt; 2027-01-06", detail)

        _status, body = self.correct("2027-01-04")
        self.assertIn("Omar2021S6", body)
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-06 at Alpha2021S6", self.get("/toolbox/1"))


if __name__ == "__main__":
    unittest.main()
