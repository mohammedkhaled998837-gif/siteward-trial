"""Control characters in hours import identity fields refused by name.

The roster, training and permit imports refuse a control character
(NUL, BEL, ESC, DEL, VT, FF, ...) by line naming the field and the
U+ code. Hours was the odd import out: a trailing VT/FF is
whitespace, so identity matching canonicalised it away and the row
imported as if typed clean (an internal VT/FF collapses to a space
and matches a stored identity spelled with a space), and a NUL/BEL
was refused only as
"not in the roster" / "not a site you have created" — a roster or
site problem that does not exist, with the raw control byte printed
into the error. Hand calc: every poisoned file below imports
0 rows with the field and code named; the clean Arabic site with a
tab-trailing employee_id imports 1 row of 160 hours.
"""

import unittest

from siteward.importing import parse_hours

HEADER = "employee_id,site,period_start,period_end,hours_worked\n"
PERIOD = "2027-03-01,2027-03-28,160\n"


def parse(text, grain="worker"):
    return parse_hours(
        text,
        site_names={"Quay2356", "Quay 2356", "رصيف2356"},
        employee_ids={"W2356", "W 2356"},
        existing_keys=set(),
        slash_format="DMY",
        grain=grain,
    )


class HoursControlCharTests(unittest.TestCase):
    def test_internal_whitespace_control_refused_named(self):
        rows, errors, _d = parse(HEADER + "W\x0b2356,Quay2356," + PERIOD)
        self.assertEqual(rows, [])
        self.assertTrue(
            any("Line 2" in e and "employee_id" in e and "U+000B" in e for e in errors),
            errors,
        )
        rows, errors, _d = parse(HEADER + "W2356,Quay\x0c2356," + PERIOD)
        self.assertEqual(rows, [])
        self.assertTrue(
            any("Line 2" in e and "site" in e and "U+000C" in e for e in errors),
            errors,
        )

    def test_nul_and_bel_named_not_roster_or_site_problem(self):
        rows, errors, _d = parse(HEADER + "W\x002356,Quay2356," + PERIOD)
        self.assertEqual(rows, [])
        self.assertTrue(
            any("employee_id" in e and "U+0000" in e for e in errors), errors
        )
        self.assertFalse(any("not in the roster" in e for e in errors), errors)
        rows, errors, _d = parse(HEADER + "W2356,Quay\x072356," + PERIOD)
        self.assertEqual(rows, [])
        self.assertTrue(any("site" in e and "U+0007" in e for e in errors), errors)
        self.assertFalse(
            any("not a site you have created" in e for e in errors), errors
        )

    def test_site_grain_guarded_and_clean_arabic_imports(self):
        rows, errors, _d = parse(
            "site,period_start,period_end,hours_worked\n"
            "Quay\x1b2356,2027-03-01,2027-03-28,4000\n",
            grain="site",
        )
        self.assertEqual(rows, [])
        self.assertTrue(any("site" in e and "U+001B" in e for e in errors), errors)
        rows, errors, _d = parse(HEADER + "W2356\t,رصيف2356," + PERIOD)
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["employee_id"], "W2356")
        self.assertEqual(rows[0]["site"], "رصيف2356")
        self.assertEqual(rows[0]["hours"], "160")


if __name__ == "__main__":
    unittest.main()
