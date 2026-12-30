"""One clock for today: default pinned in tests, explicit pin wins.

Hand expectation. The test package pins clock.today to
2027-04-15 (tests/__init__.py). An app built with no today_fn
therefore judges actual events against 2027-04-15: a toolbox
talk dated tomorrow, 2027-04-16, is refused naming both dates
and nothing is stored; a talk dated the pinned day itself,
2027-04-15, records normally (1 expected, 1 present). An app
built with an explicit today_fn of 2027-01-11 keeps that day
even though the package pin is later: a talk dated 2027-01-12,
which the package pin would accept, is refused naming
2027-01-12 and 2027-01-11. Outside the test package nothing
changes today; there is no setting for it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward import clock
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ClockTodayWd2224Tests(unittest.TestCase):
    def make_client(self, app: SitewardApp) -> Client:
        client = Client(app)
        client.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha','2027-01-01')"
        )
        conn.execute(
            "INSERT INTO workers(id,employee_id,full_name,site_id,hire_date) "
            "VALUES(1,'A1','Ann',1,'2026-06-01')"
        )
        conn.commit()
        conn.close()
        return client

    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def record(self, client: Client, talk_date: str) -> tuple[str, str]:
        status, _headers, body = client.post(
            "/toolbox",
            {
                "site_id": "1",
                "talk_date": talk_date,
                "topic": "Ladder safety",
                "presenter": "Nadia",
                "notes": "",
                "attendee_1": "1",
            },
        )
        return status, str(body)

    def test_default_today_is_the_package_pin(self) -> None:
        self.assertEqual(clock.today(), date(2027, 4, 15))
        app = SitewardApp(self.db)
        self.assertEqual(app.today_fn(), date(2027, 4, 15))

    def test_tomorrow_refused_pinned_day_accepted(self) -> None:
        client = self.make_client(SitewardApp(self.db))
        _status, body = self.record(client, "2027-04-16")
        self.assertIn("2027-04-16", body)
        self.assertIn("2027-04-15", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_talks"), [(0,)])

        status, _body = self.record(client, "2027-04-15")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT talk_date FROM toolbox_talks"), [("2027-04-15",)]
        )
        self.assertEqual(
            self.sql("SELECT employee_id,present FROM toolbox_attendance"),
            [("A1", 1)],
        )

    def test_explicit_pin_wins_over_package_pin(self) -> None:
        app = SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11))
        self.assertEqual(app.today_fn(), date(2027, 1, 11))
        client = self.make_client(app)
        _status, body = self.record(client, "2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toolbox_talks"), [(0,)])
