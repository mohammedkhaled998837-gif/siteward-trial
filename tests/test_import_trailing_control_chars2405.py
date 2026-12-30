"""Trailing whitespace control characters in import cells.

Hand calc: the shared CSV reader strips every cell, and strip
removes VT/FF/NEL, so a poisoned edge used to import as the clean
value in all four imports. Each poisoned row below is refused
naming Line 2, the column and the U+ code, and imports 0 rows; a
poisoned header imports 0; a mixed roster imports exactly the 1
clean Arabic row; a clean Arabic row with a tab imports whole.
"""

import unittest
from datetime import date

from siteward.importing import (
    parse_hours,
    parse_permits,
    parse_roster,
    parse_training,
)

ROSTER = "employee_id,full_name,job_title,site,hire_date,employment_type\n"
HOURS = "employee_id,site,period_start,period_end,hours_worked\n"
TRAINING = (
    "record_id,worker_id,topic,standard,training_date,"
    "trainer_or_evaluator,expiry_kind,expiry_or_review_date,"
    "trigger_event,trigger_date,evidence\n"
)
PERMITS = (
    "permit_id,type,site,location,company_id,issued_by,starts_at,"
    "ends_at,state,workers,controls,closed_at,close_note\n"
)


def roster(text):
    return parse_roster(
        text,
        site_names=["Riverside2405"],
        slash_format="DMY",
        today=date(2028, 6, 15),
    )


class ImportTrailingControlCharsTests(unittest.TestCase):
    def test_poisoned_rows_refused_by_line_zero_rows(self):
        cases = [
            (
                roster(
                    ROSTER + "E2405A,Nadia2405\x0b,Carpenter,Riverside2405,"
                    "2028-01-10,employee\n"
                ),
                "full_name",
                "U+000B",
            ),
            (
                parse_hours(
                    HOURS + "E2405A,Riverside2405\x0c,2028-05-01,2028-05-31,160\n",
                    site_names=["Riverside2405"],
                    employee_ids=["E2405A"],
                    existing_keys=[],
                    slash_format="DMY",
                    grain="worker",
                    today=date(2028, 6, 15),
                ),
                "site",
                "U+000C",
            ),
            (
                parse_training(
                    TRAINING + "TR2405,W2405,\x85Fall2405,1926.503,2028-01-10,"
                    "T2405,osha_calendar,2033-01-10,,,cert2405\n",
                    worker_ids=["W2405"],
                    existing_ids=[],
                    slash_format="DMY",
                    today=date(2028, 6, 15),
                ),
                "topic",
                "U+0085",
            ),
            (
                parse_permits(
                    PERMITS + "P2405A,electrical,Riverside2405,Deck2405\x0b,"
                    "OWN,Mina2405,2028-05-03T08:00,2028-05-03T16:00,"
                    "open,W2405,lock applied,,\n",
                    existing_ids=[],
                    crane_expiry={},
                    site_names=["Riverside2405"],
                    company_refs={"OWN": "OWN"},
                    worker_ids=["W2405"],
                    today=date(2028, 4, 15),
                ),
                "location",
                "U+000B",
            ),
        ]
        for (rows, errors, _d), field, code in cases:
            with self.subTest(field=field):
                self.assertEqual(rows, [])
                self.assertTrue(
                    any("Line 2" in e and field in e and code in e for e in errors),
                    errors,
                )

    def test_poisoned_header_imports_nothing(self):
        rows, errors, _d = roster(
            "employee_id\x0c,full_name,job_title,site,hire_date,"
            "employment_type\n"
            "E2405A,Nadia2405,Carpenter,Riverside2405,2028-01-10,"
            "employee\n"
        )
        self.assertEqual(rows, [])
        self.assertTrue(any("Line 1" in e and "U+000C" in e for e in errors), errors)

    def test_mixed_and_clean_rows_import_whole(self):
        rows, errors, _d = roster(
            ROSTER + "E2405A,Nadia2405\x0b,Carpenter,Riverside2405,"
            "2028-01-10,employee\n" + "E2405B,نادية2405,نجار\tأول,Riverside2405,"
            "2028-01-10,employee\n"
        )
        self.assertEqual(len(rows), 1, errors)
        self.assertEqual(rows[0]["employee_id"], "E2405B")
        self.assertTrue(any("Line 2" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
