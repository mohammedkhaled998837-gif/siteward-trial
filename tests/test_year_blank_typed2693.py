"""Blank/control year-end year in the address is refused by name.

A present-but-blank typed year must not be silently replaced by
the current year: the manager would read or download forms for a
year they never chose. A whitespace control character around the
year must not be trimmed away into the clean year either. An
absent year still opens the current year, and a named year
(Arabic-Indic, space/tab padded) shows as before.
"""

from tests.test_quarter_month import QuarterBase


class YearBlankTypedTests(QuarterBase):
    def setUp(self) -> None:
        super().setUp()
        self.make_site("Site2693")
        self.site = self.site_id("Site2693")

    def test_blank_year_refused_named_nothing_produced(self) -> None:
        for path in ("/year", "/forms/300", "/ita/cases.csv"):
            for typed in ("", "%20", "%09"):
                status, _h, body = self.c.request(
                    "GET", f"{path}?site={self.site}&year={typed}"
                )
                self.assertFalse(status.startswith("500"), (path, typed, status))
                self.assertIn("blank", body, (path, typed))
                self.assertIn("Nothing was produced", body, (path, typed))
                self.assertNotIn("Site2693 — 2027", body, (path, typed))
        status, _h, body = self.c.request("GET", "/ita/cases-all.csv?year=")
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("blank", body)
        self.assertIn("Nothing was produced", body)

    def test_control_year_refused_named_code(self) -> None:
        for typed, code in (
            ("%0B2026", "U+000B"),
            ("2026%C2%85", "U+0085"),
            ("%0C2026", "U+000C"),
            ("%1B2026", "U+001B"),
        ):
            status, _h, body = self.c.request(
                "GET", f"/year?site={self.site}&year={typed}"
            )
            self.assertFalse(status.startswith("500"), (typed, status))
            self.assertIn("Year", body, typed)
            self.assertIn(code, body, typed)
            self.assertIn("Nothing was produced", body, typed)
            self.assertNotIn("Site2693 — 2026", body, typed)

    def test_absent_and_named_still_show(self) -> None:
        status, _h, body = self.c.request("GET", f"/year?site={self.site}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Site2693 — 2027", body)
        for typed in ("2026", "٢٠٢٦", "%202026%20", "%092026%09"):
            status, _h, body = self.c.request(
                "GET", f"/year?site={self.site}&year={typed}"
            )
            self.assertTrue(status.startswith("200"), (typed, status))
            self.assertIn("Site2693 — 2026", body, typed)
            self.assertNotIn("blank", body, typed)
