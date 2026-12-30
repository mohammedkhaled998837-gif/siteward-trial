"""Manager board: safety-manager tenures at an entered date.

A view over the manager_tenure register, not a second
register. Who the safety manager is is the company's process
— Part 1904 does not govern it — but issued reports keep the
name that issued them and exactly one tenure is current, so
the board reads the same tenures the Settings history and
handover form record, at a date the manager enters; nothing
is assumed or preselected. A tenure that starts after the
entered date had not started then and is counted apart, with
the next handover named; a tenure ended on or before it is
completed with its length and handover reason; the tenure
covering it was in post then, with its days in post counted
to that date. Coverage is the share of the span from the
first start to the entered date that some tenure covers
(Decimal, undefined before the first start), and any gap or
overlap days between consecutive tenures are named, never
smoothed over. No tenure length or handover cadence is
assumed. Recording a handover in Settings moves the board.
"""

import csv
import io
import itertools
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share_undefined_nonpositive as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell


def _state(tenure: Row, asof: date) -> str:
    stamp = asof.isoformat()
    if str(tenure["effective_from"]) > stamp:
        return "not yet started"
    if tenure["effective_to"] and str(tenure["effective_to"]) <= stamp:
        return "completed"
    return "in post"


def _days(tenure: Row, asof: date) -> int:
    start = date.fromisoformat(str(tenure["effective_from"]))
    state = _state(tenure, asof)
    if state == "not yet started":
        return 0
    if state == "completed":
        end = date.fromisoformat(str(tenure["effective_to"]))
    else:
        end = asof
    return max((end - start).days, 0)


class ManagerBoardMixin(BoardCommonMixin):
    def _manager_board_rows(self, conn: Connection) -> list[Row]:
        # A cleared first entry leaves a blank tenure row until
        # the next manager is recorded into it; a blank row is
        # no manager, as on the Settings history, and its empty
        # effective_from is not a date the board can read.
        return conn.execute(
            "SELECT * FROM manager_tenure WHERE name<>'' ORDER BY effective_from, id"
        ).fetchall()

    def _manager_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Manager board",
            href="/manager-board",
        )

    def manager_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._manager_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        tenures = self._manager_board_rows(conn)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Manager board</h1>"
            "<p>Every safety-manager tenure from the "
            "<a href='/settings'>Settings history</a> at the date "
            "you enter: who was in post then and for how many "
            "days, the completed tenures with their lengths and "
            "handover reasons, and how much of the span since the "
            "first manager started some tenure covers. Record a "
            "handover in Settings and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who was in "
                "post then; no date is assumed.</p>"
                f"<div class='card'><b>tenures: {len(tenures)}</b>"
                " · coverage: undefined</div>"
                + form
                + self._manager_board_table(tenures, None)
            )
            return self.html("Manager board", body)
        states = {int(t["id"]): _state(t, asof) for t in tenures}
        started = [t for t in tenures if states[int(t["id"])] != "not yet started"]
        completed = [t for t in tenures if states[int(t["id"])] == "completed"]
        in_post = [t for t in tenures if states[int(t["id"])] == "in post"]
        upcoming = [t for t in tenures if states[int(t["id"])] == "not yet started"]
        longest = max(completed, key=lambda t: _days(t, asof), default=None)
        gap_days = 0
        overlap_days = 0
        for prev, nxt in itertools.pairwise(tenures):
            if states[int(nxt["id"])] == "not yet started" or not prev["effective_to"]:
                continue
            diff = (
                date.fromisoformat(str(nxt["effective_from"]))
                - date.fromisoformat(str(prev["effective_to"]))
            ).days
            gap_days += max(diff, 0)
            overlap_days += max(-diff, 0)
        coverage = "undefined"
        if started:
            first = date.fromisoformat(str(started[0]["effective_from"]))
            span = (asof - first).days
            covered = 0
            cursor = first
            for tenure in started:
                start = date.fromisoformat(str(tenure["effective_from"]))
                end = (
                    date.fromisoformat(str(tenure["effective_to"]))
                    if tenure["effective_to"]
                    else asof
                )
                end = min(end, asof)
                if end > cursor:
                    covered += (end - max(start, cursor)).days
                    cursor = end
            coverage = _share(covered, span)
        named = ""
        if in_post:
            current = in_post[-1]
            named += (
                f" · in post: {esc(current['name'])}"
                f" · days in post: {_days(current, asof)}"
            )
        else:
            named += " · in post: none"
        if longest is not None:
            named += (
                f" · longest completed: {esc(longest['name'])}"
                f" ({_days(longest, asof)} days)"
            )
        if upcoming:
            nxt = upcoming[0]
            named += (
                f" · next handover: {esc(nxt['name'])} ({esc(nxt['effective_from'])})"
            )
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>tenures: {len(tenures)}</b>"
            f" · started by then: {len(started)}"
            f" · handovers by then: {max(len(started) - 1, 0)}"
            f"{named}"
            f" · completed: {len(completed)}"
            f" · coverage: {coverage}"
            f" · gap days: {gap_days}"
            f" · overlap days: {overlap_days}"
            f" · starting after: {len(upcoming)}</div>"
            + form
            + f"<p><a href='/manager-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._manager_board_table(tenures, asof)
        )
        return self.html("Manager board", body)

    def _manager_board_table(self, tenures: list[Row], asof: date | None) -> str:
        rows = ""
        for tenure in tenures:
            if asof is None:
                state = "recorded"
                length = ""
            else:
                state = _state(tenure, asof)
                length = (
                    f"{_days(tenure, asof)} days" if state != "not yet started" else ""
                )
            until = (
                f"to {esc(tenure['effective_to'])}"
                if tenure["effective_to"]
                else "current"
            )
            reason = f" — {esc(tenure['reason'])}" if tenure["reason"] else ""
            rows += (
                f"<tr><td>{esc(tenure['name'])}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>from {esc(tenure['effective_from'])} {until}{reason}</td>"
                f"<td>{length}</td></tr>"
            )
        return (
            "<table><tr><th>Manager</th><th>State</th>"
            "<th>Tenure</th><th>Length</th></tr>" + rows + "</table>"
        )

    def manager_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._manager_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        tenures = self._manager_board_rows(conn)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "manager",
                "state",
                "effective_from",
                "effective_to",
                "days",
                "reason",
            ]
        )
        for tenure in tenures:
            values: list[object] = [
                asof.isoformat(),
                tenure["name"],
                _state(tenure, asof),
                tenure["effective_from"],
                tenure["effective_to"],
                _days(tenure, asof),
                tenure["reason"],
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("manager-board.csv", out.getvalue())
