"""Tester board: GFCI tests per tester at a date.

A view over the GFCI / assured-grounding register, not a
second register. 29 CFR 1926.404(b)(1)(ii) allows approved
GFCIs and (b)(1)(iii) an assured equipment grounding
conductor program with designated competent persons and tests
recorded (README, GFCI / assured grounding tests); no test
quota or pass-rate target is set, so none is assumed here.
The board is read at an as-of date the manager enters and
nothing is preselected. Per tester as recorded it shows live
(non-withdrawn) tests by then split pass/fail, the pass share
in Decimal and undefined when there is no live test, items
touched, sites covered, and the latest live test named.
Withdrawn tests and tests after the entered date are counted
apart and enter no live count; a tester with no live test by
then is named. Recording, withdrawing, or restoring a test on
the GFCI screens moves the board.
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


class _Tester:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.passed = 0
        self.withdrawn = 0
        self.after = 0
        self.items: set[str] = set()
        self.sites: set[str] = set()
        self.latest_item = ""
        self.latest_result = ""
        self.latest_date = ""

    @property
    def failed(self) -> int:
        return self.live - self.passed

    @property
    def share(self) -> str:
        return _share(self.passed, self.live)


class TesterBoardMixin(BoardCommonMixin):
    def _tester_board_rows(self, conn: Connection, asof: date | None) -> list[_Tester]:
        people: dict[str, _Tester] = {}
        for row in conn.execute(
            "SELECT t.*, i.item_id AS item_code, s.name AS site_name "
            "FROM gfci_tests t "
            "JOIN gfci_items i ON i.id=t.item_pk "
            "JOIN sites s ON s.id=i.site_id "
            "ORDER BY t.tested_date, t.id"
        ):
            name = str(row["tested_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Tester(name)
                people[identity_key(name)] = person
            tested = str(row["tested_date"])[:10]
            if asof is not None and tested > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            if str(row["result"]) == "pass":
                person.passed += 1
            person.items.add(identity_key(str(row["item_code"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_item = str(row["item_code"])
            person.latest_result = str(row["result"])
            person.latest_date = tested
        return list(people.values())

    def _tester_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Tester board",
            href="/tester-board",
        )

    def tester_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._tester_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._tester_board_rows(conn, asof)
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
            "<h1>Tester board</h1>"
            "<p>GFCI and assured-grounding tests per tester as "
            "recorded, from the <a href='/gfci'>GFCI "
            "register</a>: live tests by the date you enter, "
            "split pass and fail, items touched, sites "
            "covered, and the latest live test. No test quota "
            "or pass-rate target is built in; the as-of date "
            "is yours to enter. Record, withdraw, or restore "
            "a test on the GFCI screens and the board "
            "moves.</p>"
        )
        share = "undefined" if asof is None else _share(passed, live)
        summary = (
            f"<div class='card'><b>testers: {len(people)}</b>"
            f" · live tests: {live}"
            f" · pass: {passed}"
            f" · fail: {live - passed}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · pass share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "tested by then; no date is assumed.</p>"
                + summary
                + form
                + self._tester_board_table(people, None)
            )
            return self.html("Tester board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/tester-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._tester_board_table(people, asof)
        )
        return self.html("Tester board", body)

    def _tester_board_table(self, people: list[_Tester], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.passed} pass · "
                f"{person.failed} fail · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.items)} items · "
                f"{len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_item and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_item)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.latest_item:
                latest = (
                    f"{esc(person.latest_item)} {esc(person.latest_result)} on "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live test by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Tester</th><th>Tests</th>"
            "<th>Pass share</th><th>Latest live test</th></tr>" + rows + "</table>"
        )

    def tester_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._tester_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._tester_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "tester",
                "live_tests",
                "pass",
                "fail",
                "withdrawn",
                "after_asof",
                "pass_share",
                "items",
                "sites",
                "latest_item",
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
                len(person.items),
                len(person.sites),
                person.latest_item,
                person.latest_result,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("tester-board.csv", out.getvalue())
