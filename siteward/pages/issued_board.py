"""Issued-reports board: report kinds at a date.

A view over the issued-reports register, not a second register.
An issued report is frozen as issued; a period is superseded
only by a new version with a written reason, and a withdrawn
version keeps its reason (README, Month-end). The board is read
at an as-of date the manager enters and nothing is assumed or
preselected. Per kind (monthly, quarterly, annual, owner, and
any other kind recorded) it shows the reports issued by then,
standing (not withdrawn and not superseded by a version issued
by then), superseded, and withdrawn, the standing share in
Decimal (undefined when none was issued by then), and the
latest standing period, version, and issuer. No withdrawal date
is stored, so withdrawn is the flag as now recorded, named as
such; reports issued after the entered date enter no count.
Issuing, superseding, or withdrawing a report on the report
screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell

_KINDS = ("monthly", "quarterly", "annual", "owner")


class _Kind:
    def __init__(self, name: str) -> None:
        self.name = name
        self.issued = 0
        self.standing = 0
        self.superseded = 0
        self.withdrawn = 0
        self.latest_period = ""
        self.latest_version = ""
        self.latest_by = ""
        self.latest_date = ""
        self.latest_key: tuple[str, int, int] = ("", 0, 0)

    @property
    def share(self) -> str:
        return _share(self.standing, self.issued)


class IssuedBoardMixin(BoardCommonMixin):
    def _issued_board_kinds(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Kind], int]:
        kinds: dict[str, _Kind] = {name: _Kind(name) for name in _KINDS}
        rows = list(conn.execute("SELECT * FROM issued_reports ORDER BY id"))
        for row in rows:
            kinds.setdefault(str(row["kind"]), _Kind(str(row["kind"])))
        superseded_ids = {
            int(row["supersedes_id"])
            for row in rows
            if row["supersedes_id"] is not None
            and (asof is None or row["issued_date"] <= asof.isoformat())
        }
        after = 0
        for row in rows:
            if asof is not None and row["issued_date"] > asof.isoformat():
                after += 1
                continue
            kind = kinds[str(row["kind"])]
            kind.issued += 1
            if row["withdrawn"]:
                kind.withdrawn += 1
            elif int(row["id"]) in superseded_ids:
                kind.superseded += 1
            else:
                kind.standing += 1
                period = f"{row['period_start']} to {row['period_end']}"
                key = (
                    str(row["period_end"]),
                    int(row["version"]),
                    int(row["id"]),
                )
                if key > kind.latest_key:
                    kind.latest_key = key
                    kind.latest_period = period
                    kind.latest_version = str(row["version"])
                    kind.latest_by = str(row["issued_by"])
                    kind.latest_date = str(row["issued_date"])
        ordered = [kinds[name] for name in _KINDS]
        ordered += [kinds[name] for name in sorted(kinds) if name not in _KINDS]
        return ordered, after

    def _issued_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Issued-reports board",
            href="/issued-board",
        )

    def issued_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._issued_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        kinds, after = self._issued_board_kinds(conn, asof)
        issued = sum(k.issued for k in kinds)
        standing = sum(k.standing for k in kinds)
        superseded = sum(k.superseded for k in kinds)
        withdrawn = sum(k.withdrawn for k in kinds)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Issued-reports board</h1>"
            "<p>Issued reports per kind, from the "
            "<a href='/reports'>month-end reports</a>: the reports "
            "issued by the date you enter, standing, superseded by "
            "a newer version, or withdrawn as now recorded (no "
            "withdrawal date is stored). No period or deadline is "
            "built in; the as-of date is yours to enter. Issue, "
            "supersede, or withdraw a report on the report screens "
            "and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which reports "
                "were issued by then; no date is assumed.</p>"
                f"<div class='card'><b>kinds: {len(kinds)}</b>"
                f" · issued: {issued}"
                f" · standing: {standing}"
                f" · superseded: {superseded}"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._issued_board_table(kinds, None)
            )
            return self.html("Issued-reports board", body)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>kinds: {len(kinds)}</b>"
            f" · issued: {issued}"
            f" · standing: {standing}"
            f" · superseded: {superseded}"
            f" · withdrawn: {withdrawn}"
            f" · standing share: {_share(standing, issued)}"
            f" · issued after as-of: {after}</div>"
            + form
            + f"<p><a href='/issued-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._issued_board_table(kinds, asof)
        )
        return self.html("Issued-reports board", body)

    def _issued_board_table(self, kinds: list[_Kind], asof: date | None) -> str:
        rows = ""
        for kind in kinds:
            if kind.issued == 0:
                state = "none issued"
            elif kind.standing:
                state = "standing"
            else:
                state = "none standing"
            counts = (
                f"{kind.issued} issued · {kind.standing} standing · "
                f"{kind.superseded} superseded · {kind.withdrawn} withdrawn"
            )
            share = "undefined" if asof is None else kind.share
            latest = ""
            if kind.latest_period:
                latest = (
                    f"{esc(kind.latest_period)} version "
                    f"{esc(kind.latest_version)} by {esc(kind.latest_by)} "
                    f"on {esc(kind.latest_date)}"
                )
            rows += (
                f"<tr><td>{esc(kind.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Kind</th><th>State</th>"
            "<th>Issued reports</th><th>Standing share</th>"
            "<th>Latest standing</th></tr>" + rows + "</table>"
        )

    def issued_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._issued_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        kinds, _after = self._issued_board_kinds(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "kind",
                "issued",
                "standing",
                "superseded",
                "withdrawn",
                "standing_share",
                "latest_standing_period",
                "latest_standing_version",
                "latest_standing_issued_by",
                "latest_standing_issued_date",
            ]
        )
        for kind in kinds:
            values: list[object] = [
                asof.isoformat(),
                kind.name,
                kind.issued,
                kind.standing,
                kind.superseded,
                kind.withdrawn,
                kind.share,
                kind.latest_period,
                kind.latest_version,
                kind.latest_by,
                kind.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("issued-board.csv", out.getvalue())
