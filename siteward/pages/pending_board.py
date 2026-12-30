"""Pending-import board: waiting uploads per kind at a date.

A view over the pending-import register, not a second register.
Every import error is reported at once with line numbers and a
file with errors imports nothing unless the manager explicitly
confirms importing only the valid rows; each upload waiting for
that confirmation is its own pending file (README, Import).
The board is read at an as-of date the manager enters and
nothing is assumed or preselected. Per kind (roster, hours, and
any other kind recorded) it shows the uploads that had arrived
by then, still held (the file content is kept, as now
recorded), and settled (the content was cleared when the valid
rows were confirmed, as now recorded — no settled date is
stored, so none is claimed), the held share in Decimal
(undefined when none had arrived by then), the oldest held
file with its upload date and days waiting at the entered
date, and how many held files were semicolon-delimited.
Uploads after the entered date enter no count. No confirmation
deadline is built in. Confirming a waiting file on the Import
screen moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell

_KINDS = ("roster", "hours")


class _Kind:
    def __init__(self, name: str) -> None:
        self.name = name
        self.uploads = 0
        self.held = 0
        self.settled = 0
        self.held_semicolon = 0
        self.oldest_file = ""
        self.oldest_date = ""
        self.oldest_key: tuple[str, int] = ("9999-12-31", 0)

    @property
    def share(self) -> str:
        return _share(self.held, self.uploads)


class PendingBoardMixin(BoardCommonMixin):
    def _pending_board_kinds(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Kind], int]:
        kinds: dict[str, _Kind] = {name: _Kind(name) for name in _KINDS}
        rows = list(conn.execute("SELECT * FROM pending_imports ORDER BY id"))
        for row in rows:
            kinds.setdefault(str(row["kind"]), _Kind(str(row["kind"])))
        after = 0
        for row in rows:
            if asof is not None and row["created_date"] > asof.isoformat():
                after += 1
                continue
            kind = kinds[str(row["kind"])]
            kind.uploads += 1
            if row["content"]:
                kind.held += 1
                if row["delimiter"] == ";":
                    kind.held_semicolon += 1
                key = (str(row["created_date"]), int(row["id"]))
                if key < kind.oldest_key:
                    kind.oldest_key = key
                    kind.oldest_file = str(row["filename"])
                    kind.oldest_date = str(row["created_date"])
            else:
                kind.settled += 1
        ordered = [kinds[name] for name in _KINDS]
        ordered += [kinds[name] for name in sorted(kinds) if name not in _KINDS]
        return ordered, after

    def _pending_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Pending-import board",
            href="/pending-board",
        )

    def pending_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._pending_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        kinds, after = self._pending_board_kinds(conn, asof)
        uploads = sum(k.uploads for k in kinds)
        held = sum(k.held for k in kinds)
        settled = sum(k.settled for k in kinds)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Pending-import board</h1>"
            "<p>Waiting uploads per kind, from the "
            "<a href='/import'>import screen</a>: a file with "
            "errors imports nothing until you confirm importing "
            "only its valid rows, and each waiting upload is its "
            "own pending file. Held and settled are as now "
            "recorded (no settled date is stored). No deadline "
            "is built in; the as-of date is yours to enter. "
            "Confirm a waiting file on the import screen and "
            "the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which uploads "
                "had arrived by then; no date is assumed.</p>"
                f"<div class='card'><b>kinds: {len(kinds)}</b>"
                f" · uploads: {uploads}"
                f" · held: {held}"
                f" · settled: {settled}</div>"
                + form
                + self._pending_board_table(kinds, None)
            )
            return self.html("Pending-import board", body)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>kinds: {len(kinds)}</b>"
            f" · uploads: {uploads}"
            f" · held: {held}"
            f" · settled: {settled}"
            f" · held share: {_share(held, uploads)}"
            f" · uploaded after as-of: {after}</div>"
            + form
            + f"<p><a href='/pending-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._pending_board_table(kinds, asof)
        )
        return self.html("Pending-import board", body)

    def _pending_board_table(self, kinds: list[_Kind], asof: date | None) -> str:
        rows = ""
        for kind in kinds:
            if kind.uploads == 0:
                state = "none uploaded"
            elif kind.held:
                state = "waiting"
            else:
                state = "none waiting"
            counts = (
                f"{kind.uploads} uploads · {kind.held} held · "
                f"{kind.settled} settled · "
                f"{kind.held_semicolon} held semicolon"
            )
            share = "undefined" if asof is None else kind.share
            oldest = ""
            if kind.oldest_file and asof is not None:
                waiting = (asof - date.fromisoformat(kind.oldest_date)).days
                oldest = (
                    f"{esc(kind.oldest_file)} uploaded "
                    f"{esc(kind.oldest_date)}, waiting {waiting} days"
                )
            elif kind.oldest_file:
                oldest = f"{esc(kind.oldest_file)} uploaded {esc(kind.oldest_date)}"
            rows += (
                f"<tr><td>{esc(kind.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td></tr>"
            )
        return (
            "<table><tr><th>Kind</th><th>State</th>"
            "<th>Pending imports</th><th>Held share</th>"
            "<th>Oldest held</th></tr>" + rows + "</table>"
        )

    def pending_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._pending_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        kinds, _after = self._pending_board_kinds(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "kind",
                "uploads",
                "held",
                "settled",
                "held_share",
                "held_semicolon",
                "oldest_held_file",
                "oldest_held_uploaded",
                "oldest_held_waiting_days",
            ]
        )
        for kind in kinds:
            waiting: object = ""
            if kind.oldest_file:
                waiting = (asof - date.fromisoformat(kind.oldest_date)).days
            values: list[object] = [
                asof.isoformat(),
                kind.name,
                kind.uploads,
                kind.held,
                kind.settled,
                kind.share,
                kind.held_semicolon,
                kind.oldest_file,
                kind.oldest_date,
                waiting,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("pending-board.csv", out.getvalue())
