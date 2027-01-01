"""Scaffold competent person board: inspections per person.

A view over the scaffold tag register, not a second register.
29 CFR 1926.451(f)(3) requires scaffolds and components to be
inspected for visible defects by a competent person before
each work shift, and 1926.32(f) defines a competent person
(README, Scaffold tags); no inspection quota or pass-rate
target is set, so none is assumed here. The board is read at
an as-of date the manager enters and nothing is preselected.
Per competent person as recorded it shows live
(non-withdrawn) inspections by then split pass/fail, the pass
share in Decimal and undefined when there is no live
inspection, scaffolds touched, sites covered, and the latest
live inspection named. Withdrawn inspections and inspections
after the entered date are counted apart and enter no live
count; a person with no live inspection by then is named.
Recording, withdrawing, or restoring an inspection on the
scaffold screens moves the board.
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


class _Person:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.passed = 0
        self.withdrawn = 0
        self.after = 0
        self.scaffolds: set[str] = set()
        self.sites: set[str] = set()
        self.latest_tag = ""
        self.latest_result = ""
        self.latest_date = ""

    @property
    def failed(self) -> int:
        return self.live - self.passed

    @property
    def share(self) -> str:
        return _share(self.passed, self.live)


class ScaffoldCompetentBoardMixin(BoardCommonMixin):
    def _scaffold_competent_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Person]:
        people: dict[str, _Person] = {}
        for row in conn.execute(
            "SELECT t.*, i.tag_id AS tag_code, s.name AS site_name "
            "FROM scaffold_inspections t "
            "JOIN scaffolds i ON i.id=t.scaffold_pk "
            "JOIN sites s ON s.id=i.site_id "
            "ORDER BY t.inspected_date, t.id"
        ):
            name = str(row["competent_person"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Person(name)
                people[identity_key(name)] = person
            inspected = str(row["inspected_date"])[:10]
            if asof is not None and inspected > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            if str(row["result"]) == "pass":
                person.passed += 1
            person.scaffolds.add(identity_key(str(row["tag_code"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_tag = str(row["tag_code"])
            person.latest_result = str(row["result"])
            person.latest_date = inspected
        return list(people.values())

    def _scaffold_competent_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Scaffold competent person board",
            href="/scaffold-competent-board",
        )

    def scaffold_competent_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._scaffold_competent_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._scaffold_competent_rows(conn, asof)
        live = sum(p.live for p in people)
        passed = sum(p.passed for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Scaffold competent person board</h1>"
            "<p>Scaffold inspections per competent person as "
            "recorded, from the <a href='/scaffolds'>scaffold "
            "tag register</a>: live inspections by the date "
            "you enter, split pass and fail, scaffolds "
            "touched, sites covered, and the latest live "
            "inspection. No inspection quota or pass-rate "
            "target is built in; the as-of date is yours to "
            "enter. Record, withdraw, or restore an "
            "inspection on the scaffold screens and the "
            "board moves.</p>"
        )
        share = "undefined" if asof is None else _share(passed, live)
        summary = (
            f"<div class='card'><b>competent persons: {len(people)}</b>"
            f" · live inspections: {live}"
            f" · pass: {passed}"
            f" · fail: {live - passed}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · pass share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "inspected by then; no date is assumed.</p>"
                + summary
                + form
                + self._scaffold_competent_table(people, None)
            )
            return self.html("Scaffold competent person board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + "<p><a href='/scaffold-competent-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._scaffold_competent_table(people, asof)
        )
        return self.html("Scaffold competent person board", body)

    def _scaffold_competent_table(
        self, people: list[_Person], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.passed} pass · "
                f"{person.failed} fail · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.scaffolds)} scaffolds · "
                f"{len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_tag and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_tag)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_tag:
                latest = (
                    f"{esc(person.latest_tag)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live inspection by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Competent person</th><th>Inspections</th>"
            "<th>Pass share</th><th>Latest live inspection</th></tr>"
            + rows
            + "</table>"
        )

    def scaffold_competent_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._scaffold_competent_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._scaffold_competent_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "competent_person",
                "live_inspections",
                "pass",
                "fail",
                "withdrawn",
                "after_asof",
                "pass_share",
                "scaffolds",
                "sites",
                "latest_tag",
                "latest_result",
                "latest_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not recorded",
                person.live,
                person.passed,
                person.failed,
                person.withdrawn,
                person.after,
                person.share,
                len(person.scaffolds),
                len(person.sites),
                person.latest_tag,
                person.latest_result,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("scaffold-competent-board.csv", out.getvalue())
