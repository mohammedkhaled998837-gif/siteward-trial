"""Case board: incident cases per site at a date.

A view over the incidents register, not a second register.
29 CFR 1904.7 sets the general recording criteria and the
outcome classification (G death, H days away, I restriction,
J other recordable; DART is H+I, K/L are the day counts with
the 180-day combined cap)
(https://www.osha.gov/laws-regs/regulations/standardnumber/
1904/1904.7), exactly as the log figures already read them;
the board invents no criterion of its own. It is read at a
date the manager enters; nothing is assumed or preselected.
Per site it counts live cases, recordable and DART cases,
G/H/I/J, K/L days, the DART share of recordable cases in
Decimal (undefined when the site has no recordable case),
cases still undecided with the oldest named by case number
only (no employee name is shown), and decided cases that are
not recordable. Withdrawn cases are counted apart and cases
dated after the entered date enter no count. Deciding,
withdrawing, or restoring a case on the case screens moves
the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..rules import counted_day_pair
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell

_EMPTY_ASOF = (
    "asof is empty; enter the as-of date (YYYY-MM-DD) "
    "the board is read at — it is named in every row."
)


def _bad_asof(text: str) -> str:
    return (
        f"asof '{text}' is not a valid YYYY-MM-DD date; "
        "enter the date to read the board at. "
        "No counts are shown for it."
    )


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.recordable = 0
        self.outcomes = {"G": 0, "H": 0, "I": 0, "J": 0}
        self.k_days = 0
        self.l_days = 0
        self.undecided = 0
        self.not_recordable = 0
        self.withdrawn = 0
        self.oldest_undecided = ""
        self.oldest_date = ""

    @property
    def dart(self) -> int:
        return self.outcomes["H"] + self.outcomes["I"]

    @property
    def share(self) -> str:
        return _share(self.dart, self.recordable)


class CaseBoardMixin(BoardCommonMixin):
    def _case_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        rows = conn.execute(
            "SELECT * FROM incidents ORDER BY incident_date, id"
        ).fetchall()
        for row in rows:
            if asof is not None and row["incident_date"] > asof.isoformat():
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            if not row["decided"]:
                site.undecided += 1
                when = str(row["incident_date"])
                if not site.oldest_date or when < site.oldest_date:
                    site.oldest_date = when
                    site.oldest_undecided = str(row["case_number"] or "")
            elif row["recordable"]:
                site.recordable += 1
                outcome = str(row["outcome"] or "")
                if outcome in site.outcomes:
                    site.outcomes[outcome] += 1
                k_days, l_days = counted_day_pair(
                    row["days_away"], row["restriction_days"]
                )
                site.k_days += k_days
                site.l_days += l_days
            else:
                site.not_recordable += 1
        return sorted(sites.values(), key=lambda s: s.name), after

    def _case_board_input(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_value(
            q,
            csv_export=csv_export,
            title="Case board",
            href="/case-board",
            param="asof",
            parse=lambda text: (
                date.fromisoformat(text) if self.valid_date(text) else None
            ),
            empty_message=_EMPTY_ASOF,
            invalid_message=_bad_asof,
        )

    def case_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._case_board_input(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._case_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Case board</h1>"
            "<p>Incident cases per site, from the "
            "<a href='/incidents'>incidents register</a>: recordable "
            "and DART (H+I) cases, G/H/I/J outcomes and K/L days as "
            "the log figures read them, cases still undecided named "
            "by case number only, and the DART share of recordable "
            "cases. Decide, withdraw, or restore a case on the case "
            "screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the cases "
                "then; no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                " · DART share: undefined"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._case_board_table(sites, None)
            )
            return self.html("Case board", body)
        recordable = sum(s.recordable for s in sites)
        dart = sum(s.dart for s in sites)
        outcomes = {
            key: sum(s.outcomes[key] for s in sites) for key in ("G", "H", "I", "J")
        }
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · live: {live}"
            f" · recordable: {recordable}"
            f" · DART: {dart}"
            f" · DART share: {_share(dart, recordable)}"
            f" · G: {outcomes['G']} · H: {outcomes['H']}"
            f" · I: {outcomes['I']} · J: {outcomes['J']}"
            f" · K days away: {sum(s.k_days for s in sites)}"
            f" · L restricted days: {sum(s.l_days for s in sites)}"
            f" · undecided: {sum(s.undecided for s in sites)}"
            f" · not recordable: {sum(s.not_recordable for s in sites)}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}</div>"
            + form
            + f"<p><a href='/case-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._case_board_table(sites, asof)
        )
        return self.html("Case board", body)

    def _case_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live case"
            elif asof is None:
                state = "live"
            elif site.undecided:
                state = "undecided waiting"
            elif site.dart:
                state = "DART cases"
            elif site.recordable:
                state = "recordable, no DART"
            else:
                state = "none recordable"
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
            else:
                counts = (
                    f"{site.live} live · {site.recordable} recordable · "
                    f"{site.dart} DART · G {site.outcomes['G']} · "
                    f"H {site.outcomes['H']} · I {site.outcomes['I']} · "
                    f"J {site.outcomes['J']} · K {site.k_days} · "
                    f"L {site.l_days} · {site.undecided} undecided · "
                    f"{site.not_recordable} not recordable"
                )
                share = site.share
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(site.oldest_undecided)}</td>"
                f"<td>{esc(site.oldest_date)}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Cases</th><th>DART share</th>"
            "<th>Oldest undecided case</th><th>Incident date</th>"
            "<th>Closed</th></tr>" + rows + "</table>"
        )

    def case_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._case_board_input(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._case_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live",
                "recordable",
                "dart",
                "dart_share",
                "g",
                "h",
                "i",
                "j",
                "k_days_away",
                "l_restricted_days",
                "undecided",
                "not_recordable",
                "oldest_undecided_case",
                "oldest_undecided_date",
                "withdrawn",
            ]
        )
        for site in sites:
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.live,
                site.recordable,
                site.dart,
                site.share,
                site.outcomes["G"],
                site.outcomes["H"],
                site.outcomes["I"],
                site.outcomes["J"],
                site.k_days,
                site.l_days,
                site.undecided,
                site.not_recordable,
                site.oldest_undecided,
                site.oldest_date,
                site.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("case-board.csv", out.getvalue())
