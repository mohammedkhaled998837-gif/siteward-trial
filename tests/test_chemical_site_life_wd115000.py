"""Chemical dated outside its site's life is refused by name.

Hand calculation first (today 2027-01-11): Alpha115000 opened
2026-12-01, Beta115000 opened 2027-01-05. Solvent115000 at Alpha
stands (present 1); Alpha closes 2027-01-08. Registering or
importing another chemical at Alpha today is after closure:
refused naming Alpha115000 and 2027-01-08, present stays 1.
Removing Solvent115000 dated 2027-01-09 is refused; dated
2027-01-08 stands (present 0); restoring it at the closed site
is refused. Resin115000 at Beta stands (present 1); removing it
dated 2027-01-04 (before Beta opened) or 2027-01-12 (future) is
refused naming Beta115000; dated 2027-01-10 stands, restore
stands, remove again 2027-01-10 stands. Closing Beta at
2027-01-08 would strand that removal, so closure is refused
naming it and Beta stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "site,product_identifier,manufacturer,hazard_wording,work_area,"
    "quantity,unit,sds_revision_date,sds_accessible_at\n"
)


class ChemicalSiteLifeWd115000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha115000", "2026-12-01"),
            ("Beta115000", "2027-01-05"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": opened,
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

    def present(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM chemicals WHERE status='present'")[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "400")), (path, status, body[-400:]))
        self.assertFalse(status.startswith("303"), (path, status))
        for needle in needles:
            self.assertIn(needle, body)

    def chemical(self, product: str, site_id: str) -> dict[str, str]:
        return {
            "site_id": site_id,
            "product_identifier": product,
            "manufacturer": "Acme115000",
            "hazard_wording": "Flammable liquid",
            "work_area": "Store A115000",
            "quantity": "20",
            "unit": "L",
            "sds_revision_date": "2026-03-01",
            "sds_accessible_at": "Site office shelf",
        }

    def test_chemical_outside_site_life_refused(self) -> None:
        self.post_ok("/chemicals", self.chemical("Solvent115000", "1"))
        self.assertEqual(self.present(), 1)
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished115000"},
        )
        self.refused(
            "/chemicals",
            self.chemical("Paint115000", "1"),
            "Alpha115000",
            "2027-01-08",
        )
        self.assertEqual(self.present(), 1)
        status, _h, body = self.c.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "chemicals115000.csv",
                    (
                        HEADER + "Alpha115000,Glue115000,Bond115000,Irritant,Store B,"
                        "6,kg,2026-11-20,Store B cabinet\n"
                    ).encode(),
                )
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha115000", body)
        self.assertEqual(self.present(), 1)
        self.refused(
            "/chemicals/1/remove",
            {"removed_date": "2027-01-09", "reason": "used up115000"},
            "Alpha115000",
            "2027-01-08",
        )
        self.assertEqual(self.present(), 1)
        self.post_ok(
            "/chemicals/1/remove",
            {"removed_date": "2027-01-08", "reason": "used up115000"},
        )
        self.assertEqual(self.present(), 0)
        self.refused("/chemicals/1/restore", {}, "Alpha115000", "2027-01-08")
        self.assertEqual(self.present(), 0)

        self.post_ok("/chemicals", self.chemical("Resin115000", "2"))
        self.assertEqual(self.present(), 1)
        resin = int(
            self.sql("SELECT id FROM chemicals WHERE product_identifier='Resin115000'")[
                0
            ][0]
        )
        self.refused(
            f"/chemicals/{resin}/remove",
            {"removed_date": "2027-01-04", "reason": "used up115000"},
            "Beta115000",
            "2027-01-05",
        )
        self.refused(
            f"/chemicals/{resin}/remove",
            {"removed_date": "2027-01-12", "reason": "used up115000"},
            "2027-01-12",
        )
        self.assertEqual(self.present(), 1)
        self.post_ok(
            f"/chemicals/{resin}/remove",
            {"removed_date": "2027-01-10", "reason": "used up115000"},
        )
        self.assertEqual(self.present(), 0)
        self.post_ok(f"/chemicals/{resin}/restore", {})
        self.assertEqual(self.present(), 1)
        self.post_ok(
            f"/chemicals/{resin}/remove",
            {"removed_date": "2027-01-10", "reason": "used up115000"},
        )
        self.assertEqual(self.present(), 0)
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished115000"},
            "chemical",
            "2027-01-10",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
