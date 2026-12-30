"""Year-end address presence is read as typed, never substituted.

Hand calc: harness today is 2027-04-15, so the absent year opens
2027 and the absent site opens the first establishment by name
(Alpha2691). A present-but-blank year/site must not silently
become 2027/Alpha2691, and a whitespace control character around
a year or site id must not silently become the clean value: both
are refused by name with nothing produced. Clean, Arabic-Indic,
and space/tab padded values read as before.
"""

from tests.test_quarter_month import QuarterBase


class YearBlankTypedTests(QuarterBase):
    def setUp(self) -> None:
        super().setUp()
        self.make_site("Alpha2691")
        self.make_site("Beta2691")
        self.alpha = self.site_id("Alpha2691")
        self.beta = self.site_id("Beta2691")

    def test_blank_year_and_site_refused_by_name_no_figures(self) -> None:
        cases = (
            (f"/year?site={self.beta}&year=", "is blank", "Beta2691 — 2027"),
            ("/year?site=&year=2026", "site is blank", "Alpha2691 — 2026"),
            (
                "/forms/privacy-list?site=&year=2026",
                "site is blank",
                "Alpha2691, 2026",
            ),
            ("/ita/cases-all.csv?year=", "is blank", "case_number"),
            ("/year?site=%20&year=2026", "site is blank", "Alpha2691 — 2026"),
            (f"/year?site={self.beta}&year=%09", "is blank", "Beta2691 — 2027"),
        )
        for path, named, absent in cases:
            _status, _headers, body = self.c.request("GET", path)
            self.assertIn(named, body, path)
            self.assertNotIn(absent, body, path)

    def test_control_padded_year_and_site_refused_by_code(self) -> None:
        cases = (
            (f"/year?site={self.beta}&year=%0B2026", "U+000B"),
            (f"/year?site={self.beta}&year=2026%C2%85", "U+0085"),
            (f"/year?site=%0B{self.beta}&year=2026", "U+000B"),
            (f"/year?site={self.beta}%0C&year=2026", "U+000C"),
        )
        for path, code in cases:
            _status, _headers, body = self.c.request("GET", path)
            self.assertIn(code, body, path)
            self.assertNotIn("Beta2691 — 2026", body, path)

    def test_absent_and_named_values_read_as_before(self) -> None:
        _status, _headers, body = self.c.request("GET", "/year")
        self.assertIn("Alpha2691 — 2027", body)
        arabic_beta = str(self.beta).translate(
            str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
        )
        for path in (
            f"/year?site={self.beta}&year=2026",
            f"/year?site={arabic_beta}&year=٢٠٢٦",
            f"/year?site=%20{self.beta}%09&year=%092026%20",
        ):
            _status, _headers, body = self.c.request("GET", path)
            self.assertIn("Beta2691 — 2026", body, path)
            self.assertNotIn("is blank", body, path)
