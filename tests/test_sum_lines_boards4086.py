"""Sum of printed lines = printed total, slice B boards (sheet4086).

Hand numbers, one board per test:
1. Chemical: one place, 2 present (1 SDS missing), units L and kg
   -> 2 CSV unit rows; present column sums 2, sds_missing sums 1
   (counts on the first row per place only, blank after).
2. Committee / drill: 3 withdrawn, none live -> header withdrawn
   3 and the stub row prints 0 live / 3 withdrawn; CSV sums 3.
3. Inspection: 1 withdrawn round, 2 withdrawn observations ->
   header and the site row both print 1 and 2; CSV sums 1 and 2.
4. Lone, no as-of: 2 live shifts -> live 2, withdrawn 0.
5. Induction: 1 expires today -> header expires today 1, in date
   0, and the per-site row splits the same way.
6. Import, no as-of: 2 batches of one kind -> header batches 2
   and the kind row prints 2 batches.
7. Gate: 1 carried in and still on site, 1 in and out that day
   -> entries 1, departures 1, carried 1, present 2, still 1;
   the CSV reproduces each by its labelled direction rows, and
   in/out movement counts stay 1 and 1.
8. Confined: Ali in 2 open entries -> people inside 1 (counted
   once), open entries 2; CSV entrant_count over open rows sums 1.
9. Decision: 1 keep on the printed site by as-of, 1 amend on an
   orphan site (9999), 1 withdraw decided after -> header is the
   printed-row sum (decisions 1, keep 1, amend 0, withdraw 0),
   orphan and after named apart; CSV sums match the header.
   With no as-of the rows cover every date: decisions 2, keep 1,
   withdraw 1, orphan 1 apart.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SumLinesBoards4086Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.c.request("GET", "/sites")  # first request creates the schema
        self.sql("INSERT INTO sites (id, name) VALUES (1, 'North4086')")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple = ()) -> None:
        conn = sqlite3.connect(self.db)
        conn.execute(query, params)
        conn.commit()
        conn.close()

    def get_ok(self, path: str) -> str:
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return body

    def csv_rows(self, path: str) -> list[dict[str, str]]:
        return list(csv.DictReader(io.StringIO(self.get_ok(path))))

    def test_chemical_counts_on_first_unit_row_only(self) -> None:
        self.sql(
            "INSERT INTO chemicals (site_id, product_identifier, work_area,"
            " quantity, unit, sds_data) VALUES (1, 'Alpha4086', 'Store4086',"
            " '1', 'L', ?)",
            (b"pdf",),
        )
        self.sql(
            "INSERT INTO chemicals (site_id, product_identifier, work_area,"
            " quantity, unit) VALUES (1, 'Beta4086', 'Store4086', '2', 'kg')"
        )
        body = self.get_ok("/chemical-board")
        self.assertIn("Present: 2", body)
        self.assertIn("SDS missing: 1", body)
        note = "counts appear on the first CSV row per storage place only"
        self.assertIn(note, body)
        readme = Path("docs/chemicals-and-safety-data-sheets.md").read_text(
            encoding="utf-8"
        )
        self.assertEqual(readme.count(note), 1)
        rows = self.csv_rows("/chemical-board.csv")
        self.assertEqual(len(rows), 2, rows)
        self.assertEqual(sum(int(r["present"] or 0) for r in rows), 2)
        self.assertEqual(sum(int(r["sds_missing"] or 0) for r in rows), 1)
        self.assertEqual(rows[1]["present"], "")
        self.assertEqual(rows[1]["sds_missing"], "")

    def test_committee_stub_row_prints_withdrawn(self) -> None:
        for i in range(3):
            self.sql(
                "INSERT INTO committee_meetings (meeting_id, site_id,"
                " meeting_date, chair, cadence_days, withdrawn)"
                " VALUES (?, 1, '2027-03-01', 'Chair4086', 30, 1)",
                (f"CM4086-{i}",),
            )
        body = self.get_ok("/committee-board?asof=2027-03-10")
        self.assertIn("withdrawn: 3", body)
        self.assertIn("0 live · 3 withdrawn", body)
        rows = self.csv_rows("/committee-board.csv?asof=2027-03-10")
        self.assertEqual(sum(int(r["withdrawn_meetings"]) for r in rows), 3)

    def test_drill_stub_row_prints_withdrawn(self) -> None:
        for i in range(3):
            self.sql(
                "INSERT INTO emergency_drills (drill_id, site_id, drill_date,"
                " kind, conducted_by, scenario, assembly_point,"
                " evacuation_seconds, expected_headcount,"
                " accounted_headcount, cadence_days, withdrawn)"
                " VALUES (?, 1, '2027-03-01', 'fire', 'Lead4086', 'S4086',"
                " 'Yard4086', 60, 5, 5, 90, 1)",
                (f"DR4086-{i}",),
            )
        body = self.get_ok("/drill-board?asof=2027-03-10")
        self.assertIn("withdrawn: 3", body)
        self.assertIn("0 live · 3 withdrawn", body)
        rows = self.csv_rows("/drill-board.csv?asof=2027-03-10")
        self.assertEqual(sum(int(r["withdrawn_drills"]) for r in rows), 3)

    def test_inspection_row_prints_withdrawn_observations(self) -> None:
        self.sql(
            "INSERT INTO inspections (site_id, inspection_date, inspector,"
            " status, withdrawn) VALUES (1, '2027-03-01', 'Insp4086',"
            " 'done', 0)"
        )
        self.sql(
            "INSERT INTO inspections (site_id, inspection_date, inspector,"
            " status, withdrawn) VALUES (1, '2027-03-02', 'Insp4086',"
            " 'planned', 1)"
        )
        for i in range(2):
            self.sql(
                "INSERT INTO observations (site_id, observed_date,"
                " description, status, withdrawn)"
                " VALUES (1, '2027-03-03', ?, 'open', 1)",
                (f"Obs4086-{i}",),
            )
        body = self.get_ok("/inspection-board?asof=2027-03-10")
        self.assertIn("withdrawn rounds: 1", body)
        self.assertIn("withdrawn observations: 2", body)
        self.assertIn("1 withdrawn rounds · 2 withdrawn observations", body)
        rows = self.csv_rows("/inspection-board.csv?asof=2027-03-10")
        self.assertEqual(sum(int(r["withdrawn_rounds"]) for r in rows), 1)
        self.assertEqual(sum(int(r["withdrawn_observations"]) for r in rows), 2)

    def test_lone_no_asof_live_shifts_not_withdrawn(self) -> None:
        self.sql(
            "INSERT INTO workers (id, employee_id, full_name, site_id)"
            " VALUES (1, 'E4086', 'Worker4086', 1)"
        )
        for start in ("08:00", "13:00"):
            self.sql(
                "INSERT INTO lone_worker_shifts (worker_id, site_id,"
                " work_date, start_time, end_time, interval_minutes,"
                " contact_name, location, created_date)"
                " VALUES (1, 1, '2027-03-10', ?, '17:00', 60,"
                " 'Contact4086', 'Bay4086', '2027-03-09')",
                (start,),
            )
        body = self.get_ok("/lone-board")
        self.assertIn("live shifts: 2", body)
        self.assertIn("withdrawn: 0", body)

    def test_induction_per_site_splits_expires_today(self) -> None:
        self.sql(
            "INSERT INTO visitor_inductions (induction_id, site_id,"
            " visitor_name, organisation, host_name, inductor,"
            " induction_date, topics, escort, acknowledgement,"
            " validity_days) VALUES ('VI4086', 1, 'Visitor4086',"
            " 'Org4086', 'Host4086', 'Ind4086', '2027-03-01', 'Safety',"
            " 'escorted', 'acknowledged', 9)"
        )
        body = self.get_ok("/induction-board?asof=2027-03-10")
        self.assertIn("expires today: 1", body)
        self.assertIn("in date: 0", body)
        self.assertIn(
            "<td>North4086</td><td>1</td><td>0</td><td>0</td>"
            "<td>1</td><td>0</td><td>100.00%</td>",
            body,
        )

    def test_import_no_asof_row_prints_batch_count(self) -> None:
        for i in range(2):
            self.sql(
                "INSERT INTO applied_files (kind, filename, content_hash,"
                " applied_date, rows_imported)"
                " VALUES ('roster4086', ?, ?, '2027-03-01', 4)",
                (f"f{i}.csv", f"hash4086-{i}"),
            )
        body = self.get_ok("/import-board")
        self.assertIn("batches: 2", body)
        self.assertIn("<td>roster4086</td><td>2 batches", body)

    def test_gate_csv_carried_and_still_rows(self) -> None:
        self.sql(
            "INSERT INTO visitor_entries (entry_id, site_id, person_name,"
            " kind, company, host, purpose, entry_at, expected_departure,"
            " departed_at, induction_by) VALUES ('G4086-A', 1,"
            " 'Carried4086', 'visitor', 'Co4086', 'Host4086', 'Work',"
            " '2027-03-09 08:00', '2027-03-09 17:00', '', 'Ind4086')"
        )
        self.sql(
            "INSERT INTO visitor_entries (entry_id, site_id, person_name,"
            " kind, company, host, purpose, entry_at, expected_departure,"
            " departed_at, induction_by) VALUES ('G4086-B', 1,"
            " 'Day4086', 'visitor', 'Co4086', 'Host4086', 'Work',"
            " '2027-03-10 08:00', '2027-03-10 17:00',"
            " '2027-03-10 12:00', 'Ind4086')"
        )
        body = self.get_ok("/gate-board?asof=2027-03-10")
        for needle in (
            "entries: 1",
            "departures: 1",
            "carried in: 1",
            "present that day: 2",
            "still on site at end of day: 1",
        ):
            self.assertIn(needle, body)
        rows = self.csv_rows("/gate-board.csv?asof=2027-03-10")
        directions = [r["direction"] for r in rows]
        self.assertEqual(directions.count("in"), 1, rows)
        self.assertEqual(directions.count("out"), 1, rows)
        self.assertEqual(directions.count("carried in"), 1, rows)
        self.assertEqual(directions.count("still on site"), 1, rows)
        carried = [r for r in rows if r["direction"] == "carried in"]
        still = [r for r in rows if r["direction"] == "still on site"]
        self.assertEqual(carried[0]["entry_id"], "G4086-A")
        self.assertEqual(still[0]["entry_id"], "G4086-A")

    def test_confined_people_inside_counted_once(self) -> None:
        for i in range(2):
            self.sql(
                "INSERT INTO permits (id, permit_id, type, site, starts_at,"
                " ends_at) VALUES (?, ?, 'confined', 'North4086',"
                " '2027-03-10T08:00', '2027-03-12T16:00')",
                (i + 1, f"CP4086-{i}"),
            )
            self.sql(
                "INSERT INTO confined_entries (entry_id, permit_pk, space,"
                " entrants, attendant, entry_supervisor, entered_at,"
                " rescue) VALUES (?, ?, ?, 'Ali4086', 'Att4086',"
                " 'Sup4086', '2027-03-10 09:00', 'Team4086')",
                (f"CE4086-{i}", i + 1, f"Tank4086-{i}"),
            )
        body = self.get_ok("/confined-board?asof=2027-03-10")
        self.assertIn("People inside now: 1", body)
        self.assertIn("open entries: 2", body)
        rows = self.csv_rows("/confined-board.csv?asof=2027-03-10")
        open_rows = [r for r in rows if r["board_state"] == "inside now"]
        self.assertEqual(len(open_rows), 2, rows)
        self.assertEqual(sum(int(r["entrant_count"]) for r in open_rows), 1)

    def test_decision_header_is_printed_row_sum(self) -> None:
        for action_id, site_id, title in (
            (1, 1, "Keep4086"),
            (2, 9999, "Orphan4086"),
            (3, 1, "After4086"),
        ):
            self.sql(
                "INSERT INTO actions (id, title, site_id, owner, due_date,"
                " created_date) VALUES (?, ?, ?, 'Owner4086',"
                " '2027-04-01', '2027-03-01')",
                (action_id, title, site_id),
            )
        for action_id, choice, decided in (
            (1, "keep", "2027-03-01"),
            (2, "amend", "2027-03-02"),
            (3, "withdraw", "2027-03-20"),
        ):
            self.sql(
                "INSERT INTO spawned_action_decisions (inspection_id,"
                " action_id, choice, decided_date) VALUES (1, ?, ?, ?)",
                (action_id, choice, decided),
            )
        body = self.get_ok("/decision-board?asof=2027-03-10")
        self.assertIn("decisions: 1", body)
        self.assertIn("keep: 1", body)
        self.assertIn("amend: 0", body)
        self.assertIn("withdraw: 0", body)
        self.assertIn("orphan decisions decided by then: 1", body)
        self.assertIn("decided after: 1", body)
        self.assertNotIn("Orphan4086", body)
        rows = self.csv_rows("/decision-board.csv?asof=2027-03-10")
        self.assertEqual(sum(int(r["decisions"]) for r in rows), 1)
        self.assertEqual(sum(int(r["keep"]) for r in rows), 1)
        self.assertEqual(sum(int(r["amend"]) for r in rows), 0)
        self.assertEqual(sum(int(r["withdraw"]) for r in rows), 0)

        body = self.get_ok("/decision-board")
        self.assertIn("decisions: 2", body)
        self.assertIn("orphan decisions: 1", body)
        self.assertNotIn("Orphan4086", body)


if __name__ == "__main__":
    unittest.main()
