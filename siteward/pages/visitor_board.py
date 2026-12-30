"""Visitor board: who is on site, per site, at an entered moment.

A view over the visitor/contractor entry log, not a second
register.  No federal rule sets a visitor log or an induction
form; 29 CFR 1926.21(b)(2) requires instructing employees in
the recognition and avoidance of unsafe conditions
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21),
and the gate log this board reads is the manager's own record
built on that duty.  The board computes its states at an as-of
moment the manager enters, never from a hidden clock, and no
visit length is assumed: overdue is measured against the
expected departure entered for each visit.  An entry signed
out after the as-of moment still counts as on site then, so
the board answers who was on site at that moment for an
evacuation headcount; signing out on the entry screen moves
the board.
"""

import csv
import io
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import cast
from urllib.parse import quote

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .visitors_actions import _FMT, _moment

GROUPS = (
    "overdue on site",
    "on site",
    "departed",
    "not yet entered",
    "withdrawn",
)


def board_state(entry: Row, asof: datetime) -> str:
    if entry["withdrawn"]:
        return "withdrawn"
    entered = _moment(entry["entry_at"])
    if entered is None or entered > asof:
        return "not yet entered"
    if entry["departed_at"]:
        departed = _moment(entry["departed_at"])
        if departed is not None and departed <= asof:
            return "departed"
    expected = _moment(entry["expected_departure"])
    if expected is not None and expected < asof:
        return "overdue on site"
    return "on site"


def minutes_overdue(entry: Row, asof: datetime) -> int:
    # Only an overdue-on-site entry is overdue; a departed,
    # not-yet-entered or withdrawn entry exports 0, so the CSV
    # column sums to the board's overdue minutes.
    if board_state(entry, asof) != "overdue on site":
        return 0
    expected = _moment(entry["expected_departure"])
    if expected is None or expected >= asof:
        return 0
    return int((asof - expected).total_seconds() // 60)


def minutes_left(entry: Row, asof: datetime) -> int:
    # Only an on-site entry has minutes left; every other state
    # exports 0.
    if board_state(entry, asof) != "on site":
        return 0
    expected = _moment(entry["expected_departure"])
    if expected is None or expected < asof:
        return 0
    return int((expected - asof).total_seconds() // 60)


def board_note(entry: Row, asof: datetime) -> str:
    state = board_state(entry, asof)
    if state == "overdue on site":
        return f"{minutes_overdue(entry, asof)} minutes overdue; call the host"
    if state == "on site":
        return f"{minutes_left(entry, asof)} minutes left"
    if state == "departed":
        return f"out {entry['departed_at']}"
    if state == "not yet entered":
        return f"expected in {entry['entry_at']}"
    return "withdrawn"


def overdue_share(on_site: int, overdue: int) -> str:
    if on_site == 0:
        return "undefined"
    share = (Decimal(overdue) * 100 / Decimal(on_site)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return f"{share}%"


class VisitorBoardMixin(PageMixin):
    def _visitor_board_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT v.*, s.name AS site_name FROM visitor_entries v "
                "JOIN sites s ON s.id=v.site_id "
                "ORDER BY v.expected_departure, v.id"
            ).fetchall(),
        )

    def _board_asof(self, q: Fields) -> tuple[datetime | None, Response | None]:
        text = q.get("asof", "").strip()
        if not text:
            return None, None
        asof = _moment(text)
        if asof is None:
            body = (
                self.errors_block(
                    [
                        (
                            f"asof '{text}' is not a valid YYYY-MM-DD HH:MM "
                            "moment; enter the moment to read the board at. "
                            "No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/visitor-board'>Visitor board</a></p>"
            )
            return None, self.html("Visitor board", body)
        return asof, None

    def visitor_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._board_asof(q)
        if bad is not None:
            return bad
        rows = self._visitor_board_rows(conn)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD HH:MM)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        if asof is None:
            not_out = [r for r in rows if not r["withdrawn"] and not r["departed_at"]]
            body = (
                "<h1>Visitor board</h1>"
                "<p>Who is on site, per site, from the "
                "<a href='/visitors'>visitor entry log</a>. "
                f"<b>not signed out: {len(not_out)}</b>. Overdue is "
                "measured against each visit's entered expected "
                "departure at a moment you choose — enter the "
                "as-of moment to read the board then; no clock is "
                "assumed.</p>" + form + self._board_table(not_out, None)
            )
            return self.html("Visitor board", body)
        counts = {name: 0 for name in GROUPS}
        grouped: dict[str, list[Row]] = {name: [] for name in GROUPS}
        sites: dict[str, dict[str, object]] = {}
        for r in rows:
            state = board_state(r, asof)
            counts[state] += 1
            grouped[state].append(r)
            if state in ("overdue on site", "on site"):
                site = sites.setdefault(
                    r["site_name"],
                    {"on": 0, "overdue": 0, "hosts": set(), "companies": set()},
                )
                site["on"] = cast(int, site["on"]) + 1
                if state == "overdue on site":
                    site["overdue"] = cast(int, site["overdue"]) + 1
                cast(set[str], site["hosts"]).add(r["host"].strip().lower())
                cast(set[str], site["companies"]).add(r["company"].strip().lower())
        grouped["overdue on site"].sort(key=lambda r: -minutes_overdue(r, asof))
        on_site = counts["overdue on site"] + counts["on site"]
        site_rows = "".join(
            f"<tr><td>{esc(name)}</td><td>{s['on']}</td>"
            f"<td>{s['overdue']}</td>"
            f"<td>{len(cast(set[str], s['hosts']))}</td>"
            f"<td>{len(cast(set[str], s['companies']))}</td></tr>"
            for name, s in sorted(sites.items())
        )
        body = (
            "<h1>Visitor board</h1>"
            f"<p>As of {asof.strftime(_FMT)}, from the "
            "<a href='/visitors'>visitor entry log</a>: overdue is "
            "measured against the expected departure entered for "
            "each visit, and an entry signed out after this "
            "moment still counts as on site then. Sign out on "
            "the entry screen and the board moves.</p>"
            f"<div class='card'><b>on site: {on_site}</b>"
            f" · overdue on site: {counts['overdue on site']}"
            f" · overdue share: "
            f"{overdue_share(on_site, counts['overdue on site'])}"
            f" · departed: {counts['departed']}"
            f" · not yet entered: {counts['not yet entered']}"
            f" · withdrawn: {counts['withdrawn']}</div>" + form + "<h2>Per site</h2>"
            "<table><tr><th>Site</th><th>On site</th><th>Overdue</th>"
            "<th>Hosts</th><th>Companies</th></tr>"
            + (site_rows or "<tr><td>none</td></tr>")
            + "</table>"
            f"<p><a href='/visitor-board.csv?asof={quote(asof.strftime(_FMT))}'>"
            "Download board CSV</a></p>"
        )
        for name in GROUPS:
            body += f"<h2>{name} ({counts[name]})</h2>" + self._board_table(
                grouped[name], asof
            )
        return self.html("Visitor board", body)

    def _board_table(self, rows: list[Row], asof: datetime | None) -> str:
        out = (
            "<table><tr><th>Entry</th><th>Person</th><th>Kind</th>"
            "<th>Company</th><th>Site</th><th>Host</th><th>In</th>"
            "<th>Expected out</th><th>Out</th><th></th></tr>"
        )
        for r in rows:
            note = board_note(r, asof) if asof is not None else "not signed out"
            out += (
                f"<tr><td><a href='/visitors/{r['id']}'>"
                f"{esc(r['entry_id'])}</a></td>"
                f"<td>{esc(r['person_name'])}</td><td>{esc(r['kind'])}</td>"
                f"<td>{esc(r['company'])}</td><td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['host'])}</td><td>{esc(r['entry_at'])}</td>"
                f"<td>{esc(r['expected_departure'])}</td>"
                f"<td>{esc(r['departed_at'])}</td>"
                f"<td>{esc(note)}</td></tr>"
            )
        return out + ("" if rows else "<tr><td>none</td></tr>") + "</table>"

    def visitor_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._board_asof(q)
        if bad is not None:
            return bad
        if asof is None:
            return self.html(
                "Visitor board",
                self.errors_block(
                    [
                        (
                            "asof is empty; enter the as-of moment "
                            "(YYYY-MM-DD HH:MM) the board CSV is read "
                            "at — it is named in every row."
                        )
                    ]
                )
                + "<p><a href='/visitor-board'>Visitor board</a></p>",
            )
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "entry_id",
                "person_name",
                "kind",
                "company",
                "site",
                "host",
                "purpose",
                "entry_at",
                "expected_departure",
                "departed_at",
                "board_state",
                "minutes_overdue",
                "minutes_left",
                "board_note",
                "asof",
            ]
        )
        rows = self._visitor_board_rows(conn)
        rows.sort(
            key=lambda r: (
                GROUPS.index(board_state(r, asof)),
                -minutes_overdue(r, asof),
                r["expected_departure"],
            )
        )
        for r in rows:
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["entry_id"],
                        r["person_name"],
                        r["kind"],
                        r["company"],
                        r["site_name"],
                        r["host"],
                        r["purpose"],
                        r["entry_at"],
                        r["expected_departure"],
                        r["departed_at"],
                        board_state(r, asof),
                        str(minutes_overdue(r, asof)),
                        str(minutes_left(r, asof)),
                        board_note(r, asof),
                        asof.strftime(_FMT),
                    )
                ]
            )
        return self.download("visitor-board.csv", out.getvalue())
