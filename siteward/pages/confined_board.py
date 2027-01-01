"""Confined-space entry board: who is inside, by entered permit window.

A view over the confined-space entry log, grouped for the day:
inside now, open past permit end, closed, and withdrawn.
Construction entry is 29 CFR 1926 Subpart AA: the attendant
stays outside for the duration (1926.1204(f)), the entry
supervisor signs the permit before entry and its duration may
not exceed the time required for the task (1926.1205), and the
permit names the entrants, attendant, entry supervisor, rescue
services, and atmospheric test results (1926.1206).  Links:
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1204
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1205
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1206

The board claims no duration of its own: an entry still open
past the permit window the issuer entered is flagged by name
with the days past, and is never auto-exited — the exit is
recorded on the entry screen, and recording it moves the
board.  People inside are the named entrants of open entries,
counted once each.
"""

import csv
import io
from datetime import date

from ..importing_common import identity_key
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .confined_actions import correction_history
from .drills_actions import csv_cell

GROUPS = ("inside now", "open past permit end", "closed", "withdrawn")


def _entrant_names(entry: Row) -> list[str]:
    return [part.strip() for part in entry["entrants"].split(";") if part.strip()]


def board_state(entry: Row, asof: date) -> str:
    if entry["withdrawn"]:
        return "withdrawn"
    if entry["exited_at"]:
        return "closed"
    ends = date.fromisoformat(entry["permit_ends_at"][:10])
    if ends < asof:
        return "open past permit end"
    return "inside now"


def board_note(entry: Row, asof: date) -> str:
    state = board_state(entry, asof)
    ends = date.fromisoformat(entry["permit_ends_at"][:10])
    if state == "inside now":
        left = (ends - asof).days
        if left == 0:
            return "permit ends today"
        return f"permit ends in {left} day{'s' if left != 1 else ''}"
    if state == "open past permit end":
        past = (asof - ends).days
        return (
            f"{past} day{'s' if past != 1 else ''} past its entered "
            "permit end; still recorded inside"
        )
    if state == "closed":
        return f"out {entry['exited_at']}"
    return "withdrawn"


class ConfinedBoardMixin(PageMixin):
    # CorrectRecordsMixin provides these earlier in the MRO.
    def _asof(self, q: Fields) -> date:
        raise NotImplementedError

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        raise NotImplementedError

    def _confined_board_rows(self, conn: Connection) -> list[Row]:
        return conn.execute(
            "SELECT e.*, p.permit_id AS permit_ref, p.site AS permit_site, "
            "p.ends_at AS permit_ends_at FROM confined_entries e "
            "JOIN permits p ON p.id=e.permit_pk "
            "ORDER BY p.ends_at, e.entry_id"
        ).fetchall()

    def confined_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Confined-space entry board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        entries = self._confined_board_rows(conn)
        counts = {name: 0 for name in GROUPS}
        sections: dict[str, str] = {name: "" for name in GROUPS}
        people_inside_names: set[str] = set()
        attendants: set[str] = set()
        spaces: set[str] = set()
        for e in entries:
            state = board_state(e, asof)
            counts[state] += 1
            if state in ("inside now", "open past permit end"):
                people_inside_names.update(
                    identity_key(name) for name in _entrant_names(e)
                )
                attendants.add(identity_key(e["attendant"]))
                spaces.add(identity_key(e["space"]))
            sections[state] += (
                f"<tr><td><a href='/confined-entries/{e['id']}'>"
                f"{esc(e['entry_id'])}</a></td>"
                f"<td>{esc(e['permit_ref'])}</td>"
                f"<td>{esc(e['permit_site'])}</td>"
                f"<td>{esc(e['space'])}</td>"
                f"<td>{esc(e['entrants'])}</td>"
                f"<td>{esc(e['attendant'])}</td>"
                f"<td>{esc(e['entry_supervisor'])}</td>"
                f"<td>{esc(e['entered_at'])}</td>"
                f"<td>{esc(e['permit_ends_at'])}</td>"
                f"<td>{esc(board_note(e, asof))}</td></tr>"
            )
        open_entries = counts["inside now"] + counts["open past permit end"]
        body = (
            "<h1>Confined-space entry board</h1>"
            f"<p>As of {asof.isoformat()}. Every entry hangs off a "
            "confined-space permit already issued on the Permits "
            "screen (29 CFR 1926 Subpart AA): the attendant stays "
            "outside (1926.1204(f)) and the permit duration may "
            "not exceed the time required for the task "
            "(1926.1205). The board claims no duration of its "
            "own — an entry still open past the entered permit "
            "end is flagged by name and never auto-exited; "
            "record the exit on the "
            "<a href='/confined-entries'>entry log</a> and the "
            "board moves. A person named in two open entries is "
            "counted once: in the CSV, an open entry's "
            "entrant_count is the entrants not already counted "
            "in an earlier open entry, so the open rows sum to "
            "the people-inside total.</p>"
            "<div class='card'><b>People inside now: "
            f"{len(people_inside_names)}</b>"
            f" · open entries: {open_entries}"
            f" · inside now: {counts['inside now']}"
            f" · open past permit end: {counts['open past permit end']}"
            f" · closed: {counts['closed']}"
            f" · withdrawn: {counts['withdrawn']}"
            f" · attendants on duty: {len(attendants)}"
            f" · spaces occupied: {len(spaces)}</div>"
            f"<p><a href='/confined-board.csv?asof={asof.isoformat()}'>"
            "Download board CSV</a></p>"
        )
        for name in GROUPS:
            body += (
                f"<h2>{name} ({counts[name]})</h2>"
                "<table><tr><th>Entry</th><th>Permit</th><th>Site</th>"
                "<th>Space</th><th>Entrants</th><th>Attendant</th>"
                "<th>Supervisor</th><th>In</th><th>Permit ends</th>"
                "<th></th></tr>"
                + (sections[name] or "<tr><td>none</td></tr>")
                + "</table>"
            )
        return self.html("Confined-space entry board", body)

    def confined_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Confined-space entry board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "entry_id",
                "permit_id",
                "site",
                "space",
                "entrants",
                "entrant_count",
                "attendant",
                "entry_supervisor",
                "entered_at",
                "exited_at",
                "permit_ends_at",
                "board_state",
                "board_note",
                "asof",
                "correction_note",
            ]
        )
        counted_inside: set[str] = set()
        for e in self._confined_board_rows(conn):
            names = [identity_key(name) for name in _entrant_names(e)]
            if board_state(e, asof) in ("inside now", "open past permit end"):
                entrant_count = len(set(names) - counted_inside)
                counted_inside.update(names)
            else:
                entrant_count = len(set(names))
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        e["entry_id"],
                        e["permit_ref"],
                        e["permit_site"],
                        e["space"],
                        e["entrants"],
                        str(entrant_count),
                        e["attendant"],
                        e["entry_supervisor"],
                        e["entered_at"],
                        e["exited_at"],
                        e["permit_ends_at"],
                        board_state(e, asof),
                        board_note(e, asof),
                        asof.isoformat(),
                        correction_history(conn, e),
                    )
                ]
            )
        return self.download("confined-board.csv", out.getvalue())
