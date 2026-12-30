import sqlite3
import unittest

from siteward.store_cases import next_case_number


class CaseNumberTest(unittest.TestCase):
    def test_number_never_reused_after_edit_to_not_recordable(self):
        conn = sqlite3.connect(":memory:")
        conn.execute(
            "CREATE TABLE incidents(site_id INTEGER, recordable INTEGER,"
            " case_number TEXT)"
        )
        # 2027-01 was recordable, then edited to not recordable; it keeps
        # its number, so the next recordable case must be 2027-03, not a
        # second 2027-02 (breaker4 B1: ids 2,3 both 2027-02).
        conn.executemany(
            "INSERT INTO incidents VALUES(1,?,?)", [(0, "2027-01"), (1, "2027-02")]
        )
        self.assertEqual(next_case_number(conn, 1, 2027), "2027-03")
        # Other site / other year unaffected.
        self.assertEqual(next_case_number(conn, 2, 2027), "2027-01")
        self.assertEqual(next_case_number(conn, 1, 2028), "2028-01")


if __name__ == "__main__":
    unittest.main()
