"""First-aid board: live kits per site at an entered date.

A view over the first-aid kit register, not a second register.
29 CFR 1926.50(d)(1) requires first aid supplies be easily
accessible when required, and 1926.50(d)(2) requires the kit
contents be checked by the employer before being sent out on
each job and at least weekly on each job to ensure expended
items are replaced
(https://www.ecfr.gov/current/title-29/section-1926.50).
Appendix A to 1926.50 is non-mandatory, so contents and the
check interval stay as entered for each kit and the board is
read at a date the manager enters; nothing is assumed or
preselected. Per site the board counts live kits overdue, due
today, and in date at the entered date (next check due is the
last standing check by then, or the placed date, plus the
entered interval), the incomplete kits whose last standing
check by then named missing items, the never-checked kits, the
not-overdue share in Decimal (undefined when the site has no
live kit), the oldest overdue due date, and the responsible
people with overdue kits by name. Withdrawn kits are counted
apart and enter no live count; kits placed after the entered
date and checks dated after it enter no count. Recording a
check, withdrawing, or restoring a kit on the first-aid
screens moves the board.
"""

from collections import Counter
from datetime import date
from typing import cast

from ..importing_common import identity_key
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
from .first_aid_actions import last_check, next_due


class _Site(BoardSite):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.incomplete = 0
        self.never = 0
        self.overdue_people: Counter[str] = Counter()
        self.overdue_names: dict[str, str] = {}


class FirstAidBoardMixin(BoardCommonMixin):
    def _first_aid_board_sites(
        self, conn: Connection, asof: date | None
    ) -> tuple[list[_Site], int]:
        sites = board_sites(conn, _Site)
        checks = grouped_board_rows(
            conn,
            "SELECT * FROM first_aid_checks ORDER BY checked_date, id",
            key_column="kit_pk",
            date_column="checked_date",
            asof=asof,
        )
        after = 0
        rows = conn.execute(
            "SELECT * FROM first_aid_kits ORDER BY placed_date, id"
        ).fetchall()
        for row in rows:
            site, after_row = board_row_site(sites, cast(Row, row), asof, "placed_date")
            after += int(after_row)
            if site is None:
                continue
            kit_checks = checks.get(int(row["id"]), [])
            due = next_due(cast(Row, row), kit_checks)
            note_next_due(site, due)
            if asof is None:
                continue
            last = last_check(kit_checks)
            if last is None:
                site.never += 1
            elif last["result"] == "missing":
                site.incomplete += 1
            state, _oldest = classify_board_due(site, due, asof)
            if state == "overdue":
                responsible = str(row["responsible"])
                display = site.overdue_names.setdefault(
                    identity_key(responsible), responsible
                )
                site.overdue_people[display] += 1
        ordered = sorted(sites.values(), key=lambda s: s.name)
        return ordered, after

    def _first_aid_board_asof(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="First-aid board",
            href="/first-aid-board",
        )

    def first_aid_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._first_aid_board_asof(q, csv_export=False)
        if bad is not None:
            return bad
        sites, after = self._first_aid_board_sites(conn, asof)
        live = sum(s.live for s in sites)
        withdrawn = sum(s.withdrawn for s in sites)
        form = board_asof_form(q)
        intro = (
            "<h1>First-aid board</h1>"
            "<p>Live first-aid kits per site, from the "
            "<a href='/first-aid'>first-aid kit register</a>: the "
            "next check due is the last standing check by the "
            "entered date (or the placed date) plus the check "
            "interval in days entered for that kit, and the "
            "not-overdue share is live kits not past due over "
            "live kits. 29 CFR 1926.50(d)(2) requires kits be "
            "checked at least weekly on each job; no interval is "
            "assumed here. Record a check, withdraw, or restore "
            "a kit on the first-aid screens and the board "
            "moves.</p>"
        )
        card = (
            site_board_card_head(sites, live)
            + f" · incomplete: {sum(s.incomplete for s in sites)}"
            + f" · never checked: {sum(s.never for s in sites)}"
            + f" · withdrawn: {withdrawn}"
            + f" · placed after as-of: {after}</div>"
        )
        body = site_board_page_body(
            intro,
            asof,
            form,
            "/first-aid-board.csv",
            self._first_aid_board_table(sites, asof),
            checks_noun="checks",
            no_asof_card=site_board_no_asof_card(len(sites), live, withdrawn),
            asof_card=card,
        )
        return self.html("First-aid board", body)

    def _first_aid_board_table(self, sites: list[_Site], asof: date | None) -> str:
        rows = ""
        for site in sites:
            state = site_board_state(
                site, asof, empty_state="no live kit", mid_state=""
            )
            people = ", ".join(
                f"{esc(name)} ({count} overdue)"
                for name, count in sorted(site.overdue_people.items())
            )
            asof_counts = (
                f"{site.live} live · {site.overdue} overdue · "
                f"{site.due_today} due today · {site.in_date} in date · "
                f"{site.incomplete} incomplete · "
                f"{site.never} never checked"
            )
            tail = (
                f"<td>{esc(site.oldest_overdue)}</td>"
                f"<td>{esc(site.next_due)}</td>"
                f"<td>{people}</td>"
                f"<td>{site.withdrawn} withdrawn</td></tr>"
            )
            rows += site_board_table_row(site, state, asof, asof_counts, tail)
        return (
            "<table><tr><th>Site</th><th>State</th>"
            "<th>Live kits</th><th>Not-overdue share</th>"
            "<th>Oldest overdue due</th><th>Next due</th>"
            "<th>Responsible overdue</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def first_aid_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._first_aid_board_asof(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        sites, _after = self._first_aid_board_sites(conn, asof)
        header = [
            *SITE_BOARD_CSV_HEAD,
            "incomplete",
            "never_checked",
            "not_overdue_share",
            "oldest_overdue_due",
            "next_due",
            "responsible_overdue",
            "withdrawn",
        ]
        rows: list[list[object]] = []
        for site in sites:
            people = "; ".join(
                f"{name} ({count})"
                for name, count in sorted(site.overdue_people.items())
            )
            rows.append(
                [
                    *site_board_csv_head(asof, site),
                    site.incomplete,
                    site.never,
                    site.share,
                    site.oldest_overdue,
                    site.next_due,
                    people,
                    site.withdrawn,
                ]
            )
        return self._board_csv("first-aid-board.csv", header, rows)
