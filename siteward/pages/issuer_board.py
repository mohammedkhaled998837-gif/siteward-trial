"""Issuer board: issued reports per issuer as recorded.

A view over the issued-reports register, not a second register.
Issue freezes a report under the safety manager's name, and a
correction after issue is a new version beside the frozen one,
only with a written reason (README, Month-end); that text sets
no issuer quota or deadline, so issuers are read exactly as
recorded on each frozen version and nothing is assumed or
preselected. The issued-reports board reads the same reports
per kind; this board reads them grouped by issuer across every
kind.

The board is read at an as-of date the manager enters. Per
issuer it shows the reports issued by then, standing (not
withdrawn and not superseded by a version issued by then),
superseded, and withdrawn, the standing share in Decimal
(undefined when none was issued by then), the kinds touched,
and the latest standing kind, period, version, and date. No
withdrawal date is stored, so withdrawn is the flag as now
recorded, named as such; reports issued after the entered date
count apart and enter no dated count, and an issuer with none
issued by then is named none by then. Issuing, superseding, or
withdrawing a report on the report screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Issuer:
    def __init__(self, name: str) -> None:
        self.name = name
        self.issued = 0
        self.standing = 0
        self.superseded = 0
        self.withdrawn = 0
        self.kinds: set[str] = set()
        self.latest_kind = ""
        self.latest_period = ""
        self.latest_version = ""
        self.latest_date = ""
        self.latest_key: tuple[str, int, int] = ("", 0, 0)

    @property
    def share(self) -> str:
        return _share(self.standing, self.issued)


class IssuerBoardMixin(BoardCommonMixin):
    def _issuer_board_rows(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Issuer], int]:
        issuers: dict[str, _Issuer] = {}
        rows = list(conn.execute("SELECT * FROM issued_reports ORDER BY id"))
        for row in rows:
            # One issuer respelled with different case or spacing
            # is the same row, never two splitting its reports;
            # the first recorded spelling stays the row name.
            issuers.setdefault(
                identity_key(str(row["issued_by"])),
                _Issuer(str(row["issued_by"])),
            )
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
            issuer = issuers[identity_key(str(row["issued_by"]))]
            issuer.issued += 1
            issuer.kinds.add(identity_key(str(row["kind"])))
            if row["withdrawn"]:
                issuer.withdrawn += 1
            elif int(row["id"]) in superseded_ids:
                issuer.superseded += 1
            else:
                issuer.standing += 1
                key = (
                    str(row["period_end"]),
                    int(row["version"]),
                    int(row["id"]),
                )
                if key > issuer.latest_key:
                    issuer.latest_key = key
                    issuer.latest_kind = str(row["kind"])
                    issuer.latest_period = (
                        f"{row['period_start']} to {row['period_end']}"
                    )
                    issuer.latest_version = str(row["version"])
                    issuer.latest_date = str(row["issued_date"])
        return list(issuers.values()), after

    def _issuer_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Issuer board",
            href="/issuer-board",
        )

    def issuer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._issuer_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        issuers, after = self._issuer_board_rows(conn, asof)
        issued = sum(i.issued for i in issuers)
        standing = sum(i.standing for i in issuers)
        superseded = sum(i.superseded for i in issuers)
        withdrawn = sum(i.withdrawn for i in issuers)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Issuer board</h1>"
            "<p>Issued reports per issuer, from the "
            "<a href='/reports'>month-end reports</a>: issuers read "
            "exactly as recorded on each frozen version, the "
            "reports issued by the date you enter, standing, "
            "superseded by a newer version, or withdrawn as now "
            "recorded (no withdrawal date is stored). No issuer "
            "quota or deadline is built in; the as-of date is "
            "yours to enter. Issue, supersede, or withdraw a "
            "report on the report screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(standing, issued)
        summary = (
            f"<div class='card'><b>issuers: {len(issuers)}</b>"
            f" · issued: {issued}"
            f" · standing: {standing}"
            f" · superseded: {superseded}"
            f" · withdrawn: {withdrawn}"
            f" · standing share: {share}"
            f" · issued after as-of: {after}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which reports "
                "were issued by then; no date is assumed.</p>"
                + summary
                + form
                + self._issuer_board_table(issuers, None)
            )
            return self.html("Issuer board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/issuer-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._issuer_board_table(issuers, asof)
        )
        return self.html("Issuer board", body)

    def _issuer_board_table(self, issuers: list[_Issuer], asof: date | None) -> str:
        rows = ""
        for issuer in issuers:
            if issuer.issued == 0:
                state = "none by then"
            elif issuer.standing:
                state = "standing"
            else:
                state = "none standing"
            counts = (
                f"{issuer.issued} issued · {issuer.standing} standing · "
                f"{issuer.superseded} superseded · {issuer.withdrawn} "
                f"withdrawn · {len(issuer.kinds)} kinds"
            )
            share = "undefined" if asof is None else issuer.share
            latest = ""
            if issuer.latest_period:
                latest = (
                    f"{esc(issuer.latest_kind)} {esc(issuer.latest_period)} "
                    f"version {esc(issuer.latest_version)} "
                    f"on {esc(issuer.latest_date)}"
                )
            rows += (
                f"<tr><td>{esc(issuer.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Issuer</th><th>State</th>"
            "<th>Issued reports</th><th>Standing share</th>"
            "<th>Latest standing</th></tr>" + rows + "</table>"
        )

    def issuer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._issuer_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        issuers, _after = self._issuer_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "issuer",
                "issued",
                "standing",
                "superseded",
                "withdrawn",
                "standing_share",
                "kinds",
                "latest_standing_kind",
                "latest_standing_period",
                "latest_standing_version",
                "latest_standing_issued_date",
            ]
        )
        for issuer in issuers:
            values: list[object] = [
                asof.isoformat(),
                issuer.name,
                issuer.issued,
                issuer.standing,
                issuer.superseded,
                issuer.withdrawn,
                issuer.share,
                len(issuer.kinds),
                issuer.latest_kind,
                issuer.latest_period,
                issuer.latest_version,
                issuer.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("issuer-board.csv", out.getvalue())
