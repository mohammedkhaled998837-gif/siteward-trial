"""Ladder board: ladders per site at an entered date.

A view over the ladder register, not a second register.
29 CFR 1926.1053(b)(15) requires ladders to be inspected
periodically by a competent person
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.1053);
it names no number of days, so the period entered per ladder
(or before each use, chosen explicitly) is what counts, and
1926.1053(b)(16) requires a defective ladder to be tagged
"Do Not Use" and withdrawn until repaired. The board is read
at a date the manager enters; nothing is assumed or
preselected. Per site it counts live ladders cleared, overdue,
due before use, do not use, and never inspected at that date,
with the cleared share in Decimal (undefined when no live
ladder), the oldest overdue ladder named with its due date,
and assigned-but-not-cleared ladders counted as recall. The
latest standing inspection on or before the date decides;
inspections after it enter no count, and retired ladders are
counted apart. A site with no live ladder is named, including
a ladder site text with no sites row, which keeps its own row.
Recording, voiding, or restoring an inspection, assigning or
returning a ladder, or retiring or restoring one on the ladder
and equipment screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell
from .equipment import equipment_state


class _Site:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.cleared = 0
        self.overdue = 0
        self.due = 0
        self.do_not_use = 0
        self.never = 0
        self.retired = 0
        self.assigned = 0
        self.recall = 0
        self.oldest_id = ""
        self.oldest_due = ""

    @property
    def share(self) -> str:
        return _share(self.cleared, self.live)

    def state(self) -> str:
        if not self.live:
            return "no live ladder"
        if self.cleared == self.live:
            return "all cleared"
        return "attention"

    def oldest_text(self, asof: date) -> str:
        if not self.oldest_due:
            return ""
        days = (asof - date.fromisoformat(self.oldest_due)).days
        return f"{self.oldest_id} due {self.oldest_due}, overdue, {days} days"


class LadderBoardMixin(BoardCommonMixin):
    def _ladder_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites: dict[str, _Site] = {}
        for row in conn.execute("SELECT name FROM sites ORDER BY name, id"):
            # One site respelled with different case or spacing is
            # the same row, never two splitting its ladders; the
            # first recorded spelling stays the row name.
            sites.setdefault(identity_key(str(row["name"])), _Site(str(row["name"])))
        after = 0
        items = conn.execute(
            "SELECT * FROM equipment_items ORDER BY item_id"
        ).fetchall()
        for item in items:
            if str(item["kind"]).strip().lower() != "ladder":
                continue
            name = str(item["site"]).strip()
            site = sites.setdefault(identity_key(name), _Site(name))
            if item["retired_reason"]:
                site.retired += 1
                continue
            site.live += 1
            if asof is None:
                continue
            after += int(
                conn.execute(
                    "SELECT COUNT(*) FROM equipment_inspections "
                    "WHERE item_id=? AND void_reason='' "
                    "AND inspection_date>?",
                    (item["id"], asof.isoformat()),
                ).fetchone()[0]
            )
            latest: Row | None = conn.execute(
                "SELECT * FROM equipment_inspections WHERE item_id=? "
                "AND void_reason='' AND inspection_date<=? "
                "ORDER BY inspection_date DESC, id DESC LIMIT 1",
                (item["id"], asof.isoformat()),
            ).fetchone()
            _label, next_due, cleared = equipment_state(item, latest, asof)
            if latest is None:
                site.never += 1
            elif latest["result"] == "fail":
                site.do_not_use += 1
            elif cleared:
                site.cleared += 1
            elif item["basis"] == "each_use":
                site.due += 1
            else:
                site.overdue += 1
                if not site.oldest_due or next_due < site.oldest_due:
                    site.oldest_due = next_due
                    site.oldest_id = str(item["item_id"])
            assignment: Row | None = conn.execute(
                "SELECT * FROM equipment_assignments WHERE item_id=? "
                "AND assigned_date<=? "
                "AND (returned_date='' OR returned_date>?) "
                "ORDER BY id DESC LIMIT 1",
                (item["id"], asof.isoformat(), asof.isoformat()),
            ).fetchone()
            if assignment is not None:
                site.assigned += 1
                if not cleared:
                    site.recall += 1
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _ladder_board_params(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Ladder board",
            href="/ladder-board",
        )

    def ladder_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._ladder_board_params(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._ladder_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        retired = sum(s.retired for s in sites)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Ladder board</h1>"
            "<p>Ladders per site, from the "
            "<a href='/ladders'>ladder register</a>: cleared, "
            "overdue, due before use, do not use, and never "
            "inspected at the date you enter, by the period "
            "entered for each ladder. No period is assumed; "
            "record an inspection or assign, return, retire, or "
            "restore a ladder on the ladder and equipment "
            "screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read which "
                "ladders are cleared, overdue, due before use, "
                "do not use, or never inspected; no date is "
                "assumed.</p>"
                f"<div class='card'><b>sites: {len(sites)}</b>"
                f" · live ladders: {live}"
                f" · retired: {retired}"
                " · cleared share: undefined</div>"
                + form
                + self._ladder_board_table(sites, None)
            )
            return self.html("Ladder board", body)
        with_live = sum(1 for s in sites if s.live)
        cleared = sum(s.cleared for s in sites)
        csv_link = f"/ladder-board.csv?asof={quote(asof.isoformat())}"
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>sites: {len(sites)}</b>"
            f" · with live ladders: {with_live}"
            f" · without live ladders: {len(sites) - with_live}"
            f" · live ladders: {live}"
            f" · cleared: {cleared}"
            f" · overdue: {sum(s.overdue for s in sites)}"
            f" · due before use: {sum(s.due for s in sites)}"
            f" · do not use: {sum(s.do_not_use for s in sites)}"
            f" · never inspected: {sum(s.never for s in sites)}"
            f" · cleared share: {_share(cleared, live)}"
            f" · retired: {retired}"
            f" · assigned: {sum(s.assigned for s in sites)}"
            f" · recall: {sum(s.recall for s in sites)}"
            f" · inspections after as-of: {after}</div>"
            + form
            + f"<p><a href='{csv_link}'>Download board CSV</a></p>"
            + self._ladder_board_table(sites, asof)
        )
        return self.html("Ladder board", body)

    def _ladder_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            if asof is None:
                counts = f"{site.live} live"
                share = "undefined"
                oldest = ""
            else:
                counts = (
                    f"{site.live} live · cleared {site.cleared} · "
                    f"overdue {site.overdue} · due before use "
                    f"{site.due} · do not use {site.do_not_use} · "
                    f"never inspected {site.never} · assigned "
                    f"{site.assigned} · recall {site.recall}"
                )
                share = site.share
                oldest = site.oldest_text(asof)
            rows += (
                f"<tr><td>{esc(site.name)}</td>"
                f"<td>{esc(site.state())}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{esc(oldest)}</td>"
                f"<td>{site.retired} retired</td></tr>"
            )
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Ladders</th><th>Cleared share</th>"
            "<th>Oldest overdue</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def ladder_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._ladder_board_params(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._ladder_board_sites(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "site",
                "state",
                "live_ladders",
                "cleared",
                "overdue",
                "due_before_use",
                "do_not_use",
                "never_inspected",
                "cleared_share",
                "retired",
                "assigned",
                "recall",
                "oldest_overdue",
                "oldest_overdue_due",
                "overdue_days",
            ]
        )
        for site in sites:
            values: list[object] = [
                asof.isoformat(),
                site.name,
                site.state(),
                site.live,
                site.cleared,
                site.overdue,
                site.due,
                site.do_not_use,
                site.never,
                site.share,
                site.retired,
                site.assigned,
                site.recall,
                site.oldest_id,
                site.oldest_due,
                (asof - date.fromisoformat(site.oldest_due)).days
                if site.oldest_due
                else "",
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("ladder-board.csv", out.getvalue())
