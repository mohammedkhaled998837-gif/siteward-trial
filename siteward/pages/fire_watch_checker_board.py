"""Fire-watch checker board: timed checks per checker.

A view over the fire-watch register, not a second register.
29 CFR 1926.352 requires a fire watch for a sufficient period
after hot work where fire might develop (README, Hot-work
fire watch) and sets no check quota or clear-rate target, so
none is assumed here. The board is read at an as-of moment
the manager enters and nothing is preselected. Per checker as
recorded it shows live checks by then (standing checks on
standing watches) split clear and smoke_or_fire, the clear
share in Decimal and undefined when there is no live check,
watches and sites touched, and the latest live check named.
Checks after the entered moment, withdrawn checks, and checks
on withdrawn watches are counted apart in that precedence and
enter no live count; a checker with no live check by then is
named. Recording, withdrawing, or restoring a check or a
watch on the fire-watch screens moves the board.
"""

import csv
import io
from datetime import datetime

from ..importing_common import identity_key
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .drills_actions import csv_cell
from .fire_watch_actions import _FMT, _moment
from .grouped_board_common import (
    board_asof_form,
    moment_board_inputs,
)
from .grouped_board_common import share_percent as _fire_watch_checker_share


class _FireWatchChecker:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.clear = 0
        self.withdrawn = 0
        self.on_withdrawn_watches = 0
        self.after = 0
        self.watches: set[str] = set()
        self.sites: set[str] = set()
        self.latest_permit = ""
        self.latest_result = ""
        self.latest_at = ""

    @property
    def smoke_or_fire(self) -> int:
        return self.live - self.clear

    @property
    def share(self) -> str:
        return _fire_watch_checker_share(self.clear, self.live)


class FireWatchCheckerBoardMixin(PageMixin):
    def _fire_watch_checker_rows(
        self, conn: Connection, as_of: datetime | None
    ) -> list[_FireWatchChecker]:
        people: dict[str, _FireWatchChecker] = {}
        for row in conn.execute(
            "SELECT c.*, w.withdrawn AS watch_withdrawn, "
            "p.permit_id AS permit_code, p.site AS site_name "
            "FROM fire_watch_checks c "
            "JOIN fire_watches w ON w.id=c.fire_watch_id "
            "JOIN permits p ON p.id=w.permit_pk "
            "ORDER BY c.checked_at, c.id"
        ):
            name = str(row["checked_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _FireWatchChecker(name)
                people[identity_key(name)] = person
            checked = _moment(str(row["checked_at"]))
            if as_of is not None and (checked is None or checked > as_of):
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            if row["watch_withdrawn"]:
                person.on_withdrawn_watches += 1
                continue
            person.live += 1
            if str(row["result"]) == "clear":
                person.clear += 1
            person.watches.add(identity_key(str(row["permit_code"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_permit = str(row["permit_code"])
            person.latest_result = str(row["result"])
            person.latest_at = str(row["checked_at"])
        return list(people.values())

    def _fire_watch_checker_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[datetime | None, Response | None]:
        return moment_board_inputs(
            self,
            q,
            csv_export=csv_export,
            href="/fire-watch-checker-board",
            title="Fire-watch checker board",
        )

    def fire_watch_checker_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._fire_watch_checker_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._fire_watch_checker_rows(conn, as_of)
        live = sum(p.live for p in people)
        clear = sum(p.clear for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        on_withdrawn = sum(p.on_withdrawn_watches for p in people)
        after = sum(p.after for p in people)
        form = board_asof_form(q, "as_of", "YYYY-MM-DDTHH:MM")
        intro = (
            "<h1>Fire-watch checker board</h1>"
            "<p>Timed fire-watch checks per checker as recorded, "
            "from the <a href='/fire-watch'>fire-watch "
            "register</a>: live checks by the moment you enter, "
            "split clear and smoke_or_fire, watches and sites "
            "touched, and the latest live check. No check quota "
            "or clear-rate target is built in; the as-of "
            "moment is yours to enter. Record, withdraw, or "
            "restore a check or a watch on the fire-watch "
            "screens and the board moves.</p>"
        )
        share = "undefined" if as_of is None else _fire_watch_checker_share(clear, live)
        summary = (
            f"<div class='card'><b>checkers: {len(people)}</b>"
            f" · live checks: {live}"
            f" · clear: {clear}"
            f" · smoke_or_fire: {live - clear}"
            f" · withdrawn: {withdrawn}"
            f" · on withdrawn watches: {on_withdrawn}"
            f" · after as-of: {after}"
            f" · clear share: {share}</div>"
        )
        if as_of is None:
            body = (
                intro + "<p>Enter the as-of moment to read who had "
                "checked by then; no moment is assumed.</p>"
                + summary
                + form
                + self._fire_watch_checker_table(people, None)
            )
            return self.html("Fire-watch checker board", body)
        stamp = as_of.strftime("%Y-%m-%dT%H:%M")
        body = (
            intro
            + f"<p>As of {esc(as_of.strftime(_FMT))}.</p>"
            + summary
            + form
            + f"<p><a href='/fire-watch-checker-board.csv?as_of={stamp}'>"
            "Download board CSV</a></p>" + self._fire_watch_checker_table(people, as_of)
        )
        return self.html("Fire-watch checker board", body)

    def _fire_watch_checker_table(
        self, people: list[_FireWatchChecker], as_of: datetime | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.clear} clear · "
                f"{person.smoke_or_fire} smoke_or_fire · "
                f"{person.withdrawn} withdrawn · "
                f"{person.on_withdrawn_watches} on withdrawn watches · "
                f"{person.after} after as-of · {len(person.watches)} watches · "
                f"{len(person.sites)} sites"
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
                    f"{esc(person.latest_permit)} {esc(person.latest_result)} at "
                    f"{esc(person.latest_at)}, {minutes} minutes before"
                )
            elif person.latest_permit:
                latest = (
                    f"{esc(person.latest_permit)} {esc(person.latest_result)} at "
                    f"{esc(person.latest_at)}"
                )
            else:
                latest = "no live check by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Checker</th><th>Checks</th>"
            "<th>Clear share</th><th>Latest live check</th></tr>" + rows + "</table>"
        )

    def fire_watch_checker_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._fire_watch_checker_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        people = self._fire_watch_checker_rows(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "checker",
                "live_checks",
                "clear",
                "smoke_or_fire",
                "withdrawn",
                "on_withdrawn_watches",
                "after_as_of",
                "clear_share",
                "watches",
                "sites",
                "latest_permit",
                "latest_result",
                "latest_at",
            ]
        )
        stamp = as_of.strftime("%Y-%m-%dT%H:%M")
        for person in people:
            values: list[object] = [
                stamp,
                person.name if person.name else "not recorded",
                person.live,
                person.clear,
                person.smoke_or_fire,
                person.withdrawn,
                person.on_withdrawn_watches,
                person.after,
                person.share,
                len(person.watches),
                len(person.sites),
                person.latest_permit,
                person.latest_result,
                person.latest_at,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("fire-watch-checker-board.csv", out.getvalue())
