"""Import board: applied batches per kind at an entered date.

A view over the import batches the Import screen records, not a
second register. Every applied file is a numbered batch
identified by its content hash, applying the same file again is
rejected, and a batch can be reversed from the Import screen
(README, Import); the board invents no date, and the as-of date
is entered by the manager, never assumed. Per kind it counts
batches applied on or before the entered date, standing (not
reversed by then — a reversal dated after the entered date
still stood then), reversed by then, the standing rows those
batches imported, and the latest standing file by name and
date, with the standing share in Decimal (undefined when no
batch was applied by then). Batches applied after the entered
date count apart and enter no dated count. Importing a file or
reversing a batch on the Import screen moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


def _parse_asof(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


class _Kind:
    def __init__(self, name: str) -> None:
        self.name = name
        self.total = 0
        self.applied = 0
        self.standing = 0
        self.reversed = 0
        self.standing_rows = 0
        self.latest_file = ""
        self.latest_date = ""


class ImportBoardMixin(BoardCommonMixin):
    def _import_board_kinds(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Kind], int, int]:
        kinds: dict[str, _Kind] = {}
        total = 0
        after = 0
        rows = conn.execute(
            "SELECT * FROM applied_files ORDER BY applied_date, id"
        ).fetchall()
        for row in rows:
            total += 1
            kind = kinds.setdefault(str(row["kind"]), _Kind(str(row["kind"])))
            kind.total += 1
            if asof is None:
                continue
            applied = str(row["applied_date"] or "")
            if not applied or applied > asof.isoformat():
                after += 1
                continue
            kind.applied += 1
            reversed_on = str(row["reversed_date"] or "")
            if reversed_on and reversed_on <= asof.isoformat():
                kind.reversed += 1
            else:
                kind.standing += 1
                kind.standing_rows += int(row["rows_imported"])
                kind.latest_file = str(row["filename"] or "")
                kind.latest_date = applied
        return sorted(kinds.values(), key=lambda k: k.name), total, after

    def _import_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_value(
            q,
            csv_export=csv_export,
            title="Import board",
            href="/import-board",
            param="asof",
            parse=_parse_asof,
            empty_message=(
                "asof is empty; enter the as-of date "
                "(YYYY-MM-DD) the board CSV is read "
                "for — it is named in every row."
            ),
            invalid_message=lambda text: (
                f"asof '{text}' is not a date; enter the "
                "as-of date (YYYY-MM-DD) to read the "
                "board for. No counts are shown for it."
            ),
        )

    def import_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._import_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        kinds, total, after = self._import_board_kinds(conn, asof)
        form = (
            "<form method='get' class='card'><h2>Read the board for</h2>"
            "<label>As-of date (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Import board</h1>"
            "<p>Import batches per kind, from the "
            "<a href='/import'>Import screen</a>: applied by the "
            "date you enter, standing or reversed by then, and "
            "the rows the standing batches imported. No date is "
            "assumed. Import a file or reverse a batch on the "
            "Import screen and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which batches "
                "stood then; no date is assumed.</p>"
                f"<div class='card'><b>batches: {total}</b>"
                " · standing share: undefined</div>"
                + form
                + self._import_board_table(kinds, None)
            )
            return self.html("Import board", body)
        applied = sum(k.applied for k in kinds)
        standing = sum(k.standing for k in kinds)
        reversed_count = sum(k.reversed for k in kinds)
        standing_rows = sum(k.standing_rows for k in kinds)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>kinds: {len(kinds)}</b>"
            f" · applied: {applied}"
            f" · standing: {standing}"
            f" · reversed: {reversed_count}"
            f" · standing rows: {standing_rows}"
            f" · standing share: {_share(standing, applied)}"
            f" · applied after: {after}</div>"
            + form
            + f"<p><a href='/import-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._import_board_table(kinds, asof)
        )
        return self.html("Import board", body)

    def _import_board_table(self, kinds: list[_Kind], asof: date | None) -> str:
        rows = ""
        for kind in kinds:
            if asof is None:
                detail = f"{kind.total} batches · enter a date"
                latest = ""
            else:
                detail = (
                    f"applied {kind.applied} · standing "
                    f"{kind.standing} · reversed {kind.reversed} · "
                    f"standing rows {kind.standing_rows} · share "
                    f"{_share(kind.standing, kind.applied)}"
                )
                latest = (
                    f"{esc(kind.latest_file)} on {esc(kind.latest_date)}"
                    if kind.latest_file
                    else "no standing batch"
                )
            rows += (
                f"<tr><td>{esc(kind.name)}</td>"
                f"<td>{esc(detail)}</td>"
                f"<td>{latest}</td></tr>"
            )
        if not kinds:
            rows = "<tr><td colspan='3'>No import batches recorded.</td></tr>"
        return (
            "<table><tr><th>Kind</th><th>Batches</th>"
            "<th>Latest standing file</th></tr>" + rows + "</table>"
        )

    def import_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._import_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        kinds, _total, _after = self._import_board_kinds(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "kind",
                "applied",
                "standing",
                "reversed",
                "standing_rows",
                "standing_share",
                "latest_standing_file",
                "latest_standing_date",
            ]
        )
        for kind in kinds:
            values: list[object] = [
                asof.isoformat(),
                kind.name,
                kind.applied,
                kind.standing,
                kind.reversed,
                kind.standing_rows,
                _share(kind.standing, kind.applied),
                kind.latest_file,
                kind.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("import-board.csv", out.getvalue())
