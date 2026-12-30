"""Heat board: live WBGT readings per site at an entered moment.

A view over the heat readings register, not a second register.
OSHA's heat guidance (water, rest, shade) is guidance, not a
federal heat standard setting a WBGT limit or work/rest minutes
(https://www.osha.gov/heat-exposure/water-rest-shade), so the
board holds no limit and no schedule: bands stay as entered
from the site heat plan, and the board is read at a moment the
manager enters; nothing is assumed or preselected. Per site the
board counts live readings measured by then in a band (the
highest entered band for that site and unit at or below the
effective WBGT, measured plus the clothing adjustment as
entered) and below the lowest band entered or with no band
entered, the in-band share in Decimal (undefined when the site
has no live reading by then), and the latest live reading by
then with its effective WBGT and band work/rest. Withdrawn
readings are counted apart and enter no live count; readings
measured after the entered moment enter no count. Recording,
correcting, withdrawing, or restoring a reading or band on the
heat screens moves the board.
"""

import csv
import io
from datetime import datetime
from typing import cast
from urllib.parse import quote

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .heat_actions import heat_band_for, heat_effective


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.in_band = 0
        self.below = 0
        self.withdrawn = 0
        self.latest_id = ""
        self.latest_at = ""
        self.latest_effective = ""
        self.latest_band = ""

    @property
    def share(self) -> str:
        return _share(self.in_band, self.live)


class HeatBoardMixin(PageMixin):
    def _heat_board_band(self, bands: list[Row], reading: Row) -> Row | None:
        return heat_band_for(bands, reading)

    def _heat_board_sites(
        self, conn: Connection, as_of: str | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        bands = cast(
            list[Row], conn.execute("SELECT * FROM heat_bands ORDER BY id").fetchall()
        )
        after = 0
        rows = conn.execute(
            "SELECT * FROM heat_readings ORDER BY measured_at, id"
        ).fetchall()
        for row in rows:
            if as_of is not None and row["measured_at"] > as_of:
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            if as_of is None:
                continue
            band = self._heat_board_band(bands, cast(Row, row))
            if band is None:
                site.below += 1
                band_text = "below the lowest band entered — no schedule entered"
            else:
                site.in_band += 1
                band_text = (
                    f"band {band['band_id']}: {band['work_minutes']} work / "
                    f"{band['rest_minutes']} rest — {band['action']}"
                )
            site.latest_id = str(row["reading_id"])
            site.latest_at = str(row["measured_at"])
            site.latest_effective = (
                f"effective WBGT {heat_effective(cast(Row, row))} {row['unit']}"
            )
            site.latest_band = band_text
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _heat_board_as_of(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[str | None, Response | None]:
        text = q.get("as_of", "").strip()
        if not text:
            if csv_export:
                body = (
                    self.errors_block(
                        [
                            (
                                "as_of is empty; enter the as-of moment "
                                "(YYYY-MM-DD HH:MM) the board CSV is read "
                                "at — it is named in every row."
                            )
                        ]
                    )
                    + "<p><a href='/heat-board'>Heat board</a></p>"
                )
                return None, self.html("Heat board", body)
            return None, None
        try:
            parsed = datetime.strptime(text, "%Y-%m-%d %H:%M")
            valid = parsed.strftime("%Y-%m-%d %H:%M") == text
        except ValueError:
            valid = False
        if not valid:
            body = (
                self.errors_block(
                    [
                        (
                            f"as_of '{text}' is not a valid YYYY-MM-DD HH:MM "
                            "moment; enter the moment to read the board "
                            "at. No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/heat-board'>Heat board</a></p>"
            )
            return None, self.html("Heat board", body)
        return text, None

    def heat_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._heat_board_as_of(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._heat_board_sites(conn, as_of)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD HH:MM)</label>"
            f"<input name='as_of' value='{esc(q.get('as_of', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Heat board</h1>"
            "<p>Live WBGT readings per site, from the "
            "<a href='/heat'>heat readings register</a>: each reading "
            "takes the highest band entered for its site and unit at "
            "or below its effective WBGT (measured WBGT plus the "
            "clothing adjustment as entered), and the in-band share "
            "is live readings in a band over live readings. OSHA's "
            "heat guidance is guidance, not a federal heat standard "
            "setting a WBGT limit or work/rest minutes, so no limit "
            "or schedule is assumed here. Record, correct, withdraw, "
            "or restore a reading or band on the heat screens and "
            "the board moves.</p>"
        )
        if as_of is None:
            body = (
                intro + "<p>Enter the as-of moment to read which "
                "readings are in a band then; no moment is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._heat_board_table(sites, None)
            )
            return self.html("Heat board", body)
        in_band = sum(s.in_band for s in sites)
        below = sum(s.below for s in sites)
        body = (
            intro + f"<p>As of {esc(as_of)}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · live: {live}"
            f" · in a band: {in_band}"
            f" · below the lowest band or no band entered: {below}"
            f" · in-band share: {_share(in_band, live)}"
            f" · withdrawn: {withdrawn}"
            f" · measured after as-of: {after}</div>"
            + form
            + f"<p><a href='/heat-board.csv?as_of={quote(as_of)}'>"
            "Download board CSV</a></p>" + self._heat_board_table(sites, as_of)
        )
        return self.html("Heat board", body)

    def _heat_board_table(self, sites: list[_Site], as_of: str | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live reading"
            elif as_of is None:
                state = "live"
            elif site.latest_band.startswith("below"):
                state = "latest below the lowest band"
            else:
                state = "latest in a band"
            if as_of is None:
                counts = f"{site.live} live"
                share = "undefined"
                latest = ""
            else:
                counts = (
                    f"{site.live} live · {site.in_band} in a band · "
                    f"{site.below} below the lowest band or no band entered"
                )
                share = site.share
                latest = (
                    f"{esc(site.latest_id)} {esc(site.latest_at)} "
                    f"{esc(site.latest_effective)} — {esc(site.latest_band)}"
                    if site.latest_id
                    else ""
                )
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live readings</th><th>In-band share</th>"
            "<th>Latest live reading</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def heat_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._heat_board_as_of(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        sites, _after = self._heat_board_sites(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "site",
                "live",
                "in_band",
                "below_or_no_band",
                "in_band_share",
                "latest_reading",
                "latest_at",
                "latest_effective",
                "latest_band",
                "withdrawn",
            ]
        )
        for site in sites:
            values: list[object] = [
                as_of,
                site.name,
                site.live,
                site.in_band,
                site.below,
                site.share,
                site.latest_id,
                site.latest_at,
                site.latest_effective,
                site.latest_band,
                site.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("heat-board.csv", out.getvalue())
