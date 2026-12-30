"""Orientation board: who still owes an acknowledgement, per crew.

A view over the subcontractor orientation sessions and their
rosters, not a second register. 29 CFR 1926.21(b)(2) requires
the employer to instruct each employee in the recognition and
avoidance of unsafe conditions and in the regulations
applicable to the work environment
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21).
That text names no orientation roster, no acknowledgement form
and no pending deadline, so the board is read at a date the
manager enters and the optional waiting-over window in days is
likewise entered by the manager; no deadline is assumed or
preselected. An acknowledgement dated after the as-of date had
not happened at that date, so that person is pending then.
"""

import csv
import io
from datetime import date
from typing import cast
from urllib.parse import quote

from .board_common import window_board_inputs
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .sub_orientation import ack_percent

GROUPS = (
    "pending acknowledgement",
    "acknowledged",
    "session not yet held",
    "withdrawn",
)


def board_state(record: Row, asof: date) -> str:
    if record["withdrawn"] or record["session_withdrawn"]:
        return "withdrawn"
    if date.fromisoformat(record["session_date"]) > asof:
        return "session not yet held"
    if (
        record["acknowledgement"] == "acknowledged"
        and record["ack_date"]
        and date.fromisoformat(record["ack_date"]) <= asof
    ):
        return "acknowledged"
    return "pending acknowledgement"


def days_waiting(record: Row, asof: date) -> int:
    # Only a pending attendee is waiting; every other state
    # exports 0, so the CSV column never sums an acknowledged,
    # not-yet-held or withdrawn attendee as waiting.
    if board_state(record, asof) != "pending acknowledgement":
        return 0
    return (asof - date.fromisoformat(record["session_date"])).days


def board_note(record: Row, asof: date) -> str:
    state = board_state(record, asof)
    if state == "pending acknowledgement":
        note = f"waiting {days_waiting(record, asof)} days"
        if record["acknowledgement"] == "acknowledged":
            note += "; acknowledgement dated after the as-of date"
        else:
            note += "; chase the acknowledgement"
        return note
    return state


class OrientationBoardMixin(PageMixin):
    def _orientation_board_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT a.*, s.session_id AS session_code, "
                "s.company_name, s.session_date, s.presenter, "
                "s.withdrawn AS session_withdrawn, "
                "st.name AS site_name "
                "FROM sub_orientation_attendees a "
                "JOIN sub_orientation_sessions s ON s.id=a.session_id "
                "JOIN sites st ON st.id=s.site_id ORDER BY a.id"
            ).fetchall(),
        )

    def _orientation_sessions(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT s.*, st.name AS site_name, "
                "(SELECT COUNT(*) FROM sub_orientation_attendees a "
                "WHERE a.session_id=s.id AND a.withdrawn=0) "
                "AS live_attendees "
                "FROM sub_orientation_sessions s "
                "JOIN sites st ON st.id=s.site_id ORDER BY s.id"
            ).fetchall(),
        )

    def _orientation_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, int | None, Response | None]:
        return window_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/orientation-board",
            title="Orientation board",
            field="over",
            minimum=0,
            descriptor="waiting-over",
        )

    def orientation_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, over, bad = self._orientation_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        rows = self._orientation_board_rows(conn)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<label>Waiting over days (you choose)</label>"
            f"<input name='over' value='{esc(q.get('over', ''))}'>"
            "<button>Read board</button></form>"
        )
        if asof is None:
            pending = [
                r
                for r in rows
                if not r["withdrawn"]
                and not r["session_withdrawn"]
                and r["acknowledgement"] != "acknowledged"
            ]
            body = (
                "<h1>Orientation board</h1>"
                "<p>Who still owes an acknowledgement across "
                "every subcontractor crew, from the "
                "<a href='/subcontractor-orientation'>"
                "subcontractor orientation records</a>. "
                f"<b>pending acknowledgement: {len(pending)}</b>. "
                "Enter the as-of date to read the board then, "
                "with days waiting since each session; no "
                "acknowledgement deadline is assumed.</p>"
                + form
                + self._orientation_board_table(pending, None)
            )
            return self.html("Orientation board", body)
        counts = {name: 0 for name in GROUPS}
        grouped: dict[str, list[Row]] = {name: [] for name in GROUPS}
        crews: dict[tuple[str, str], dict[str, int]] = {}
        chase: list[Row] = []
        for r in rows:
            state = board_state(r, asof)
            counts[state] += 1
            grouped[state].append(r)
            if state in ("pending acknowledgement", "acknowledged"):
                crew = crews.setdefault(
                    (r["site_name"], r["company_name"]),
                    {"live": 0, "pending": 0, "acknowledged": 0},
                )
                crew["live"] += 1
                if state == "pending acknowledgement":
                    crew["pending"] += 1
                else:
                    crew["acknowledged"] += 1
            if (
                over is not None
                and state == "pending acknowledgement"
                and days_waiting(r, asof) > over
            ):
                chase.append(r)
        grouped["pending acknowledgement"].sort(key=lambda r: -days_waiting(r, asof))
        chase.sort(key=lambda r: -days_waiting(r, asof))
        sessions = self._orientation_sessions(conn)
        held = [
            s
            for s in sessions
            if not s["withdrawn"] and date.fromisoformat(s["session_date"]) <= asof
        ]
        empty = [s for s in held if not s["live_attendees"]]
        live = counts["pending acknowledgement"] + counts["acknowledged"]
        crew_rows = "".join(
            f"<tr><td>{esc(site)}</td><td>{esc(company)}</td>"
            f"<td>{c['live']}</td><td>{c['pending']}</td>"
            f"<td>{c['acknowledged']}</td>"
            f"<td>{ack_percent(c['acknowledged'], c['live'])}</td></tr>"
            for (site, company), c in sorted(crews.items())
        )
        empty_line = ""
        if empty:
            named = ", ".join(
                f"{s['session_id']} ({s['company_name']}, "
                f"{s['site_name']}, {s['session_date']})"
                for s in empty
            )
            empty_line = (
                "<p>Held sessions with an empty roster: "
                f"{esc(named)} — add the roster on the session "
                "screen or withdraw the session.</p>"
            )
        csv_href = f"/orientation-board.csv?asof={quote(asof.isoformat())}"
        if over is not None:
            csv_href += f"&over={over}"
        body = (
            "<h1>Orientation board</h1>"
            f"<p>As of {asof.isoformat()}, from the "
            "<a href='/subcontractor-orientation'>subcontractor "
            "orientation records</a>: pending acknowledgement "
            "first with days waiting since the session, then "
            "acknowledged, sessions not yet held, and withdrawn. "
            "Record a late acknowledgement on the session screen "
            "and the board moves.</p>"
            f"<div class='card'><b>live attendees: {live}</b>"
            f" · pending acknowledgement: "
            f"{counts['pending acknowledgement']}"
            f" · acknowledged: {counts['acknowledged']}"
            f" · acknowledged share: "
            f"{ack_percent(counts['acknowledged'], live)}"
            f" · session not yet held: "
            f"{counts['session not yet held']}"
            f" · withdrawn: {counts['withdrawn']}"
            f" · sessions held: {len(held)}"
            f" · empty roster: {len(empty)}</div>"
            + empty_line
            + form
            + "<h2>Per site and company</h2>"
            "<table><tr><th>Site</th><th>Company</th>"
            "<th>Live attendees</th><th>Pending</th>"
            "<th>Acknowledged</th><th>Acknowledged share</th></tr>"
            + (crew_rows or "<tr><td>none</td></tr>")
            + "</table>"
            f"<p><a href='{csv_href}'>Download board CSV</a></p>"
        )
        if over is not None:
            body += (
                f"<h2>waiting over {over} days: {len(chase)}</h2>"
                + self._orientation_board_table(chase, asof)
            )
        for name in GROUPS:
            body += f"<h2>{name} ({counts[name]})</h2>" + (
                self._orientation_board_table(grouped[name], asof)
            )
        return self.html("Orientation board", body)

    def _orientation_board_table(self, rows: list[Row], asof: date | None) -> str:
        out = (
            "<table><tr><th>Attendee</th><th>Person</th>"
            "<th>Trade</th><th>Company</th><th>Site</th>"
            "<th>Session</th><th>Session date</th>"
            "<th>Acknowledged on</th><th></th></tr>"
        )
        for r in rows:
            note = board_note(r, asof) if asof is not None else "pending"
            out += (
                f"<tr><td>{esc(r['attendee_id'])}</td>"
                f"<td>{esc(r['person_name'])}</td>"
                f"<td>{esc(r['trade'])}</td>"
                f"<td>{esc(r['company_name'])}</td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td><a href='/subcontractor-orientation/"
                f"{r['session_id']}'>{esc(r['session_code'])}</a></td>"
                f"<td>{esc(r['session_date'])}</td>"
                f"<td>{esc(r['ack_date'])}</td>"
                f"<td>{esc(note)}</td></tr>"
            )
        return out + ("" if rows else "<tr><td>none</td></tr>") + "</table>"

    def orientation_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, over, bad = self._orientation_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "attendee_id",
                "person_name",
                "trade",
                "company_name",
                "site",
                "session_id",
                "session_date",
                "presenter",
                "acknowledgement",
                "ack_date",
                "ack_method",
                "board_state",
                "days_waiting",
                "board_note",
                "asof",
                "over_days",
            ]
        )
        rows = self._orientation_board_rows(conn)
        rows.sort(
            key=lambda r: (
                GROUPS.index(board_state(r, asof)),
                -days_waiting(r, asof),
            )
        )
        for r in rows:
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["attendee_id"],
                        r["person_name"],
                        r["trade"],
                        r["company_name"],
                        r["site_name"],
                        r["session_code"],
                        r["session_date"],
                        r["presenter"],
                        r["acknowledgement"],
                        r["ack_date"],
                        r["ack_method"],
                        board_state(r, asof),
                        str(days_waiting(r, asof)),
                        board_note(r, asof),
                        asof.isoformat(),
                        "" if over is None else str(over),
                    )
                ]
            )
        return self.download("orientation-board.csv", out.getvalue())
