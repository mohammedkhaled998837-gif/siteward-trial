"""Inspector board: equipment inspections per inspector at a date.

A view over the equipment register, not a second register.
29 CFR 1926.20(b)(2) requires frequent and regular inspections
by designated competent persons (README, Equipment inspections);
it prescribes no inspection quota or pass-rate target, so none
is assumed and each inspector is read as recorded. The board is
read at an as-of date the manager enters and nothing is
preselected. Per inspector it shows live (non-void) inspections
by then split pass/fail, the pass share in Decimal (undefined
when none are live by then), items touched, sites covered, and
the latest live inspection named with its result and days
before the date; voided inspections and inspections after the
date are counted apart, and an inspector with no live
inspection by then is named. Recording or voiding an inspection
on the equipment screen moves the board.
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


class _Inspector:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.passed = 0
        self.failed = 0
        self.voided = 0
        self.after = 0
        self.items: set[str] = set()
        self.sites: set[str] = set()
        self.latest_date = ""
        self.latest_item = ""
        self.latest_result = ""

    @property
    def share(self) -> str:
        return _share(self.passed, self.live)


class InspectorBoardMixin(BoardCommonMixin):
    def _inspector_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Inspector]:
        inspectors: dict[str, _Inspector] = {}
        for row in conn.execute(
            "SELECT i.*, e.item_id AS item_code, e.site AS site_name "
            "FROM equipment_inspections i "
            "JOIN equipment_items e ON e.id=i.item_id "
            "ORDER BY i.inspection_date, i.id"
        ):
            name = str(row["inspector"])
            person = inspectors.get(identity_key(name))
            if person is None:
                person = _Inspector(name)
                inspectors[identity_key(name)] = person
            if asof is not None and str(row["inspection_date"]) > asof.isoformat():
                person.after += 1
                continue
            if row["void_reason"]:
                person.voided += 1
                continue
            person.live += 1
            if row["result"] == "pass":
                person.passed += 1
            else:
                person.failed += 1
            person.items.add(identity_key(str(row["item_code"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.latest_date = str(row["inspection_date"])
            person.latest_item = str(row["item_code"])
            person.latest_result = str(row["result"])
        return list(inspectors.values())

    def _inspector_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Inspector board",
            href="/inspector-board",
        )

    def inspector_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._inspector_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._inspector_board_rows(conn, asof)
        live = sum(p.live for p in people)
        passed = sum(p.passed for p in people)
        failed = sum(p.failed for p in people)
        voided = sum(p.voided for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Inspector board</h1>"
            "<p>Equipment inspections per inspector as recorded, "
            "from the <a href='/equipment'>equipment register</a>: "
            "live inspections by the date you enter split pass and "
            "fail, items touched, sites covered, and the latest "
            "live inspection. No inspection quota or pass-rate "
            "target is built in; the as-of date is yours to enter. "
            "Record or void an inspection on the equipment screen "
            "and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(passed, live)
        summary = (
            f"<div class='card'><b>inspectors: {len(people)}</b>"
            f" · live inspections: {live}"
            f" · pass: {passed}"
            f" · fail: {failed}"
            f" · voided: {voided}"
            f" · after as-of: {after}"
            f" · pass share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who had "
                "inspected by then; no date is assumed.</p>"
                + summary
                + form
                + self._inspector_board_table(people, None)
            )
            return self.html("Inspector board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/inspector-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._inspector_board_table(people, asof)
        )
        return self.html("Inspector board", body)

    def _inspector_board_table(
        self, people: list[_Inspector], asof: date | None
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.passed} pass · "
                f"{person.failed} fail · {person.voided} voided · "
                f"{person.after} after as-of · {len(person.items)} items · "
                f"{len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.latest_date and asof is not None:
                days = (asof - date.fromisoformat(person.latest_date)).days
                latest = (
                    f"{esc(person.latest_item)} {esc(person.latest_result)} "
                    f"{esc(person.latest_date)}, {days} days before"
                )
            elif person.live:
                latest = (
                    f"{esc(person.latest_item)} {esc(person.latest_result)} "
                    f"{esc(person.latest_date)}"
                )
            else:
                latest = "no live inspection by then"
            rows += (
                f"<tr><td>{esc(person.name)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Inspector</th><th>Inspections</th>"
            "<th>Pass share</th><th>Latest live inspection</th></tr>"
            + rows
            + "</table>"
        )

    def inspector_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._inspector_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._inspector_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "inspector",
                "live_inspections",
                "pass",
                "fail",
                "voided",
                "after_asof",
                "pass_share",
                "items",
                "sites",
                "latest_live_item",
                "latest_live_result",
                "latest_live_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name,
                person.live,
                person.passed,
                person.failed,
                person.voided,
                person.after,
                person.share,
                len(person.items),
                len(person.sites),
                person.latest_item,
                person.latest_result,
                person.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("inspector-board.csv", out.getvalue())
