"""Kit checker board: first-aid kit checks per checker.

A view over the first-aid kit register, not a second
register. 29 CFR 1926.50(d)(2) requires kit contents checked
by the employer before being sent out on each job and at
least weekly on each job to ensure expended items are
replaced (README, First-aid kits); no check quota or
complete-rate target is set, so none is assumed here. The
board is read at an as-of date the manager enters and
nothing is preselected. Per checker as recorded it shows
live checks by then (standing checks on live kits) split
complete and missing, the complete share in Decimal and
undefined when there is no live check, kits and sites
touched, and the latest live check named. Withdrawn checks,
checks on withdrawn kits, and checks after the entered date
are counted apart in that precedence and enter no live
count; a checker with no live check by then is named.
Recording, withdrawing, or restoring a check or a kit on
the first-aid screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Checker:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.complete = 0
        self.withdrawn = 0
        self.on_withdrawn_kits = 0
        self.after = 0
        self.kits: set[str] = set()
        self.sites: set[str] = set()
        self.latest_kit = ""
        self.latest_result = ""
        self.latest_date = ""

    @property
    def missing(self) -> int:
        return self.live - self.complete

    @property
    def share(self) -> str:
        return _share(self.complete, self.live)


class KitCheckerBoardMixin(BoardCommonMixin):
    def _kit_checker_rows(self, conn: Connection, asof: date | None) -> list[_Checker]:
        people: dict[str, _Checker] = {}
        for row in conn.execute(
            "SELECT c.*, k.kit_id AS kit_code, k.withdrawn AS kit_withdrawn, "
            "s.name AS site_name "
            "FROM first_aid_checks c "
            "JOIN first_aid_kits k ON k.id=c.kit_pk "
            "JOIN sites s ON s.id=k.site_id "
            "ORDER BY c.checked_date, c.id"
        ):
            name = str(row["checked_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Checker(name)
                people[identity_key(name)] = person
            checked = str(row["checked_date"])[:10]
            if asof is not None and checked > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            if row["kit_withdrawn"]:
                person.on_withdrawn_kits += 1
                continue
            person.live += 1
            if str(row["result"]) == "complete":
                person.complete += 1
            person.kits.add(identity_key(str(row["kit_code"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_kit = str(row["kit_code"])
            person.latest_result = str(row["result"])
            person.latest_date = checked
        return list(people.values())

    def _kit_checker_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Kit checker board",
            href="/kit-checker-board",
        )

    def kit_checker_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._kit_checker_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._kit_checker_rows(conn, asof)
        live = sum(p.live for p in people)
        complete = sum(p.complete for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        on_withdrawn = sum(p.on_withdrawn_kits for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Kit checker board</h1>"
            "<p>First-aid kit checks per checker as recorded, "
            "from the <a href='/first-aid'>first-aid kit "
            "register</a>: live checks by the date you enter, "
            "split complete and missing, kits and sites "
            "touched, and the latest live check. No check quota "
            "or complete-rate target is built in; the as-of "
            "date is yours to enter. Record, withdraw, or "
            "restore a check or a kit on the first-aid screens "
            "and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(complete, live)
        summary = (
            f"<div class='card'><b>checkers: {len(people)}</b>"
            f" · live checks: {live}"
            f" · complete: {complete}"
            f" · missing: {live - complete}"
            f" · withdrawn: {withdrawn}"
            f" · on withdrawn kits: {on_withdrawn}"
            f" · after as-of: {after}"
            f" · complete share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "checked by then; no date is assumed.</p>"
                + summary
                + form
                + self._kit_checker_table(people, None)
            )
            return self.html("Kit checker board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/kit-checker-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._kit_checker_table(people, asof)
        )
        return self.html("Kit checker board", body)

    def _kit_checker_table(self, people: list[_Checker], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.complete} complete · "
                f"{person.missing} missing · {person.withdrawn} withdrawn · "
                f"{person.on_withdrawn_kits} on withdrawn kits · "
                f"{person.after} after as-of · {len(person.kits)} kits · "
                f"{len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_kit and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_kit)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_kit:
                latest = (
                    f"{esc(person.latest_kit)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}"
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
            "<th>Complete share</th><th>Latest live check</th></tr>" + rows + "</table>"
        )

    def kit_checker_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._kit_checker_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._kit_checker_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "checker",
                "live_checks",
                "complete",
                "missing",
                "withdrawn",
                "on_withdrawn_kits",
                "after_asof",
                "complete_share",
                "kits",
                "sites",
                "latest_kit",
                "latest_result",
                "latest_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.complete,
                person.missing,
                person.withdrawn,
                person.on_withdrawn_kits,
                person.after,
                person.share,
                len(person.kits),
                len(person.sites),
                person.latest_kit,
                person.latest_result,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("kit-checker-board.csv", out.getvalue())
