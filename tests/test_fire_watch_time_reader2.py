"""A written fire-watch end that is not a time of day is refused.

Expected figures first: a hot-work permit on 2026-12-30 starting
08:00, ending 16:00, closed 17:00. "fire watch ends 16:30" is a
real time before the 17:00 close, so the row imports. "24:00"
and "12:60" are not times of day, so each is refused by name and
no row imports; neither may crash the import.
"""

import unittest

from siteward.importing_permits import parse_permits

HEADER = (
    "permit_id,type,site,location,company_id,issued_by,starts_at,"
    "ends_at,state,workers,controls,closed_at,close_note"
)


def parse(controls: str):
    row = (
        "P1,hot_work,North,Yard,Acme,Mona,2026-12-30T08:00,"
        f'2026-12-30T16:00,closed,W01,"{controls}",'
        "2026-12-30T17:00,done"
    )
    return parse_permits(
        HEADER + "\n" + row,
        existing_ids=[],
        crane_expiry={},
        site_names=["North"],
        company_refs={"Acme": "Acme"},
        worker_ids=["W01"],
    )


class FireWatchTimeTest(unittest.TestCase):
    def test_real_time_before_close_imports(self):
        rows, errors, _ = parse("fire watch ends 16:30")
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)

    def test_not_a_time_of_day_refused_by_name(self):
        for written in ("24:00", "12:60"):
            with self.subTest(written=written):
                rows, errors, _ = parse(f"fire watch ends {written}")
                self.assertEqual(rows, [])
                self.assertTrue(
                    any(written in e and "not a time of day" in e for e in errors),
                    errors,
                )


if __name__ == "__main__":
    unittest.main()
