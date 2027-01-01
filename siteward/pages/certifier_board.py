"""Certifier board: 300A certifications per certifier at a date.

A view over the annual summaries the Form 300A screens record,
not a second register. 29 CFR 1904.32 requires a company
executive to certify the annual summary (README, Form 300A,
https://www.osha.gov/laws-regs/regulations/standardnumber/1904/1904.32);
it sets no certifier quota or share target, so none is assumed
and each certifier is read as recorded. The board is read at
an as-of date the manager enters and nothing is preselected.
Per certifier it shows live certifications by then (certified
date on or before the entered date), the share of live
certifications in Decimal and undefined when none live, the
sites, years, and titles touched, and the latest live
certification with its days before the date. Certifications
after the entered date and summaries with figures but no
certifier count apart and enter no live count; an empty
certifier is never merged into a person. Certifying, clearing,
or correcting a summary on the 300A screen moves the board.
"""

import csv
import io
import re
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_asof(text: str) -> date | None:
    try:
        return date.fromisoformat(text) if _DATE.match(text) else None
    except ValueError:
        return None


class _Certifier:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.sites: set[int] = set()
        self.years: set[int] = set()
        self.titles: set[str] = set()
        self.latest: Row | None = None
        self.latest_site = ""
        self.latest_on: date | None = None
        self.latest_days = 0


class CertifierBoardMixin(BoardCommonMixin):
    def _certifier_board_rows(
        self, conn: Connection, asof: date
    ) -> tuple[list[_Certifier], int, int, int]:
        certifiers: dict[str, _Certifier] = {}
        after = 0
        uncertified = 0
        site_names = {
            int(row["id"]): str(row["name"])
            for row in conn.execute("SELECT id, name FROM sites")
        }
        for row in conn.execute(
            "SELECT * FROM annual_summaries ORDER BY certified_date, id"
        ):
            name = str(row["certified_by"] or "")
            if not name:
                uncertified += 1
                continue
            entry = certifiers.get(identity_key(name))
            if entry is None:
                entry = _Certifier(name)
                certifiers[identity_key(name)] = entry
            when = str(row["certified_date"] or "")
            certified = date.fromisoformat(when) if _DATE.match(when) else None
            if certified is None or certified > asof:
                after += 1
                continue
            entry.live += 1
            entry.sites.add(int(row["site_id"]))
            entry.years.add(int(row["year"]))
            if str(row["certified_title"] or ""):
                entry.titles.add(identity_key(str(row["certified_title"])))
            if entry.latest_on is None or certified > entry.latest_on:
                entry.latest = row
                entry.latest_site = site_names.get(int(row["site_id"]), "")
                entry.latest_on = certified
                entry.latest_days = (asof - certified).days
        live = sum(entry.live for entry in certifiers.values())
        return list(certifiers.values()), live, after, uncertified

    def _certifier_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_value(
            q,
            csv_export=csv_export,
            title="Certifier board",
            href="/certifier-board",
            param="asof",
            parse=_parse_asof,
            empty_message=(
                "asof is empty; enter the as-of date "
                "(YYYY-MM-DD) the board CSV is read "
                "at — it is named in every row."
            ),
            invalid_message=lambda text: (
                f"asof '{text}' is not a valid YYYY-MM-DD "
                "date; enter the date to read the board at. "
                "No counts are shown for it."
            ),
        )

    def certifier_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._certifier_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Certifier board</h1>"
            "<p>Form 300A certifications per certifier as recorded, "
            "from the <a href='/forms/300a'>300A summaries</a>: live "
            "certifications by the date you enter, each certifier's "
            "share of them, sites, years, and titles touched, and "
            "the latest live certification. No certifier quota or "
            "share target is built in; the as-of date is yours to "
            "enter. Certify, clear, or correct a summary on the "
            "300A screen and the board moves.</p>"
        )
        if asof is None:
            recorded_by_key: dict[str, tuple[str, int]] = {}
            for row in conn.execute(
                "SELECT certified_by FROM annual_summaries "
                "WHERE certified_by <> '' ORDER BY certified_date, id"
            ):
                name = str(row["certified_by"])
                key = identity_key(name)
                first, count = recorded_by_key.get(key, (name, 0))
                recorded_by_key[key] = (first, count + 1)
            recorded = [recorded_by_key[key] for key in sorted(recorded_by_key)]
            stub_rows = "".join(
                f"<tr><td>{esc(name)}</td><td>{count} summaries recorded</td></tr>"
                for name, count in recorded
            )
            body = (
                intro + "<p>Enter the as-of date to read each "
                "certifier then; no date is assumed. One row per "
                "certifier recorded:</p>"
                f"<div class='card'><b>certifiers: {len(recorded)}</b>"
                " · share: undefined</div>" + form + "<table><tr><th>Certifier</th>"
                "<th>Summaries recorded</th></tr>" + stub_rows + "</table>"
            )
            return self.html("Certifier board", body)
        rows, live, after, uncertified = self._certifier_board_rows(conn, asof)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>certifiers: {len(rows)}</b>"
            f" · live certifications: {live}"
            f" · after the date: {after}"
            f" · uncertified summaries: {uncertified}"
            + (" · share: undefined" if not live else "")
            + "</div>"
            + form
            + f"<p><a href='/certifier-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._certifier_board_table(rows, live)
        )
        return self.html("Certifier board", body)

    def _certifier_board_table(self, rows: list[_Certifier], live: int) -> str:
        out = ""
        for entry in rows:
            state = (
                "certified by then" if entry.live else "no live certification by then"
            )
            counts = (
                f"{entry.live} live · {len(entry.sites)} sites · "
                f"{len(entry.years)} years · {len(entry.titles)} titles"
            )
            if entry.latest is None:
                latest = "no live certification by then"
            else:
                latest = (
                    f"{esc(entry.latest_site)} year {entry.latest['year']}, "
                    f"certified {esc(entry.latest['certified_date'])}, "
                    f"<b>{entry.latest_days} days</b> before"
                )
            out += (
                f"<tr><td>{esc(entry.name) if entry.name else 'not recorded'}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{_share(entry.live, live) if entry.live else 'undefined'}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Certifier</th><th>State</th>"
            "<th>Certifications</th><th>Share of live</th>"
            "<th>Latest live certification</th></tr>" + out + "</table>"
        )

    def certifier_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._certifier_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        rows, live, _after, _uncertified = self._certifier_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "certifier",
                "live",
                "share_of_live",
                "sites",
                "years",
                "titles",
                "latest_site",
                "latest_year",
                "latest_certified_date",
                "latest_days_before",
            ]
        )
        for entry in rows:
            latest = entry.latest
            values: list[object] = [
                asof.isoformat(),
                entry.name if entry.name else "not recorded",
                entry.live,
                _share(entry.live, live) if entry.live else "undefined",
                len(entry.sites),
                len(entry.years),
                len(entry.titles),
                entry.latest_site if latest is not None else "",
                latest["year"] if latest is not None else "",
                latest["certified_date"] if latest is not None else "",
                entry.latest_days if latest is not None else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("certifier-board.csv", out.getvalue())
