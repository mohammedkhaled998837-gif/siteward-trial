"""Exit recorder board: confined-space exits per recorder.

A view over the confined-space entry log, not a second
register. Construction entry is 29 CFR 1926 Subpart AA: the
permit duration may not exceed the time required for the task
(1926.1205) and exit is recorded with its time and who
recorded it (README, Confined-space entries); no rule sets a
recorder quota or a within-window target, so none is assumed
here. The board is read at an as-of date the manager enters
and nothing is preselected. Per exit recorder as recorded it
shows live exits by then (exit recorded on or before it, not
withdrawn) split within the entered permit window and after
permit end, the within-window share in Decimal and undefined
when there is no live exit, spaces, sites, attendants,
supervisors and entrants touched, and the latest live exit
named. Withdrawn exits and exits after the entered date are
counted apart in that precedence and enter no live count; a
recorder with no live exit by then is named. Recording an
exit, reopening, withdrawing, or restoring an entry on the
entry screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _exit_recorder_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _ExitRecorder:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.within = 0
        self.after_end = 0
        self.withdrawn = 0
        self.after = 0
        self.spaces: set[str] = set()
        self.sites: set[str] = set()
        self.attendants: set[str] = set()
        self.supervisors: set[str] = set()
        self.entrants: set[str] = set()
        self.latest_id = ""
        self.latest_date = ""

    @property
    def share(self) -> str:
        return _exit_recorder_share(self.within, self.live)


class ExitRecorderBoardMixin(BoardCommonMixin):
    def _exit_recorder_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_ExitRecorder]:
        people: dict[str, _ExitRecorder] = {}
        for row in conn.execute(
            "SELECT e.*, p.site AS permit_site, p.ends_at AS permit_ends_at "
            "FROM confined_entries e JOIN permits p ON p.id=e.permit_pk "
            "WHERE e.exited_by <> '' "
            "ORDER BY e.exited_at, e.id"
        ):
            name = str(row["exited_by"])
            # A recorder respelled (case or spacing) is the same
            # person; the first recorded spelling stays the name.
            person = people.get(identity_key(name))
            if person is None:
                person = _ExitRecorder(name)
                people[identity_key(name)] = person
            day = str(row["exited_at"])[:10]
            if asof is not None and day > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            if day <= str(row["permit_ends_at"])[:10]:
                person.within += 1
            else:
                person.after_end += 1
            person.spaces.add(identity_key(str(row["space"])))
            person.sites.add(identity_key(str(row["permit_site"])))
            person.attendants.add(identity_key(str(row["attendant"])))
            person.supervisors.add(identity_key(str(row["entry_supervisor"])))
            for entrant in str(row["entrants"]).split(";"):
                if entrant.strip():
                    person.entrants.add(identity_key(entrant))
            person.latest_id = str(row["entry_id"])
            person.latest_date = day
        return list(people.values())

    def _exit_recorder_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Exit recorder board",
            href="/exit-recorder-board",
        )

    def exit_recorder_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._exit_recorder_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._exit_recorder_rows(conn, asof)
        live = sum(p.live for p in people)
        within = sum(p.within for p in people)
        after_end = sum(p.after_end for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Exit recorder board</h1>"
            "<p>Confined-space exits per exit recorder as recorded, "
            "from the <a href='/confined-entries'>entry log</a>: "
            "live exits by the date you enter, split within the "
            "permit window entered for each entry and after permit "
            "end, spaces, sites, attendants, supervisors and "
            "entrants touched, and the latest live exit. The permit "
            "duration may not exceed the time required for the task "
            "(1926.1205); no recorder quota or within-window target "
            "is built in, and the as-of date is yours to enter. "
            "Record an exit, reopen, withdraw, or restore an entry "
            "on the entry screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _exit_recorder_share(within, live)
        summary = (
            f"<div class='card'><b>exit recorders: {len(people)}</b>"
            f" · live exits: {live}"
            f" · within window: {within}"
            f" · after permit end: {after_end}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · within-window share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "recorded an exit by then; no date is assumed.</p>"
                + summary
                + form
                + self._exit_recorder_table(people, None)
            )
            return self.html("Exit recorder board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/exit-recorder-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._exit_recorder_table(people, asof)
        )
        return self.html("Exit recorder board", body)

    def _exit_recorder_table(
        self, people: list[_ExitRecorder], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live exits · "
                f"{person.within} within window · "
                f"{person.after_end} after permit end · "
                f"{person.withdrawn} withdrawn · "
                f"{person.after} after as-of · "
                f"{len(person.spaces)} spaces · "
                f"{len(person.sites)} sites · "
                f"{len(person.attendants)} attendants · "
                f"{len(person.supervisors)} supervisors · "
                f"{len(person.entrants)} entrants"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_id and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_id)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_id:
                latest = f"{esc(person.latest_id)} on {esc(person.latest_date)}"
            else:
                latest = "no live exit by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Exit recorder</th><th>Exits</th>"
            "<th>Within-window share</th><th>Latest live exit</th></tr>"
            + rows
            + "</table>"
        )

    def exit_recorder_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._exit_recorder_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._exit_recorder_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "exit_recorder",
                "live_exits",
                "within_window",
                "after_permit_end",
                "withdrawn",
                "after_asof",
                "within_window_share",
                "spaces",
                "sites",
                "attendants",
                "supervisors",
                "entrants",
                "latest_entry",
                "latest_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.within,
                person.after_end,
                person.withdrawn,
                person.after,
                person.share,
                len(person.spaces),
                len(person.sites),
                len(person.attendants),
                len(person.supervisors),
                len(person.entrants),
                person.latest_id,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("exit-recorder-board.csv", out.getvalue())
