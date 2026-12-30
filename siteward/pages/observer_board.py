"""Observer board: observations per observer at a date.

A view over the existing inspection observation register, not a
second register. 29 CFR 1926.20(b)(2) requires the employer's
program to provide for frequent and regular inspections of the
job sites, materials, and equipment by designated competent
persons (README, Inspection plan,
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.20);
it prescribes no observation quota or closure target, so none
is assumed and each observer is read as recorded, a blank one
shown as not recorded and never merged into a person. The
board is read at an as-of date the manager enters and nothing
is preselected. Per observer it shows live observations
observed by then, open and closed, the closed share in Decimal
and undefined when none live, the sites touched, and the
oldest open observation with its age. Withdrawn observations
and ones observed after the entered date count apart and enter
no live count. Recording, closing, reopening, or withdrawing
an observation on the inspection screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .common import Connection, Fields, Files, PageMixin, Response
from .drills_actions import csv_cell
from .grouped_board_common import (
    ObservationGroup,
    board_asof_form,
    collect_observation_groups,
    date_board_inputs,
    observation_group_row,
)
from .grouped_board_common import share_percent as _share


class _Observer(ObservationGroup):
    def __init__(self, name: str) -> None:
        super().__init__()
        self.name = name


class ObserverBoardMixin(PageMixin):
    def _observer_board_rows(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Observer], int, int]:
        return collect_observation_groups(conn, asof, "observer", _Observer)

    def _observer_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return date_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/observer-board",
            title="Observer board",
        )

    def observer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._observer_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        observers, withdrawn, after = self._observer_board_rows(conn, asof)
        live = sum(entry.live for entry in observers)
        open_count = sum(entry.open for entry in observers)
        closed = sum(entry.closed for entry in observers)
        form = board_asof_form(q, "asof", "YYYY-MM-DD")
        intro = (
            "<h1>Observer board</h1>"
            "<p>Inspection observations per observer as recorded, "
            "from the <a href='/inspections'>inspection rounds</a>: "
            "live observations observed by the date you enter, open "
            "and closed, sites touched, and the oldest open "
            "observation. A blank observer is named not recorded "
            "and never merged into a person. No observation quota "
            "or closure target is built in; the as-of date is "
            "yours to enter. Record, close, reopen, or withdraw an "
            "observation on the inspection screens and the board "
            "moves.</p>"
        )
        share = "undefined" if asof is None else _share(closed, live)
        summary = (
            f"<div class='card'><b>observers: {len(observers)}</b>"
            f" · live: {live}"
            f" · open: {open_count}"
            f" · closed: {closed}"
            f" · closed share: {share}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read each "
                "observer then; no date is assumed.</p>"
                + summary
                + form
                + self._observer_board_table(observers, None)
            )
            return self.html("Observer board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/observer-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._observer_board_table(observers, asof)
        )
        return self.html("Observer board", body)

    def _observer_board_table(
        self, observers: list[_Observer], asof: date | None
    ) -> str:
        rows = "".join(
            observation_group_row(entry, entry.name, asof) for entry in observers
        )
        return (
            "<table><tr><th>Observer</th><th>State</th>"
            "<th>Observations</th><th>Closed share</th>"
            "<th>Oldest open</th></tr>" + rows + "</table>"
        )

    def observer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._observer_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        observers, _withdrawn, _after = self._observer_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "observer",
                "live",
                "open",
                "closed",
                "closed_share",
                "sites",
                "oldest_open",
                "oldest_open_since",
                "oldest_open_days",
            ]
        )
        for entry in observers:
            values: list[object] = [
                asof.isoformat(),
                entry.name if entry.name else "not recorded",
                entry.live,
                entry.open,
                entry.closed,
                entry.closed_share,
                len(entry.sites),
                entry.oldest,
                entry.oldest_since,
                entry.oldest_days if entry.oldest else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("observer-board.csv", out.getvalue())
