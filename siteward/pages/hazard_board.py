"""Hazard board: near-miss/hazard reports per site at a date.

A view over the near-miss and hazard report register, not a second
register. OSHA's Recommended Practices for Safety and Health
Programs in Construction (OSHA 3886,
http://www.osha.gov/sites/default/files/publications/OSHA3886.pdf)
recommends a simple procedure for workers to report injuries,
incidents including near misses/close calls, and hazards. No
deadline, frequency, or severity scale is built in, so the board
is read at an as-of date the manager enters, with the open-age
days the manager works to; nothing is assumed or preselected.
Per site the board counts live reports reported by then, split by
kind and by open / converted to a corrective action, the
converted share in Decimal (undefined when the site has no live
report), the oldest open report by id with its age in days, the
open reports older than the entered age, and the open reports
with no immediate action recorded. Withdrawn reports are counted
apart and enter no live count; reports reported after the entered
date enter no count. Recording, converting, withdrawing, or
restoring a report on the hazard screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from .boards_common import share as _share
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    esc,
    written_whole_value,
)
from .drills_actions import csv_cell


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.near = 0
        self.hazard = 0
        self.open = 0
        self.converted = 0
        self.older = 0
        self.no_immediate = 0
        self.withdrawn = 0
        self.oldest_open_id = ""
        self.oldest_open_date = ""

    @property
    def share(self) -> str:
        return _share(self.converted, self.live)


class HazardBoardMixin(PageMixin):
    def _hazard_board_sites(
        self, conn: Connection, asof: date | None, age_days: int | None
    ) -> tuple[list[_Site], int]:
        sites: dict[int, _Site] = {}
        for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
            sites[int(row["id"])] = _Site(str(row["name"]))
        after = 0
        for row in conn.execute(
            "SELECT * FROM hazard_reports ORDER BY reported_date, id"
        ):
            if asof is not None and row["reported_date"] > asof.isoformat():
                after += 1
                continue
            site = sites.get(int(row["site_id"]))
            if site is None:
                continue
            if row["withdrawn"]:
                site.withdrawn += 1
                continue
            site.live += 1
            if row["kind"] == "near_miss":
                site.near += 1
            else:
                site.hazard += 1
            if row["action_id"]:
                site.converted += 1
                continue
            site.open += 1
            if not site.oldest_open_date or row["reported_date"] < (
                site.oldest_open_date
            ):
                site.oldest_open_date = str(row["reported_date"])
                site.oldest_open_id = str(row["report_id"])
            if not str(row["immediate_action"]).strip():
                site.no_immediate += 1
            if asof is not None and age_days is not None:
                age = (asof - date.fromisoformat(row["reported_date"])).days
                if age > age_days:
                    site.older += 1
        return sorted(sites.values(), key=lambda s: s.name), after

    def _hazard_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, int | None, Response | None]:
        text = q.get("asof", "").strip()
        age_text = q.get("age_days", "").strip()
        if not text:
            if csv_export:
                body = (
                    self.errors_block(
                        [
                            (
                                "asof is empty; enter the as-of date "
                                "(YYYY-MM-DD) the board CSV is read at — it "
                                "is named in every row."
                            )
                        ]
                    )
                    + "<p><a href='/hazard-board'>Hazard board</a></p>"
                )
                return None, None, self.html("Hazard board", body)
            return None, None, None
        if not self.valid_date(text):
            body = (
                self.errors_block(
                    [
                        (
                            f"asof '{text}' is not a valid YYYY-MM-DD date; "
                            "enter the date to read the board at. "
                            "No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/hazard-board'>Hazard board</a></p>"
            )
            return None, None, self.html("Hazard board", body)
        if not age_text:
            if csv_export:
                body = (
                    self.errors_block(
                        [
                            (
                                "age_days is empty; enter the open-age "
                                "days you work to — it is named in "
                                "every row and none is assumed."
                            )
                        ]
                    )
                    + "<p><a href='/hazard-board'>Hazard board</a></p>"
                )
                return None, None, self.html("Hazard board", body)
            return date.fromisoformat(text), None, None
        if not age_text.isdecimal():
            body = (
                self.errors_block(
                    [
                        (
                            f"age_days '{age_text}' is not a whole number "
                            "of days (0 or more); enter the open-age "
                            "days you work to. No counts are shown "
                            "for it."
                        )
                    ]
                )
                + "<p><a href='/hazard-board'>Hazard board</a></p>"
            )
            return None, None, self.html("Hazard board", body)
        return date.fromisoformat(text), written_whole_value(age_text), None

    def hazard_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, age_days, bad = self._hazard_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._hazard_board_sites(conn, asof, age_days)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<label>Open older than (days you work to)</label>"
            f"<input name='age_days' value='{esc(q.get('age_days', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Hazard board</h1>"
            "<p>Near-miss and hazard reports per site, from the "
            "<a href='/hazards'>near misses &amp; hazards register</a>: "
            "live reports reported by the date you enter, split by "
            "kind and by open / converted to a corrective action, "
            "with the oldest open report to chase. No deadline or "
            "severity scale is built in; the as-of date and the "
            "open-age days are yours to enter. Record, convert, "
            "withdraw, or restore a report on the hazard screens "
            "and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date and the open-age "
                "days to read which reports are still open then; "
                "no date is assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live: {live}"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._hazard_board_table(sites, None, None)
            )
            return self.html("Hazard board", body)
        near = sum(s.near for s in sites)
        hazard = sum(s.hazard for s in sites)
        open_count = sum(s.open for s in sites)
        converted = sum(s.converted for s in sites)
        older = sum(s.older for s in sites)
        no_immediate = sum(s.no_immediate for s in sites)
        age_label = (
            f" · open older than {age_days} days: {older}"
            if age_days is not None
            else " · enter age_days to count open older than it"
        )
        csv_link = (
            f"<p><a href='/hazard-board.csv?asof={quote(asof.isoformat())}"
            f"&amp;age_days={age_days}'>Download board CSV</a></p>"
            if age_days is not None
            else ""
        )
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · live: {live}"
            f" · near misses: {near}"
            f" · hazards: {hazard}"
            f" · open: {open_count}"
            f" · converted: {converted}"
            f" · converted share: {_share(converted, live)}"
            + age_label
            + f" · open without immediate action: {no_immediate}"
            f" · withdrawn: {withdrawn}"
            f" · reported after as-of: {after}</div>"
            + form
            + csv_link
            + self._hazard_board_table(sites, asof, age_days)
        )
        return self.html("Hazard board", body)

    def _hazard_board_table(
        self, sites: list[_Site], asof: date | None, age_days: int | None
    ) -> str:
        rows = ""
        for site in sites:
            if site.live == 0:
                state = "no live report"
            elif asof is None:
                state = "live"
            elif site.open:
                state = "open reports to chase"
            else:
                state = "all converted"
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
                oldest = ""
            else:
                counts = (
                    f"{site.live} live · {site.near} near miss(es) · "
                    f"{site.hazard} hazard(s) · {site.open} open · "
                    f"{site.converted} converted"
                )
                if age_days is not None:
                    counts += f" · {site.older} older than {age_days} days"
                counts += f" · {site.no_immediate} without immediate action"
                share = site.share
                if site.oldest_open_id:
                    age = (asof - date.fromisoformat(site.oldest_open_date)).days
                    oldest = (
                        f"{esc(site.oldest_open_id)} "
                        f"({esc(site.oldest_open_date)}, {age} days)"
                    )
                else:
                    oldest = ""
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{oldest}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live reports</th><th>Converted share</th>"
            "<th>Oldest open</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def hazard_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, age_days, bad = self._hazard_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None and age_days is not None
        sites, _after = self._hazard_board_sites(conn, asof, age_days)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "age_days",
                "site",
                "live",
                "near_misses",
                "hazards",
                "open",
                "converted",
                "converted_share",
                "open_older_than_age_days",
                "open_without_immediate_action",
                "oldest_open_id",
                "oldest_open_date",
                "oldest_open_age_days",
                "withdrawn",
            ]
        )
        for site in sites:
            age = (
                (asof - date.fromisoformat(site.oldest_open_date)).days
                if site.oldest_open_date
                else ""
            )
            values: list[object] = [
                asof.isoformat(),
                age_days,
                site.name,
                site.live,
                site.near,
                site.hazard,
                site.open,
                site.converted,
                site.share,
                site.older,
                site.no_immediate,
                site.oldest_open_id,
                site.oldest_open_date,
                age,
                site.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("hazard-board.csv", out.getvalue())
