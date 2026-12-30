"""Decider board: weather stops per decider at an entered moment.

A view over the weather stoppage register, not a second
register. No federal paragraph sets one weather threshold for
all construction work (wind, lightning, rain and snow limits
live in site plans, crane charts and equipment manuals), so
each stop's entered threshold, unit, basis and comparison
decide threshold met, exactly as on the register; OSHA
weather-emergency guidance is at
https://www.osha.gov/emergency-preparedness/weather . No
decider quota or threshold-met share target is assumed; each
decider is read as recorded, a blank one shown as not recorded
and never merged into a person. The board is read at a moment
the manager enters; nothing is assumed or preselected. Per
decider it counts live stops started by then, threshold met
and not met, still stopped at the moment (no resume, or a
resume after it) and resumed by then, stopped minutes and
worker-minutes up to the moment (a still stop counts its
elapsed minutes, never past the moment), the threshold-met
share in Decimal (undefined when the decider has no live
stop), the sites touched, the oldest still stop by name with
its elapsed minutes, and the latest live stop by name with
the minutes before the moment it stopped. Withdrawn stops are
counted apart and enter no live count; stops started after
the moment enter no live count. Recording, resuming,
withdrawing, or restoring a stop on the weather screens moves
the board.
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


class _Decider:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.met = 0
        self.still = 0
        self.resumed = 0
        self.minutes = 0
        self.worker_minutes = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[int] = set()
        self.oldest_still = ""
        self.oldest_still_minutes = 0
        self.latest_id = ""
        self.latest_stopped: datetime | None = None

    @property
    def share(self) -> str:
        return _share(self.met, self.live)


class DeciderBoardMixin(PageMixin):
    def _decider_board_rows(
        self, conn: Connection, asof: datetime | None
    ) -> list[_Decider]:
        deciders: dict[str, _Decider] = {}
        rows = conn.execute(
            "SELECT * FROM weather_stops ORDER BY stopped_at, id"
        ).fetchall()
        for raw in rows:
            row = cast(Row, raw)
            stopped = when(str(row["stopped_at"]))
            if stopped is None:
                continue
            name = str(row["decided_by"])
            decider = deciders.setdefault(name, _Decider(name))
            if asof is not None and stopped > asof:
                decider.after += 1
                continue
            if row["withdrawn"]:
                decider.withdrawn += 1
                continue
            decider.live += 1
            decider.sites.add(int(row["site_id"]))
            if decider.latest_stopped is None or stopped >= decider.latest_stopped:
                decider.latest_stopped = stopped
                decider.latest_id = str(row["stop_id"])
            if asof is None:
                continue
            if threshold_met(row):
                decider.met += 1
            resumed = when(str(row["resumed_at"])) if row["resumed_at"] else None
            if resumed is not None and resumed <= asof:
                decider.resumed += 1
                end = resumed
            else:
                decider.still += 1
                end = asof
                elapsed = int((asof - stopped).total_seconds() // 60)
                if elapsed > decider.oldest_still_minutes or not decider.oldest_still:
                    decider.oldest_still = str(row["stop_id"])
                    decider.oldest_still_minutes = elapsed
            minutes = int((end - stopped).total_seconds() // 60)
            decider.minutes += minutes
            decider.worker_minutes += minutes * int(row["workers_affected"])
        return sorted(deciders.values(), key=lambda d: d.name)

    def _decider_board_asof(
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
                    + "<p><a href='/decider-board'>Decider board</a></p>"
                )
                return None, self.html("Decider board", body)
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
                + "<p><a href='/decider-board'>Decider board</a></p>"
            )
            return None, self.html("Decider board", body)
        return moment, None

    def decider_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._decider_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        deciders = self._decider_board_rows(conn, asof)
        live = sum(d.live for d in deciders)
        withdrawn = sum(d.withdrawn for d in deciders)
        form = weather_board_form(q.get("asof", ""))
        intro = weather_board_intro("Decider board", "decider")
        if asof is None:
            body = (
                intro + "<p>Enter the as-of moment to read which "
                "stops were still stopped, resumed, and threshold "
                "met then; no moment is assumed, and the "
                "threshold-met share is undefined until then.</p>"
                f"<div class='card'><b>deciders: {len(deciders)}</b>"
                f" · live: {live}"
                f" · withdrawn: {withdrawn}"
                " · threshold-met share: undefined</div>"
                + form
                + self._decider_board_table(deciders, None)
            )
            return self.html("Decider board", body)
        stamp = asof.strftime("%Y-%m-%d %H:%M")
        met = sum(d.met for d in deciders)
        body = (
            intro + f"<p>As of {stamp}.</p>"
            f"<div class='card'><b>deciders: {len(deciders)}</b>"
            f" · live: {live}"
            f" · threshold met: {met}"
            f" · threshold not met: {live - met}"
            f" · still stopped: {sum(d.still for d in deciders)}"
            f" · resumed: {sum(d.resumed for d in deciders)}"
            f" · threshold-met share: {_share(met, live)}"
            f" · stopped minutes: {sum(d.minutes for d in deciders)}"
            f" · worker-minutes: {sum(d.worker_minutes for d in deciders)}"
            f" · withdrawn: {withdrawn}"
            f" · started after as-of: {sum(d.after for d in deciders)}</div>"
            + form
            + f"<p><a href='/decider-board.csv?asof={quote(stamp)}'>"
            "Download board CSV</a></p>" + self._decider_board_table(deciders, asof)
        )
        return self.html("Decider board", body)

    def _decider_board_table(
        self, deciders: list[_Decider], asof: datetime | None
    ) -> str:
        rows = ""
        for decider in deciders:
            name = esc(decider.name) if decider.name else "not recorded"
            apart = (
                f"{decider.withdrawn} withdrawn · {decider.after} started after as-of"
            )
            if not decider.live:
                rows += (
                    f"<tr><td>{name}</td>"
                    "<td>no live stop</td><td></td>"
                    "<td>undefined</td>"
                    f"<td>{apart}</td></tr>"
                )
                continue
            if asof is None:
                counts = f"{decider.live} live · sites {len(decider.sites)}"
                detail = ""
                share = "undefined"
            else:
                counts = (
                    f"{decider.live} live · {decider.met} threshold met · "
                    f"{decider.live - decider.met} threshold not met · "
                    f"{decider.still} still stopped · "
                    f"{decider.resumed} resumed · "
                    f"sites {len(decider.sites)}"
                )
                oldest = (
                    f" · oldest still {esc(decider.oldest_still)} "
                    f"{decider.oldest_still_minutes} minutes"
                    if decider.oldest_still
                    else ""
                )
                assert decider.latest_stopped is not None
                before = int((asof - decider.latest_stopped).total_seconds() // 60)
                detail = (
                    f"{decider.minutes} stopped minutes · "
                    f"{decider.worker_minutes} worker-minutes{oldest} · "
                    f"latest live {esc(decider.latest_id)} "
                    f"{before} minutes before"
                )
                share = decider.share
            rows += (
                f"<tr><td>{name}</td>"
                f"<td>{counts}</td>"
                f"<td>{detail}</td>"
                f"<td>{share}</td>"
                f"<td>{apart}</td></tr>"
            )
        return (
            "<table><tr><th>Decider</th><th>Live stops</th>"
            "<th>Minutes</th><th>Threshold-met share</th>"
            "<th>Counted apart</th></tr>" + rows + "</table>"
        )

    def decider_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._decider_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        deciders = self._decider_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "decider",
                "live",
                "threshold_met",
                "threshold_not_met",
                "still_stopped",
                "resumed",
                "threshold_met_share",
                "sites",
                "stopped_minutes",
                "worker_minutes",
                "oldest_still_stop",
                "oldest_still_minutes",
                "latest_live_stop",
                "latest_live_minutes_before",
                "withdrawn",
                "started_after_asof",
            ]
        )
        stamp = asof.strftime("%Y-%m-%d %H:%M")
        for decider in deciders:
            before: object = ""
            if decider.latest_stopped is not None:
                before = int((asof - decider.latest_stopped).total_seconds() // 60)
            values: list[object] = [
                stamp,
                decider.name if decider.name else "not recorded",
                decider.live,
                decider.met,
                decider.live - decider.met,
                decider.still,
                decider.resumed,
                decider.share,
                len(decider.sites),
                decider.minutes,
                decider.worker_minutes,
                decider.oldest_still,
                decider.oldest_still_minutes if decider.oldest_still else "",
                decider.latest_id,
                before,
                decider.withdrawn,
                decider.after,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("decider-board.csv", out.getvalue())
