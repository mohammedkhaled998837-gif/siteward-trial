"""Overlapping lone shifts for one worker are refused.

Hand calculation first: Ann works alone 2027-01-06 08:00-12:00,
interval 60, due 09:00, 10:00, 11:00, 12:00. A second lone shift
11:00-15:00 overlaps 11:00-12:00 (60 minutes) with the first, so
it is refused naming the standing shift and its hours; live
shifts stay 1. An adjacent shift 12:00-16:00 touches at 12:00
only and stands: live shifts 2. Withdraw both, schedule
11:00-15:00 (live shifts 1), then restoring 08:00-12:00 over
the live 11:00-15:00 is refused and it stays withdrawn.
"""

from tests.test_lone_workers2923 import LoneWorkers2923Tests


class LoneOverlapWatchdog0850g7Tests(LoneWorkers2923Tests):
    def test_overlapping_lone_shift_refused_adjacent_stands(self) -> None:
        status, _h, body = self.schedule()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        first = self.sql("SELECT id FROM lone_worker_shifts")[0][0]
        status, _h, body = self.schedule(
            start_time="11:00", end_time="15:00", location="South gate0850"
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("overlaps", body)
        self.assertIn("08:00", body)
        self.assertIn("12:00", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lone_worker_shifts WHERE withdrawn=0"),
            [(1,)],
        )
        # Adjacent at 12:00 only: stands.
        status, _h, body = self.schedule(
            start_time="12:00", end_time="16:00", location="South gate0850"
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lone_worker_shifts WHERE withdrawn=0"),
            [(2,)],
        )
        adjacent = self.sql(
            "SELECT id FROM lone_worker_shifts WHERE start_time='12:00'"
        )[0][0]
        for shift in (first, adjacent):
            status, _h, body = self.c.post(
                f"/lone-workers/{shift}/withdraw", {"reason": "Rota changed0850"}
            )
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.schedule(
            start_time="11:00", end_time="15:00", location="South gate0850"
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM lone_worker_shifts WHERE withdrawn=0"),
            [(1,)],
        )
        # Restoring 08:00-12:00 over the live 11:00-15:00 is refused.
        status, _h, body = self.c.post(
            f"/lone-workers/{first}/restore", {"reason": "Rota back0850"}
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("overlaps", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM lone_worker_shifts WHERE id=?", (first,)),
            [(1,)],
        )
