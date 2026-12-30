"""Permit control characters: issue and import share one guard.

Hand calc: a control character (category Cc) in permit_id,
location, issued_by, workers, controls or close_note refuses the
row by line, naming the field and the code, and stores 0 rows.
Tab anywhere and newline in controls are ordinary text and the
clean row imports whole: rows = 1.
"""

import unittest
from datetime import date

from siteward.importing import parse_permits

FIELDS = [
    "permit_id",
    "type",
    "site",
    "location",
    "company_id",
    "issued_by",
    "starts_at",
    "ends_at",
    "state",
    "workers",
    "controls",
    "closed_at",
    "close_note",
]

BASE = {
    "permit_id": "P2237A",
    "type": "electrical",
    "site": "Riverside Tower",
    "location": "Panel DB-9",
    "company_id": "OWN",
    "issued_by": "Mina",
    "starts_at": "2027-05-03T08:00",
    "ends_at": "2027-05-03T16:00",
    "state": "open",
    "workers": "W08",
    "controls": "lock L-9 applied",
    "closed_at": "",
    "close_note": "",
}


def _csv_text(row):
    # Plain text, not csv.writer: on Python 3.10 the writer itself
    # refuses the NUL case this test must hand to the import.
    def cell(value):
        if any(ch in value for ch in ',"\n\r'):
            return '"' + value.replace('"', '""') + '"'
        return value

    lines = [",".join(FIELDS), ",".join(cell(row[name]) for name in FIELDS)]
    return "\n".join(lines) + "\n"


def _parse(**overrides):
    row = dict(BASE, **overrides)
    return parse_permits(
        _csv_text(row),
        existing_ids=[],
        crane_expiry={},
        site_names=["Riverside Tower"],
        company_refs={"OWN": "OWN"},
        worker_ids=["W08"],
        today=date(2027, 4, 15),
    )


class PermitControlCharTests(unittest.TestCase):
    def test_control_characters_refused_by_line(self):
        cases = [
            ({"permit_id": "P\x00A"}, "permit_id", "U+0000"),
            ({"location": "Panel\x07DB-9"}, "location", "U+0007"),
            ({"issued_by": "Mina\x1b[31m"}, "issued_by", "U+001B"),
            # Interior VT: an edge VT is whitespace the CSV reader
            # strips before storage, an interior one would store.
            ({"workers": "W0\x0b8"}, "workers", "U+000B"),
            ({"controls": "lock\x7f applied"}, "controls", "U+007F"),
            (
                {
                    "state": "closed",
                    "closed_at": "2027-05-03T17:00",
                    "close_note": "done\x08",
                },
                "close_note",
                "U+0008",
            ),
        ]
        for overrides, field, code in cases:
            with self.subTest(field=field):
                rows, errors, _d = _parse(**overrides)
                self.assertEqual(rows, [])
                self.assertTrue(
                    any("Line 2" in e and field in e and code in e for e in errors),
                    errors,
                )

    def test_tab_newline_and_arabic_import_whole(self):
        rows, errors, _d = _parse(
            location="لوحة DB-9",
            issued_by="Mina\tHaddad",
            controls="lock L-9 applied\ntag on panel",
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["location"], "لوحة DB-9")
        self.assertEqual(rows[0]["controls"], "lock L-9 applied\ntag on panel")


if __name__ == "__main__":
    unittest.main()
