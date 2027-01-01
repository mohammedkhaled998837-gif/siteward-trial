"""plan occurrence action pages."""

import unicodedata
from datetime import date

from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    esc,
)


class PlanActionsMixin(PageMixin):
    # Text caps and recorded-date horizon, as on the other forms:
    # short fields 300 chars, long text 10000, and a recorded date
    # past the future-date horizon the user chose in Settings (if
    # any) is refused. Every
    # refusal names the field, the actual length/date and the limit,
    # and all errors are reported at once (breaker 389 defect 3).
    def _plan_cap(self, errors: list[str], f: Fields, field: str, limit: int) -> None:
        value = f.get(field) or ""
        if len(value) > limit:
            errors.append(
                f"{field} is {len(value)} characters; the limit is "
                f"{limit}. Nothing was saved."
            )

    def _plan_control(
        self, errors: list[str], f: Fields, field: str, long_text: bool
    ) -> None:
        # Control characters are not text: a pasted binary column
        # shift would freeze NUL/escape bytes into the occurrence
        # printed on the plan, and a completed-by name carrying one
        # splits identity from the same person typed cleanly.
        # Refused by name beside the length caps, reading the value
        # as typed; tab is whitespace, and newline/CR stay allowed
        # in the long texts.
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
                "nothing was saved."
            )

    def _plan_horizon(
        self, conn: Connection, errors: list[str], field: str, value: str
    ) -> None:
        horizon = store.future_horizon_days(conn)
        if (
            horizon is not None
            and self.valid_date(value or "")
            and (date.fromisoformat(value) - self.today_fn()).days > horizon
        ):
            errors.append(
                f"{field} {value} is more than {horizon} days ahead "
                f"of today ({self.today_fn().isoformat()}), the "
                "future-date horizon you chose in Settings; a "
                "recorded date that far in the future is "
                "refused. Nothing was saved."
            )

    def plan_occurrence(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        occ_id: str,
        verb: str,
    ) -> Response:
        row = conn.execute(
            "SELECT o.*,i.item_type,i.frequency_kind,i.active_from,i.site_id "
            "FROM plan_occurrences o "
            "JOIN plan_items i ON i.id=o.item_id WHERE o.id=?",
            (occ_id,),
        ).fetchone()
        if row is None:
            return self.html("Not found", "<h1>Not found</h1>", "404 Not Found")
        errors = []
        # Only an open occurrence can be completed, missed, cancelled
        # or moved; restore (with a written reason) is the named way
        # back from a terminal state, so completion % cannot be moved
        # after the fact without a correction record.
        if verb == "restore":
            if row["status"] == "open":
                errors.append(
                    "This occurrence is open, so there is nothing to restore."
                )
            else:
                # Restoring revives the occurrence open, so the
                # same site-life rule as generating it applies:
                # one due after the site closed (cancelled before
                # closure, so closure was not blocked) stays
                # cancelled, with nobody able to complete it.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (row["site_id"],)
                ).fetchone()
                life = self.lifecycle_error(
                    site, str(row["due_date"]), "plan occurrence due"
                )
                if life:
                    errors.append(life)
        elif row["status"] != "open":
            past = {
                "complete": "completed",
                "missed": "missed",
                "cancel": "cancelled",
                "move": "moved",
            }[verb]
            errors.append(
                f"This occurrence is {row['status']}, not open, so it "
                f"cannot be {past}. Restore it with a written "
                f"reason first if that record was wrong."
            )
        cur = None
        if verb == "complete":
            if not self.valid_date(f.get("completed_date", "")):
                errors.append("completed_date is required.")
            self._plan_horizon(
                conn, errors, "completed_date", f.get("completed_date", "")
            )
            if self.valid_date(f.get("completed_date", "")):
                # A completion happened at the item's site, so it
                # cannot be dated before that site opened or after
                # it closed, the same lifecycle rule the other
                # dated-record doors use.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (row["site_id"],)
                ).fetchone()
                life = self.lifecycle_error(
                    site, f["completed_date"], "plan occurrence completion"
                )
                if life:
                    errors.append(life)
                # A completion is a fact that has happened for this
                # occurrence: it cannot predate the plan item being
                # active or the month the occurrence is due in
                # (that would count an earlier inspection as this
                # period's on-time completion), and it cannot be
                # dated in the future.
                period_start = row["due_date"][:7] + "-01"
                earliest = max(row["active_from"] or "", period_start)
                if f["completed_date"] < earliest:
                    errors.append(
                        f"completed_date {f['completed_date']} is "
                        f"before this occurrence's plan period "
                        f"(due {row['due_date']}, period from "
                        f"{period_start}, item active from "
                        f"{row['active_from']}); an inspection from "
                        "before the period cannot count as this "
                        "occurrence completed on time. Nothing was "
                        "saved."
                    )
                today = self.today_fn().isoformat()
                if f["completed_date"] > today:
                    errors.append(
                        f"completed_date {f['completed_date']} is "
                        f"in the future (today is {today}); a "
                        "completion that has not happened yet is "
                        "refused. Nothing was saved."
                    )
            if not (f.get("completed_by") or "").strip():
                errors.append("completed_by is required.")
            self._plan_cap(errors, f, "completed_by", 300)
            self._plan_cap(errors, f, "equipment_decision", 10000)
            self._plan_control(errors, f, "completed_by", False)
            self._plan_control(errors, f, "equipment_decision", True)
            if (
                row["item_type"] == "crane"
                and row["frequency_kind"] == "monthly"
                and f.get("completed_date", "") > row["due_date"]
                and not (f.get("equipment_decision") or "").strip()
            ):
                errors.append(
                    "Late crane monthly: record the not-used "
                    "decision with its date range "
                    "(1926.1412(e)(2))."
                )
            if not errors:
                cur = conn.execute(
                    "UPDATE plan_occurrences SET status='completed',"
                    "completed_date=?,completed_by=?,equipment_decision=? "
                    "WHERE id=? AND status='open'",
                    (
                        f["completed_date"],
                        f["completed_by"],
                        f.get("equipment_decision", ""),
                        occ_id,
                    ),
                )
        elif verb in ("missed", "cancel", "restore", "move"):
            if not (f.get("reason") or "").strip():
                errors.append(f"A written reason is required to {verb}.")
            self._plan_cap(errors, f, "reason", 10000)
            self._plan_control(errors, f, "reason", True)
            if verb == "move" and not self.valid_date(f.get("display_due", "")):
                errors.append(
                    "display_due must be a date; late is still "
                    "measured against the original due date."
                )
            if verb == "move" and self.valid_date(f.get("display_due", "")):
                # The display date may move; late is still measured
                # against the original due date. A move past the
                # future-date horizon the user chose in Settings
                # (if any) is refused.
                gap = abs(
                    (
                        date.fromisoformat(f["display_due"])
                        - date.fromisoformat(row["due_date"])
                    ).days
                )
                horizon = store.future_horizon_days(conn)
                if horizon is not None and gap > horizon:
                    errors.append(
                        f"display_due {f['display_due']} is {gap} days "
                        f"from the original due date "
                        f"{row['due_date']}; a display date more than "
                        f"{horizon} days from its occurrence, the "
                        "future-date horizon you chose in Settings, "
                        "is refused. Nothing was saved."
                    )
            if not errors:
                if verb == "missed":
                    cur = conn.execute(
                        "UPDATE plan_occurrences SET "
                        "status='missed',cancel_reason=? "
                        "WHERE id=? AND status='open'",
                        (f["reason"], occ_id),
                    )
                elif verb == "cancel":
                    cur = conn.execute(
                        "UPDATE plan_occurrences SET "
                        "status='cancelled',cancel_reason=? "
                        "WHERE id=? AND status='open'",
                        (f["reason"], occ_id),
                    )
                elif verb == "restore":
                    cur = conn.execute(
                        "UPDATE plan_occurrences SET status='open',"
                        "completed_date='',completed_by='',"
                        "equipment_decision='',cancel_reason='' "
                        "WHERE id=? AND status IN "
                        "('completed','missed','cancelled')",
                        (occ_id,),
                    )
                else:
                    cur = conn.execute(
                        "UPDATE plan_occurrences SET "
                        "display_due=?,move_reason=? "
                        "WHERE id=? AND status='open'",
                        (f["display_due"], f["reason"], occ_id),
                    )
        if cur is not None and cur.rowcount != 1:
            now = conn.execute(
                "SELECT status FROM plan_occurrences WHERE id=?", (occ_id,)
            ).fetchone()
            errors.append(
                f"This occurrence is {now['status'] if now else 'gone'}"
                f", so it cannot be changed this way; another "
                f"submission "
                f"changed it first and nothing was overwritten."
            )
        if errors:
            return self.html(
                "Inspection plan",
                self.errors_block(errors) + "<p>Nothing was saved.</p>",
            )
        store.audit(
            conn,
            "plan_occurrence",
            occ_id,
            verb,
            f.get("reason", "") or f.get("completed_date", ""),
            on=self.today_fn(),
        )
        conn.commit()
        return self.redirect(f"/plan?month={row['due_date'][:7]}")

    def plan_event(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        item_id: str,
    ) -> Response:
        item = conn.execute(
            "SELECT * FROM plan_items WHERE id=?", (item_id,)
        ).fetchone()
        if item is None:
            return self.html(
                "Not found",
                f"<h1>Plan item #{esc(item_id)} not found</h1>",
                "404 Not Found",
            )
        errors = []
        if (
            not self.valid_date(f.get("due_date", ""))
            or not (f.get("trigger") or "").strip()
        ):
            errors.append("due_date and trigger are required.")
        elif (item["active_from"] and f["due_date"] < item["active_from"]) or (
            item["active_to"] and f["due_date"] > item["active_to"]
        ):
            # Scheduled generation only generates inside the
            # item's active window, and a completion cannot
            # predate active_from: an event occurrence due
            # outside the window could never be completed on
            # time and would inflate the plan denominator for a
            # period the item was not active.
            errors.append(
                f"due_date {f['due_date']} is outside this item's "
                f"active window {item['active_from'] or '...'} to "
                f"{item['active_to'] or '...'}; an event occurrence "
                "is only generated while the item is active."
            )
        if self.valid_date(f.get("due_date", "")):
            # Monthly generation clips due dates outside the
            # site's life and completing one dated after closure
            # is refused, so an event occurrence due outside that
            # life would sit open in the planned denominator with
            # nobody able to complete it; refuse it by name here.
            # Due on the opening or closure day itself stands.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (item["site_id"],)
            ).fetchone()
            life = self.lifecycle_error(site, f["due_date"], "plan event occurrence")
            if life:
                errors.append(life + " Nothing was saved.")
        self._plan_horizon(conn, errors, "due_date", f.get("due_date", ""))
        self._plan_cap(errors, f, "trigger", 10000)
        self._plan_control(errors, f, "trigger", True)
        if errors:
            return self.html(
                "Inspection plan",
                self.errors_block(errors) + "<p>Nothing was saved.</p>",
            )
        cur = conn.execute(
            "INSERT OR IGNORE INTO plan_occurrences(item_id,due_date,shift,"
            "trigger) VALUES(?,?,?,?)",
            (item_id, f["due_date"], "event", f["trigger"]),
        )
        conn.commit()
        msg = "1 generated" if cur.rowcount else "0 generated; already existed"
        return self.html(
            "Inspection plan",
            f"<h1>Inspection plan</h1><p class='ok'>{msg}: "
            f"event-triggered {esc(f['trigger'])}.</p>",
        )
