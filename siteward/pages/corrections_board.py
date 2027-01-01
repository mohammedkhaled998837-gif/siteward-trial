"""Corrections board: audit-log corrections per record kind.

A view over the corrections register (the audit log of
screen-made undo, edit, withdrawal and reversal), not a second
register. The stored log is kept updated during the retention
period (29 CFR 1904.33,
https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.33);
that text sets no correction quota or deadline here, so the
board reads the manager's own corrections at a date the
manager enters and nothing is assumed or preselected. Per
record kind it counts corrections recorded on or before the
entered date, the distinct records they touch, the kind's
share of all corrections by then in Decimal (undefined when
nothing is counted yet), and the latest correction by then.
Corrections recorded after the entered date and corrections
with no valid date recorded are counted apart and enter no
dated count. Making a correction on any register screen moves
the board.
"""

import csv
import io
from datetime import date
from typing import cast
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as share_percent
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell


class _Kind:
    def __init__(self, name: str) -> None:
        self.name = name
        self.entries = 0
        self.counted = 0
        self.records: set[str] = set()
        self.after = 0
        self.undated = 0
        self.latest: Row | None = None


class CorrectionsBoardMixin(BoardCommonMixin):
    def _corrections_board_kinds(
        self, conn: Connection, asof: date | None
    ) -> list[_Kind]:
        kinds: dict[str, _Kind] = {}
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY event_date, id"
        ).fetchall()
        for row in rows:
            kind = kinds.setdefault(str(row["entity"]), _Kind(str(row["entity"])))
            kind.entries += 1
            if asof is None:
                continue
            when = str(row["event_date"] or "")
            if not self.valid_date(when):
                kind.undated += 1
                continue
            if when > asof.isoformat():
                kind.after += 1
                continue
            kind.counted += 1
            if str(row["entity_id"] or ""):
                kind.records.add(identity_key(str(row["entity_id"])))
            kind.latest = cast(Row, row)
        return sorted(kinds.values(), key=lambda k: k.name)

    def _corrections_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Corrections board",
            href="/corrections-board",
        )

    def corrections_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._corrections_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        kinds = self._corrections_board_kinds(conn, asof)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Corrections board</h1>"
            "<p>Corrections per record kind, from the "
            "<a href='/corrections'>corrections register</a>: every "
            "undo, edit, withdrawal and reversal made from the "
            "screen, recorded on or before the date you enter. "
            "The stored log is kept updated during retention "
            "(1904.33); no correction quota is assumed here. "
            "Make a correction on any register screen and the "
            "board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the "
                "corrections standing then; no date is assumed.</p>"
                f"<div class='card'><b>kinds: {len(kinds)}</b>"
                f" · entries: {sum(k.entries for k in kinds)}"
                " · share: undefined</div>"
                + form
                + self._corrections_board_table(kinds, dated=False, total=0)
            )
            return self.html("Corrections board", body)
        total = sum(k.counted for k in kinds)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>kinds: {len(kinds)}</b>"
            f" · corrections: {total}"
            f" · records: {sum(len(k.records) for k in kinds)}"
            f" · after as-of: {sum(k.after for k in kinds)}"
            f" · undated: {sum(k.undated for k in kinds)}</div>"
            + form
            + f"<p><a href='/corrections-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            + self._corrections_board_table(kinds, dated=True, total=total)
        )
        return self.html("Corrections board", body)

    def _corrections_board_table(
        self, kinds: list[_Kind], *, dated: bool, total: int
    ) -> str:
        rows = ""
        for kind in kinds:
            if dated:
                state = "live" if kind.counted else "none by then"
                counts = f"{kind.counted} corrections · {len(kind.records)} records"
                share = share_percent(kind.counted, total)
            else:
                state = "live" if kind.entries else "none"
                counts = f"{kind.entries} entries"
                share = "undefined"
            latest = kind.latest
            if dated and latest is not None:
                latest_text = (
                    f"{esc(latest['event_date'])} "
                    f"{esc(latest['entity_id'])} {esc(latest['event'])}"
                )
            else:
                latest_text = ""
            rows += (
                f"<tr><td>{esc(kind.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest_text}</td>"
                f"<td>{kind.after} after · {kind.undated} undated</td></tr>"
            )
        return (
            "<table><tr><th>Record kind</th><th>State</th>"
            "<th>Corrections</th><th>Share</th>"
            "<th>Latest correction</th><th>Apart</th></tr>" + rows + "</table>"
        )

    def corrections_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._corrections_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        kinds = self._corrections_board_kinds(conn, asof)
        total = sum(k.counted for k in kinds)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "kind",
                "corrections",
                "records",
                "share",
                "latest_date",
                "latest_record",
                "latest_event",
                "after_asof",
                "undated",
            ]
        )
        for kind in kinds:
            latest = kind.latest
            values: list[object] = [
                asof.isoformat(),
                kind.name,
                kind.counted,
                len(kind.records),
                share_percent(kind.counted, total),
                latest["event_date"] if latest is not None else "",
                latest["entity_id"] if latest is not None else "",
                latest["event"] if latest is not None else "",
                kind.after,
                kind.undated,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("corrections-board.csv", out.getvalue())
