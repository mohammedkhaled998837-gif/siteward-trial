"""Lone worker board: who is out alone, and who is overdue.

A view over the lone-worker check-in register, not a second
register. The source is guidance, labelled as such: HSE
lone-working guidance says to monitor lone workers and keep in
touch, with pre-agreed intervals of regular contact and a reliable
system to confirm the worker has returned to base
(https://www.hse.gov.uk/lone-working/employer/training-supervision-monitoring.htm).
It is not a US federal rule and it sets no interval and no grace
period, so the board invents neither: the interval and contact are
the ones entered for each shift, and the board is read at a moment
the manager enters; no clock is assumed. Each live shift is in one
state at that moment -- ended, not returned first, then on shift
with a missed check-in, on shift, not yet started, returned safe --
and withdrawn shifts are counted apart and enter no count. The met
share is met over due slots in Decimal, undefined when no slot is
due yet. Scheduling, recording a check-in or a safe return, or
withdrawing or restoring a shift on the register screen moves the
board.
"""

import csv
import io
from datetime import datetime
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell
from .lone_workers import _fmt, _parse_moment

_ORDER = {
    "ended not returned": 0,
    "on shift, missed check-in": 1,
    "on shift": 2,
    "not yet started": 3,
    "returned safe": 4,
    "live": 5,
    "withdrawn": 6,
}


class _Shift:
    def __init__(self, row: Row) -> None:
        self.row = row
        # Without an as-of moment a live shift is still live; only
        # a withdrawn shift reads withdrawn.
        self.state = "withdrawn" if row["withdrawn"] else "live"
        self.met = 0
        self.missed = 0
        self.pending = 0
        self.next_due = ""
        self.last_missed = ""


class LoneBoardMixin(BoardCommonMixin):
    # LoneWorkersMixin provides the slot rule earlier in the MRO:
    # one rule for the register, the board and the CSV.
    def _slots(
        self, conn: Connection, shift: Row, as_of: datetime
    ) -> list[tuple[datetime, str, str]]:
        raise NotImplementedError

    def _lone_board_shifts(
        self, conn: Connection, as_of: datetime | None
    ) -> list[_Shift]:
        rows = conn.execute(
            "SELECT l.*, w.full_name, w.employee_id, s.name AS site_name "
            "FROM lone_worker_shifts l "
            "JOIN workers w ON w.id=l.worker_id "
            "JOIN sites s ON s.id=l.site_id "
            "ORDER BY l.work_date, l.start_time, l.id"
        ).fetchall()
        shifts: list[_Shift] = []
        for row in rows:
            shift = _Shift(row)
            if as_of is not None and not row["withdrawn"]:
                start = _parse_moment(f"{row['work_date']}T{row['start_time']}")
                end = _parse_moment(f"{row['work_date']}T{row['end_time']}")
                assert start is not None and end is not None
                for due, status, _met_by in self._slots(conn, row, as_of):
                    if status == "met":
                        shift.met += 1
                    elif status == "missed":
                        shift.missed += 1
                        shift.last_missed = _fmt(due)
                    else:
                        shift.pending += 1
                        if not shift.next_due:
                            shift.next_due = _fmt(due)
                returned = (
                    _parse_moment(row["returned_at"]) if row["returned_at"] else None
                )
                if returned is not None and returned <= as_of:
                    shift.state = "returned safe"
                elif as_of < start:
                    shift.state = "not yet started"
                elif as_of >= end:
                    shift.state = "ended not returned"
                elif shift.missed:
                    shift.state = "on shift, missed check-in"
                else:
                    shift.state = "on shift"
            shifts.append(shift)
        shifts.sort(
            key=lambda s: (
                _ORDER[s.state],
                str(s.row["work_date"]),
                str(s.row["start_time"]),
                int(s.row["id"]),
            )
        )
        return shifts

    def _lone_board_as_of(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[datetime | None, Response | None]:
        return self._entered_board_value(
            q,
            csv_export=csv_export,
            title="Lone worker board",
            href="/lone-board",
            param="as_of",
            parse=_parse_moment,
            empty_message=(
                "as_of is empty; enter the as-of moment "
                "(YYYY-MM-DDTHH:MM) the board CSV is read "
                "at — it is named in every row."
            ),
            invalid_message=lambda text: (
                f"as_of '{text}' is not a valid date and time; "
                "enter the moment to read the board at. "
                "No counts are shown for it."
            ),
        )

    def lone_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._lone_board_as_of(q, csv_export=False)
        if bad is not None:
            return bad
        shifts = self._lone_board_shifts(conn, as_of)
        live = [s for s in shifts if s.state != "withdrawn"]
        withdrawn = len(shifts) - len(live)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of <input name='as_of' type='datetime-local' "
            f"value='{esc(q.get('as_of', ''))}' required></label>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Lone worker board</h1>"
            "<p>Every lone shift from the "
            "<a href='/lone-workers'>check-in register</a> in one "
            "state at the moment you enter: ended, not returned "
            "first, then on shift with a missed check-in, on shift, "
            "not yet started, and returned safe; withdrawn shifts "
            "are counted apart. The interval and contact are the "
            "ones entered for each shift; no interval, grace period "
            "or clock is assumed. Record a check-in or a safe "
            "return on the register screen and the board moves.</p>"
        )
        if as_of is None:
            body = (
                intro + "<p>Enter the as-of moment to read who is out, who "
                "has missed a check-in and who has not returned "
                "then; no moment is assumed, and the met share is "
                "undefined until a slot is due.</p>"
                f"<div class='card'><b>live shifts: {len(shifts) - withdrawn}</b>"
                f" · withdrawn: {withdrawn}</div>" + form
            )
            return self.html("Lone worker board", body)
        met = sum(s.met for s in live)
        missed = sum(s.missed for s in live)
        pending = sum(s.pending for s in live)
        body = (
            intro + f"<p>As of {esc(_fmt(as_of))}.</p>"
            f"<div class='card'><b>live shifts: {len(live)}</b>"
            f" · on shift: {sum(1 for s in live if s.state.startswith('on shift'))}"
            " · ended not returned: "
            f"{sum(1 for s in live if s.state == 'ended not returned')}"
            f" · returned safe: {sum(1 for s in live if s.state == 'returned safe')}"
            " · not yet started: "
            f"{sum(1 for s in live if s.state == 'not yet started')}"
            " · shifts with a missed check-in: "
            f"{sum(1 for s in live if s.missed)}"
            f" · missed slots: {missed}"
            f" · met {met} of {met + missed} due ({_share(met, met + missed)})"
            f" · not yet due slots: {pending}"
            f" · withdrawn: {withdrawn}</div>"
            + form
            + f"<p><a href='/lone-board.csv?as_of="
            f"{quote(as_of.strftime('%Y-%m-%dT%H:%M'))}'>"
            "Download board CSV</a></p>"
            + self._lone_board_sites(shifts)
            + self._lone_board_table(shifts)
        )
        return self.html("Lone worker board", body)

    def _lone_board_sites(self, shifts: list[_Shift]) -> str:
        sites: dict[str, list[_Shift]] = {}
        for shift in shifts:
            sites.setdefault(str(shift.row["site_name"]), []).append(shift)
        rows = ""
        for name in sorted(sites):
            group = sites[name]
            live = [s for s in group if s.state != "withdrawn"]
            met = sum(s.met for s in live)
            missed = sum(s.missed for s in live)
            rows += (
                f"<tr><td>{esc(name)}</td><td>{len(live)}</td>"
                f"<td>{sum(1 for s in live if s.state.startswith('on shift'))}</td>"
                "<td>"
                f"{sum(1 for s in live if s.state == 'ended not returned')}</td>"
                f"<td>{missed}</td>"
                f"<td>met {met} of {met + missed} due "
                f"({_share(met, met + missed)})</td>"
                f"<td>{len(group) - len(live)}</td></tr>"
            )
        return (
            "<div class='card'><h2>By site</h2><table><tr><th>Site</th>"
            "<th>Live shifts</th><th>On shift</th>"
            "<th>Ended not returned</th><th>Missed slots</th>"
            "<th>Met share</th><th>Withdrawn</th></tr>" + rows + "</table></div>"
        )

    def _lone_board_table(self, shifts: list[_Shift]) -> str:
        rows = ""
        for shift in shifts:
            row = shift.row
            state = shift.state
            if state == "ended not returned":
                state = "ended, not returned"
            rows += (
                f"<tr><td>{esc(state)}</td>"
                f"<td><a href='/lone-workers/{row['id']}'>"
                f"{esc(row['full_name'])}</a> ({esc(row['employee_id'])})</td>"
                f"<td>{esc(row['site_name'])}</td>"
                f"<td>{esc(row['location'])}</td>"
                f"<td>{esc(row['work_date'])} {esc(row['start_time'])}–"
                f"{esc(row['end_time'])}, every {row['interval_minutes']} "
                f"minutes to {esc(row['contact_name'])}</td>"
                f"<td>met {shift.met} · missed {shift.missed} · "
                f"not yet due {shift.pending}</td>"
                f"<td>{esc(shift.last_missed)}</td>"
                f"<td>{esc(shift.next_due)}</td></tr>"
            )
        return (
            "<table><tr><th>State</th><th>Worker</th><th>Site</th>"
            "<th>Location</th><th>Shift</th><th>Slots</th>"
            "<th>Last missed due</th><th>Next due</th></tr>" + rows + "</table>"
        )

    def lone_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._lone_board_as_of(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        shifts = self._lone_board_shifts(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "state",
                "worker",
                "employee_id",
                "site",
                "location",
                "work_date",
                "start_time",
                "end_time",
                "interval_minutes",
                "contact",
                "met_slots",
                "missed_slots",
                "pending_slots",
                "last_missed_due",
                "next_due",
                "returned_at",
            ]
        )
        for shift in shifts:
            row = shift.row
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        as_of.strftime("%Y-%m-%dT%H:%M"),
                        shift.state,
                        row["full_name"],
                        row["employee_id"],
                        row["site_name"],
                        row["location"],
                        row["work_date"],
                        row["start_time"],
                        row["end_time"],
                        row["interval_minutes"],
                        row["contact_name"],
                        shift.met,
                        shift.missed,
                        shift.pending,
                        shift.last_missed,
                        shift.next_due,
                        row["returned_at"],
                    )
                ]
            )
        return self.download("lone-board.csv", out.getvalue())
