"""Severity board: observations per severity label at a date.

A view over the existing inspection observation register, not a
second register. Severity labels are the company's own and
Part 1904 imposes none (README, inspection rounds), so labels
are read exactly as recorded, a blank label is named not
recorded, and no severity scale or ranking is built in. The
board is read at an as-of date the manager enters and nothing
is assumed or preselected. Per label it shows live observations
observed by then, open and closed, the closed share in Decimal
and undefined when none live, the sites touched, and the oldest
open observation with its age. Withdrawn observations and ones
observed after the entered date count apart and enter no live
count. Recording, closing, reopening, or withdrawing an
observation on the inspection screens moves the board.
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


class _Label(ObservationGroup):
    def __init__(self, label: str) -> None:
        super().__init__()
        self.label = label


class SeverityBoardMixin(PageMixin):
    def _severity_board_labels(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Label], int, int]:
        return collect_observation_groups(conn, asof, "severity", _Label)

    def _severity_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return date_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/severity-board",
            title="Severity board",
        )

    def severity_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._severity_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        labels, withdrawn, after = self._severity_board_labels(conn, asof)
        live = sum(entry.live for entry in labels)
        open_count = sum(entry.open for entry in labels)
        closed = sum(entry.closed for entry in labels)
        form = board_asof_form(q, "asof", "YYYY-MM-DD")
        intro = (
            "<h1>Severity board</h1>"
            "<p>Inspection observations per severity label, from the "
            "<a href='/inspections'>inspection rounds</a>: labels read "
            "exactly as recorded (your company's own labels; a blank "
            "one is named not recorded), live observations observed "
            "by the date you enter, open and closed. No severity "
            "scale or ranking is built in; the as-of date is yours "
            "to enter. Record, close, reopen, or withdraw an "
            "observation on the inspection screens and the board "
            "moves.</p>"
        )
        share = "undefined" if asof is None else _share(closed, live)
        summary = (
            f"<div class='card'><b>labels: {len(labels)}</b>"
            f" · live: {live}"
            f" · open: {open_count}"
            f" · closed: {closed}"
            f" · closed share: {share}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read each label "
                "then; no date is assumed.</p>"
                + summary
                + form
                + self._severity_board_table(labels, None)
            )
            return self.html("Severity board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/severity-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._severity_board_table(labels, asof)
        )
        return self.html("Severity board", body)

    def _severity_board_table(self, labels: list[_Label], asof: date | None) -> str:
        rows = "".join(
            observation_group_row(entry, entry.label, asof) for entry in labels
        )
        return (
            "<table><tr><th>Severity label</th><th>State</th>"
            "<th>Observations</th><th>Closed share</th>"
            "<th>Oldest open</th></tr>" + rows + "</table>"
        )

    def severity_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._severity_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        labels, _withdrawn, _after = self._severity_board_labels(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "severity_label",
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
        for entry in labels:
            values: list[object] = [
                asof.isoformat(),
                entry.label,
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
        return self.download("severity-board.csv", out.getvalue())
