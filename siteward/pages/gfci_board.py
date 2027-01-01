"""GFCI board: live items per site at an entered date.

A view over the GFCI / assured-grounding register, not a
second register. 29 CFR 1926.404(b)(1)(ii) sets no federal
test interval for GFCI items, so the entered interval is the
site program's own; (b)(1)(iii)(E) requires assured-grounding
tests at intervals not exceeding 3 months, 6 months for cord
sets and receptacles fixed and not exposed to damage, and
(b)(1)(iii)(F) bars use of equipment that has not met the
paragraph (https://www.ecfr.gov/current/title-29/section-1926.404).
The board is read at a date the manager enters; nothing is
assumed or preselected. Per site it counts live items
overdue, due today, and in date at the entered date (next
due is the earliest due date over the kinds the declared
route requires, each from its latest standing test of that
kind on or before that date, or the in-service date, plus
the entered months), the not-overdue
share in Decimal (undefined when the site has no live item),
do-not-use items with a standing failed test of any kind by
then (a pass clears only fails of its own kind),
never-tested items, items whose entered interval is over
the (E) cap, the protection routes, and the oldest overdue
item by name. Withdrawn items are counted apart, and items
in service after the entered date and tests after it enter
no count. Recording a test, correcting, withdrawing, or
restoring an item on the GFCI screens moves the board.
"""

from datetime import date
from typing import cast

from .boards_common import (
    SITE_BOARD_CSV_HEAD,
    BoardCommonMixin,
    BoardSite,
    board_asof_form,
    board_row_site,
    board_sites,
    classify_board_due,
    grouped_board_rows,
    note_next_due,
    site_board_card_head,
    site_board_csv_head,
    site_board_no_asof_card,
    site_board_page_body,
    site_board_state,
    site_board_table_row,
)
from .common import Connection, Fields, Files, Response, Row, esc
from .gfci_actions import cap_flag, failed_tests, next_due


class _Site(BoardSite):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.do_not_use = 0
        self.never = 0
        self.cap_flagged = 0
        self.gfci = 0
        self.assured = 0
        self.oldest_item = ""


class GfciBoardMixin(BoardCommonMixin):
    def _gfci_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites = board_sites(conn, _Site)
        tests = grouped_board_rows(
            conn,
            "SELECT * FROM gfci_tests ORDER BY tested_date, id",
            key_column="item_pk",
            date_column="tested_date",
            asof=asof,
            skip_withdrawn=True,
        )
        after = 0
        rows = conn.execute(
            "SELECT * FROM gfci_items ORDER BY in_service_date, id"
        ).fetchall()
        for row in rows:
            site, after_row = board_row_site(
                sites, cast(Row, row), asof, "in_service_date"
            )
            after += int(after_row)
            if site is None:
                continue
            if row["protection_kind"] == "gfci":
                site.gfci += 1
            else:
                site.assured += 1
            if cap_flag(row):
                site.cap_flagged += 1
            item_tests = tests.get(int(row["id"]), [])
            if failed_tests(item_tests):
                site.do_not_use += 1
            if not item_tests:
                site.never += 1
            due = next_due(row, item_tests)
            note_next_due(site, due)
            if asof is None:
                continue
            _state, oldest = classify_board_due(site, due, asof)
            if oldest:
                site.oldest_item = str(row["item_id"])
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _gfci_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q, csv_export=csv_export, title="GFCI board", href="/gfci-board"
        )

    def gfci_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._gfci_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._gfci_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = board_asof_form(q)
        intro = (
            "<h1>GFCI board</h1>"
            "<p>Live GFCI and assured-grounding items per site, "
            "from the <a href='/gfci'>GFCI / assured grounding "
            "register</a>: next test due is the last standing "
            "test (or the in-service date) plus the interval in "
            "months entered for that item, and the not-overdue "
            "share is live items not past due over live items. "
            "Record a test, correct, withdraw, or restore an "
            "item on the GFCI screens and the board moves.</p>"
        )
        card = (
            site_board_card_head(sites, live)
            + f" · do not use: {sum(s.do_not_use for s in sites)}"
            + f" · never tested: {sum(s.never for s in sites)}"
            + f" · cap-flagged: {sum(s.cap_flagged for s in sites)}"
            + f" · withdrawn: {withdrawn}"
            + f" · in service after as-of: {after}</div>"
        )
        body = site_board_page_body(
            intro,
            asof,
            form,
            "/gfci-board.csv",
            self._gfci_board_table(sites, asof),
            checks_noun="tests",
            no_asof_card=site_board_no_asof_card(len(sites), live, withdrawn),
            asof_card=card,
        )
        return self.html("GFCI board", body)

    def _gfci_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            state = site_board_state(
                site,
                asof,
                empty_state="no live item",
                mid_state="do not use" if site.do_not_use else "",
            )
            asof_counts = (
                f"{site.live} live · {site.overdue} overdue · "
                f"{site.due_today} due today · {site.in_date} in date · "
                f"{site.do_not_use} do not use · {site.never} never "
                f"tested · {site.cap_flagged} cap-flagged"
            )
            tail = (
                f"<td>{esc(site.oldest_item)}</td>"
                f"<td>{esc(site.oldest_overdue)}</td>"
                f"<td>{esc(site.next_due)}</td>"
                f"<td>{site.gfci} gfci · {site.assured} assured</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
            rows += site_board_table_row(site, state, asof, asof_counts, tail)
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live items</th><th>Not-overdue share</th>"
            "<th>Oldest overdue item</th><th>Oldest overdue due</th>"
            "<th>Next due</th><th>Routes</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def gfci_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._gfci_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._gfci_board_sites(conn, asof)
        header = [
            *SITE_BOARD_CSV_HEAD,
            "not_overdue_share",
            "do_not_use",
            "never_tested",
            "cap_flagged",
            "gfci",
            "assured_grounding",
            "oldest_overdue_item",
            "oldest_overdue_due",
            "next_due",
            "withdrawn",
        ]
        rows: list[list[object]] = [
            [
                *site_board_csv_head(asof, site),
                site.share,
                site.do_not_use,
                site.never,
                site.cap_flagged,
                site.gfci,
                site.assured,
                site.oldest_item,
                site.oldest_overdue,
                site.next_due,
                site.withdrawn,
            ]
            for site in sites
        ]
        return self._board_csv("gfci-board.csv", header, rows)
