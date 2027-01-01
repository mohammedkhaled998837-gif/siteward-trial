"""First-aid kit actions: record/withdraw/restore a check,
correct a kit, withdraw/restore a kit, and CSV export.
Split from first_aid.py by job; FirstAidMixin inherits this.
"""

from typing import cast

from ..importing_common import identity_key
from .common import Connection, Fields, Response, Row
from .first_aid_kit import (
    FirstAidKitMixin,
    kit_flags,
    kit_interval_errors,
    last_check,
    next_due,
    standing_checks,
)

__all__ = [
    "FirstAidActionsMixin",
    "kit_flags",
    "kit_interval_errors",
    "last_check",
    "next_due",
    "standing_checks",
]


class FirstAidActionsMixin(FirstAidKitMixin):
    # FirstAidMixin provides these; declared for the checker.
    def _kit_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _checks_by_kit(self, conn: Connection) -> dict[int, list[Row]]:
        raise NotImplementedError

    def _kit_refusal(self, kit: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _kit_action(self, conn: Connection, kit: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._kit_withdraw(conn, kit, f, form)
        if form in ("withdraw_check", "restore_check"):
            return self._check_withdraw(conn, kit, f, form)
        if kit["withdrawn"]:
            return self._kit_refusal(
                kit,
                [
                    (
                        f"Kit {kit['kit_id']} is withdrawn; it cannot be "
                        "checked or corrected until it is restored."
                    )
                ],
            )
        if form == "check":
            return self._kit_check(conn, kit, f)
        if form == "correct":
            return self._kit_correct(conn, kit, f)
        if form == "correct_check":
            return self._check_correct(conn, kit, f)
        return self._kit_refusal(kit, [f"Unknown form '{form}'."])

    def _kit_check(self, conn: Connection, kit: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in ("checked_date", "checked_by", "result", "missing_items", "notes")
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("checked_date", "checked_by", "result")
            if not values[k]
        ]
        if values["checked_date"] and not self.valid_date(values["checked_date"]):
            errors.append(
                f"checked_date '{values['checked_date']}' is not a "
                "valid YYYY-MM-DD date."
            )
        elif values["checked_date"] and values["checked_date"] < kit["placed_date"]:
            errors.append(
                f"checked_date {values['checked_date']} is before "
                f"the kit was placed ({kit['placed_date']})."
            )
        elif values["checked_date"] > self.today_fn().isoformat():
            # A kit is checked on a day that happened: dated after
            # today (one day late is the usual typo) it records a
            # check nobody has done and pushes the next due date
            # out past the real one.
            errors.append(
                f"checked_date {values['checked_date']} is after "
                f"today {self.today_fn().isoformat()}; enter the "
                "date the kit was checked."
            )
        if values["result"] and values["result"] not in ("complete", "missing"):
            errors.append(
                f"result '{values['result']}' is not a check result; "
                "choose complete or missing."
            )
        if values["result"] == "missing" and not values["missing_items"]:
            errors.append(
                "missing_items is empty; name what is missing so it can be replaced."
            )
        if values["result"] == "complete" and values["missing_items"]:
            errors.append(
                "A complete check cannot name missing items; record "
                "the result as missing, or clear missing_items."
            )
        if self.valid_date(values["checked_date"]):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (kit["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["checked_date"], "first-aid check"
            )
            if problem:
                errors.append(problem)
        if not errors:
            clash = self._identical_standing_check(
                conn,
                kit,
                values["checked_date"],
                values["checked_by"],
                values["result"],
                values["missing_items"],
                values["notes"],
            )
            if clash:
                errors.append(clash)
        if errors:
            return self._kit_refusal(kit, errors)
        conn.execute(
            "INSERT INTO first_aid_checks(kit_pk, checked_date, "
            "checked_by, result, missing_items, notes) "
            "VALUES(?,?,?,?,?,?)",
            (
                kit["id"],
                values["checked_date"],
                values["checked_by"],
                values["result"],
                values["missing_items"],
                values["notes"],
            ),
        )
        return self.redirect(f"/first-aid/{kit['id']}")

    def _identical_standing_check(
        self,
        conn: Connection,
        kit: Row,
        checked_date: str,
        checked_by: str,
        result: str,
        missing_items: str,
        notes: str,
        exclude_id: int = 0,
    ) -> str | None:
        """Refusal naming a standing check identical to the one
        being recorded, restored or corrected into, else None."""
        for other in conn.execute(
            "SELECT * FROM first_aid_checks WHERE kit_pk=? "
            "AND withdrawn=0 AND checked_date=? AND result=? AND id<>?",
            (kit["id"], checked_date, result, exclude_id),
        ).fetchall():
            if (
                identity_key(str(other["checked_by"])) == identity_key(checked_by)
                and identity_key(str(other["missing_items"] or ""))
                == identity_key(missing_items)
                and identity_key(str(other["notes"] or "")) == identity_key(notes)
            ):
                return (
                    f"This check is already recorded live for kit "
                    f"{kit['kit_id']}: {other['checked_date']} by "
                    f"{other['checked_by']} ({other['result']}); "
                    "the identical check is not counted twice. "
                    "Withdraw the standing check first if it was "
                    "entered in error."
                )
        return None

    def _check_withdraw(
        self, conn: Connection, kit: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
        check_id = f.get("check_id", "").strip()
        if not check_id:
            errors.insert(
                0, "check_id is empty; enter it — it is never filled in for you."
            )
        check = None
        if check_id.isascii() and check_id.isdigit() and len(check_id) <= 18:
            check = cast(
                Row | None,
                conn.execute(
                    "SELECT * FROM first_aid_checks WHERE id=? AND kit_pk=?",
                    (int(check_id), kit["id"]),
                ).fetchone(),
            )
        if check_id and check is None:
            errors.append(f"check_id '{check_id}' is not a check of this kit.")
        if form == "restore_check" and kit["withdrawn"]:
            # A check restored onto a withdrawn kit would stand
            # live on it and revive as the latest standing check
            # the moment the kit is restored, without anyone
            # restoring it on a live kit. Withdrawing a check on
            # a withdrawn kit stays allowed as cleanup.
            errors.append(
                f"Kit {kit['kit_id']} is withdrawn; restore the kit "
                "before restoring a check on it. The check stays "
                "withdrawn."
            )
        if check is not None:
            if form == "withdraw_check" and check["withdrawn"]:
                errors.append("That check is already withdrawn.")
            if form == "restore_check" and not check["withdrawn"]:
                errors.append("That check is standing, not withdrawn.")
            if form == "restore_check" and check["withdrawn"]:
                clash = self._identical_standing_check(
                    conn,
                    kit,
                    str(check["checked_date"]),
                    str(check["checked_by"]),
                    str(check["result"]),
                    str(check["missing_items"] or ""),
                    str(check["notes"] or ""),
                    int(check["id"]),
                )
                if clash:
                    errors.append(clash)
                # Restoring brings the check back live at its
                # kit's site, so the same site-life rule as
                # recording it applies: a check dated after the
                # site closed (withdrawn before closure, so
                # closure was not blocked) stays withdrawn.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (kit["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, str(check["checked_date"]), "first-aid check"
                )
                if problem:
                    errors.append(problem)
        if errors or check is None:
            return self._kit_refusal(kit, errors)
        verb = "withdrawn" if form == "withdraw_check" else "restored"
        entry = f"check {verb} on {event_date} by {actor}: {reason}"
        note = (
            f"{check['correction_note']}; {entry}"
            if check["correction_note"]
            else entry
        )
        if form == "withdraw_check":
            conn.execute(
                "UPDATE first_aid_checks SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", note, check["id"]),
            )
        else:
            conn.execute(
                "UPDATE first_aid_checks SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, check["id"]),
            )
        return self.redirect(f"/first-aid/{kit['id']}")

    def _check_correct(self, conn: Connection, kit: Row, f: Fields) -> Response:
        check_id = f.get("check_id", "").strip()
        checked_by = f.get("checked_by", "").strip()
        reason = f.get("reason", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("check_id", check_id),
                ("checked_by", checked_by),
                ("reason", reason),
            )
            if not v
        ]
        check = None
        if check_id.isascii() and check_id.isdigit() and len(check_id) <= 18:
            check = cast(
                Row | None,
                conn.execute(
                    "SELECT * FROM first_aid_checks WHERE id=? AND kit_pk=?",
                    (int(check_id), kit["id"]),
                ).fetchone(),
            )
        if check_id and check is None:
            errors.append(f"check_id '{check_id}' is not a check of this kit.")
        # Absent checked_date/result/missing_items (an older form)
        # keep the recorded values; a present blank date or result
        # is refused by name below. A mistyped check date or result
        # moves the next due date and the incomplete flag, so it is
        # correctable here under the same rules as recording a check.
        checked_date = (
            f.get("checked_date", str(check["checked_date"])).strip()
            if check is not None
            else f.get("checked_date", "").strip()
        )
        result = (
            f.get("result", str(check["result"])).strip()
            if check is not None
            else f.get("result", "").strip()
        )
        missing_items = (
            f.get("missing_items", str(check["missing_items"] or "")).strip()
            if check is not None
            else f.get("missing_items", "").strip()
        )
        if "checked_date" in f and not checked_date:
            errors.append(
                "checked_date is empty; enter it — it is never filled in for you."
            )
        elif checked_date and not self.valid_date(checked_date):
            errors.append(
                f"checked_date '{checked_date}' is not a valid YYYY-MM-DD date."
            )
        elif checked_date and checked_date < kit["placed_date"]:
            errors.append(
                f"checked_date {checked_date} is before "
                f"the kit was placed ({kit['placed_date']})."
            )
        elif checked_date > self.today_fn().isoformat():
            errors.append(
                f"checked_date {checked_date} is after "
                f"today {self.today_fn().isoformat()}; enter the "
                "date the kit was checked."
            )
        if "result" in f and not result:
            errors.append("result is empty; enter it — it is never filled in for you.")
        elif result and result not in ("complete", "missing"):
            errors.append(
                f"result '{result}' is not a check result; choose complete or missing."
            )
        if result == "missing" and not missing_items:
            errors.append(
                "missing_items is empty; name what is missing so it can be replaced."
            )
        if result == "complete" and missing_items:
            errors.append(
                "A complete check cannot name missing items; record "
                "the result as missing, or clear missing_items."
            )
        if self.valid_date(checked_date):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (kit["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, checked_date, "first-aid check")
            if problem:
                errors.append(problem)
        changes: list[str] = []
        if check is not None:
            if checked_by and checked_by != check["checked_by"]:
                changes.append(f"checker {check['checked_by']} -> {checked_by}")
            if checked_date != check["checked_date"]:
                changes.append(
                    f"checked_date {check['checked_date']} -> {checked_date}"
                )
            if result != check["result"]:
                changes.append(f"result {check['result']} -> {result}")
            if missing_items != str(check["missing_items"] or ""):
                changes.append(
                    f"missing_items {check['missing_items'] or '(none)'} "
                    f"-> {missing_items or '(none)'}"
                )
            if not changes and not errors:
                errors.append(
                    f"checked_by '{checked_by}' is already the checker; "
                    "nothing to correct."
                )
        if check is not None and not check["withdrawn"] and checked_by and not errors:
            clash = self._identical_standing_check(
                conn,
                kit,
                checked_date,
                checked_by,
                result,
                missing_items,
                str(check["notes"] or ""),
                int(check["id"]),
            )
            if clash:
                errors.append(clash)
        if errors or check is None:
            return self._kit_refusal(kit, errors)
        entry = f"{'; '.join(changes)}: {reason}"
        note = (
            f"{check['correction_note']}; {entry}"
            if check["correction_note"]
            else entry
        )
        conn.execute(
            "UPDATE first_aid_checks SET checked_date=?, checked_by=?, "
            "result=?, missing_items=?, correction_note=? WHERE id=?",
            (checked_date, checked_by, result, missing_items, note, check["id"]),
        )
        return self.redirect(f"/first-aid/{kit['id']}")
