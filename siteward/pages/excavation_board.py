"""Excavation daily-inspection board: today's state per trench.

29 CFR 1926.651(k)(1) requires daily inspections of excavations,
adjacent areas and protective systems by a competent person
before work begins and as needed throughout the shift;
1926.651(k)(2) requires exposed employees be removed where the
competent person finds evidence of a possible cave-in,
protective-system failure, hazardous atmosphere or other
hazardous condition, until precautions have been taken. This
board is a view over the same excavation records as the
Excavations page — one record per excavation, never a second
register counting the same trench twice — grouping every live
excavation into one state for today: do-not-enter (latest
standing inspection found a hazard), awaiting today's inspection,
or cleared today. Recording an inspection here writes the same
inspection record as the detail screen, through the same
validation. Depth and protective system stay as entered
(1926.652(a)(1)); nothing is preselected
(https://www.ecfr.gov/current/title-29/section-1926.651).
"""

import csv
import io
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import cast

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .excavations import SYSTEM_LABELS
from .excavations_actions import last_inspection
from .person_board_common import excavation_inspection_fields

BOARD_CATEGORIES = (
    "do-not-enter",
    "awaiting today's inspection",
    "cleared today",
    "not yet opened",
    "withdrawn",
)


def board_category(excavation: Row, last: Row | None, today: str) -> str:
    """One state per excavation for today, from its latest
    standing inspection. A hazard finding is do-not-enter until
    a later safe inspection, and is never also counted as
    awaiting."""
    if excavation["withdrawn"]:
        return "withdrawn"
    if str(excavation["opened_date"]) > today:
        return "not yet opened"
    if last is not None and last["result"] == "hazard_found":
        return "do-not-enter"
    if last is not None and last["inspected_date"] == today:
        return "cleared today"
    return "awaiting today's inspection"


def board_days(
    excavation: Row, last: Row | None, category: str, today: date
) -> int | None:
    """Days the board reports for a row: hazard age for
    do-not-enter, days waited for awaiting (since the last
    inspection, or since opening if never inspected)."""
    if category == "do-not-enter" and last is not None:
        return (today - date.fromisoformat(str(last["inspected_date"]))).days
    if category == "awaiting today's inspection":
        since = (
            str(last["inspected_date"])
            if last is not None
            else str(excavation["opened_date"])
        )
        return (today - date.fromisoformat(since)).days
    return None


class ExcavationBoardMixin(PageMixin):
    # ExcavationsMixin provides these earlier in the MRO.
    def _excavation(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _excavation_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _inspections_by_excavation(self, conn: Connection) -> dict[int, list[Row]]:
        raise NotImplementedError

    def _excavation_inspect(
        self,
        conn: Connection,
        excavation: Row,
        f: Fields,
        back: str = "",
    ) -> Response:
        raise NotImplementedError

    def _excavation_board_rows(
        self, conn: Connection
    ) -> list[tuple[Row, Row | None, str, int | None]]:
        today = self.today_fn()
        today_iso = today.isoformat()
        inspections = self._inspections_by_excavation(conn)
        rows: list[tuple[Row, Row | None, str, int | None]] = []
        for excavation in self._excavation_rows(conn):
            last = last_inspection(inspections.get(int(excavation["id"]), []))
            category = board_category(excavation, last, today_iso)
            rows.append(
                (
                    excavation,
                    last,
                    category,
                    board_days(excavation, last, category, today),
                )
            )
        rows.sort(
            key=lambda row: (
                BOARD_CATEGORIES.index(row[2]),
                str(row[0]["excavation_id"]).lower(),
            )
        )
        return rows

    @staticmethod
    def _excavation_board_counts(
        rows: list[tuple[Row, Row | None, str, int | None]],
    ) -> dict[str, int]:
        counts = {category: 0 for category in BOARD_CATEGORIES}
        for _excavation, _last, category, _days in rows:
            counts[category] += 1
        return counts

    def excavation_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        rows = self._excavation_board_rows(conn)
        counts = self._excavation_board_counts(rows)
        awaiting = counts["awaiting today's inspection"]
        live_opened = counts["do-not-enter"] + awaiting + counts["cleared today"]
        if live_opened:
            cleared_pct = (
                Decimal(counts["cleared today"]) * 100 / live_opened
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            share = f"{cleared_pct}%"
        else:
            share = "undefined"
        body = (
            "<h1>Excavation inspection board</h1>"
            "<p>Today's state of every excavation, do-not-enter "
            "first. 29 CFR 1926.651(k)(1) requires a daily "
            "inspection by a competent person before work begins; "
            "a hazard finding flags the excavation do-not-enter "
            "until a later safe inspection (1926.651(k)(2)). "
            "Record today's inspection here or on the excavation "
            "page — both write the same record.</p>"
            f"<div class='card'>Live opened excavations: {live_opened} · "
            f"cleared today: {counts['cleared today']} · "
            f"awaiting today's inspection: {awaiting} · "
            f"do-not-enter: {counts['do-not-enter']} · "
            f"not yet opened: {counts['not yet opened']} · "
            f"withdrawn: {counts['withdrawn']} · "
            f"cleared share: {share} (as of {today})</div>"
            "<p><a href='/excavation-board.csv'>Export board CSV</a> · "
            "<a href='/excavation-inspections.csv'>"
            "Export inspection history CSV</a> · "
            "<a href='/excavations'>Excavations</a></p>"
            "<table><tr><th>Excavation</th><th>Site</th>"
            "<th>Location</th><th>Depth</th>"
            "<th>Protective system</th><th>State today</th>"
            "<th>Last inspection</th><th>Note</th></tr>"
        )
        for excavation, last, category, days in rows:
            last_text = (
                f"{esc(last['inspected_date'])} by "
                f"{esc(last['competent_person'])} — {esc(last['result'])}"
                if last is not None
                else "never inspected"
            )
            if category == "do-not-enter" and last is not None:
                note = f"hazard age {days} days — {esc(last['findings'])}" + (
                    f" (precautions: {esc(last['precautions'])})"
                    if last["precautions"]
                    else ""
                )
            elif category == "awaiting today's inspection":
                note = (
                    f"never inspected, waited {days} days"
                    if last is None
                    else f"waited {days} days"
                )
            elif category == "not yet opened":
                note = f"opens {esc(excavation['opened_date'])}"
            elif category == "withdrawn":
                note = esc(excavation["withdraw_reason"])
            else:
                note = "safe to enter today"
            body += (
                f"<tr><td><a href='/excavations/{excavation['id']}'>"
                f"{esc(excavation['excavation_id'])}</a></td>"
                f"<td>{esc(excavation['site_name'])}</td>"
                f"<td>{esc(excavation['location'])}</td>"
                f"<td>{esc(excavation['depth_feet'])} ft</td>"
                f"<td>{esc(SYSTEM_LABELS[str(excavation['protective_system'])])}"
                f" {esc(excavation['system_detail'])}</td>"
                f"<td>{category}</td><td>{last_text}</td>"
                f"<td>{note}</td></tr>"
            )
        body += "</table>"
        for excavation, _last, category, _days in rows:
            if category not in ("do-not-enter", "awaiting today's inspection"):
                continue
            body += (
                f"<form method='post' class='card' "
                f"action='/excavation-board/{excavation['id']}/inspect'>"
                f"<h2>Record inspection — "
                f"{esc(excavation['excavation_id'])} ({category})</h2>"
                + excavation_inspection_fields()
            )
        return self.html("Excavation inspection board", body)

    def excavation_board_inspect(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        excavation = self._excavation(conn, pk)
        if excavation is None:
            return self.html("Excavation", "<h1>Not found</h1>", "404 Not Found")
        if excavation["withdrawn"]:
            return self.html(
                "Excavation inspection board",
                self.errors_block(
                    [
                        (
                            f"Excavation {excavation['excavation_id']} is "
                            "withdrawn; it cannot be inspected until it "
                            "is restored."
                        )
                    ]
                )
                + "<p><a href='/excavation-board'>"
                "Back to excavation board</a></p>",
            )
        return self._excavation_inspect(conn, excavation, f, back="/excavation-board")

    def excavation_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "excavation_id",
                "site",
                "location",
                "depth_feet",
                "protective_system",
                "system_detail",
                "opened_date",
                "state_today",
                "days",
                "last_inspected",
                "competent_person",
                "last_result",
                "findings",
            ]
        )
        for excavation, last, category, days in self._excavation_board_rows(conn):
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        excavation["excavation_id"],
                        excavation["site_name"],
                        excavation["location"],
                        excavation["depth_feet"],
                        excavation["protective_system"],
                        excavation["system_detail"],
                        excavation["opened_date"],
                        category,
                        "" if days is None else days,
                        last["inspected_date"] if last is not None else "",
                        last["competent_person"] if last is not None else "",
                        last["result"] if last is not None else "",
                        last["findings"] if last is not None else "",
                    )
                ]
            )
        return self.download("excavation-board.csv", out.getvalue())

    def excavation_inspections_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "excavation_id",
                "site",
                "location",
                "inspected_date",
                "competent_person",
                "result",
                "findings",
                "precautions",
                "state",
                "withdraw_reason",
                "notes",
            ]
        )
        for row in conn.execute(
            "SELECT i.*, e.excavation_id, e.location, "
            "s.name AS site_name FROM excavation_inspections i "
            "JOIN excavations e ON e.id=i.excavation_pk "
            "JOIN sites s ON s.id=e.site_id "
            "ORDER BY i.inspected_date, i.id"
        ):
            inspection = cast(Row, row)
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        inspection["excavation_id"],
                        inspection["site_name"],
                        inspection["location"],
                        inspection["inspected_date"],
                        inspection["competent_person"],
                        inspection["result"],
                        inspection["findings"],
                        inspection["precautions"],
                        "withdrawn" if inspection["withdrawn"] else "standing",
                        inspection["withdraw_reason"],
                        inspection["notes"],
                    )
                ]
            )
        return self.download("excavation-inspections.csv", out.getvalue())
