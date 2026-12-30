"""Chair board: safety committee meetings per chair.

A view over the safety committee register, not a second
register. OSHA's worker-participation guidance names
establishing a safety committee as a way workers partner
in safety planning (README, Safety committee meetings);
no federal rule sets this committee's cadence, so no
cadence, chair quota, or share target is assumed here.
The board is read at an as-of date the manager enters and
nothing is preselected. Per chair as recorded it shows
live meetings by then (meeting date on or before it, not
withdrawn), sites touched (the header site count is distinct
sites counted once; per-chair site counts overlap and must
not be added), attendees listed, present and
absent as chosen per attendee, the attendance share in
Decimal and undefined when none are listed, decisions of
those meetings converted and never converted, closed (the
linked action closed by then), open, and overdue (open
past its due date), the closed share and undefined when
there is no counted decision, the latest live meeting
named, and the oldest open decision named. Meetings after
the entered date and withdrawn meetings are counted apart
in that precedence and enter no live count; a chair with
no live meeting by then is named, and an empty chair
reads not recorded. Recording, withdrawing, or restoring
a meeting, adding attendees or decisions, converting a
decision, or closing its action on the committee and
action screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _chair_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Chair:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.listed = 0
        self.present = 0
        self.absent = 0
        self.decisions = 0
        self.converted = 0
        self.never = 0
        self.closed = 0
        self.open = 0
        self.overdue = 0
        self.latest_id = ""
        self.latest_date = ""
        self.oldest_text = ""
        self.oldest_due = ""

    @property
    def attendance(self) -> str:
        return _chair_share(self.present, self.listed)

    @property
    def closed_share(self) -> str:
        return _chair_share(self.closed, self.decisions)


class ChairBoardMixin(BoardCommonMixin):
    def _chair_rows(self, conn: Connection, asof: date | None) -> list[_Chair]:
        chairs: dict[str, _Chair] = {}
        live_ids: dict[int, _Chair] = {}
        for row in conn.execute(
            "SELECT m.*, s.name AS site_name FROM committee_meetings m "
            "JOIN sites s ON s.id=m.site_id "
            "ORDER BY m.meeting_date, m.id"
        ):
            name = str(row["chair"])
            chair = chairs.get(name)
            if chair is None:
                chair = _Chair(name)
                chairs[name] = chair
            day = str(row["meeting_date"])[:10]
            if asof is not None and day > asof.isoformat():
                chair.after += 1
                continue
            if row["withdrawn"]:
                chair.withdrawn += 1
                continue
            chair.live += 1
            chair.sites.add(str(row["site_name"]))
            chair.latest_id = str(row["meeting_id"])
            chair.latest_date = day
            live_ids[int(row["id"])] = chair
        for row in conn.execute(
            "SELECT meeting_id, present FROM committee_attendees ORDER BY id"
        ):
            chair = live_ids.get(int(row["meeting_id"]))
            if chair is None:
                continue
            chair.listed += 1
            if row["present"]:
                chair.present += 1
            else:
                chair.absent += 1
        for row in conn.execute(
            "SELECT d.meeting_id, d.decision, d.due_date, d.action_id, "
            "a.status AS action_status, a.closed_date "
            "FROM committee_decisions d "
            "LEFT JOIN actions a ON a.id=d.action_id "
            "ORDER BY d.due_date, d.id"
        ):
            chair = live_ids.get(int(row["meeting_id"]))
            if chair is None:
                continue
            chair.decisions += 1
            if row["action_id"] is None:
                chair.never += 1
            else:
                chair.converted += 1
            closed_date = str(row["closed_date"] or "")
            closed = row["action_status"] == "closed" and (
                asof is None or not closed_date or closed_date <= asof.isoformat()
            )
            if closed:
                chair.closed += 1
                continue
            chair.open += 1
            if asof is not None and row["due_date"] < asof.isoformat():
                chair.overdue += 1
            if not chair.oldest_due:
                chair.oldest_due = str(row["due_date"])
                chair.oldest_text = str(row["decision"])
        return list(chairs.values())

    def _chair_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Chair board",
            href="/chair-board",
        )

    def chair_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._chair_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        chairs = self._chair_rows(conn, asof)
        live = sum(c.live for c in chairs)
        sites = len(set().union(*(c.sites for c in chairs))) if chairs else 0
        listed = sum(c.listed for c in chairs)
        present = sum(c.present for c in chairs)
        absent = sum(c.absent for c in chairs)
        decisions = sum(c.decisions for c in chairs)
        converted = sum(c.converted for c in chairs)
        never = sum(c.never for c in chairs)
        closed = sum(c.closed for c in chairs)
        open_count = sum(c.open for c in chairs)
        overdue = sum(c.overdue for c in chairs)
        withdrawn = sum(c.withdrawn for c in chairs)
        after = sum(c.after for c in chairs)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Chair board</h1>"
            "<p>Safety committee meetings per chair as recorded, "
            "from the <a href='/committee'>safety committee "
            "meetings</a>: live meetings by the date you enter, "
            "sites touched, attendees listed, present and absent "
            "as chosen, and the decisions of those meetings "
            "converted or never converted, closed, open, and "
            "overdue past their due date. No cadence, chair "
            "quota, or share target is built in; the as-of date "
            "is yours to enter. Record, withdraw, or restore a "
            "meeting, add attendees or decisions, convert a "
            "decision, or close its action and the board "
            "moves.</p>"
        )
        attendance = "undefined" if asof is None else _chair_share(present, listed)
        closed_share = "undefined" if asof is None else _chair_share(closed, decisions)
        summary = (
            f"<div class='card'><b>chairs: {len(chairs)}</b>"
            f" · live meetings: {live}"
            f" · sites: {sites} (distinct, counted once — do not "
            "add the per-chair site counts)"
            f" · listed: {listed}"
            f" · present: {present}"
            f" · absent: {absent}"
            f" · attendance: {attendance}"
            f" · decisions: {decisions}"
            f" · converted: {converted}"
            f" · never converted: {never}"
            f" · closed: {closed}"
            f" · open: {open_count}"
            f" · overdue: {overdue}"
            f" · closed share: {closed_share}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "chairs had meetings by then; no date "
                "is assumed.</p>" + summary + form + self._chair_table(chairs, None)
            )
            return self.html("Chair board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/chair-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._chair_table(chairs, asof)
        )
        return self.html("Chair board", body)

    def _chair_table(self, chairs: list[_Chair], asof: date | None) -> str:
        rows = ""
        for chair in chairs:
            counts = (
                f"{chair.live} live · {len(chair.sites)} sites touched · "
                f"{chair.listed} listed · {chair.present} present · "
                f"{chair.absent} absent · {chair.decisions} decisions · "
                f"{chair.converted} converted · "
                f"{chair.never} never converted · {chair.closed} closed · "
                f"{chair.open} open · {chair.overdue} overdue · "
                f"{chair.withdrawn} withdrawn · "
                f"{chair.after} after as-of"
            )
            attendance = "undefined" if asof is None else chair.attendance
            closed_share = "undefined" if asof is None else chair.closed_share
            if chair.latest_id and asof is not None:
                days = (asof - date.fromisoformat(chair.latest_date)).days
                latest = (
                    f"{esc(chair.latest_id)} on "
                    f"{esc(chair.latest_date)}, {days} days before"
                )
                if chair.oldest_due:
                    past = (asof - date.fromisoformat(chair.oldest_due)).days
                    when = (
                        f"{past} days past due"
                        if past > 0
                        else f"due {esc(chair.oldest_due)}"
                    )
                    latest += f"; oldest open {esc(chair.oldest_text)}, {when}"
            elif chair.latest_id:
                latest = f"{esc(chair.latest_id)} on {esc(chair.latest_date)}"
            else:
                latest = "no live meeting by then"
            rows += (
                f"<tr><td>{esc(chair.name) if chair.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{attendance}</td>"
                f"<td>{closed_share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Chair</th><th>Meetings</th>"
            "<th>Attendance</th><th>Closed share</th>"
            "<th>Latest live meeting</th></tr>" + rows + "</table>"
        )

    def chair_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._chair_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        chairs = self._chair_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "chair",
                "live_meetings",
                "sites_touched_per_chair_do_not_add",
                "listed",
                "present",
                "absent",
                "attendance",
                "decisions",
                "converted",
                "never_converted",
                "closed",
                "open",
                "overdue",
                "closed_share",
                "withdrawn",
                "after_asof",
                "latest_meeting",
                "latest_date",
                "oldest_open_due",
                "oldest_open_decision",
            ]
        )
        for chair in chairs:
            values: list[object] = [
                asof.isoformat(),
                chair.name if chair.name else "not recorded",
                chair.live,
                len(chair.sites),
                chair.listed,
                chair.present,
                chair.absent,
                chair.attendance,
                chair.decisions,
                chair.converted,
                chair.never,
                chair.closed,
                chair.open,
                chair.overdue,
                chair.closed_share,
                chair.withdrawn,
                chair.after,
                chair.latest_id,
                chair.latest_date,
                chair.oldest_due,
                chair.oldest_text,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("chair-board.csv", out.getvalue())
