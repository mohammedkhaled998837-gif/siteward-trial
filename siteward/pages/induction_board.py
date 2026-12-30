"""Induction board: who still needs acknowledgement, per site.

A view over the visitor induction records, not a second register.
29 CFR 1926.21(b)(2) requires the employer to instruct each
employee in the recognition and avoidance of unsafe conditions
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21).
No federal rule sets a visitor induction form or a validity
period, so the validity in days stays the one the manager entered
for each visitor, and the board is read at a date the manager
enters.  The optional expiring-within window in days is likewise
entered by the manager; no window is assumed or preselected.
An induction dated after the entered date is counted apart as
after as-of and enters no live count; an acknowledgement dated
after it is still pending then.
"""

import csv
import io
from datetime import date
from typing import cast
from urllib.parse import quote

from .board_common import percent_share, window_board_inputs
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .visitor_induction_actions import valid_through

GROUPS = (
    "pending acknowledgement",
    "expired",
    "expires today",
    "in date",
    "withdrawn",
    "after as-of",
)


def board_state(record: Row, asof: date) -> str:
    if date.fromisoformat(record["induction_date"]) > asof:
        return "after as-of"
    if record["withdrawn"]:
        return "withdrawn"
    if record["acknowledgement"] != "acknowledged" or (
        record["ack_date"] and date.fromisoformat(record["ack_date"]) > asof
    ):
        return "pending acknowledgement"
    written = valid_through(record)
    if written.startswith("after "):
        return "in date"
    through = date.fromisoformat(written)
    if through < asof:
        return "expired"
    if through == asof:
        return "expires today"
    return "in date"


def days_pending(record: Row, asof: date) -> int:
    if board_state(record, asof) != "pending acknowledgement":
        return 0
    return max(0, (asof - date.fromisoformat(record["induction_date"])).days)


def days_expired(record: Row, asof: date) -> int:
    if board_state(record, asof) != "expired":
        return 0
    return (asof - date.fromisoformat(valid_through(record))).days


def days_left(record: Row, asof: date) -> int:
    # Only an in-date or expires-today record has days left; every
    # other state exports 0, so the CSV columns never sum a
    # pending, expired or withdrawn record as in date.
    if board_state(record, asof) not in ("in date", "expires today"):
        return 0
    # Counted from the entered validity, so a stored validity
    # past the calendar still counts instead of crashing.
    return (
        int(record["validity_days"])
        + (date.fromisoformat(record["induction_date"]) - asof).days
    )


def board_note(record: Row, asof: date) -> str:
    state = board_state(record, asof)
    if state == "pending acknowledgement":
        return f"waiting {days_pending(record, asof)} days; host to chase"
    if state == "expired":
        return f"expired {days_expired(record, asof)} days ago"
    if state == "expires today":
        return "expires today"
    if state == "in date":
        return f"{days_left(record, asof)} days left"
    return state


def in_date_share(live: int, in_date: int) -> str:
    return percent_share(in_date, live)


class InductionBoardMixin(PageMixin):
    def _induction_board_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT v.*, s.name AS site_name FROM visitor_inductions v "
                "JOIN sites s ON s.id=v.site_id ORDER BY v.id"
            ).fetchall(),
        )

    def _board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, int | None, Response | None]:
        return window_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/induction-board",
            title="Induction board",
            field="within",
            minimum=1,
            descriptor="expiring-within",
        )

    def induction_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, within, bad = self._board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        rows = self._induction_board_rows(conn)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<label>Expiring within days (you choose)</label>"
            f"<input name='within' value='{esc(q.get('within', ''))}'>"
            "<button>Read board</button></form>"
        )
        if asof is None:
            pending = [
                r
                for r in rows
                if not r["withdrawn"] and r["acknowledgement"] != "acknowledged"
            ]
            body = (
                "<h1>Induction board</h1>"
                "<p>Who still needs to acknowledge their "
                "induction, per site, from the "
                "<a href='/visitor-inductions'>visitor induction "
                "records</a>. "
                f"<b>pending acknowledgement: {len(pending)}</b>. "
                "Expiry is measured against the validity in days "
                "entered for each visitor at a date you choose — "
                "enter the as-of date to read the board then; no "
                "validity period or window is assumed.</p>"
                + form
                + self._induction_board_table(pending, None)
            )
            return self.html("Induction board", body)
        counts = {name: 0 for name in GROUPS}
        grouped: dict[str, list[Row]] = {name: [] for name in GROUPS}
        sites: dict[str, dict[str, int]] = {}
        expiring: list[Row] = []
        for r in rows:
            state = board_state(r, asof)
            counts[state] += 1
            grouped[state].append(r)
            if state not in ("withdrawn", "after as-of"):
                site = sites.setdefault(
                    r["site_name"],
                    {
                        "live": 0,
                        "pending": 0,
                        "expired": 0,
                        "expires_today": 0,
                        "in_date": 0,
                    },
                )
                site["live"] += 1
                if state == "pending acknowledgement":
                    site["pending"] += 1
                elif state == "expired":
                    site["expired"] += 1
                elif state == "expires today":
                    site["expires_today"] += 1
                else:
                    site["in_date"] += 1
            if (
                within is not None
                and state in ("in date", "expires today")
                and days_left(r, asof) <= within
            ):
                expiring.append(r)
        grouped["pending acknowledgement"].sort(key=lambda r: -days_pending(r, asof))
        grouped["expired"].sort(key=lambda r: -days_expired(r, asof))
        grouped["in date"].sort(key=lambda r: days_left(r, asof))
        live = sum(
            counts[name] for name in GROUPS if name not in ("withdrawn", "after as-of")
        )
        in_date = counts["in date"] + counts["expires today"]
        site_rows = "".join(
            f"<tr><td>{esc(name)}</td><td>{s['live']}</td>"
            f"<td>{s['pending']}</td><td>{s['expired']}</td>"
            f"<td>{s['expires_today']}</td><td>{s['in_date']}</td>"
            "<td>"
            f"{in_date_share(s['live'], s['in_date'] + s['expires_today'])}"
            "</td></tr>"
            for name, s in sorted(sites.items())
        )
        csv_href = f"/induction-board.csv?asof={quote(asof.isoformat())}"
        if within is not None:
            csv_href += f"&within={within}"
        body = (
            "<h1>Induction board</h1>"
            f"<p>As of {asof.isoformat()}, from the "
            "<a href='/visitor-inductions'>visitor induction "
            "records</a>: pending acknowledgement first, then "
            "expired against the validity entered for each "
            "visitor, expires today, and in date. Record the "
            "acknowledgement on the record screen and the board "
            "moves.</p>"
            f"<div class='card'><b>live: {live}</b>"
            f" · pending acknowledgement: "
            f"{counts['pending acknowledgement']}"
            f" · expired: {counts['expired']}"
            f" · expires today: {counts['expires today']}"
            f" · in date: {counts['in date']}"
            f" · in-date share: {in_date_share(live, in_date)}"
            f" · withdrawn: {counts['withdrawn']}"
            f" · after as-of: {counts['after as-of']}</div>"
            + form
            + "<h2>Per site</h2>"
            "<table><tr><th>Site</th><th>Live</th><th>Pending</th>"
            "<th>Expired</th><th>Expires today</th><th>In date</th>"
            "<th>In-date share</th></tr>"
            + (site_rows or "<tr><td>none</td></tr>")
            + "</table>"
            f"<p><a href='{csv_href}'>Download board CSV</a></p>"
        )
        if within is not None:
            body += (
                f"<h2>expiring within {within} days: "
                f"{len(expiring)}</h2>" + self._induction_board_table(expiring, asof)
            )
        for name in GROUPS:
            body += f"<h2>{name} ({counts[name]})</h2>" + (
                self._induction_board_table(grouped[name], asof)
            )
        return self.html("Induction board", body)

    def _induction_board_table(self, rows: list[Row], asof: date | None) -> str:
        out = (
            "<table><tr><th>ID</th><th>Visitor</th>"
            "<th>Organisation</th><th>Site</th><th>Host</th>"
            "<th>Induction</th><th>Valid through</th><th></th></tr>"
        )
        for r in rows:
            note = board_note(r, asof) if asof is not None else "pending"
            out += (
                f"<tr><td><a href='/visitor-inductions/{r['id']}'>"
                f"{esc(r['induction_id'])}</a></td>"
                f"<td>{esc(r['visitor_name'])}</td>"
                f"<td>{esc(r['organisation'])}</td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['host_name'])}</td>"
                f"<td>{esc(r['induction_date'])}</td>"
                f"<td>{valid_through(r)}</td>"
                f"<td>{esc(note)}</td></tr>"
            )
        return out + ("" if rows else "<tr><td>none</td></tr>") + "</table>"

    def induction_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, within, bad = self._board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "induction_id",
                "visitor_name",
                "organisation",
                "site",
                "host_name",
                "inductor",
                "induction_date",
                "escort",
                "acknowledgement",
                "valid_through",
                "board_state",
                "days_pending",
                "days_expired",
                "days_left",
                "board_note",
                "asof",
                "within_days",
            ]
        )
        rows = self._induction_board_rows(conn)
        rows.sort(
            key=lambda r: (
                GROUPS.index(board_state(r, asof)),
                -days_pending(r, asof),
                -days_expired(r, asof),
                days_left(r, asof),
            )
        )
        for r in rows:
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["induction_id"],
                        r["visitor_name"],
                        r["organisation"],
                        r["site_name"],
                        r["host_name"],
                        r["inductor"],
                        r["induction_date"],
                        r["escort"],
                        r["acknowledgement"],
                        valid_through(r),
                        board_state(r, asof),
                        str(days_pending(r, asof)),
                        str(days_expired(r, asof)),
                        str(days_left(r, asof)),
                        board_note(r, asof),
                        asof.isoformat(),
                        "" if within is None else str(within),
                    )
                ]
            )
        return self.download("induction-board.csv", out.getvalue())
