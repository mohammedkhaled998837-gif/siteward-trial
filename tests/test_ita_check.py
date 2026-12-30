"""ITA check screen: read back a file without importing it."""

import csv
import hashlib
import io
import os
import re
import sqlite3
import tempfile
import unittest

from siteward.ita_templates import OFFICIAL_300_301_HEADER, OFFICIAL_300A_HEADER
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


def without_tokens(body: str) -> str:
    # Each fetch embeds fresh CSRF/submit tokens; the check result
    # is identical in every other byte, so normalize only those.
    return re.sub(
        r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+(")', r"\g<1>TOKEN\g<2>", body
    )


def csv_bytes(header, rows, delimiter=",", encoding="utf-8"):
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter)
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue().encode(encoding)


def row300a(**over):
    row = [
        "Plant 1",
        "256986325",
        "ABC Company",
        "123 Main St",
        "Washington",
        "DC",
        "20001",
        "112210",
        "Hog feedlots",
        "21",
        "1",
        "2024",
        "77",
        "152152",
        "1",
        "0",
        "3",
        "1",
        "2",
        "10",
        "5",
        "2",
        "1",
        "2",
        "0",
        "0",
        "1",
        "",
    ]
    for key, value in over.items():
        row[OFFICIAL_300A_HEADER.index(key)] = value
    return row


def rowcase(**over):
    row = [
        "Plant 1",
        "2024",
        "1",
        "Machinist",
        "9/2/2024",
        "Line A",
        "Fingertips amputated in stamping machine",
        "3",
        "0",
        "10",
        "1",
        "2/2/1995",
        "3/3/2020",
        "M",
        "1",
        "0",
        "8:00",
        "10:15",
        "",
        "Operating press",
        "Hand caught in press",
        "Fingertips lost",
        "Mechanical press",
        "",
    ]
    for key, value in over.items():
        row[OFFICIAL_300_301_HEADER.index(key)] = value
    return row


class ItaCheckTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.client = Client(SitewardApp(self.db))

    def check(self, data, kind="300a", encoding="utf-8", name="f.csv"):
        fields = {"encoding": encoding}
        if kind is not None:
            fields["kind"] = kind
        return self.client.post("/ita/check", fields, {"file": (name, data)})

    def counts(self):
        self.client.request("GET", "/ita/check")
        conn = sqlite3.connect(self.db)
        try:
            return {
                t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in ("sites", "incidents", "applied_files")
            }
        finally:
            conn.close()

    def test_form_nothing_preselected(self):
        status, _h, body = self.client.request("GET", "/ita/check")
        self.assertEqual(status, "200 OK")
        self.assertIn("Check an ITA file", body)
        self.assertNotIn("selected", body.split("name='kind'")[1].split("</select>")[0])
        self.assertNotIn(
            "selected", body.split("name='encoding'")[1].split("</select>")[0]
        )

    def test_300a_sample_rows_accepted_hash_shown(self):
        rows = [
            row300a(),
            row300a(
                establishment_name="Store 2",
                ein="321589765",
                no_injuries_illnesses="2",
                total_dafw_cases="0",
                total_djtr_cases="0",
                total_other_cases="0",
                total_dafw_days="0",
                total_djtr_days="0",
                total_injuries="0",
                total_skin_disorders="0",
                total_respiratory_conditions="0",
                total_other_illnesses="0",
            ),
            row300a(establishment_name="Store 3", ein="269854163"),
        ]
        data = csv_bytes(OFFICIAL_300A_HEADER, rows)
        before = self.counts()
        status, _h, body = self.check(data)
        self.assertEqual(status, "200 OK")
        self.assertIn("Accepted rows: 3", body)
        self.assertIn(hashlib.sha256(data).hexdigest(), body)
        self.assertIn("ein_number", body)  # discrepancy named
        self.assertEqual(self.counts(), before)

    def test_cases_rows_accepted(self):
        rows = [rowcase(case_number=str(i)) for i in range(1, 6)]
        _s, _h, body = self.check(
            csv_bytes(OFFICIAL_300_301_HEADER, rows), kind="cases"
        )
        self.assertIn("Accepted rows: 5", body)
        self.assertIn("privacy", body.lower())

    def test_derived_errors_all_at_once_zero_accepted(self):
        header = ["ein_number" if c == "ein" else c for c in OFFICIAL_300A_HEADER]
        rows = [
            row300a(ein="25698632"),
            row300a(
                establishment_name="Store 2",
                ein="321589765",
                total_dafw_cases="0",
                total_djtr_cases="0",
                total_other_cases="0",
                total_injuries="0",
                total_skin_disorders="0",
                total_respiratory_conditions="0",
                total_other_illnesses="0",
            ),
        ]
        before = self.counts()
        _s, _h, body = self.check(csv_bytes(header, rows))
        self.assertIn("0 accepted", body)
        self.assertIn("ein_number", body)
        self.assertIn("not 9 digits", body)
        self.assertIn("contradicts", body)
        self.assertNotIn("success", body.lower())
        self.assertEqual(self.counts(), before)

    def test_case_negative_days_zero_accepted(self):
        _s, _h, body = self.check(
            csv_bytes(OFFICIAL_300_301_HEADER, [rowcase(dafw_num_away="-3")]),
            kind="cases",
        )
        self.assertIn("0 accepted", body)
        self.assertIn("dafw_num_away", body)

    def test_same_file_twice_identical_nothing_duplicated(self):
        data = csv_bytes(OFFICIAL_300A_HEADER, [row300a()])
        first = self.check(data)[2]
        second = self.check(data)[2]
        self.assertEqual(without_tokens(first), without_tokens(second))
        self.assertEqual(self.counts()["applied_files"], 0)

    def test_semicolon_windows1256_arabic_intact(self):
        data = csv_bytes(
            OFFICIAL_300A_HEADER,
            [row300a(establishment_name="مصنع النور")],
            delimiter=";",
            encoding="cp1256",
        )
        _s, _h, body = self.check(data, encoding="windows-1256")
        self.assertIn("مصنع النور", body)
        self.assertIn("semicolon", body)
        self.assertIn("Accepted rows: 1", body)
        _s, _h, body = self.check(data, encoding="utf-8")
        self.assertIn("0 accepted", body)
        self.assertIn("Windows-1256", body)

    def test_empty_negative_bad_ein_all_once(self):
        data = csv_bytes(
            OFFICIAL_300A_HEADER,
            [row300a(establishment_name="", ein="123", total_deaths="-1")],
        )
        _s, _h, body = self.check(data)
        self.assertIn("0 accepted", body)
        self.assertIn("establishment_name is empty", body)
        self.assertIn("not 9 digits", body)
        self.assertIn("total_deaths", body)

    def test_kind_not_chosen_and_foreign_origin(self):
        data = csv_bytes(OFFICIAL_300A_HEADER, [row300a()])
        _s, _h, body = self.check(data, kind=None)
        self.assertIn("Choose the file kind", body)
        self.assertIn("0 accepted", body)
        status, _h, _b = self.client.post(
            "/ita/check",
            {"kind": "300a", "encoding": "utf-8"},
            {"file": ("f.csv", data)},
            origin="http://evil.example",
        )
        self.assertEqual(status, "403 Forbidden")

    def test_huge_field_named_refusal(self):
        data = csv_bytes(
            OFFICIAL_300A_HEADER, [row300a(industry_description="x" * 200000)]
        )
        status, _h, body = self.check(data)
        self.assertEqual(status, "200 OK")
        self.assertIn("0 accepted", body)
        self.assertIn("too large", body)

    def test_errors_name_file_line_not_data_row(self):
        # Header is line 1 in Excel; first data row is line 2, and a
        # blank line still counts, so the bad row below is line 4.
        good = csv_bytes(OFFICIAL_300A_HEADER, [row300a()]).decode()
        bad = (
            csv_bytes(OFFICIAL_300A_HEADER, [row300a(company_name="")])
            .decode()
            .splitlines()[1]
        )
        data = (good + "\n" + bad + "\n").encode()
        _s, _h, body = self.check(data)
        self.assertIn("Line 4, company_name is empty", body)
        self.assertIn("0 accepted", body)


if __name__ == "__main__":
    unittest.main()
