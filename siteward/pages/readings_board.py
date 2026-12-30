"""Readings board: atmospheric readings per substance at a date.

A view over the confined-space readings register, not a second
register. The permit names atmospheric test results with tester
names and times (1926.1206); limits are entered per reading and
the program holds no atmospheric limit of its own and preselects
none (README, Confined-space entries). A reading beyond its
entered limit refuses the entry, so stored readings are within
their entered limits; the board shows how close each substance
came, as the smallest margin to the limit the manager entered.
Links:
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1206

The board is read at an as-of date the manager enters and
nothing is assumed or preselected. Per substance it shows the
readings tested by then on live entries, the entries covered,
at_least/at_most counts, the share of counted readings in
Decimal (undefined when none), the smallest margin, and the
latest reading named with its entry. Readings on withdrawn
entries and readings tested after the entered date enter no
count and are named apart. Recording an entry on the
confined-entries screen moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell
from .grouped_board_common import (
    ReadingGroup,
    board_asof_form,
    collect_reading_groups,
    date_board_inputs,
    reading_group_row,
)
from .grouped_board_common import share_percent as _share


class _Substance(ReadingGroup):
    pass


def _readings_latest(row: Row) -> str:
    return (
        f"{row['measured_value']} {row['unit']} "
        f"{row['comparison']} {row['limit_value']} "
        f"by {row['tester']}"
    )


class ReadingsBoardMixin(PageMixin):
    def _readings_board_substances(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Substance], int, int, int]:
        return collect_reading_groups(
            conn, asof, "substance", _Substance, _readings_latest
        )

    def _readings_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return date_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/readings-board",
            title="Readings board",
        )

    def readings_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._readings_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        substances, counted, withdrawn, after = self._readings_board_substances(
            conn, asof
        )
        entries = len({pk for sub in substances for pk in sub.entries})
        form = board_asof_form(q, "asof", "YYYY-MM-DD")
        intro = (
            "<h1>Readings board</h1>"
            "<p>Atmospheric readings per substance, from the "
            "<a href='/confined-entries'>confined-space entry "
            "log</a>: the permit names atmospheric test results "
            "with tester names and times (1926.1206), limits are "
            "entered per reading and the program holds none of "
            "its own. A reading beyond its entered limit refuses "
            "the entry, so the smallest margin shows how close "
            "each substance came to the limit entered for it. "
            "The as-of date is yours to enter; record an entry "
            "and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "readings had been tested by then; no date is "
                "assumed.</p>"
                f"<div class='card'><b>substances: {len(substances)}</b>"
                f" · readings: {counted}"
                f" · entries covered: {entries}"
                f" · withdrawn-entry readings: {withdrawn}</div>"
                + form
                + self._readings_board_table(substances, counted, None)
            )
            return self.html("Readings board", body)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>substances: {len(substances)}</b>"
            f" · readings: {counted}"
            f" · entries covered: {entries}"
            f" · withdrawn-entry readings: {withdrawn}"
            f" · tested after as-of: {after}</div>"
            + form
            + f"<p><a href='/readings-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._readings_board_table(substances, counted, asof)
        )
        return self.html("Readings board", body)

    def _readings_board_table(
        self, substances: list[_Substance], counted: int, asof: date | None
    ) -> str:
        rows = ""
        for sub in substances:
            state = "tested" if sub.readings else "none tested"
            counts = (
                f"{sub.readings} readings · {len(sub.entries)} entries · "
                f"{sub.at_least} at_least · {sub.at_most} at_most"
            )
            share = "undefined" if asof is None else _share(sub.readings, counted)
            rows += reading_group_row(sub, state, counts, share)
        return (
            "<table><tr><th>Substance</th><th>State</th>"
            "<th>Readings</th><th>Share</th><th>Margin</th>"
            "<th>Latest reading</th></tr>" + rows + "</table>"
        )

    def readings_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._readings_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        substances, counted, _withdrawn, _after = self._readings_board_substances(
            conn, asof
        )
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "substance",
                "readings",
                "entries",
                "at_least",
                "at_most",
                "share",
                "smallest_margin",
                "latest_reading",
                "latest_entry",
                "latest_tested_at",
            ]
        )
        for sub in substances:
            values: list[object] = [
                asof.isoformat(),
                sub.name,
                sub.readings,
                len(sub.entries),
                sub.at_least,
                sub.at_most,
                _share(sub.readings, counted),
                "" if sub.smallest_margin is None else str(sub.smallest_margin),
                sub.latest,
                sub.latest_entry,
                sub.latest_tested,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("readings-board.csv", out.getvalue())
