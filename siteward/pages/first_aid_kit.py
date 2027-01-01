"""First-aid kit helpers, kit correction, withdraw/restore and
CSV export, split from first_aid_actions.py by job;
FirstAidActionsMixin inherits this, so the combined class is
unchanged.
"""

import csv
import io
from datetime import date, timedelta
from typing import TYPE_CHECKING, cast

from ..importing_common import identity_key
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    duplicate_id_error,
    interval_days_errors,
    interval_days_value,
    site_id_error,
)
from .drills_actions import csv_cell

__all__ = [
    "FirstAidKitMixin",
    "kit_flags",
    "kit_interval_errors",
    "last_check",
    "next_due",
    "standing_checks",
]


def standing_checks(checks: list[Row]) -> list[Row]:
    return [c for c in checks if not c["withdrawn"]]


def last_check(checks: list[Row]) -> Row | None:
    standing = standing_checks(checks)
    if not standing:
        return None
    return max(standing, key=lambda c: (c["checked_date"], c["id"]))


def next_due(kit: Row, checks: list[Row]) -> str:
    last = last_check(checks)
    base = last["checked_date"] if last is not None else kit["placed_date"]
    start = date.fromisoformat(base)
    try:
        due = start + timedelta(days=int(kit["check_interval_days"]))
    except OverflowError:
        return "after 9999-12-31"
    return due.isoformat()


def kit_flags(kit: Row, checks: list[Row], today: str) -> dict[str, object]:
    """Live/withdrawn, overdue, incomplete and never-checked
    for one kit, from its standing checks only."""
    live = not kit["withdrawn"]
    last = last_check(checks)
    due = next_due(kit, checks)
    overdue_days = 0
    if live and due < today:
        overdue_days = (date.fromisoformat(today) - date.fromisoformat(due)).days
    return {
        "live": live,
        "last": last,
        "due": due,
        "overdue_days": overdue_days,
        "incomplete": bool(live and last is not None and last["result"] == "missing"),
        "never": bool(live and last is None),
    }


def kit_interval_errors(value: str, placed_date: str) -> list[str]:
    """First-aid check-interval refusal, wording as entered."""
    return interval_days_errors(
        value,
        placed_date,
        "check_interval_days",
        "next check due date",
        "",
    )


class FirstAidKitMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by FirstAidMixin in the combined class.
        def _kit_rows(self, conn: Connection) -> list[Row]: ...

        def _checks_by_kit(self, conn: Connection) -> dict[int, list[Row]]: ...

        def _kit_refusal(self, kit: Row, errors: list[str]) -> Response: ...

    def _kit_correct(self, conn: Connection, kit: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "location",
                "contents",
                "responsible",
                "check_interval_days",
                "reason",
                "actor",
                "event_date",
            )
        }
        if "responsible" not in f:
            values["responsible"] = str(kit["responsible"])
        # Absent placed_date (an older form) keeps the recorded
        # date; a blank one is refused by name below.
        placed_date = f.get("placed_date", str(kit["placed_date"])).strip()
        # Absent site_id (an older form) keeps the recorded site;
        # a present one corrects a kit recorded against the wrong
        # site, under the same recorded-site rule as creating it.
        site_id = f.get("site_id", str(kit["site_id"])).strip()
        # Absent kit_id (an older form) keeps the recorded ID; a
        # present one corrects a label typed wrong, under the same
        # one-kit-one-ID rule as registering it.
        kit_id = f.get("kit_id", str(kit["kit_id"])).strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "location",
                "contents",
                "responsible",
                "reason",
                "actor",
                "event_date",
            )
            if not values[k]
        ]
        if "kit_id" in f and not kit_id:
            errors.append("kit_id is empty; enter it — it is never filled in for you.")
        elif identity_key(kit_id) != identity_key(str(kit["kit_id"])):
            duplicate = duplicate_id_error(
                conn, "first_aid_kits", "kit_id", kit_id, "Kit ID", "kit"
            )
            if duplicate:
                errors.append(duplicate)
        site = None
        if "site_id" in f and not site_id:
            errors.append("site_id is empty; enter it — it is never filled in for you.")
        elif site_id:
            site_error = site_id_error(conn, site_id)
            if site_error:
                errors.append(site_error)
            else:
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (int(site_id),)
                ).fetchone()
        if not placed_date:
            errors.append("Placed date is required; nothing changed.")
        elif not self.valid_date(placed_date):
            errors.append(
                f"placed_date '{placed_date}' is not a valid YYYY-MM-DD date."
            )
        elif placed_date > self.today_fn().isoformat():
            errors.append(
                f"placed_date {placed_date} is after today "
                f"{self.today_fn().isoformat()}; enter the date the "
                "kit was placed, nothing changed."
            )
        elif site is not None:
            # The placed date and every standing check must stand
            # inside the corrected site's life, the state recording
            # the kit or a check there would have refused.
            problem = self.lifecycle_error(site, placed_date, "first-aid kit")
            if problem:
                errors.append(problem)
            # A standing check dated before the corrected placed
            # date would stand before the kit existed, the state
            # recording a check refuses.
            for check in conn.execute(
                "SELECT checked_date, checked_by FROM first_aid_checks "
                "WHERE kit_pk=? AND withdrawn=0 ORDER BY checked_date, id",
                (kit["id"],),
            ).fetchall():
                if str(check["checked_date"]) < placed_date:
                    errors.append(
                        f"Check {check['checked_date']} by "
                        f"{check['checked_by']} is before corrected "
                        f"placed_date {placed_date}; a check cannot "
                        "stand before the kit was placed, nothing "
                        "changed."
                    )
                check_problem = self.lifecycle_error(
                    site, str(check["checked_date"]), "first-aid check"
                )
                if check_problem:
                    errors.append(check_problem)
        errors += kit_interval_errors(
            values["check_interval_days"],
            placed_date if self.valid_date(placed_date) else kit["placed_date"],
        )
        if values["event_date"] and not self.valid_date(values["event_date"]):
            errors.append(
                f"event_date '{values['event_date']}' is not a valid YYYY-MM-DD date."
            )
        future = self.future_event_date_error(values["event_date"])
        if future:
            errors.append(future)
        if errors:
            return self._kit_refusal(kit, errors)
        changes = "; ".join(
            f"{k} {kit[k]} -> {values[k]}"
            for k in ("location", "contents", "responsible")
            if str(kit[k]) != values[k]
        )
        if str(kit["kit_id"]) != kit_id:
            changes = f"kit_id {kit['kit_id']} -> {kit_id}" + (
                f"; {changes}" if changes else ""
            )
        if site is not None and int(kit["site_id"]) != int(site["id"]):
            changes += (
                f"{'; ' if changes else ''}site {kit['site_name']} -> {site['name']}"
            )
        if str(kit["placed_date"]) != placed_date:
            changes += (
                f"{'; ' if changes else ''}placed_date "
                f"{kit['placed_date']} -> {placed_date}"
            )
        interval = interval_days_value(values["check_interval_days"])
        if int(kit["check_interval_days"]) != interval:
            changes += (
                f"{'; ' if changes else ''}check_interval_days "
                f"{kit['check_interval_days']} -> {interval}"
            )
        if not changes:
            return self._kit_refusal(
                kit,
                [
                    (
                        f"Kit {kit['kit_id']} already stands with these values; "
                        "nothing to correct."
                    )
                ],
            )
        entry = (
            f"{changes} on "
            f"{values['event_date']} by {values['actor']}: "
            f"{values['reason']}"
        )
        note = f"{kit['correction_note']}; {entry}" if kit["correction_note"] else entry
        conn.execute(
            "UPDATE first_aid_kits SET kit_id=?, site_id=?, location=?, "
            "contents=?, responsible=?, placed_date=?, "
            "check_interval_days=?, correction_note=? WHERE id=?",
            (
                kit_id,
                int(site_id),
                values["location"],
                values["contents"],
                values["responsible"],
                placed_date,
                interval_days_value(values["check_interval_days"]),
                note,
                kit["id"],
            ),
        )
        return self.redirect(f"/first-aid/{kit['id']}")

    def _kit_withdraw(
        self, conn: Connection, kit: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
        if form == "withdraw" and kit["withdrawn"]:
            errors.append(f"Kit {kit['kit_id']} is already withdrawn.")
        if form == "restore" and not kit["withdrawn"]:
            errors.append(
                f"Kit {kit['kit_id']} is live, not withdrawn; "
                "there is nothing to restore."
            )
        if form == "restore" and kit["withdrawn"] and not errors:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (kit["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(kit["placed_date"]), "first-aid kit"
            )
            if problem:
                errors.append(problem)
            # Restoring the kit also revives its standing checks,
            # so each one binds to the site's life like recording
            # or restoring that check does: a check dated after
            # the site closed (the kit withdrawn before closure,
            # so closure was not blocked) stays out with the kit.
            # A withdrawn check binds nothing.
            for check in conn.execute(
                "SELECT checked_date FROM first_aid_checks "
                "WHERE kit_pk=? AND withdrawn=0 ORDER BY checked_date",
                (kit["id"],),
            ):
                problem = self.lifecycle_error(
                    site, str(check["checked_date"]), "first-aid check"
                )
                if problem:
                    errors.append(problem)
                    break
        if errors:
            return self._kit_refusal(kit, errors)
        verb = "withdrawn" if form == "withdraw" else "restored"
        entry = f"kit {verb} on {event_date} by {actor}: {reason}"
        note = f"{kit['correction_note']}; {entry}" if kit["correction_note"] else entry
        if form == "withdraw":
            conn.execute(
                "UPDATE first_aid_kits SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", note, kit["id"]),
            )
        else:
            conn.execute(
                "UPDATE first_aid_kits SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (note, kit["id"]),
            )
        return self.redirect(f"/first-aid/{kit['id']}")

    # -- export ---------------------------------------------------------
    def first_aid_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        checks = self._checks_by_kit(conn)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "kit_id",
                "site",
                "location",
                "contents",
                "responsible",
                "placed_date",
                "check_interval_days",
                "last_checked",
                "last_result",
                "missing_items",
                "next_due",
                "status",
                "overdue_days",
                "notes",
                "correction_note",
            ]
        )
        for kit in self._kit_rows(conn):
            flags = kit_flags(kit, checks.get(int(kit["id"]), []), today)
            last = cast(Row | None, flags["last"])
            if not flags["live"]:
                status = "withdrawn"
            elif flags["incomplete"]:
                status = "incomplete"
            elif flags["never"]:
                status = "never checked"
            else:
                status = "live"
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        kit["kit_id"],
                        kit["site_name"],
                        kit["location"],
                        kit["contents"],
                        kit["responsible"],
                        kit["placed_date"],
                        kit["check_interval_days"],
                        last["checked_date"] if last is not None else "",
                        last["result"] if last is not None else "",
                        last["missing_items"] if last is not None else "",
                        flags["due"],
                        status,
                        flags["overdue_days"] or "",
                        kit["notes"],
                        kit["correction_note"],
                    )
                ]
            )
        return self.download("first-aid-kits.csv", out.getvalue())
