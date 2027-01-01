"""Air tester board: atmospheric readings per air tester at a date.

A view over the confined-space readings register, not a second
register. The permit names atmospheric test results with tester
names and times (1926.1206); limits are entered per reading and
the program holds no atmospheric limit of its own and preselects
none (README, Confined-space entries). A reading beyond its
entered limit refuses the entry, so stored readings are within
their entered limits; the board shows how close each tester
came, as the smallest margin to the limit the manager entered.
Links:
https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1206

The board is read at an as-of date the manager enters and
nothing is assumed or preselected. Per air tester as recorded
it shows the live readings tested by then on live entries,
entries and substances touched, at_least/at_most counts, the
share of live readings in Decimal (undefined when the tester
has no live reading or no date is entered), the smallest
margin, and the latest live reading named with its entry.
Readings tested after the entered date and readings on
withdrawn entries are counted apart in that precedence and
enter no live count; a tester with no live reading is named.
No tester quota or share target is assumed. Recording an
entry on the confined-entries screen moves the board.
"""

import csv
import io
from collections.abc import Callable
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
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


class _AirTester(ReadingGroup):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.substances: set[str] = set()

    def record(self, row: Row, latest: Callable[[Row], str]) -> None:
        # A substance respelled is the same substance, counted once.
        self.substances.add(identity_key(str(row["substance"])))
        super().record(row, latest)


def _air_tester_latest(row: Row) -> str:
    return (
        f"{row['substance']} {row['measured_value']} "
        f"{row['unit']} {row['comparison']} "
        f"{row['limit_value']}"
    )


class AirTesterBoardMixin(PageMixin):
    def _air_tester_board_testers(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_AirTester], int, int, int]:
        return collect_reading_groups(
            conn, asof, "tester", _AirTester, _air_tester_latest
        )

    def _air_tester_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return date_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/air-tester-board",
            title="Air tester board",
        )

    def air_tester_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._air_tester_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        testers, counted, withdrawn, after = self._air_tester_board_testers(conn, asof)
        entries = len({pk for sub in testers for pk in sub.entries})
        form = board_asof_form(q, "asof", "YYYY-MM-DD")
        intro = (
            "<h1>Air tester board</h1>"
            "<p>Atmospheric readings per air tester, from the "
            "<a href='/confined-entries'>confined-space entry "
            "log</a>: the permit names atmospheric test results "
            "with tester names and times (1926.1206), limits are "
            "entered per reading and the program holds none of "
            "its own. A reading beyond its entered limit refuses "
            "the entry, so the smallest margin shows how close "
            "each tester came to the limit entered for it. "
            "The as-of date is yours to enter; record an entry "
            "and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "readings had been tested by then; no date is "
                "assumed.</p>"
                f"<div class='card'><b>air testers: {len(testers)}</b>"
                f" · live readings: {counted}"
                f" · entries covered: {entries}"
                f" · withdrawn-entry readings: {withdrawn}</div>"
                + form
                + self._air_tester_board_table(testers, counted, None)
            )
            return self.html("Air tester board", body)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>air testers: {len(testers)}</b>"
            f" · live readings: {counted}"
            f" · entries covered: {entries}"
            f" · withdrawn-entry readings: {withdrawn}"
            f" · tested after as-of: {after}</div>"
            + form
            + f"<p><a href='/air-tester-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._air_tester_board_table(testers, counted, asof)
        )
        return self.html("Air tester board", body)

    def _air_tester_board_table(
        self, testers: list[_AirTester], counted: int, asof: date | None
    ) -> str:
        rows = ""
        for sub in testers:
            state = "tested" if sub.readings else "none tested"
            counts = (
                f"{sub.readings} readings · {len(sub.entries)} entries · "
                f"{len(sub.substances)} substances · "
                f"{sub.at_least} at_least · {sub.at_most} at_most"
            )
            share = (
                "undefined"
                if asof is None or not sub.readings
                else _share(sub.readings, counted)
            )
            rows += reading_group_row(sub, state, counts, share)
        return (
            "<table><tr><th>Air tester</th><th>State</th>"
            "<th>Readings</th><th>Share</th><th>Margin</th>"
            "<th>Latest reading</th></tr>" + rows + "</table>"
        )

    def air_tester_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._air_tester_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        testers, counted, _withdrawn, _after = self._air_tester_board_testers(
            conn, asof
        )
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "air_tester",
                "readings",
                "entries",
                "substances",
                "at_least",
                "at_most",
                "share",
                "smallest_margin",
                "latest_reading",
                "latest_entry",
                "latest_tested_at",
            ]
        )
        for sub in testers:
            values: list[object] = [
                asof.isoformat(),
                sub.name,
                sub.readings,
                len(sub.entries),
                len(sub.substances),
                sub.at_least,
                sub.at_most,
                "undefined" if not sub.readings else _share(sub.readings, counted),
                "" if sub.smallest_margin is None else str(sub.smallest_margin),
                sub.latest,
                sub.latest_entry,
                sub.latest_tested,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("air-tester-board.csv", out.getvalue())
