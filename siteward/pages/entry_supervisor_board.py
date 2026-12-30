"""Entry supervisor board: confined-space entries per supervisor.

A view over the confined-space entry log, not a second
register. Construction entry is 29 CFR 1926 Subpart AA: the
entry supervisor signs before entry and the permit duration
may not exceed the time required for the task (1926.1205)
(README, Confined-space entries); no rule sets a supervisor
quota or a closed-rate target, so none is assumed here. The
board is read at an as-of date the manager enters and nothing
is preselected. Per entry supervisor as recorded it shows
live entries by then (entered on or before it, not withdrawn)
split inside now, open past permit end, and closed by the
entered permit window and the exit recorded by then, the
closed share in Decimal and undefined when there is no live
entry, spaces, sites, attendants, entrants and rescue
services touched, the latest live entry named, and the oldest
open one named. Withdrawn entries and entries after the
entered date are counted apart in that precedence and enter
no live count; a supervisor with no live entry by then is
named, and an empty supervisor reads not recorded. Recording
an exit, reopening, withdrawing, or restoring an entry on the
entry screens moves the board.
"""

from datetime import date
from urllib.parse import quote

from .board_common import (
    EntryBoardPerson,
    entry_board_csv_text,
    entry_board_inputs,
    entry_board_people,
    entry_board_table,
    percent_share,
)
from .common import Connection, Fields, Files, PageMixin, Response, esc

_entry_supervisor_share = percent_share
_EntrySupervisor = EntryBoardPerson
_TOUCHED: tuple[tuple[str, str | None], ...] = (
    ("spaces", "space"),
    ("sites", "permit_site"),
    ("attendants", "attendant"),
    ("rescue_services", "rescue"),
    ("entrants", None),
)


class EntrySupervisorBoardMixin(PageMixin):
    def _entry_supervisor_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_EntrySupervisor]:
        return entry_board_people(conn, asof, "entry_supervisor", _TOUCHED)

    def _entry_supervisor_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return entry_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/entry-supervisor-board",
            title="Entry supervisor board",
        )

    def entry_supervisor_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._entry_supervisor_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._entry_supervisor_rows(conn, asof)
        live = sum(p.live for p in people)
        inside = sum(p.inside for p in people)
        past_end = sum(p.past_end for p in people)
        closed = sum(p.closed for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Entry supervisor board</h1>"
            "<p>Confined-space entries per entry supervisor as "
            "recorded, "
            "from the <a href='/confined-entries'>entry log</a>: "
            "live entries by the date you enter, split inside now, "
            "open past permit end, and closed against the permit "
            "window entered for each entry, spaces, sites, "
            "attendants, entrants and rescue services touched, "
            "the latest live "
            "entry, and the oldest open one. The entry "
            "supervisor signs before entry (1926.1205); no "
            "supervisor quota or "
            "closed-rate target is built in, and the as-of date "
            "is yours to enter. Record an exit, reopen, withdraw, "
            "or restore an entry on the entry screens and the "
            "board moves.</p>"
        )
        share = "undefined" if asof is None else _entry_supervisor_share(closed, live)
        summary = (
            f"<div class='card'><b>entry supervisors: {len(people)}</b>"
            f" · live entries: {live}"
            f" · inside now: {inside}"
            f" · open past permit end: {past_end}"
            f" · closed: {closed}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · closed share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "supervised entries by then; no date is assumed.</p>"
                + summary
                + form
                + self._entry_supervisor_table(people, None)
            )
            return self.html("Entry supervisor board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/entry-supervisor-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._entry_supervisor_table(people, asof)
        )
        return self.html("Entry supervisor board", body)

    def _entry_supervisor_table(
        self, people: list[_EntrySupervisor], asof: date | None
    ) -> str:
        return entry_board_table(people, asof, "Entry supervisor")

    def entry_supervisor_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._entry_supervisor_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._entry_supervisor_rows(conn, asof)
        keys = tuple(key for key, _field in _TOUCHED)
        text = entry_board_csv_text(people, asof, "entry_supervisor", keys)
        return self.download("entry-supervisor-board.csv", text)
