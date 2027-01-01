"""Watcher board: hot-work fire watches per watcher.

A view over the fire-watch register, not a second register.
29 CFR 1926.352 requires a fire watch for a sufficient
period after hot work where fire might develop and sets no
number of minutes (README, Hot-work fire watch), so each
watch period is the minutes entered on its log and no
watcher quota or completed-rate target is assumed here. The
board is read at a moment the manager enters and nothing is
preselected. Per watcher as recorded it shows live watches
by then (work ended on or before it, not withdrawn) split
completed by then, still watching, and overdue past the
entered watch-until with no sign-off by then (due exactly
is not overdue), the completed share in Decimal and
undefined when there is no live watch, sites, permits and
sign-off names touched, the latest live watch named, and
the oldest overdue watch named with its overdue minutes.
Withdrawn watches and watches whose work ends after the
moment are counted apart in that precedence and enter no
live count; a watcher with no live watch by then is named.
Logging, signing off, correcting, withdrawing, or restoring
a watch on the fire-watch screens moves the board.
"""

import csv
import io
from datetime import datetime
from urllib.parse import quote

from ..importing_common import identity_key
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .drills_actions import csv_cell
from .fire_watch_actions import _FMT, _moment, _until
from .grouped_board_common import (
    board_asof_form,
    moment_board_inputs,
)
from .grouped_board_common import share_percent as _watcher_share


class _Watcher:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.completed = 0
        self.watching = 0
        self.overdue = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.permits: set[str] = set()
        self.signoffs: set[str] = set()
        self.latest_permit = ""
        self.latest_at = ""
        self.oldest_overdue_permit = ""
        self.oldest_overdue_minutes = 0

    @property
    def share(self) -> str:
        return _watcher_share(self.completed, self.live)


class WatcherBoardMixin(PageMixin):
    def _watcher_rows(self, conn: Connection, as_of: datetime | None) -> list[_Watcher]:
        people: dict[str, _Watcher] = {}
        for row in conn.execute(
            "SELECT fw.*, p.permit_id AS permit_code, p.site AS permit_site "
            "FROM fire_watches fw JOIN permits p ON p.id=fw.permit_pk "
            "ORDER BY fw.work_ended_at, fw.id"
        ):
            name = str(row["watcher"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Watcher(name)
                people[identity_key(name)] = person
            ended = _moment(str(row["work_ended_at"]))
            if as_of is not None and (ended is None or ended > as_of):
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            completed_at = _moment(str(row["completed_at"]))
            until = _until(row)
            if as_of is not None and completed_at is not None and completed_at <= as_of:
                person.completed += 1
            elif as_of is not None and until is not None and until < as_of:
                person.overdue += 1
                minutes = int((as_of - until).total_seconds() // 60)
                if minutes > person.oldest_overdue_minutes:
                    person.oldest_overdue_minutes = minutes
                    person.oldest_overdue_permit = str(row["permit_code"])
            else:
                person.watching += 1
            person.sites.add(identity_key(str(row["permit_site"])))
            person.permits.add(identity_key(str(row["permit_code"])))
            if str(row["completed_by"]):
                person.signoffs.add(identity_key(str(row["completed_by"])))
            person.latest_permit = str(row["permit_code"])
            person.latest_at = str(row["work_ended_at"])
        return list(people.values())

    def _watcher_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[datetime | None, Response | None]:
        return moment_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/watcher-board",
            title="Watcher board",
        )

    def watcher_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._watcher_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._watcher_rows(conn, as_of)
        live = sum(p.live for p in people)
        completed = sum(p.completed for p in people)
        watching = sum(p.watching for p in people)
        overdue = sum(p.overdue for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = board_asof_form(q, "as_of", "YYYY-MM-DDTHH:MM")
        intro = (
            "<h1>Watcher board</h1>"
            "<p>Hot-work fire watches per watcher as recorded, "
            "from the <a href='/fire-watch'>fire-watch log</a>: "
            "live watches by the moment you enter, split completed "
            "by then, still watching, and overdue past the entered "
            "watch-until with no sign-off, sites, permits and "
            "sign-off names touched, the latest live watch, and "
            "the oldest overdue watch. 29 CFR 1926.352 sets no "
            "number of minutes, so each period is the one entered "
            "on its log; no watcher quota or completed-rate target "
            "is built in, and the as-of moment is yours to enter. "
            "Log, sign off, correct, withdraw, or restore a watch "
            "on the fire-watch screens and the board moves.</p>"
        )
        share = "undefined" if as_of is None else _watcher_share(completed, live)
        summary = (
            f"<div class='card'><b>watchers: {len(people)}</b>"
            f" · live watches: {live}"
            f" · completed: {completed}"
            f" · watching: {watching}"
            f" · overdue: {overdue}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · completed share: {share}</div>"
        )
        if as_of is None:
            body = (
                intro + "<p>Enter the as-of moment to read who had "
                "a live watch by then; no moment is assumed.</p>"
                + summary
                + form
                + self._watcher_table(people, None)
            )
            return self.html("Watcher board", body)
        stamp = quote(as_of.strftime("%Y-%m-%dT%H:%M"))
        body = (
            intro
            + f"<p>As of {esc(as_of.strftime(_FMT))}.</p>"
            + summary
            + form
            + f"<p><a href='/watcher-board.csv?as_of={stamp}'>"
            "Download board CSV</a></p>" + self._watcher_table(people, as_of)
        )
        return self.html("Watcher board", body)

    def _watcher_table(self, people: list[_Watcher], as_of: datetime | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live watches · "
                f"{person.completed} completed · "
                f"{person.watching} watching · "
                f"{person.overdue} overdue · "
                f"{person.withdrawn} withdrawn · "
                f"{person.after} after as-of · "
                f"{len(person.sites)} sites · "
                f"{len(person.permits)} permits · "
                f"{len(person.signoffs)} sign-off names"
            )
            share = "undefined" if as_of is None else person.share
            if person.latest_permit and as_of is not None:
                latest_moment = _moment(person.latest_at)
                minutes = (
                    int((as_of - latest_moment).total_seconds() // 60)
                    if latest_moment is not None
                    else 0
                )
                latest = (
                    f"{esc(person.latest_permit)} work ended "
                    f"{esc(person.latest_at)}, {minutes} minutes before"
                )
            elif person.latest_permit:
                latest = (
                    f"{esc(person.latest_permit)} work ended {esc(person.latest_at)}"
                )
            else:
                latest = "no live watch by then"
            if person.oldest_overdue_permit:
                latest += (
                    f"; oldest overdue {esc(person.oldest_overdue_permit)} "
                    f"{person.oldest_overdue_minutes} minutes overdue"
                )
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Watcher</th><th>Watches</th>"
            "<th>Completed share</th><th>Latest live watch</th></tr>"
            + rows
            + "</table>"
        )

    def watcher_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._watcher_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        people = self._watcher_rows(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "watcher",
                "live_watches",
                "completed",
                "watching",
                "overdue",
                "withdrawn",
                "after_asof",
                "completed_share",
                "sites",
                "permits",
                "signoff_names",
                "latest_permit",
                "latest_work_ended_at",
                "oldest_overdue_permit",
                "oldest_overdue_minutes",
            ]
        )
        for person in people:
            values: list[object] = [
                as_of.strftime(_FMT),
                person.name if person.name else "not recorded",
                person.live,
                person.completed,
                person.watching,
                person.overdue,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                len(person.permits),
                len(person.signoffs),
                person.latest_permit,
                person.latest_at,
                person.oldest_overdue_permit,
                person.oldest_overdue_minutes,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("watcher-board.csv", out.getvalue())
