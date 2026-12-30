"""Closing a site must not strand its field records either.

Hand expectation first (month closing): a site with a visitor
induction on 2027-02-03 and a scaffold erected 2027-02-05 cannot
be closed on 2027-01-31, because both records happened after the
closure date; the guard names both, as it already does for a
toolbox talk or drill. Closing on 2027-02-05 (the last record's
day) strands nothing. A withdrawn induction does not block.
"""

import unittest

from siteward import store


class SiteCloseStrandedFieldRecordsReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = store.connect(":memory:")
        self.conn.execute("INSERT INTO sites(id,name) VALUES(1,'North Yard')")
        self.conn.execute(
            "INSERT INTO visitor_inductions(induction_id,site_id,"
            "visitor_name,organisation,host_name,inductor,"
            "induction_date,topics,escort,acknowledgement,"
            "validity_days) VALUES('VI-1',1,'Guest','Acme','Host',"
            "'Inductor','2027-02-03','PPE','Escort','signed',30)"
        )
        self.conn.execute(
            "INSERT INTO scaffolds(tag_id,site_id,location,"
            "erected_date,competent_person,inspection_interval_days)"
            " VALUES('SC-1',1,'Bay 1','2027-02-05','Competent',7)"
        )
        self.conn.commit()

    def test_close_before_records_refused_by_name(self) -> None:
        stranded = store.site_records_outside(self.conn, 1, closed="2027-01-31")
        self.assertEqual(
            stranded,
            [
                ("visitor induction", "2027-02-03"),
                ("scaffold", "2027-02-05"),
            ],
        )
        self.assertEqual(
            store.site_records_outside(self.conn, 1, closed="2027-02-05"),
            [],
        )
        self.conn.execute("UPDATE visitor_inductions SET withdrawn=1 WHERE id=1")
        self.assertEqual(
            store.site_records_outside(self.conn, 1, closed="2027-02-04"),
            [("scaffold", "2027-02-05")],
        )


if __name__ == "__main__":
    unittest.main()
