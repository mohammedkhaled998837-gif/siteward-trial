"""Matrix board: required-topic coverage per topic at a date.

A view over the training matrix, not a second register.
29 CFR 1926.21(b)(2) requires instruction in recognising and
avoiding unsafe conditions
(https://www.osha.gov/laws-regs/regulations/standardnumber/
1926/1926.21); it sets no universal refresher interval, so
each topic's manager-entered interval and basis decide, as on
the Training matrix screen. The board is read at a date the
manager enters; nothing is assumed or preselected. Per live
topic it counts every worker current, expired, or missing at
that date — a cell takes the latest active training record
trained on or before the date, expiry is the earlier of that
date plus the entered interval and the record's card/OSHA
expiry date, and no such record is missing, never
current — with the coverage share in Decimal (undefined when
there are no cells). A worker whose recorded hire date is
after the entered date was not employed then and enters no
cell; a blank hire date is unknown and stays counted.
Withdrawn requirements and records
trained after the entered date are counted apart, and the
oldest expired cell and the next expiry are named. Correcting
a requirement on the matrix screen moves the board.
"""

import csv
import io
from datetime import date
from typing import TypedDict
from urllib.parse import quote

from .. import importing
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell
from .training_matrix import matrix_cell_expiry

identity_key = importing.identity_key


class _TopicRow(TypedDict):
    topic: str
    interval_days: int
    basis: str
    workers: int
    current: int
    expired: int
    missing: int


class MatrixBoardMixin(BoardCommonMixin):
    def _matrix_board_data(
        self, conn: Connection, asof: date
    ) -> tuple[list[_TopicRow], int, int, list[tuple[date, str, str]], int]:
        reqs = conn.execute(
            "SELECT * FROM training_requirements WHERE withdrawn=0 ORDER BY topic, id"
        ).fetchall()
        withdrawn = conn.execute(
            "SELECT COUNT(*) FROM training_requirements WHERE withdrawn=1"
        ).fetchone()[0]
        workers = conn.execute(
            "SELECT * FROM workers WHERE hire_date='' OR hire_date<=? "
            "ORDER BY employee_id",
            (asof.isoformat(),),
        ).fetchall()
        records = conn.execute(
            "SELECT * FROM training_records WHERE withdrawn=0"
            " AND superseded_by='' ORDER BY training_date, id"
        ).fetchall()
        latest: dict[tuple[str, str], Row] = {}
        after = 0
        for r in records:
            if str(r["training_date"]) > asof.isoformat():
                after += 1
                continue
            latest[(r["worker_id"], identity_key(r["topic"]))] = r
        rows: list[_TopicRow] = []
        expired_cells: list[tuple[date, str, str]] = []
        current_expiries: list[tuple[date, str, str]] = []
        for req in reqs:
            counts = {"current": 0, "expired": 0, "missing": 0}
            for w in workers:
                rec = latest.get((w["employee_id"], identity_key(req["topic"])))
                if rec is None:
                    counts["missing"] += 1
                    continue
                expiry = matrix_cell_expiry(rec, int(req["interval_days"]))
                if expiry < asof:
                    counts["expired"] += 1
                    expired_cells.append(
                        (expiry, str(w["full_name"]), str(req["topic"]))
                    )
                else:
                    counts["current"] += 1
                    current_expiries.append(
                        (expiry, str(req["topic"]), str(w["full_name"]))
                    )
            rows.append(
                {
                    "topic": str(req["topic"]),
                    "interval_days": int(req["interval_days"]),
                    "basis": str(req["basis"]),
                    "workers": len(workers),
                    "current": counts["current"],
                    "expired": counts["expired"],
                    "missing": counts["missing"],
                }
            )
        named = sorted(expired_cells)[:1] + sorted(current_expiries)[:1]
        return rows, int(withdrawn), after, named, len(workers)

    def _matrix_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Matrix board",
            href="/matrix-board",
        )

    def matrix_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._matrix_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        workers = conn.execute("SELECT COUNT(*) FROM workers").fetchone()[0]
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Matrix board</h1>"
            "<p>Every live required topic from the "
            "<a href='/training-matrix'>Training matrix</a> at the "
            "date you enter: workers current, expired, or missing "
            "on the manager-entered interval, with the coverage "
            "share. Correct a requirement on the matrix screen "
            "and the board moves.</p>"
        )
        if asof is None:
            recorded = conn.execute(
                "SELECT topic FROM training_requirements "
                "WHERE withdrawn=0 ORDER BY topic, id"
            ).fetchall()
            stub_rows = "".join(
                f"<tr><td>{esc(topic)}</td><td>{workers} workers</td></tr>"
                for (topic,) in recorded
            )
            body = (
                intro + "<p>Enter the as-of date to read the "
                "coverage standing then; no date is assumed. One "
                "row per live topic; the worker count is the same "
                "distinct workers on every row, counted once in "
                "the header — do not add the rows.</p>"
                f"<div class='card'><b>topics: {len(recorded)}</b>"
                f" · workers: {workers} (distinct, counted once — "
                "do not add the per-topic worker counts)"
                " · coverage: undefined</div>"
                + form
                + "<table><tr><th>Topic</th><th>Workers</th></tr>"
                + stub_rows
                + "</table>"
            )
            return self.html("Matrix board", body)
        rows, withdrawn, after, named, workers = self._matrix_board_data(conn, asof)
        cells = sum(r["workers"] for r in rows)
        current = sum(r["current"] for r in rows)
        expired = sum(r["expired"] for r in rows)
        missing = sum(r["missing"] for r in rows)
        named_text = ""
        if named and expired:
            expiry, name, topic = named[0]
            named_text += (
                f" · oldest expired: {esc(name)} {esc(topic)} ({expiry.isoformat()})"
            )
        if len(named) > 1 or (named and not expired):
            expiry, topic, _name = named[-1]
            named_text += f" · next expiry: {esc(topic)} ({expiry.isoformat()})"
        table_rows = "".join(
            f"<tr><td>{esc(r['topic'])}</td>"
            f"<td>{r['interval_days']}</td>"
            f"<td>{esc(r['basis'])}</td>"
            f"<td>{r['workers']}</td><td>{r['current']}</td>"
            f"<td>{r['expired']}</td><td>{r['missing']}</td>"
            f"<td>{_share(int(r['current']), int(r['workers']))}</td></tr>"
            for r in rows
        )
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>topics: {len(rows)}</b>"
            f" · workers: {workers}"
            f" · cells: {cells}"
            f" · current: {current}"
            f" · expired: {expired}"
            f" · missing: {missing}"
            f" · coverage: {_share(current, cells)}"
            f" · withdrawn requirements: {withdrawn}"
            f" · records after as-of: {after}"
            f"{named_text}</div>"
            + form
            + f"<p><a href='/matrix-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>"
            "<table><tr><th>Topic</th><th>Interval days</th>"
            "<th>Basis</th><th>Workers</th><th>Current</th>"
            "<th>Expired</th><th>Missing</th><th>Coverage</th></tr>"
            + table_rows
            + "</table>"
        )
        return self.html("Matrix board", body)

    def matrix_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._matrix_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        rows, _withdrawn, _after, _named, _workers = self._matrix_board_data(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "topic",
                "interval_days",
                "basis",
                "workers",
                "current",
                "expired",
                "missing",
                "coverage",
            ]
        )
        for r in rows:
            values: list[object] = [
                asof.isoformat(),
                r["topic"],
                r["interval_days"],
                r["basis"],
                r["workers"],
                r["current"],
                r["expired"],
                r["missing"],
                _share(r["current"], r["workers"]),
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("matrix-board.csv", out.getvalue())
