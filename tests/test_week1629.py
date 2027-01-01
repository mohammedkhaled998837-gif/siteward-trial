"""One case through a full week, across import/case/actions/report.

Hand calculation first (week 2027-01-04..2027-01-10):
- The first hours file says Mon-Fri 8h + Sat 4h = 44h. That is wrong:
  Friday was a partial 4h day. Reversing that batch and importing the
  corrected file gives Mon-Thu 8 + Fri 4 + Sat 4 = 40 hours.
- One recordable H case in the week; its days are changed from
  2 away / 1 restricted to 3 away / 2 restricted (K=3, L=2).
- TRIR = 1 * 200,000 / 40 = 5000.00. DART counts the same H case,
  so DART is also 5000.00.
- Three corrective actions: one closed (partial completion), one
  withdrawn, one left open: closed/withdrawn/open = 1/1/1.
- Equipment: harness H-1629 (before each use) passes 2027-01-05, is
  assigned to W1629 that day and returned; ladder L-1629 on the
  manager's 7-day period passes 2027-01-04, so next due is
  2027-01-11 and assigning it that day is refused as overdue.
- Ladder register in the same week: L-1629 alone is a ladder
  (H-1629 is not), due 2027-01-11, so on 2027-01-11 live 1,
  cleared 0, do not use 0, inspection due 1, share 0.00%.
- The week's job hazard analysis: 2 steps, reviewed and signed inside
  the week, revision 1, export header + 2 step rows.
- The week's safety committee meets 2027-01-07 on the manager's
  30-day cadence (next due 2027-02-06): 2 present, 1 absent, one
  decision due 2027-01-12 converted to an action (actions 4 + 1
  = 5, closed/withdrawn/open = 1/1/3), overdue decisions 0 on
  2027-01-11. It is not a recordable case; hours/rates do not move.
- One near miss converted to a corrective action and one hazard
  report left open in the same week: live reports 2 = near miss 1 +
  hazard 1 = open 1 + converted 1; actions 3 + 1 converted = 4
  (closed/withdrawn/open = 1/1/2). A near miss is not a recordable
  case, so hours/TRIR/DART do not move.
- One toolbox talk in the week with the week's only roster worker
  attending: present 1 of 1 (100.00%), missing 0.
The final report and its issued snapshot must carry those numbers,
not the 44-hour first file's (which would give 4545.45).
- Chemicals in the same week (1910.1200 list + SDS): register two
  substances, one with its SDS file attached, then remove the other
  with a reason: present 1, SDS on file 1, SDS missing 0.
- The week's emergency drill is held 2027-01-08 on the manager's
  90-day cadence (next due 2027-04-08): evacuation 95 seconds,
  expected 1, accounted 1, missing 0, one finding due 2027-01-15
  converted to an action, overdue findings 0 on 2027-01-11. It is
  not a recordable case; hours/rates do not move.
- One silica exposure sample in the week measured 62 against the
  manager-entered limit 50 (124.00% of limit, over), converted to
  one corrective action. Drill finding + exposure together:
  actions 5 + 1 + 1 = 7 (closed/withdrawn/open = 1/1/5). An
  exposure sample is not a recordable case, so hours/TRIR/DART
  do not move.
- One confined-space entry in the week on permit CS-1629:
  entrant W1629, attendant Nadia1629, oxygen 20.9 at_least the
  manager-entered 19.5, exit recorded: inside 0, closed 1.
  Not a recordable case; hours/rates/actions do not move.
- One contractor entry in the week (induction confirmed, host
  named, expected out 2027-01-08 16:00, signed out 15:30): on
  site 0 and overdue 0 checked as of 2027-01-08 17:00, departed
  1. Not a recordable case; hours/rates/actions do not move.
- One crane lift plan in the week: LP-1629 load 12 t, chart
  capacity 16 t at radius 15 m, threshold 75 as entered ->
  75.00% of chart, critical 1. Its pre-lift checklist has 2
  manager items, 1 done and 1 not applicable with a reason:
  pending 0, done of applicable 1/1 = 100.00%. Not a
  recordable case; hours/rates/actions do not move.
- One heat reading in the week: band at WBGT C 28 or above ->
  45 work / 15 rest as entered, reading WBGT 29 + adjustment 0
  = effective 29, so 45/15. Not a recordable case;
  hours/rates/actions do not move.
- Lone worker in the same week: W1629 alone 2027-01-07 18:00-20:00
  on the manager's 60-minute interval, due 19:00 and 20:00, one
  check-in at 18:50: as of 20:00 met 1, missed 1, not yet due 0.
- First-aid kit in the same week: FA-1629 placed 2027-01-04 on
  the manager's 7-day check interval, checked complete that day,
  so next due is 2027-01-11 (due today): live 1, overdue 0,
  incomplete 0, never checked 0. Not a recordable case;
  hours/actions do not move.
- Hot work in the same week: permit HW-1629 work ends
  2027-01-07 15:00, manager-entered fire watch 45 minutes, so
  watch until 15:45; checked as of 16:00 overdue 1 (15 minutes);
  a clear watch check at 15:20 (standing 1, clear 1, 20 minutes
  after work ended), signed off 15:50, then overdue 0 and
  completed 1. Actions
  stay 7; hours/rates do not move.
- Emergency card in the same week: assembly Gate A1629, numbers
  verified 2027-01-04 on the manager's 30-day review interval, so
  next review due is 2027-02-03 and overdue is 0 on 2027-01-11;
  2 live contacts. Not a recordable case; hours/actions do not
  move.
- Excavation in the same week: EX-1629, 6 ft, shoring entered
  by the manager, opened 2027-01-08, inspected 2027-01-11 by
  the competent person safe to enter: live 1, not inspected
  today 0, do-not-enter 0, never inspected 0. Not a recordable
  case; hours/actions do not move.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_week1629_part1 import Week1629Part1Stage
from tests.test_week1629_part2 import Week1629Part2Stage
from tests.test_week1629_part3 import Week1629Part3Stage
from tests.test_week1629_part4 import Week1629Part4Stage
from tests.test_week1629_part5 import Week1629Part5Stage
from tests.test_week1629_part6 import Week1629Part6Stage
from tests.test_week1629_part7 import Week1629Part7Stage


class Week1629Tests(
    Week1629Part1Stage,
    Week1629Part2Stage,
    Week1629Part3Stage,
    Week1629Part4Stage,
    Week1629Part5Stage,
    Week1629Part6Stage,
    Week1629Part7Stage,
    unittest.TestCase,
):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 11)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields=None, files=None):
        status, _h, body = self.c.post(path, fields or {}, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return body

    def test_one_case_full_week(self):
        incident_id = self.run_week1629_part1()
        self.run_week1629_part2(incident_id)
        self.run_week1629_part3(incident_id)
        self.run_week1629_part4(incident_id)
        self.run_week1629_part5(incident_id)
        self.run_week1629_part6()
        self.run_week1629_part7()


if __name__ == "__main__":
    unittest.main()
