"""Gate log board: one day's gate movements in one place.

A view over the visitor/contractor entry log for the as-of date
the manager chooses: entries that day, departures that day,
people carried in from before, who is still on site at the end
of the day, and the movements in time order, per site and in
total. No second register: signing out, correcting, withdrawing,
or restoring on the visitors screen moves the board. Withdrawn
entries enter no count and are named apart; entries after the
chosen day are not counted. The still-on-site share is Decimal
and undefined when nobody was present that day, never zero.

No federal rule sets a visitor log or a gate board. 29 CFR
1926.21(b)(2) requires instructing employees in the recognition
and avoidance of unsafe conditions
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21);
this board is the manager's own gate record built on that duty,
the same basis as the entry log itself.
"""

import csv
import io
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from ..importing_common import identity_key
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell


class _Day:
    """Counts for one scope (all sites, or one site)."""

    def __init__(self) -> None:
        self.entries = 0
        self.departures = 0
        self.carried = 0
        self.still = 0
        self.withdrawn = 0
        self.people: set[str] = set()
        self.carried_rows: list[Row] = []
        self.still_rows: list[Row] = []
        self.withdrawn_rows: list[Row] = []
        self.companies: set[str] = set()

    @property
    def present(self) -> int:
        return self.entries + self.carried

    def share(self) -> str:
        if not self.present:
            return "undefined"
        pct = (Decimal(self.still) * 100 / Decimal(self.present)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return f"{pct}%"


class GateBoardMixin(PageMixin):
    # CorrectRecordsMixin provides these earlier in the MRO.
    def _asof(self, q: Fields) -> date:
        raise NotImplementedError

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        raise NotImplementedError

    def _gate_rows(self, conn: Connection) -> list[Row]:
        return conn.execute(
            "SELECT v.*, s.name AS site_name FROM visitor_entries v "
            "JOIN sites s ON s.id=v.site_id ORDER BY v.entry_at, v.id"
        ).fetchall()

    def _gate_day(
        self, conn: Connection, asof: date
    ) -> tuple[_Day, dict[str, _Day], list[tuple[str, str, Row]]]:
        total = _Day()
        per_site: dict[str, _Day] = {}
        movements: list[tuple[str, str, Row]] = []
        day = asof.isoformat()
        for row in self._gate_rows(conn):
            entered = str(row["entry_at"])[:10]
            departed = str(row["departed_at"] or "")[:10]
            site = per_site.setdefault(str(row["site_name"]), _Day())
            if row["withdrawn"]:
                if entered == day:
                    total.withdrawn += 1
                    site.withdrawn += 1
                    total.withdrawn_rows.append(row)
                continue
            if entered > day:
                continue
            carried = entered < day and (not departed or departed >= day)
            if entered == day:
                total.entries += 1
                site.entries += 1
                movements.append((str(row["entry_at"]), "in", row))
            elif carried:
                total.carried += 1
                site.carried += 1
                total.carried_rows.append(row)
            else:
                continue
            if departed == day:
                total.departures += 1
                site.departures += 1
                movements.append((str(row["departed_at"]), "out", row))
            if not departed or departed > day:
                total.still += 1
                site.still += 1
                total.still_rows.append(row)
            total.people.add(identity_key(str(row["person_name"])))
            site.people.add(identity_key(str(row["person_name"])))
            total.companies.add(identity_key(str(row["company"])))
            site.companies.add(identity_key(str(row["company"])))
        movements.sort(key=lambda m: (m[0], m[2]["entry_id"]))
        return total, per_site, movements

    def gate_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Gate log board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        total, per_site, movements = self._gate_day(conn, asof)
        body = (
            "<h1>Gate log board</h1>"
            f"<p>Gate movements for {asof.isoformat()}, from the "
            "visitor and contractor entry log. No federal rule "
            "sets a visitor log; the gate record rests on the "
            "instruction duty in 29 CFR 1926.21(b)(2), and the "
            "day shown is the one you choose. Sign out, correct, "
            "withdraw, or restore on the "
            "<a href='/visitors'>visitors screen</a> and the "
            "board moves.</p>"
            "<form method='get' action='/gate-board'>"
            f"<label>Day <input name='asof' value='{asof.isoformat()}'>"
            "</label> <button>Show day</button></form>"
            f"<div class='card'><b>entries: {total.entries}</b>"
            f" · departures: {total.departures}"
            f" · carried in: {total.carried}"
            f" · present that day: {total.present}"
            f" · still on site at end of day: {total.still}"
            f" · still-on-site share: {total.share()}"
            f" · distinct people: {len(total.people)}"
            f" · distinct companies: {len(total.companies)}"
            f" · withdrawn: {total.withdrawn}</div>"
            f"<p><a href='/gate-board.csv?asof={asof.isoformat()}'>"
            "Download board CSV</a> — in/out rows are the day's "
            "movements; carried in, still on site, and withdrawn "
            "rows are labelled as such, so each header count is "
            "the count of its labelled rows.</p>"
        )
        for site_name in sorted(per_site):
            site = per_site[site_name]
            if not site.present and not site.withdrawn:
                continue
            body += (
                f"<h2>{esc(site_name)}</h2><p>entries: {site.entries}"
                f" · departures: {site.departures}"
                f" · carried in: {site.carried}"
                f" · present that day: {site.present}"
                f" · still on site at end of day: {site.still}"
                f" · still-on-site share: {site.share()}"
                f" · withdrawn: {site.withdrawn}</p>"
            )
        body += (
            "<h2>Movements</h2><table><tr><th>Time</th><th>In/out</th>"
            "<th>Entry</th><th>Person</th><th>Kind</th><th>Company</th>"
            "<th>Site</th><th>Host</th></tr>"
        )
        for moment, direction, row in movements:
            body += (
                f"<tr><td>{esc(moment)}</td><td>{direction}</td>"
                f"<td>{esc(row['entry_id'])}</td>"
                f"<td>{esc(row['person_name'])}</td>"
                f"<td>{esc(row['kind'])}</td>"
                f"<td>{esc(row['company'])}</td>"
                f"<td>{esc(row['site_name'])}</td>"
                f"<td>{esc(row['host'])}</td></tr>"
            )
        body += "</table>"
        if total.still_rows:
            body += "<h2>Still on site at end of day</h2><ul>"
            for row in total.still_rows:
                body += (
                    f"<li>{esc(row['entry_id'])} — "
                    f"{esc(row['person_name'])} ({esc(row['company'])}, "
                    f"{esc(row['site_name'])}, host {esc(row['host'])}, "
                    f"in since {esc(row['entry_at'])})</li>"
                )
            body += "</ul>"
        if total.withdrawn:
            body += (
                f"<p>Withdrawn entries that day: {total.withdrawn}; "
                "they enter no count above. Restore one from the "
                "visitors screen to bring it back.</p>"
            )
        return self.html("Gate log board", body)

    def gate_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        bad = self._bad_asof(q, "Gate log board")
        if bad is not None:
            return bad
        asof = self._asof(q)
        total, _per_site, movements = self._gate_day(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "moment",
                "entry_id",
                "direction",
                "person",
                "kind",
                "company",
                "site",
                "host",
                "asof",
            ]
        )
        # In/out rows are the movements; the labelled rows after
        # them reproduce the carried-in, still-on-site, and
        # withdrawn header counts without entering the movement
        # sums. Present that day is in + carried in.
        labelled = (
            [(str(r["entry_at"]), "carried in", r) for r in total.carried_rows]
            + [(str(r["entry_at"]), "still on site", r) for r in total.still_rows]
            + [(str(r["entry_at"]), "withdrawn", r) for r in total.withdrawn_rows]
        )
        for moment, direction, row in [*movements, *labelled]:
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        moment,
                        row["entry_id"],
                        direction,
                        row["person_name"],
                        row["kind"],
                        row["company"],
                        row["site_name"],
                        row["host"],
                        asof.isoformat(),
                    )
                ]
            )
        return self.download("gate-board.csv", out.getvalue())
