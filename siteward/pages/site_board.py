"""Site board: establishments per state at an entered date.

A view over the sites register, not a second register. OSHA
records are kept per establishment (29 CFR 1904.30,
https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.30),
so the board reads the same sites the Sites screen records, at
a date the manager enters; nothing is assumed or preselected.
A site opened after the entered date is not yet opened and
counted apart, a site closed on or before it is closed with
its reason named, and the rest are operating then. For the
operating sites the board names any identity field still
blank — street address, city, state, ZIP, NAICS code, EIN,
size code, establishment type, the fields printed on the 300A
and the ITA file — and counts the complete ones, their share
in Decimal (undefined when none is operating), how many are
their own establishment, and how many keep their own 300 Log,
share one, or have the log arrangement still unchosen, so the
three log lines sum to the operating count. The oldest operating site, the next
opening, and the latest closure are named. Editing a site on
its Sites screen moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell

_IDENTITY = (
    "street_address",
    "city",
    "state",
    "zip",
    "naics_code",
    "ein_number",
    "size_code",
    "establishment_type",
)


def _state(site: Row, asof: date) -> str:
    stamp = asof.isoformat()
    if str(site["opened_date"]) > stamp:
        return "not yet opened"
    if site["closed_date"] and str(site["closed_date"]) <= stamp:
        return "closed"
    return "operating"


def _gaps(site: Row) -> list[str]:
    return [field for field in _IDENTITY if not str(site[field]).strip()]


class SiteBoardMixin(BoardCommonMixin):
    def _site_board_rows(self, conn: Connection) -> list[Row]:
        return conn.execute("SELECT * FROM sites ORDER BY name, id").fetchall()

    def _site_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Site board",
            href="/site-board",
        )

    def site_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._site_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites = self._site_board_rows(conn)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Site board</h1>"
            "<p>Every establishment from the "
            "<a href='/sites'>Sites register</a> at the date you "
            "enter: operating, closed with its reason, or not yet "
            "opened, with any identity field still blank named — "
            "the address, NAICS, EIN, size, and type printed on "
            "the 300A and the ITA file. Edit a site on its Sites "
            "screen and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the "
                "establishments standing then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                " · complete share: undefined</div>"
                + form
                + self._site_board_table(sites, None)
            )
            return self.html("Site board", body)
        states = {int(s["id"]): _state(s, asof) for s in sites}
        operating = [s for s in sites if states[int(s["id"])] == "operating"]
        closed = [s for s in sites if states[int(s["id"])] == "closed"]
        upcoming = [s for s in sites if states[int(s["id"])] == "not yet opened"]
        complete = [s for s in operating if not _gaps(s)]
        own_est = [s for s in operating if s["is_establishment"]]
        own_log = [s for s in operating if s["log_arrangement"] == "own_log"]
        shared_log = [s for s in operating if s["log_arrangement"] == "shared_log"]
        unchosen_log = len(operating) - len(own_log) - len(shared_log)
        oldest = min(
            operating,
            key=lambda s: (str(s["opened_date"]), str(s["name"])),
            default=None,
        )
        next_opening = min(
            upcoming,
            key=lambda s: (str(s["opened_date"]), str(s["name"])),
            default=None,
        )
        latest_closure = max(
            closed, key=lambda s: (str(s["closed_date"]), str(s["name"])), default=None
        )
        named = ""
        if oldest is not None:
            named += (
                f" · oldest operating: {esc(oldest['name'])}"
                f" ({esc(oldest['opened_date'])})"
            )
        if next_opening is not None:
            named += (
                f" · next opening: {esc(next_opening['name'])}"
                f" ({esc(next_opening['opened_date'])})"
            )
        if latest_closure is not None:
            named += (
                f" · latest closure: {esc(latest_closure['name'])}"
                f" ({esc(latest_closure['closed_date'])})"
            )
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · operating: {len(operating)}"
            f" · closed: {len(closed)}"
            f" · not yet opened: {len(upcoming)}"
            f" · complete identity: {len(complete)}"
            f" · complete share: {_share(len(complete), len(operating))}"
            f" · own establishment operating: {len(own_est)}"
            f" · own log operating: {len(own_log)}"
            f" · shared log operating: {len(shared_log)}"
            f" · log arrangement unchosen operating: {unchosen_log}"
            f"{named}</div>"
            + form
            + f"<p><a href='/site-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._site_board_table(sites, asof)
        )
        return self.html("Site board", body)

    def _site_board_table(self, sites: list[Row], asof: date | None) -> str:
        rows = ""
        for site in sites:
            gaps = _gaps(site)
            identity = (
                "complete identity" if not gaps else "missing: " + ", ".join(gaps)
            )
            if asof is None:
                state = "recorded"
                detail = f"opened {esc(site['opened_date'])}"
            else:
                state = _state(site, asof)
                if state == "closed":
                    detail = (
                        f"closed {esc(site['closed_date'])}"
                        f" — {esc(site['closure_reason'])}"
                    )
                elif state == "not yet opened":
                    detail = f"opens {esc(site['opened_date'])}"
                else:
                    detail = f"opened {esc(site['opened_date'])}"
            log = (
                "own log"
                if site["log_arrangement"] == "own_log"
                else f"shared log with {esc(site['shared_log_with'])}"
                if site["log_arrangement"] == "shared_log"
                else "log arrangement unchosen"
            )
            establishment = (
                "own establishment"
                if site["is_establishment"]
                else "not own establishment"
            )
            rows += (
                f"<tr><td>{esc(site['name'])}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{detail}</td>"
                f"<td>{esc(identity)}</td>"
                f"<td>{esc(establishment)} · {log}</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Dates</th><th>Identity fields</th>"
            "<th>Establishment and log</th></tr>" + rows + "</table>"
        )

    def site_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._site_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites = self._site_board_rows(conn)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "state",
                "missing_identity_fields",
                "opened_date",
                "closed_date",
                "closure_reason",
                "own_establishment",
                "log_arrangement",
                "shared_log_with",
            ]
        )
        for site in sites:
            values: list[object] = [
                asof.isoformat(),
                site["name"],
                _state(site, asof),
                ";".join(_gaps(site)),
                site["opened_date"],
                site["closed_date"],
                site["closure_reason"],
                "yes" if site["is_establishment"] else "no",
                site["log_arrangement"] or "unchosen",
                site["shared_log_with"],
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("site-board.csv", out.getvalue())
