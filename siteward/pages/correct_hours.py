"""Correction pages for hours entries."""

import unicodedata
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import TypedDict, cast

from .. import importing, store
from ..forms_tables import display_hours
from ..importing import site_hours_max as _site_hours_max
from ..importing_hours import WorkerPeriod, connected_periods, worker_hours_violation
from .common import Connection, Fields, Files, PageMixin, Response, esc

site_hours_max = cast(Callable[[date, date], Decimal], _site_hours_max)


class OrphanHours(TypedDict):
    employee_id: str
    total: Decimal
    n: int


class CorrectHoursMixin(PageMixin):
    def _orphan_hours(
        self,
        conn: Connection,
        start: str | None = None,
        end: str | None = None,
        site_id: int | None = None,
    ) -> list[OrphanHours]:
        """Hours rows naming an employee who has no worker record
        (e.g. the roster batch was reversed while hours stayed).

        Totals are summed as Decimal in Python, never as REAL:
        1234567.89 + 0.11 prints 1234568, not 1.23457e+06."""
        sql = (
            "SELECT h.employee_id, h.hours FROM hours_entries h WHERE "
            "h.employee_id IS NOT NULL AND h.employee_id != '' AND "
            "NOT EXISTS (SELECT 1 FROM workers w WHERE "
            "w.employee_id = h.employee_id)"
        )
        params: list[object] = []
        if start:
            sql += " AND h.period_end >= ? AND h.period_start <= ?"
            params += [start, end]
        if site_id:
            sql += " AND h.site_id = ?"
            params.append(site_id)
        totals: dict[str, OrphanHours] = {}
        for row in conn.execute(sql + " ORDER BY h.employee_id, h.id", params):
            entry = totals.setdefault(
                row["employee_id"],
                {"employee_id": row["employee_id"], "total": Decimal(0), "n": 0},
            )
            entry["total"] += Decimal(str(row["hours"]))
            entry["n"] += 1
        return [totals[key] for key in sorted(totals)]

    def _orphan_warning(self, orphans: list[OrphanHours]) -> str:
        if not orphans:
            return ""
        named = ", ".join(
            f"{esc(o['employee_id'])} ({display_hours(o['total'])}h in {o['n']} row(s))"
            for o in orphans
        )
        return (
            "<div class='warn'><b>Hours with no worker record:</b> "
            f"{named}. These hours still count in the rates. They "
            "usually remain after a roster import batch was reversed "
            "while its hours batch stayed applied — re-import the "
            "roster, correct the employee ID, or delete the hours "
            "rows if they should not count.</div>"
        )

    def hours_page(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        # Every entry stays reachable for correction: a payroll
        # correction to an old month must not be stranded behind
        # the latest 200 rows once later months are imported.
        # The manager picks a month, and pages of 200 walk the
        # rest; nothing is capped away without a way to it.
        month = q.get("month", "").strip()
        page_raw = q.get("page", "").strip() or "1"
        errors: list[str] = []
        month_start: date | None = None
        month_end: date | None = None
        if month:
            try:
                year_s, month_s = month.split("-")
                if len(year_s) != 4 or len(month_s) != 2:
                    raise ValueError
                month_start = date(int(year_s), int(month_s), 1)
                month_end = date(
                    month_start.year + (month_start.month == 12),
                    month_start.month % 12 + 1,
                    1,
                ) - timedelta(days=1)
            except ValueError:
                errors.append(
                    f"month '{month}' is not a calendar month "
                    "(YYYY-MM); no hours rows are shown for it."
                )
        page_no = 0
        if page_raw.isascii() and page_raw.isdigit() and len(page_raw) <= 9:
            page_no = int(page_raw)
        if page_no < 1:
            errors.append(
                f"page '{page_raw}' is not a page number from 1; "
                "no hours rows are shown for it."
            )
        if errors:
            return self.html(
                "Hours",
                "<h1>Hours entries</h1>" + self.errors_block(errors),
            )
        where = ""
        params: list[object] = []
        if month_start is not None and month_end is not None:
            where = "WHERE h.period_start <= ? AND h.period_end >= ? "
            params = [month_end.isoformat(), month_start.isoformat()]
        total = conn.execute(
            "SELECT COUNT(*) FROM hours_entries h "
            "JOIN sites s ON s.id=h.site_id " + where,
            params,
        ).fetchone()[0]
        pages = max(1, (total + 199) // 200)
        if page_no > pages:
            return self.html(
                "Hours",
                "<h1>Hours entries</h1>"
                + self.errors_block(
                    [
                        (
                            f"page {page_no} does not exist: {total} "
                            f"hours entries make {pages} page(s); "
                            "no hours rows are shown for it."
                        )
                    ]
                ),
            )
        orphans = {o["employee_id"] for o in self._orphan_hours(conn)}
        rows = ""
        shown = 0
        for h in conn.execute(
            "SELECT h.*, s.name site_name FROM hours_entries h "
            "JOIN sites s ON s.id=h.site_id "
            + where
            + "ORDER BY h.period_start DESC, h.id DESC LIMIT 200 OFFSET ?",
            [*params, (page_no - 1) * 200],
        ):
            shown += 1
            orphan = " <b>(no worker record)</b>" if h["employee_id"] in orphans else ""
            rows += f"""
            <tr><td>{esc(h["employee_id"] or "(site)")}{orphan}</td>
            <td>{esc(h["site_name"])}</td>
            <td>{esc(h["period_start"])} to {esc(h["period_end"])}</td>
            <td><span class='print-hours'>{display_hours(h["hours"])}</span>
            <form method='post' action='/hours/{h["id"]}/edit'>
            <input name='hours' value='{esc(h["hours"])}' size='6'>
            <button>Save</button></form></td>
            <td><form method='post' action='/hours/{h["id"]}/delete'>
            <button>Delete (cannot be undone; rates lose these hours)</button>
            </form></td></tr>"""
        month_q = f"month={month}&" if month else ""
        nav = ""
        if page_no > 1:
            nav += f"<a href='/hours?{month_q}page={page_no - 1}'>Previous page</a> "
        if page_no < pages:
            nav += f"<a href='/hours?{month_q}page={page_no + 1}'>Next page</a>"
        scope = f" overlapping {month}" if month else ""
        note = (
            f"<p class='small'>Showing {shown} of {total} hours "
            f"entries{scope} (page {page_no} of {pages}).</p>"
            + (f"<p>{nav}</p>" if nav else "")
        )
        finder = (
            "<form method='get' action='/hours'>"
            "<label>Month <input type='month' name='month' "
            f"value='{esc(month)}'></label>"
            "<button>Show that month</button> "
            "<a href='/hours'>All months</a></form>"
        )
        body = (
            "<h1>Hours entries</h1><p>Correct or delete an hours row; "
            "every change is recorded under Corrections.</p>"
            + finder
            + self._orphan_warning(self._orphan_hours(conn))
            + note
            + "<div class='card'><table><tr><th>Employee</th><th>Site</th>"
            f"<th>Period</th><th>Hours</th><th></th></tr>{rows}"
            "</table></div>"
        )
        return self.html("Hours", body)

    def hours_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        entry_id: str,
        verb: str,
    ) -> Response:
        entry = conn.execute(
            "SELECT * FROM hours_entries WHERE id=?", (entry_id,)
        ).fetchone()
        if entry is None:
            return self.html(
                "Not found",
                f"<h1>Hours entry {esc(entry_id)} not found</h1>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/hours")
        if verb == "delete":
            conn.execute("DELETE FROM hours_entries WHERE id=?", (entry_id,))
            store.audit(
                conn,
                "hours entry",
                entry_id,
                "deleted",
                f"{entry['employee_id']} {entry['period_start']} {entry['hours']}h",
                on=self.today_fn(),
            )
        else:
            # A control character is not part of a number: stripping
            # would trim a whitespace one (VT, FF, NEL) at either end
            # away and save the clean number in silence, while the
            # same character at the edge of an hours import cell is
            # refused by line. Read the value as typed and refuse by
            # name; tab and ordinary spaces stay allowed.
            bad = next(
                (
                    ch
                    for ch in f.get("hours", "")
                    if ch != "\t" and unicodedata.category(ch) == "Cc"
                ),
                None,
            )
            if bad is not None:
                return self.html(
                    "Hours",
                    self.errors_block(
                        [
                            (
                                f"Hours contains the control character "
                                f"U+{ord(bad):04X} — re-enter it without "
                                "control characters. Nothing changed."
                            )
                        ]
                    ),
                )
            raw_hours = f.get("hours", "").strip()
            # The same plain-number parser as the hours import:
            # exponent/underscore/sign forms are refused by name
            # in both, never read as a different-looking number.
            hours = importing.parse_plain_hours(raw_hours)
            if hours is None:
                return self.html(
                    "Hours",
                    self.errors_block(
                        [
                            (
                                f"Hours '{raw_hours}' is not a plain number "
                                "above zero — write it as digits with an "
                                "optional decimal point, not exponent or "
                                "underscore notation. Nothing changed."
                            )
                        ]
                    ),
                )
            if hours <= 0:
                return self.html(
                    "Hours",
                    self.errors_block(
                        ["Hours must be a number above zero. Nothing changed."]
                    ),
                )
            try:
                recorded = Decimal(str(entry["hours"]))
            except InvalidOperation:
                recorded = None
            if recorded is not None and hours == recorded:
                return self.html(
                    "Hours",
                    self.errors_block(
                        [
                            (
                                f"This hours entry already stands at "
                                f"{display_hours(recorded)} hours for "
                                f"{entry['period_start']} to "
                                f"{entry['period_end']}; sending the "
                                "same value changes nothing. "
                                "Nothing changed."
                            )
                        ]
                    ),
                )
            # Same caps as import: one worker cannot work more hours
            # than the period holds; a site total (no employee) sums
            # many workers but not more than a site could work.
            start: date | None
            end: date | None
            try:
                start = date.fromisoformat(entry["period_start"])
                end = date.fromisoformat(entry["period_end"])
            except ValueError:
                start = end = None
            if start is None or end is None or end < start:
                # A stored period that is not a real, forward
                # period cannot be capped; saving anyway would
                # skip the caps in silence. Name it, save nothing.
                return self.html(
                    "Hours",
                    self.errors_block(
                        [
                            (
                                f"Stored period {entry['period_start']} "
                                f"to {entry['period_end']} for this "
                                "hours entry is not a valid forward "
                                "period, so the hours caps cannot be "
                                "checked. Nothing changed."
                            )
                        ]
                    ),
                )
            if start and end and end >= start:
                if entry["employee_id"]:
                    max_hours = Decimal(((end - start).days + 1) * 24)
                    if hours > max_hours:
                        return self.html(
                            "Hours",
                            self.errors_block(
                                [
                                    (
                                        f"Hours {hours} is more than the "
                                        f"{max_hours} hours in the period "
                                        f"{start} to {end} for "
                                        f"{entry['employee_id']}. Nothing changed."
                                    )
                                ]
                            ),
                        )
                    # Same impossible-total rule as import, across
                    # every site: split work is real, but one worker
                    # cannot total more than 24 hours a day.
                    others: list[WorkerPeriod] = []
                    unreadable: list[str] = []
                    for row in conn.execute(
                        "SELECT id, period_start, period_end, hours "
                        "FROM hours_entries WHERE employee_id=? "
                        "AND id<>?",
                        (entry["employee_id"], entry_id),
                    ):
                        try:
                            other_start = date.fromisoformat(row["period_start"])
                            other_end = date.fromisoformat(row["period_end"])
                            other_hours = Decimal(row["hours"])
                            if other_end < other_start:
                                raise ValueError("reversed period")
                            others.append((other_start, other_end, other_hours))
                        except (ValueError, InvalidOperation, TypeError):
                            unreadable.append(
                                f"entry {row['id']} "
                                f"({row['period_start']} to "
                                f"{row['period_end']}, {row['hours']}h)"
                            )
                    if unreadable:
                        return self.html(
                            "Hours",
                            self.errors_block(
                                [
                                    (
                                        f"Stored hours for "
                                        f"{entry['employee_id']} include "
                                        f"{'; '.join(unreadable)}, which "
                                        "is not a valid forward period, "
                                        "so the across-sites cap cannot "
                                        "be checked. Nothing changed."
                                    )
                                ]
                            ),
                        )
                    focus = (start, end, hours)
                    violation = worker_hours_violation(connected_periods(others, focus))
                    if violation is not None:
                        w_start, w_end, required, capacity = violation
                        return self.html(
                            "Hours",
                            self.errors_block(
                                [
                                    (
                                        f"Hours for {entry['employee_id']} "
                                        f"across all sites would total "
                                        f"{required} in {w_start} to {w_end}, "
                                        f"more than the {capacity} hours that "
                                        "period holds (24 hours a day for one "
                                        "worker). Nothing changed."
                                    )
                                ]
                            ),
                        )
                else:
                    max_hours = site_hours_max(start, end)
                    if hours > max_hours:
                        return self.html(
                            "Hours",
                            self.errors_block(
                                [
                                    (
                                        f"Hours '{f.get('hours', '')}' is more "
                                        f"than the {max_hours} hours a site "
                                        f"could work in the period {start} to "
                                        f"{end} (24 hours a day for 1,000,000 "
                                        "workers). Nothing changed."
                                    )
                                ]
                            ),
                        )
            conn.execute(
                "UPDATE hours_entries SET hours=? WHERE id=?", (str(hours), entry_id)
            )
            store.audit(
                conn,
                "hours entry",
                entry_id,
                "edited",
                f"{entry['hours']} -> {hours}",
                on=self.today_fn(),
            )
        return self.redirect("/hours")
