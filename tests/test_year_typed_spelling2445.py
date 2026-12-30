"""Year-end year spellings int() silently accepts are refused by name."""

from tests.test_quarter_month import QuarterBase


class YearTypedSpellingTests(QuarterBase):
    def setUp(self) -> None:
        super().setUp()
        self.make_site("Site2445")
        self.site = self.site_id("Site2445")

    def test_underscore_and_signed_year_refused_named(self) -> None:
        for typed, encoded in (("2_027", "2_027"), ("+2027", "%2B2027")):
            for path in ("/year", "/forms/300", "/ita/cases.csv"):
                status, _h, body = self.c.request(
                    "GET", f"{path}?site={self.site}&year={encoded}"
                )
                self.assertFalse(status.startswith("500"), (path, typed, status))
                self.assertIn(typed, body, (path, typed))
                self.assertIn("not a calendar year", body, (path, typed))

    def test_arabic_indic_and_clean_year_show(self) -> None:
        for typed in ("٢٠٢٧", "2027"):
            status, _h, body = self.c.request(
                "GET", f"/year?site={self.site}&year={typed}"
            )
            self.assertTrue(status.startswith("200"), (typed, status))
            self.assertIn("2027", body, typed)
            self.assertNotIn("not a calendar year", body, typed)
