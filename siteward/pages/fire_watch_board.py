"""Fire-watch board: hot-work watches per site at a moment.

A view over the fire-watch register, not a second register.
29 CFR 1926.352 requires a fire watch for a sufficient period
after hot work where fire might develop
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352)
and sets no number of minutes, so the watch period is the one
entered on each log and the board is read at a moment the
manager enters; no period and no clock are assumed. Per site:
standing watches whose work had ended by then, watching,
overdue (past watch-until with no sign-off by then; due
exactly is not overdue), completed by then, the completed
share in Decimal (undefined with no standing watch, never
zero), standing checks by result, and the oldest overdue
watch named with its watcher. Withdrawn watches and watches
whose work ends after the moment are counted apart and enter
no site count; a site with no watch by then is named apart.
Logging, checking, signing off, correcting, withdrawing, or
restoring on the fire-watch screen moves the board.
"""

import csv
import io
from datetime import datetime

from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .fire_watch_actions import _FMT, _moment, _until


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.watches: list[Row] = []
        self.completed = 0
        self.overdue: list[tuple[Row, int]] = []
        self.clear = 0
        self.alarm = 0

    @property
    def watching(self) -> int:
        return len(self.watches) - self.completed


class FireWatchBoardMixin(PageMixin):
    def _fire_board(
        self, conn: Connection, as_of: datetime
    ) -> tuple[list[_Site], int, int]:
        rows = conn.execute("SELECT id, name FROM sites ORDER BY name, id").fetchall()
        sites = [_Site(str(row["name"])) for row in rows]
        by_name = {site.name: site for site in sites}
        withdrawn = 0
        after = 0
        for watch in conn.execute(
            "SELECT fw.*, p.permit_id, p.site FROM fire_watches fw "
            "JOIN permits p ON p.id=fw.permit_pk "
            "ORDER BY fw.work_ended_at, fw.id"
        ):
            if watch["withdrawn"]:
                withdrawn += 1
                continue
            ended = _moment(str(watch["work_ended_at"]))
            if ended is None or ended > as_of:
                after += 1
                continue
            site = by_name.get(str(watch["site"]))
            if site is None:
                continue
            site.watches.append(watch)
            completed_at = (
                _moment(str(watch["completed_at"])) if watch["completed_at"] else None
            )
            if completed_at is not None and completed_at <= as_of:
                site.completed += 1
            else:
                until = _until(watch)
                if until is not None and until < as_of:
                    minutes = int((as_of - until).total_seconds() // 60)
                    site.overdue.append((watch, minutes))
            for check in conn.execute(
                "SELECT result, checked_at FROM fire_watch_checks "
                "WHERE fire_watch_id=? AND withdrawn=0",
                (watch["id"],),
            ):
                checked = _moment(str(check["checked_at"]))
                if checked is None or checked > as_of:
                    continue
                if check["result"] == "clear":
                    site.clear += 1
                elif check["result"] == "smoke_or_fire":
                    site.alarm += 1
        for site in sites:
            site.overdue.sort(key=lambda item: -item[1])
        return sites, withdrawn, after

    def _fire_board_as_of(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[datetime | None, Response | None]:
        text = q.get("as_of", "").strip()
        if not text:
            if csv_export:
                body = (
                    self.errors_block(
                        [
                            (
                                "as_of is empty; enter the as-of moment "
                                "(YYYY-MM-DDTHH:MM) the board CSV is read "
                                "at — it is named in every row."
                            )
                        ]
                    )
                    + "<p><a href='/fire-watch-board'>Fire-watch board</a></p>"
                )
                return None, self.html("Fire-watch board", body)
            return None, None
        moment = _moment(text.replace("T", " "))
        if moment is None or "T" not in text:
            body = (
                self.errors_block(
                    [
                        (
                            f"as_of '{text}' is not a valid YYYY-MM-DDTHH:MM "
                            "moment; enter the moment to read the board at. "
                            "No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/fire-watch-board'>Fire-watch board</a></p>"
            )
            return None, self.html("Fire-watch board", body)
        return moment, None

    def fire_watch_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._fire_board_as_of(q, csv_export=False)
        if bad is not None:
            return bad
        intro = (
            "<h1>Fire-watch board</h1>"
            "<p>Hot-work fire watches per site at the moment you "
            "enter, from the <a href='/fire-watch'>fire-watch "
            "register</a>. 29 CFR 1926.352 requires a fire watch "
            "for a sufficient period after hot work and sets no "
            "number of minutes, so the period is the one entered "
            "on each log; no clock is assumed. Log, check, sign "
            "off, correct, withdraw, or restore on the register "
            "screen and the board moves.</p>"
            "<form method='get' action='/fire-watch-board'>"
            "<label>As of <input name='as_of' type='datetime-local' "
            f"value='{esc(q.get('as_of', ''))}' required></label> "
            "<button>Show board</button></form>"
        )
        if as_of is None:
            body = intro + (
                "<p>enter the as-of moment to read who is still "
                "watching, who is overdue, and who has signed off "
                "then; no moment is assumed.</p>"
            )
            return self.html("Fire-watch board", body)
        sites, withdrawn, after = self._fire_board(conn, as_of)
        with_watch = [s for s in sites if s.watches]
        watches = sum(len(s.watches) for s in sites)
        completed = sum(s.completed for s in sites)
        stamp = as_of.strftime("%Y-%m-%dT%H:%M")
        body = intro + (
            f"<p>As of {esc(as_of.strftime(_FMT))}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with a watch: {len(with_watch)}"
            f" · without a watch: {len(sites) - len(with_watch)}"
            f" · watches: {watches}"
            f" · watching: {watches - completed}"
            f" · overdue: {sum(len(s.overdue) for s in sites)}"
            f" · completed: {completed}"
            f" · completed share: {_share(completed, watches)}"
            f" · clear checks: {sum(s.clear for s in sites)}"
            f" · alarm checks: {sum(s.alarm for s in sites)}"
            f" · withdrawn watches: {withdrawn}"
            f" · watches after as-of: {after}</div>"
            f"<p><a href='/fire-watch-board.csv?as_of={stamp}'>"
            "Download fire-watch board CSV</a></p>"
        )
        for site in sites:
            if not site.watches:
                body += (
                    f"<h2>{esc(site.name)}</h2>"
                    "<p>no watch recorded by this moment · "
                    "completed share: undefined</p>"
                )
                continue
            oldest = ""
            if site.overdue:
                watch, minutes = site.overdue[0]
                oldest = (
                    f" · oldest overdue {esc(watch['permit_id'])} by "
                    f"{esc(watch['watcher'])}, {minutes} minutes overdue"
                )
            body += (
                f"<h2>{esc(site.name)}</h2>"
                f"<p>watches: {len(site.watches)}"
                f" · watching: {site.watching}"
                f" · overdue: {len(site.overdue)}"
                f" · completed: {site.completed}"
                " · completed share: "
                f"{_share(site.completed, len(site.watches))}"
                f" · clear checks: {site.clear}"
                f" · alarm checks: {site.alarm}{oldest}</p>"
            )
        return self.html("Fire-watch board", body)

    def fire_watch_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._fire_board_as_of(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        sites, _withdrawn, _after = self._fire_board(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "site",
                "watches",
                "watching",
                "overdue",
                "completed",
                "completed_share",
                "clear_checks",
                "alarm_checks",
                "oldest_overdue_permit",
                "oldest_overdue_watcher",
                "oldest_overdue_minutes",
            ]
        )
        for site in sites:
            oldest = site.overdue[0] if site.overdue else None
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        as_of.strftime(_FMT),
                        site.name,
                        len(site.watches),
                        site.watching,
                        len(site.overdue),
                        site.completed,
                        _share(site.completed, len(site.watches)),
                        site.clear,
                        site.alarm,
                        str(oldest[0]["permit_id"]) if oldest else "",
                        str(oldest[0]["watcher"]) if oldest else "",
                        oldest[1] if oldest else "",
                    )
                ]
            )
        return self.download("fire-watch-board.csv", out.getvalue())
