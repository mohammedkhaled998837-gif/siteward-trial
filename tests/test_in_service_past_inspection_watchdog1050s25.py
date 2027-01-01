"""In-service date corrected past a standing inspection (watchdog1050s25).

Hand calculation first (today 2027-01-11): site Alpha1050S25 opened
2026-12-01. Electrical EL-1050S25 in service 2027-01-02 with
inspection EI-1050S25 on 2027-01-05 (live 1): correcting in-service
to 2027-01-06 is refused naming EI-1050S25 and both dates, stored
stays 2027-01-02; correcting to 2027-01-05 stands. Tool TL-1050S25
in service 2027-01-02 with inspection TI-1050S25 on 2027-01-05
(live 1): correcting to 2027-01-06 is refused naming TI-1050S25,
stored stays 2027-01-02, and still refused after TI-1050S25 is
withdrawn (live 0, it restores); correcting to 2027-01-05 stands
and restoring TI-1050S25 then stands (live 1).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InServicePastInspectionWatchdog1050s25Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S25",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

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

    def reason(self) -> dict[str, str]:
        return {
            "reason": "date read from plate1050S25",
            "actor": "Dana1050S25",
            "event_date": "2027-01-11",
        }

    def test_in_service_corrected_past_inspection_refused(self) -> None:
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": "EL-1050S25",
                "site_id": "1",
                "kind": "generator",
                "location": "Yard1050S25",
                "interval_days": "30",
                "interval_basis": "site program1050S25",
                "decided_by": "Mona1050S25",
                "in_service_date": "2027-01-02",
                "notes": "",
            },
        )
        el = int(
            self.sql(
                "SELECT id FROM electrical_installations "
                "WHERE installation_id='EL-1050S25'"
            )[0][0]
        )
        self.post_ok(
            f"/electrical-board/{el}",
            {
                "form": "inspect",
                "inspection_id": "EI-1050S25",
                "inspected_date": "2027-01-05",
                "inspector": "Ivy1050S25",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM electrical_inspections WHERE withdrawn=0"),
            [(1,)],
        )
        electrical = {
            "form": "correct",
            "kind": "generator",
            "location": "Yard1050S25",
            "interval_days": "30",
            "interval_basis": "site program1050S25",
            "decided_by": "Mona1050S25",
            "notes": "",
            **self.reason(),
        }
        status, _h, body = self.c.post(
            f"/electrical-board/{el}",
            {**electrical, "in_service_date": "2027-01-06"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("EI-1050S25", body)
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-06", body)
        self.assertEqual(
            self.sql(
                f"SELECT in_service_date FROM electrical_installations WHERE id={el}"
            ),
            [("2027-01-02",)],
        )
        self.post_ok(
            f"/electrical-board/{el}",
            {**electrical, "in_service_date": "2027-01-05"},
        )
        self.assertEqual(
            self.sql(
                f"SELECT in_service_date FROM electrical_installations WHERE id={el}"
            ),
            [("2027-01-05",)],
        )

        self.post_ok(
            "/tool-board",
            {
                "tool_id": "TL-1050S25",
                "site_id": "1",
                "kind": "hand",
                "name": "Hammer1050S25",
                "serial": "SN-1050S25",
                "location": "Store1050S25",
                "interval_days": "30",
                "interval_basis": "site program1050S25",
                "decided_by": "Mona1050S25",
                "in_service_date": "2027-01-02",
                "notes": "",
            },
        )
        tl = int(self.sql("SELECT id FROM tools WHERE tool_id='TL-1050S25'")[0][0])
        self.post_ok(
            f"/tool-board/{tl}",
            {
                "form": "inspect",
                "inspection_id": "TI-1050S25",
                "inspected_date": "2027-01-05",
                "inspector": "Ivy1050S25",
                "result": "pass",
                "guard_state": "present",
                "defect": "",
                "notes": "",
            },
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM tool_inspections WHERE withdrawn=0"),
            [(1,)],
        )
        tool = {
            "form": "correct",
            "kind": "hand",
            "name": "Hammer1050S25",
            "serial": "SN-1050S25",
            "location": "Store1050S25",
            "interval_days": "30",
            "interval_basis": "site program1050S25",
            "decided_by": "Mona1050S25",
            "notes": "",
            **self.reason(),
        }
        for withdrawn in (False, True):
            if withdrawn:
                pk = int(
                    self.sql(
                        "SELECT id FROM tool_inspections "
                        "WHERE inspection_id='TI-1050S25'"
                    )[0][0]
                )
                self.post_ok(
                    f"/tool-board/{tl}",
                    {
                        "form": "withdraw_inspection",
                        "inspection_pk": str(pk),
                        **self.reason(),
                    },
                )
                self.assertEqual(
                    self.sql("SELECT COUNT(*) FROM tool_inspections WHERE withdrawn=0"),
                    [(0,)],
                )
            status, _h, body = self.c.post(
                f"/tool-board/{tl}", {**tool, "in_service_date": "2027-01-06"}
            )
            self.assertTrue(status.startswith("200"), (status, body[-400:]))
            self.assertIn("TI-1050S25", body)
            self.assertIn("2027-01-05", body)
            self.assertIn("2027-01-06", body)
            self.assertEqual(
                self.sql(f"SELECT in_service_date FROM tools WHERE id={tl}"),
                [("2027-01-02",)],
            )
        self.post_ok(f"/tool-board/{tl}", {**tool, "in_service_date": "2027-01-05"})
        self.assertEqual(
            self.sql(f"SELECT in_service_date FROM tools WHERE id={tl}"),
            [("2027-01-05",)],
        )
        pk = int(
            self.sql(
                "SELECT id FROM tool_inspections WHERE inspection_id='TI-1050S25'"
            )[0][0]
        )
        self.post_ok(
            f"/tool-board/{tl}",
            {"form": "restore_inspection", "inspection_pk": str(pk), **self.reason()},
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM tool_inspections WHERE withdrawn=0"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
