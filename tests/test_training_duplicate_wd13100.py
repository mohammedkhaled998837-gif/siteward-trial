"""Workday wd13100: identical live training record under a new id.

Hand calc before running: today is pinned 2027-04-15 by tests base.
TR13100A for W01, topic Crane13100, standard 1926.1427, trained
2027-01-04 by Dana13100, osha_calendar expiry 2032-01-04, evidence
cert13100: 1 imported, current 1 as of 2027-01-11. The identical
record resubmitted as TR13100B is refused naming TR13100A, 0
imported, records stay 1 and current stays 1. A same-day second
session with a different trainer (Omar13100) is a different record:
accepted, current 2. After TR13100A is withdrawn with a reason, the
identical content as TR13100C is accepted again (withdrawn does not
block), current back to 2 (Omar13100 session + TR13100C).
"""

from tests.test_training_permits import TrainingPermitsBase


def row(rid, trainer="Dana13100"):
    return (
        f"{rid},W01,Crane13100,1926.1427,2027-01-04,{trainer},"
        "osha_calendar,2032-01-04,,,cert13100\n"
    )


class TrainingDuplicateWd13100Tests(TrainingPermitsBase):
    def current(self):
        _s, _h, body = self.c.request("GET", "/training?asof=2027-01-11")
        return body

    def test_identical_live_training_under_new_id_refused(self):
        _s, _h, body = self.upload_training(row("TR13100A"))
        self.assertIn("1 imported", body)
        self.assertIn("current: 1", self.current())

        _s, _h, body = self.upload_training(row("TR13100B"))
        self.assertIn("0 imported", body)
        self.assertIn("TR13100A", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records"), [(1,)])
        self.assertIn("current: 1", self.current())

        _s, _h, body = self.upload_training(row("TR13100D", trainer="Omar13100"))
        self.assertIn("1 imported", body)
        self.assertIn("current: 2", self.current())

        rid = self.sql("SELECT id FROM training_records WHERE record_id='TR13100A'")[0][
            0
        ]
        self.c.post(
            f"/training/{rid}/withdraw",
            {"reason": "entered twice13100"},
        )
        _s, _h, body = self.upload_training(row("TR13100C"))
        self.assertIn("1 imported", body)
        self.assertIn("current: 2", self.current())
