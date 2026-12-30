"""Weather board: weather stops per site at an entered moment.

A view over the weather stoppage register, not a second
register. No federal paragraph sets one weather threshold for
all construction work (wind, lightning, rain and snow limits
live in site plans, crane charts and equipment manuals), so
each stop's entered threshold, unit, basis and comparison
decide threshold met, exactly as on the register; OSHA
weather-emergency guidance is at
https://www.osha.gov/emergency-preparedness/weather . The
board is read at a moment the manager enters; nothing is
assumed or preselected. Per site it counts live stops started
by then, threshold met and not met, still stopped at the
moment (no resume, or a resume after it) and resumed by then,
stopped minutes and worker-minutes up to the moment (a still
stop counts its elapsed minutes, never past the moment), the
threshold-met share in Decimal (undefined when the site has
no live stop), and the oldest still stop by name with its
elapsed minutes. Withdrawn stops are counted apart and enter
no live count; stops started after the moment enter no live
count. Recording, resuming, withdrawing, or restoring a stop
on the weather screens moves the board.
"""

import csv
import io
from datetime import datetime
from typing import cast
from urllib.parse import quote

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .person_board_common import weather_board_form, weather_board_intro
from .weather_stops_common import threshold_met, when


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.met = 0
        self.still = 0
        self.resumed = 0
        self.minutes = 0
        self.worker_minutes = 0
        self.withdrawn = 0
        self.oldest_still = ""
        self.oldest_still_minutes = 0

    @property
    def share(self) -> str:
        return _share(self.met, self.live)


class WeatherBoardMixin(PageMixin):
    def _weather_board_sites(
        self, conn: Connection, asof: datetime | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        rows = conn.execute(
            "SELECT * FROM weather_stops ORDER BY stopped_at, id"
        ).fetchall()
        for raw in rows:
            row = cast(Row, raw)
            stopped = when(str(row["stopped_at"]))
            if stopped is None:
                continue
            if asof is not None and stopped > asof:
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            if asof is None:
                continue
            if threshold_met(row):
                site.met += 1
            resumed = when(str(row["resumed_at"])) if row["resumed_at"] else None
            if resumed is not None and resumed <= asof:
                site.resumed += 1
                end = resumed
            else:
                site.still += 1
                end = asof
                elapsed = int((asof - stopped).total_seconds() // 60)
                if elapsed > site.oldest_still_minutes or not site.oldest_still:
                    site.oldest_still = str(row["stop_id"])
                    site.oldest_still_minutes = elapsed
            minutes = int((end - stopped).total_seconds() // 60)
            site.minutes += minutes
            site.worker_minutes += minutes * int(row["workers_affected"])
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _weather_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[datetime | None, Response | None]:
        text = q.get("asof", "").strip()
        if not text:
            if csv_export:
                body = (
                    self.errors_block(
                        [
                            (
                                "asof is empty; enter the as-of moment "
                                "(YYYY-MM-DD HH:MM) the board CSV is read "
                                "at — it is named in every row."
                            )
                        ]
                    )
                    + "<p><a href='/weather-board'>Weather board</a></p>"
                )
                return None, self.html("Weather board", body)
            return None, None
        moment = when(text.replace("T", " "))
        if moment is None:
            body = (
                self.errors_block(
                    [
                        (
                            f"asof '{text}' is not a valid YYYY-MM-DD HH:MM "
                            "moment; enter the moment to read the board "
                            "at. No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/weather-board'>Weather board</a></p>"
            )
            return None, self.html("Weather board", body)
        return moment, None

    def weather_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._weather_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._weather_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = weather_board_form(q.get("asof", ""))
        intro = weather_board_intro("Weather board", "site")
        if asof is None:
            body = (
                intro + "<p>Enter the as-of moment to read which "
                "stops were still stopped, resumed, and threshold "
                "met then; no moment is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._weather_board_table(sites, None)
            )
            return self.html("Weather board", body)
        stamp = asof.strftime("%Y-%m-%d %H:%M")
        met = sum(s.met for s in sites)
        still = sum(s.still for s in sites)
        resumed = sum(s.resumed for s in sites)
        minutes = sum(s.minutes for s in sites)
        worker_minutes = sum(s.worker_minutes for s in sites)
        with_live = sum(1 for s in sites if s.live)
        body = (
            intro + f"<p>As of {stamp}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live stops: {with_live}"
            f" · without live stops: {len(sites) - with_live}"
            f" · live: {live}"
            f" · threshold met: {met}"
            f" · threshold not met: {live - met}"
            f" · still stopped: {still}"
            f" · resumed: {resumed}"
            f" · threshold-met share: {_share(met, live)}"
            f" · stopped minutes: {minutes}"
            f" · worker-minutes: {worker_minutes}"
            f" · withdrawn: {withdrawn}"
            f" · started after as-of: {after}</div>"
            + form
            + f"<p><a href='/weather-board.csv?asof={quote(stamp)}'>"
            "Download board CSV</a></p>" + self._weather_board_table(sites, asof)
        )
        return self.html("Weather board", body)

    def _weather_board_table(self, sites: list[_Site], asof: datetime | None) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live stop"
            elif asof is None:
                state = "live"
            elif site.still:
                state = "still stopped"
            else:
                state = "all resumed"
            oldest = (
                f"{esc(site.oldest_still)} · {site.oldest_still_minutes} minutes"
                if site.oldest_still
                else ""
            )
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
                minutes = ""
            else:
                counts = (
                    f"{site.live} live · {site.met} threshold met · "
                    f"{site.live - site.met} threshold not met · "
                    f"{site.still} still stopped · "
                    f"{site.resumed} resumed"
                )
                share = site.share
                minutes = (
                    f"{site.minutes} stopped minutes · "
                    f"{site.worker_minutes} worker-minutes"
                )
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{minutes}</td>"
                f"<td>{oldest}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live stops</th><th>Threshold-met share</th>"
            "<th>Minutes</th><th>Oldest still stopped</th>"
            "<th>Closed</th></tr>" + rows + "</table>"
        )

    def weather_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._weather_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._weather_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "live",
                "threshold_met",
                "threshold_not_met",
                "still_stopped",
                "resumed",
                "threshold_met_share",
                "stopped_minutes",
                "worker_minutes",
                "oldest_still_stop",
                "oldest_still_minutes",
                "withdrawn",
            ]
        )
        stamp = asof.strftime("%Y-%m-%d %H:%M")
        for site in sites:
            values: list[object] = [
                stamp,
                site.name,
                site.live,
                site.met,
                site.live - site.met,
                site.still,
                site.resumed,
                site.share,
                site.minutes,
                site.worker_minutes,
                site.oldest_still,
                site.oldest_still_minutes if site.oldest_still else "",
                site.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("weather-board.csv", out.getvalue())
