"""plan item pages."""

import unicodedata
from datetime import date, timedelta
from typing import TYPE_CHECKING

from .. import forms as formlib
from .. import rules, store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    esc,
)
from .plan_view import canonical_month


class PlanItemsMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by PlanActionsMixin in the combined app.
        def _plan_cap(
            self, errors: list[str], f: Fields, field: str, limit: int
        ) -> None: ...

    def plan_item_new(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        errors = []
        for field in (
            "site_id",
            "area",
            "title",
            "item_type",
            "basis",
            "frequency_kind",
            "calendar",
            "owner",
            "competence_recorded",
            "active_from",
            "active_to",
            "plan_version",
            "shifts_per_day",
        ):
            if not (f.get(field) or "").strip():
                errors.append(f"{field} is required — nothing was guessed.")
        for field in ("area", "title", "owner"):
            self._plan_cap(errors, f, field, 300)
        self._plan_cap(errors, f, "basis", 10000)
        # Control characters are not text: a pasted binary column
        # shift would freeze NUL/escape bytes into the item printed
        # on the plan, and an owner name carrying one splits
        # identity from the same owner typed cleanly. Refused by
        # name beside the length caps; tab is whitespace, and
        # newline/CR stay allowed in the basis.
        for field, long_text in (
            ("area", False),
            ("title", False),
            ("owner", False),
            ("basis", True),
        ):
            value = f.get(field) or ""
            allowed_chars = "\t\r\n" if long_text else "\t"
            bad = next(
                (
                    ch
                    for ch in value
                    if ch not in allowed_chars and unicodedata.category(ch) == "Cc"
                ),
                None,
            )
            if bad is not None:
                errors.append(
                    f"{field} contains control character "
                    f"U+{ord(bad):04X}, which is not text — "
                    "re-enter it without that character."
                )
        kind, typ = f.get("frequency_kind", ""), f.get("item_type", "")
        # Closed choice lists: a value the form never offered (bogus
        # type/frequency/calendar) is refused by name here, so one
        # poisoned item can never be stored and break generation
        # for the whole month later (breaker 268).
        for field, allowed in (
            ("item_type", ("general", "excavation", "scaffold", "crane")),
            (
                "frequency_kind",
                (
                    "weekly",
                    "daily",
                    "each_shift",
                    "monthly",
                    "every_n",
                    "crane",
                    "event",
                ),
            ),
            ("calendar", ("working", "calendar")),
            ("competence_recorded", ("yes", "no")),
            ("shift_duty_cover", ("", "in_plan", "elsewhere")),
        ):
            value = f.get(field, "")
            # Read as typed: a control character in the choice is
            # invisible in the not-one-of refusal, so name it by
            # field and code, as on the other choice doors. Tab
            # stays whitespace.
            bad = next(
                (ch for ch in value if ch != "\t" and unicodedata.category(ch) == "Cc"),
                None,
            )
            if bad is not None:
                errors.append(
                    f"{field} contains control character "
                    f"U+{ord(bad):04X}, which is not text — "
                    "choose it again without that character; "
                    "nothing was saved."
                )
            elif value and value not in allowed:
                errors.append(
                    f"{field} '{value}' is not one of "
                    f"{', '.join(a for a in allowed if a)}."
                )

        def _int_in(field: str, lo: int, hi: int) -> None:
            typed = f.get(field) or ""
            # Read as typed: strip would trim a whitespace control
            # character (VT/FF/NEL) at either end into a clean
            # number saved in silence. Tab stays whitespace.
            bad = next(
                (ch for ch in typed if ch != "\t" and unicodedata.category(ch) == "Cc"),
                None,
            )
            if bad is not None:
                errors.append(
                    f"{field} contains control character "
                    f"U+{ord(bad):04X}, which is not text — "
                    "nothing was saved."
                )
                return
            raw = typed.strip()
            if not raw:
                return
            # Read as a typed whole number, never raw int(): a
            # spelling the form never offered (1_0, +1) would
            # otherwise be recorded in silence as another plan
            # (10 shifts a day). Arabic-Indic digits read
            # canonically, as elsewhere.
            canonical = formlib.canonical_whole_number(raw)
            if canonical is None:
                errors.append(
                    f"{field} '{raw}' is not a whole number; nothing was saved."
                )
                return
            value = int(canonical)
            if not lo <= value <= hi:
                errors.append(
                    f"{field} must be between {lo} and {hi}; "
                    f"'{raw}' would generate a wrong plan."
                )

        _int_in("shifts_per_day", 1, 12)
        _int_in("plan_version", 1, 10000)
        if kind == "weekly" or (f.get("weekday") or "").strip():
            _int_in("weekday", 0, 6)
        if kind == "every_n" or (f.get("interval_days") or "").strip():
            _int_in("interval_days", 1, 3650)
        if (
            kind in ("monthly", "every_n", "crane")
            and self.valid_date(f.get("anchor_date", ""))
            and self.valid_date(f.get("active_to", ""))
            and f["anchor_date"] > f["active_to"]
        ):
            errors.append(
                f"anchor_date {f['anchor_date']} is after active_to "
                f"{f['active_to']}; this item could never come due."
            )
        if typ in rules.PLAN_FLOORS:
            para, floor_allowed = rules.PLAN_FLOORS[typ]
            if kind and kind not in floor_allowed:
                errors.append(
                    f"{typ} items must be {' or '.join(floor_allowed)} — "
                    f"{para} sets the floor whatever basis label is chosen."
                )
            if f.get("competence_recorded") == "no":
                errors.append(
                    f"Owner is not recorded competent for {typ}; {para} "
                    "requires a competent person. Nothing was saved."
                )
        if typ == "crane" and kind == "monthly" and not f.get("shift_duty_cover"):
            errors.append(
                "Crane monthly: choose where the 1926.1412(d) shift duty is covered."
            )
        if kind == "weekly" and not (f.get("weekday") or "").strip():
            errors.append("weekday is required for weekly items.")
        if kind == "every_n" and not (f.get("interval_days") or "").strip():
            errors.append("interval_days is required for every-N items.")
        if kind in ("monthly", "every_n", "crane") and not self.valid_date(
            f.get("anchor_date", "")
        ):
            errors.append("anchor_date is required and must be a date.")
        for field in ("active_from", "active_to"):
            if f.get(field) and not self.valid_date(f[field]):
                errors.append(f"{field} must be a date.")
        if (
            f.get("active_from")
            and f.get("active_to")
            and f["active_to"] < f["active_from"]
        ):
            errors.append("active_to is before active_from.")
        # A start or monthly anchor past the future-date horizon
        # the user chose in Settings (if any) is refused by name;
        # with none chosen, a far planned start records as entered.
        # A window over 3660 days is refused separately below.
        horizon = store.future_horizon_days(conn)
        for field in ("active_from", "anchor_date"):
            value = f.get(field) or ""
            if (
                horizon is not None
                and self.valid_date(value)
                and (date.fromisoformat(value) - self.today_fn()).days > horizon
            ):
                limit = (
                    self.today_fn() + timedelta(days=horizon)
                    if horizon <= 3650000
                    else None
                )
                errors.append(
                    f"{field} {value} is more than {horizon} days "
                    f"ahead of today ({self.today_fn().isoformat()}), "
                    "the future-date horizon you chose in Settings"
                    + (f"; the limit is {limit.isoformat()}" if limit else "")
                    + ", so this item would never come due. Check "
                    "the year; nothing was saved."
                )
        if self.valid_date(f.get("active_from") or "") and self.valid_date(
            f.get("active_to") or ""
        ):
            window = (
                date.fromisoformat(f["active_to"])
                - date.fromisoformat(f["active_from"])
            ).days
            if window > 3660:
                errors.append(
                    f"active_to {f['active_to']} makes an active "
                    f"window of {window} days from "
                    f"{f['active_from']}; the limit is 3660 days. "
                    "Check the year; nothing was saved."
                )
        site = conn.execute(
            "SELECT * FROM sites WHERE id=?", (f.get("site_id"),)
        ).fetchone()
        if f.get("site_id") and site is None:
            errors.append("site does not exist.")
        if site is not None and store.site_is_closed(site):
            errors.append("Site is closed; it generates no plan items.")
        if errors:
            return self.html(
                "Inspection plan",
                "<h1>Inspection plan</h1>"
                + self.errors_block(errors)
                + "<p>Nothing was saved.</p>",
            )
        conn.execute(
            "INSERT INTO plan_items(site_id,area,title,item_type,basis,"
            "frequency_kind,weekday,interval_days,anchor_date,"
            "shifts_per_day,calendar,owner,competence_recorded,"
            "active_from,active_to,plan_version,shift_duty_cover) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                int(f["site_id"]),
                f["area"],
                f["title"],
                typ,
                f["basis"],
                kind,
                formlib.canonical_whole_number(f.get("weekday", "")) or "",
                formlib.canonical_whole_number(f.get("interval_days", "")) or "",
                f.get("anchor_date", ""),
                int(f["shifts_per_day"]),
                f["calendar"],
                f["owner"],
                f["competence_recorded"],
                f["active_from"],
                f["active_to"],
                int(f["plan_version"]),
                f.get("shift_duty_cover", ""),
            ),
        )
        conn.commit()
        return self.redirect("/plan")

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
        for item in conn.execute("SELECT * FROM plan_items").fetchall():
            if item["frequency_kind"] == "event":
                continue
            try:
                dates = rules.plan_dates(item, start, end)
            except (ValueError, TypeError, ZeroDivisionError):
                # A row stored before creation validation existed:
                # name it and generate the rest instead of 500.
                skipped.append(item)
                continue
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
        body += f"<p><a href='/plan?month={month}'>View {month}</a></p>"
        return self.html("Inspection plan", body)
