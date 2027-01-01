"""Reporter board: hazard reports per reporter at a date.

A view over the existing near-miss and hazard report register,
not a second register. The reporting procedure behind the
record is OSHA 3886 (README, Near misses and hazard reports):
a simple procedure for workers to report injuries, incidents
including near misses/close calls, and hazards, with an option
to report anonymously. A blank reporter is therefore read as
not named and is never merged into a person. No deadline,
frequency or reporter quota is prescribed, so none is assumed.
The board is read at an as-of date the manager enters and
nothing is preselected. Per reporter as recorded it shows live
reports reported by then split by kind, converted by then
(a conversion counts from the day its action was created,
never before) and open, the converted share in Decimal and
undefined when there is
no live report, the sites covered, and the oldest open report
named with its age. Withdrawn reports and reports dated after
the entered date are counted apart and enter no live count; a
reporter with no live report by then is named. A reporter typed
respelled (case or spacing) is the same reporter and counts once
under the first recorded spelling. Recording,
correcting, converting, withdrawing, or restoring a report on
the hazard screens moves the board.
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


class _Reporter:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.near_misses = 0
        self.hazards = 0
        self.converted = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[str] = set()
        self.oldest_open_id = ""
        self.oldest_open_date = ""

    @property
    def open(self) -> int:
        return self.live - self.converted

    @property
    def share(self) -> str:
        return _share(self.converted, self.live)


class ReporterBoardMixin(BoardCommonMixin):
    def _reporter_board_rows(
        self, conn: Connection, asof: date | None
    ) -> list[_Reporter]:
        people: dict[str, _Reporter] = {}
        for row in conn.execute(
            "SELECT h.*, s.name AS site_name, "
            "a.created_date AS converted_on FROM hazard_reports h "
            "JOIN sites s ON s.id=h.site_id "
            "LEFT JOIN actions a ON a.id=h.action_id "
            "ORDER BY h.reported_date, h.id"
        ):
            name = str(row["reporter"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Reporter(name)
                people[identity_key(name)] = person
            if asof is not None and str(row["reported_date"]) > asof.isoformat():
                person.after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            if str(row["kind"]) == "near_miss":
                person.near_misses += 1
            else:
                person.hazards += 1
            person.sites.add(identity_key(str(row["site_name"])))
            converted_on = str(row["converted_on"] or "")[:10]
            if row["action_id"] and (
                asof is None or not converted_on or converted_on <= asof.isoformat()
            ):
                person.converted += 1
            elif not person.oldest_open_id:
                person.oldest_open_id = str(row["report_id"])
                person.oldest_open_date = str(row["reported_date"])
        return list(people.values())

    def _reporter_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Reporter board",
            href="/reporter-board",
        )

    def reporter_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._reporter_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._reporter_board_rows(conn, asof)
        live = sum(p.live for p in people)
        near = sum(p.near_misses for p in people)
        hazards = sum(p.hazards for p in people)
        converted = sum(p.converted for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Reporter board</h1>"
            "<p>Near-miss and hazard reports per reporter as "
            "recorded, from the <a href='/hazards'>hazard "
            "register</a>: live reports reported by the date you "
            "enter, split by kind, converted by that date and "
            "open, sites "
            "covered, and the oldest open report. A blank "
            "reporter reads not named and is never merged into a "
            "person. No reporting deadline or reporter quota is "
            "built in; the as-of date is yours to enter. Record, "
            "correct, convert, withdraw, or restore a report on "
            "the hazard screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(converted, live)
        summary = (
            f"<div class='card'><b>reporters: {len(people)}</b>"
            f" · live reports: {live}"
            f" · near misses: {near}"
            f" · hazards: {hazards}"
            f" · converted: {converted}"
            f" · open: {live - converted}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · converted share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who "
                "reported by then; no date is assumed.</p>"
                + summary
                + form
                + self._reporter_board_table(people, None)
            )
            return self.html("Reporter board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/reporter-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._reporter_board_table(people, asof)
        )
        return self.html("Reporter board", body)

    def _reporter_board_table(self, people: list[_Reporter], asof: date | None) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.near_misses} near misses · "
                f"{person.hazards} hazards · {person.converted} converted · "
                f"{person.open} open · {person.withdrawn} withdrawn · "
                f"{person.after} after as-of · {len(person.sites)} sites"
            )
            share = "undefined" if asof is None else person.share
            if person.oldest_open_id and asof is not None:
                days = (asof - date.fromisoformat(person.oldest_open_date)).days
                oldest = (
                    f"{esc(person.oldest_open_id)} on "
                    f"{esc(person.oldest_open_date)}, {days} days old"
                )
            elif person.oldest_open_id:
                oldest = (
                    f"{esc(person.oldest_open_id)} on {esc(person.oldest_open_date)}"
                )
            elif person.live:
                oldest = "no open report"
            else:
                oldest = "no live report by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not named'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td></tr>"
            )
        return (
            "<table><tr><th>Reporter</th><th>Reports</th>"
            "<th>Converted share</th><th>Oldest open report</th></tr>"
            + rows
            + "</table>"
        )

    def reporter_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._reporter_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        people = self._reporter_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "reporter",
                "live_reports",
                "near_misses",
                "hazards",
                "converted",
                "open",
                "withdrawn",
                "after_asof",
                "converted_share",
                "sites",
                "oldest_open_report",
                "oldest_open_date",
            ]
        )
        for person in people:
            values: list[object] = [
                asof.isoformat(),
                person.name if person.name else "not named",
                person.live,
                person.near_misses,
                person.hazards,
                person.converted,
                person.open,
                person.withdrawn,
                person.after,
                person.share,
                len(person.sites),
                person.oldest_open_id,
                person.oldest_open_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("reporter-board.csv", out.getvalue())
