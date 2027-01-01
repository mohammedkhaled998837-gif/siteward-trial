"""plan item pages."""

import unicodedata
from collections.abc import Callable
from datetime import date, timedelta
from typing import TYPE_CHECKING, cast

from .. import forms as formlib
from .. import rules, store
from ..importing import identity_key as _identity_key
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
)
from .plan_generate import PlanGenerateMixin

identity_key = cast(Callable[[str | None], str], _identity_key)


class PlanItemsMixin(PlanGenerateMixin):
    if TYPE_CHECKING:
        # Provided by PlanActionsMixin in the combined app.
        def _plan_cap(
            self, errors: list[str], f: Fields, field: str, limit: int
        ) -> None: ...

    @staticmethod
    def _identical_plan_item(conn: Connection, f: Fields) -> Row | None:
        """The standing item this submission repeats field for field.

        Text compares by identity (case, spacing and invisible-format
        variants are one item) and numbers by value (00 is weekday 0),
        so a resubmitted form cannot double the planned denominator.
        Any differing field is a different standing item.
        """

        def text(value: str) -> str:
            return " ".join(identity_key(value).split())

        def whole(field: str) -> str:
            # By value: canonical spelling keeps leading zeros
            # ("01" stays a month elsewhere), but weekday 00 and
            # weekday 0 generate the same Mondays.
            value = formlib.canonical_whole_number(f.get(field, "")) or ""
            return value.lstrip("0") or ("0" if value else "")

        wanted = (
            text(f["area"]),
            text(f["title"]),
            f["item_type"],
            text(f["basis"]),
            f["frequency_kind"],
            whole("weekday"),
            whole("interval_days"),
            f.get("anchor_date", ""),
            whole("shifts_per_day"),
            f["calendar"],
            text(f["owner"]),
            f["competence_recorded"],
            f["active_from"],
            f["active_to"],
            whole("plan_version"),
            f.get("shift_duty_cover", ""),
        )
        for row in conn.execute(
            "SELECT * FROM plan_items WHERE site_id=? ORDER BY id",
            (int(f["site_id"]),),
        ):
            standing = (
                text(row["area"]),
                text(row["title"]),
                row["item_type"],
                text(row["basis"]),
                row["frequency_kind"],
                str(row["weekday"]).lstrip("0") or ("0" if str(row["weekday"]) else ""),
                str(row["interval_days"]).lstrip("0")
                or ("0" if str(row["interval_days"]) else ""),
                row["anchor_date"],
                str(row["shifts_per_day"]),
                row["calendar"],
                text(row["owner"]),
                row["competence_recorded"],
                row["active_from"],
                row["active_to"],
                str(row["plan_version"]),
                row["shift_duty_cover"],
            )
            if standing == wanted:
                return cast(Row, row)
        return None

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
        weekday = formlib.canonical_whole_number((f.get("weekday") or "").strip())
        if (
            kind == "weekly"
            and f.get("calendar") == "working"
            and weekday is not None
            and 5 <= int(weekday) <= 6
        ):
            # The working calendar is Monday to Friday, so a weekly
            # Saturday or Sunday item on it generates no occurrence
            # ever: the inspection would silently never be chased.
            day_name = ("Saturday", "Sunday")[int(weekday) - 5]
            errors.append(
                f"weekday {weekday} is {day_name}, but the working "
                "calendar runs Monday to Friday; this item could "
                "never come due. Choose the calendar calendar for "
                f"a {day_name} inspection, or a weekday from 0 "
                "(Monday) to 4 (Friday). Nothing was saved."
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
        if not errors and kind != "event":
            # The generator itself decides: an active window that
            # contains no due date (a weekly Monday item active
            # Tuesday to Sunday, a monthly item whose window ends
            # the day before its anchor day) would record an
            # inspection that never comes due and is never chased.
            # Event items are trigger-based and have no dated
            # occurrence by design, so they stand.
            probe = {
                "active_from": f["active_from"],
                "active_to": f["active_to"],
                "frequency_kind": kind,
                "calendar": f["calendar"],
                "shifts_per_day": int(f["shifts_per_day"]),
                "weekday": formlib.canonical_whole_number(f.get("weekday", "")) or "",
                "interval_days": formlib.canonical_whole_number(
                    f.get("interval_days", "")
                )
                or "",
                "anchor_date": f.get("anchor_date", ""),
            }
            if not rules.plan_dates(
                probe,
                date.fromisoformat(f["active_from"]),
                date.fromisoformat(f["active_to"]),
            ):
                errors.append(
                    f"No due date falls inside the active window "
                    f"{f['active_from']} to {f['active_to']}; this "
                    "item could never come due. Widen the window "
                    "to include a due date; nothing was saved."
                )
        if not errors and site is not None:
            standing = self._identical_plan_item(conn, f)
            if standing is not None:
                errors.append(
                    f"Plan item #{standing['id']} "
                    f"({standing['title']}) is already recorded "
                    "with every field the same; the identical item "
                    "is not recorded twice, so its occurrences and "
                    "the planned denominator are not doubled."
                )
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
