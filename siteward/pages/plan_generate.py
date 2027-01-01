"""Inspection plan generation, split from plan_items.py by
job; PlanItemsMixin inherits this, so the combined class
is unchanged.
"""

from datetime import date, timedelta

from .. import rules
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .plan_view import canonical_month


class PlanGenerateMixin(PageMixin):
    def plan_generate(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        typed_month = (f.get("month") or "").strip()
        month = canonical_month(typed_month)
        if month is None:
            return self.html(
                "Inspection plan",
                self.errors_block(
                    [(f"month '{typed_month}' is not a calendar month (YYYY-MM).")]
                )
                + "<p>Nothing was saved.</p>",
            )
        year, mon = int(month[:4]), int(month[5:7])
        if not 1900 <= year <= 2200:
            return self.html(
                "Inspection plan",
                self.errors_block(
                    [(f"month '{typed_month}' is not a calendar month (YYYY-MM).")]
                )
                + "<p>Nothing was saved.</p>",
            )
        start = date(year, mon, 1)
        end = date(year + (mon == 12), mon % 12 + 1, 1) - timedelta(days=1)
        made = existed = 0
        skipped = []
        outside: list[str] = []
        for item in conn.execute(
            "SELECT i.*, s.name AS site_name, s.opened_date, "
            "s.closed_date FROM plan_items i "
            "JOIN sites s ON s.id=i.site_id"
        ).fetchall():
            if item["frequency_kind"] == "event":
                continue
            try:
                dates = rules.plan_dates(item, start, end)
            except (ValueError, TypeError, ZeroDivisionError):
                # A row stored before creation validation existed:
                # name it and generate the rest instead of 500.
                skipped.append(item)
                continue
            # An occurrence is owed only inside its site's life:
            # generating a month after the site closed (or one
            # starting before it opened) must not create planned
            # inspections nobody can ever do, which would sit in
            # the denominator overdue forever. The clipped dates
            # are named, never silently made or dropped.
            opened = str(item["opened_date"] or "")
            closed = str(item["closed_date"] or "")
            clipped = [
                due
                for due, _shift in dates
                if (opened and due.isoformat() < opened)
                or (closed and due.isoformat() > closed)
            ]
            if clipped:
                life = f"opened {opened}" if opened else "opening not recorded"
                if closed:
                    life += f", closed {closed}"
                outside.append(
                    f"item {item['id']} ({esc(item['title'])}) at "
                    f"{esc(item['site_name'])} ({life}): "
                    f"{len(clipped)} due date(s) outside the site's "
                    "life were not generated"
                )
                dates = [
                    (due, shift)
                    for due, shift in dates
                    if not (opened and due.isoformat() < opened)
                    and not (closed and due.isoformat() > closed)
                ]
            for due, shift in dates:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO plan_occurrences"
                    "(item_id,due_date,shift) VALUES(?,?,?)",
                    (item["id"], due.isoformat(), shift),
                )
                if cur.rowcount:
                    made += 1
                else:
                    existed += 1
        conn.commit()
        body = (
            f"<h1>Inspection plan</h1><p class='ok'>{made} generated; "
            f"{existed} already existed. Generating twice creates "
            f"nothing the second time.</p>"
        )
        if skipped:
            named = "; ".join(f"item {i['id']} ({esc(i['title'])})" for i in skipped)
            body += (
                f"<div class='warn'><b>{len(skipped)} plan "
                f"item(s) skipped:</b> {named} — stored values "
                "are not valid plan values, so no dates were "
                "generated for them. The other items generated "
                "normally.</div>"
            )
        if outside:
            body += (
                "<div class='warn'><b>Outside site life:</b> "
                + "; ".join(outside)
                + ".</div>"
            )
        body += f"<p><a href='/plan?month={month}'>View {month}</a></p>"
        return self.html("Inspection plan", body)
