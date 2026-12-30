"""Fall protection board actions: validation, readiness checks,
correction, withdraw/restore and CSV export. Split from
fall_board.py by job; FallBoardMixin inherits this.
"""

import csv
import io
from datetime import date, timedelta

from .common import Connection, Fields, Files, Response, Row, interval_days_value
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

AREA_FIELDS = (
    "location",
    "protection_system",
    "competent_person",
    "check_interval_days",
    "opened_date",
    "notes",
)
CHECK_FIELDS = ("checked_date", "checked_by", "result", "findings")
CATEGORIES = (
    "not ready",
    "overdue",
    "check due today",
    "never checked",
    "ready",
    "not yet opened",
    "withdrawn",
)


def board_state(
    area: Row, last: Row | None, today: date
) -> tuple[str, str, int | None]:
    """(category, next due, days) for one area today.

    Next due is the last ready check plus the interval the
    manager entered for the area; a not-ready latest check is
    never also counted as due or overdue.
    """
    if area["withdrawn"]:
        return "withdrawn", "", None
    opened = date.fromisoformat(str(area["opened_date"]))
    if opened > today:
        return "not yet opened", "", (opened - today).days
    if last is not None and last["result"] == "not_ready":
        checked = date.fromisoformat(str(last["checked_date"]))
        return "not ready", "", (today - checked).days
    if last is None:
        return "never checked", str(area["opened_date"]), (today - opened).days
    checked = date.fromisoformat(str(last["checked_date"]))
    due = checked + timedelta(days=int(area["check_interval_days"]))
    if today < due:
        return "ready", due.isoformat(), (due - today).days
    if today == due:
        return "check due today", due.isoformat(), 0
    return "overdue", due.isoformat(), (today - due).days


class FallBoardActionsMixin(ReasonErrorsMixin):
    # FallBoardMixin provides these; declared for the checker.
    def _fall_area(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _fall_board_rows(
        self, conn: Connection
    ) -> list[tuple[Row, Row | None, str, str, int | None]]:
        raise NotImplementedError

    # -- validation -------------------------------------------------------
    @staticmethod
    def _fall_area_values(f: Fields) -> dict[str, str]:
        return {k: f.get(k, "").strip() for k in AREA_FIELDS}

    def _fall_area_value_errors(self, values: dict[str, str]) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("location", "protection_system", "competent_person")
            if not values[k]
        ]
        interval = values["check_interval_days"]
        if not interval.isdecimal() or not 1 <= interval_days_value(interval) <= 3650:
            errors.append(
                f"check_interval_days '{interval}' is not a whole number "
                "of days from 1 to 3650; enter the check interval from "
                "your company rule — no interval is preselected."
            )
        if not values["opened_date"]:
            errors.append(
                "opened_date is empty; enter it — it is never filled in for you."
            )
        elif not self.valid_date(values["opened_date"]):
            errors.append(
                f"opened_date '{values['opened_date']}' is not a valid YYYY-MM-DD date."
            )
        return errors

    def _fall_duplicate_location_errors(
        self,
        conn: Connection,
        site_id: object,
        location: str,
        exclude_pk: object = None,
    ) -> list[str]:
        row = conn.execute(
            "SELECT area_id FROM fall_areas WHERE site_id=? "
            "AND lower(location)=lower(?) AND withdrawn=0 AND id IS NOT ?",
            (site_id, location, exclude_pk),
        ).fetchone()
        if row:
            return [
                (
                    "this site already has a live fall-protection area at "
                    f"{location} ({row[0]}); record its check or withdraw "
                    "it first — nothing was stored."
                )
            ]
        return []

    @staticmethod
    def _fall_check_values(f: Fields) -> dict[str, str]:
        return {k: f.get(k, "").strip() for k in CHECK_FIELDS}

    def _fall_check_value_errors(self, area: Row, values: dict[str, str]) -> list[str]:
        errors = []
        if not values["checked_by"]:
            errors.append(
                "checked_by is empty; enter it — it is never filled in for you."
            )
        checked = values["checked_date"]
        if not checked:
            errors.append(
                "checked_date is empty; enter it — it is never filled in for you."
            )
        elif not self.valid_date(checked):
            errors.append(f"checked_date '{checked}' is not a valid YYYY-MM-DD date.")
        elif checked < str(area["opened_date"]):
            errors.append(
                f"checked_date {checked} is before the area opened "
                f"({area['opened_date']}); nothing was stored."
            )
        elif checked > self.today_fn().isoformat():
            errors.append(
                f"checked_date {checked} is in the future; a readiness "
                "check is recorded as found, never ahead — nothing "
                "was stored."
            )
        if values["result"] not in ("ready", "not_ready"):
            errors.append(
                "result is not chosen; choose ready or not_ready as "
                "you found the area — it is never chosen for you."
            )
        elif values["result"] == "not_ready" and not values["findings"]:
            errors.append(
                "findings is empty; a not-ready area needs what is "
                "wrong named so the crew knows why — it is never "
                "filled in for you."
            )
        return errors

    @staticmethod
    def _fall_note(old: str, addition: str) -> str:
        return addition if not old else old + " " + addition

    def _fall_refusal(self, area: Row, errors: list[str]) -> Response:
        return self.html(
            "Fall protection area",
            self.errors_block(errors)
            + f"<p><a href='/fall-board/{area['id']}'>Back to area</a></p>",
            "400 Bad Request",
        )

    # -- readiness checks ---------------------------------------------------
    def fall_board_check(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        area = self._fall_area(conn, pk)
        if area is None:
            return self.html(
                "Fall protection area", "<h1>Not found</h1>", "404 Not Found"
            )
        if method != "POST":
            return self.redirect(f"/fall-board/{area['id']}")
        return self._fall_record_check(conn, area, f)

    def _fall_record_check(self, conn: Connection, area: Row, f: Fields) -> Response:
        check_id = f.get("check_id", "").strip()
        values = self._fall_check_values(f)
        errors = []
        if area["withdrawn"]:
            errors.append(
                "this area is withdrawn; restore it before recording "
                "a check — nothing was stored."
            )
        if not check_id:
            errors.append(
                "check_id is empty; enter it — it is never filled in for you."
            )
        elif conn.execute(
            "SELECT 1 FROM fall_area_checks WHERE lower(check_id)=lower(?)",
            (check_id,),
        ).fetchone():
            errors.append(
                f"check ID {check_id} is already recorded; nothing was stored."
            )
        errors += self._fall_check_value_errors(area, values)
        if errors:
            return self._fall_refusal(area, errors)
        conn.execute(
            "INSERT INTO fall_area_checks(check_id, area_pk, "
            "checked_date, checked_by, result, findings) "
            "VALUES (?,?,?,?,?,?)",
            (
                check_id,
                area["id"],
                values["checked_date"],
                values["checked_by"],
                values["result"],
                values["findings"],
            ),
        )
        conn.commit()
        return self.redirect(f"/fall-board/{area['id']}")

    # -- detail actions -----------------------------------------------------
    def _fall_area_action(self, conn: Connection, area: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form == "correct":
            return self._fall_area_correct(conn, area, f)
        if form in ("withdraw", "restore"):
            return self._fall_area_withdraw(conn, area, f, form)
        if form in ("check_correct", "check_withdraw", "check_restore"):
            return self._fall_check_action(conn, area, f, form)
        return self._fall_refusal(area, [f"form '{form}' is not known."])

    def _fall_area_correct(self, conn: Connection, area: Row, f: Fields) -> Response:
        if area["withdrawn"]:
            return self._fall_refusal(
                area, ["this area is withdrawn; restore it before correcting."]
            )
        values = self._fall_area_values(f)
        errors = self._reason_errors(f)
        errors += self._fall_area_value_errors(values)
        errors += self._fall_duplicate_location_errors(
            conn, area["site_id"], values["location"], area["id"]
        )
        if errors:
            return self._fall_refusal(area, errors)
        values["check_interval_days"] = str(
            interval_days_value(values["check_interval_days"])
        )
        changes = "; ".join(
            f"{k} {area[k]} -> {values[k]}"
            for k in AREA_FIELDS
            if str(area[k]) != values[k]
        )
        note = self._fall_note(
            area["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()}"
            + (f" ({changes})" if changes else " (no field changed)"),
        )
        conn.execute(
            "UPDATE fall_areas SET location=?, protection_system=?, "
            "competent_person=?, check_interval_days=?, opened_date=?, "
            "notes=?, correction_note=? WHERE id=?",
            (
                values["location"],
                values["protection_system"],
                values["competent_person"],
                interval_days_value(values["check_interval_days"]),
                values["opened_date"],
                values["notes"],
                note,
                area["id"],
            ),
        )
        conn.commit()
        return self.redirect(f"/fall-board/{area['id']}")

    def _fall_area_withdraw(
        self, conn: Connection, area: Row, f: Fields, form: str
    ) -> Response:
        errors = self._reason_errors(f)
        if form == "withdraw" and area["withdrawn"]:
            errors.append("this area is already withdrawn.")
        if form == "restore" and not area["withdrawn"]:
            errors.append("this area is not withdrawn.")
        if form == "restore" and area["withdrawn"]:
            errors += self._fall_duplicate_location_errors(
                conn, area["site_id"], str(area["location"]), area["id"]
            )
        if errors:
            return self._fall_refusal(area, errors)
        note = self._fall_note(
            area["correction_note"],
            f"{'Withdrawn' if form == 'withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by {f['actor'].strip()}: "
            f"{f['reason'].strip()}",
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE fall_areas SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f["reason"].strip(), note, area["id"]),
            )
        else:
            conn.execute(
                "UPDATE fall_areas SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (note, area["id"]),
            )
        conn.commit()
        return self.redirect(f"/fall-board/{area['id']}")

    def _fall_check_action(
        self, conn: Connection, area: Row, f: Fields, form: str
    ) -> Response:
        check_pk = f.get("check_pk", "").strip()
        check = None
        if check_pk.isdigit():
            check = conn.execute(
                "SELECT * FROM fall_area_checks WHERE id=? AND area_pk=?",
                (check_pk, area["id"]),
            ).fetchone()
        if check is None:
            return self._fall_refusal(area, ["that check is not on this area."])
        if form == "check_correct":
            return self._fall_check_correct(conn, area, check, f)
        errors = self._reason_errors(f)
        if form == "check_withdraw" and check["withdrawn"]:
            errors.append("this check is already withdrawn.")
        if form == "check_restore" and not check["withdrawn"]:
            errors.append("this check is not withdrawn.")
        if errors:
            return self._fall_refusal(area, errors)
        note = self._fall_note(
            check["correction_note"],
            f"{'Withdrawn' if form == 'check_withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by {f['actor'].strip()}: "
            f"{f['reason'].strip()}",
        )
        if form == "check_withdraw":
            conn.execute(
                "UPDATE fall_area_checks SET withdrawn=1, "
                "withdraw_reason=?, correction_note=? WHERE id=?",
                (f["reason"].strip(), note, check["id"]),
            )
        else:
            conn.execute(
                "UPDATE fall_area_checks SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, check["id"]),
            )
        conn.commit()
        return self.redirect(f"/fall-board/{area['id']}")

    def _fall_check_correct(
        self, conn: Connection, area: Row, check: Row, f: Fields
    ) -> Response:
        if check["withdrawn"]:
            return self._fall_refusal(
                area, ["this check is withdrawn; restore it before correcting."]
            )
        values = self._fall_check_values(f)
        errors = self._reason_errors(f)
        errors += self._fall_check_value_errors(area, values)
        if errors:
            return self._fall_refusal(area, errors)
        changes = "; ".join(
            f"{k} {check[k]} -> {values[k]}"
            for k in CHECK_FIELDS
            if str(check[k]) != values[k]
        )
        note = self._fall_note(
            check["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()}"
            + (f" ({changes})" if changes else " (no field changed)"),
        )
        conn.execute(
            "UPDATE fall_area_checks SET checked_date=?, checked_by=?, "
            "result=?, findings=?, correction_note=? WHERE id=?",
            (
                values["checked_date"],
                values["checked_by"],
                values["result"],
                values["findings"],
                note,
                check["id"],
            ),
        )
        conn.commit()
        return self.redirect(f"/fall-board/{area['id']}")

    # -- export -------------------------------------------------------------
    def fall_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "area_id",
                "site",
                "location",
                "protection_system",
                "competent_person",
                "check_interval_days",
                "opened_date",
                "status",
                "last_check_date",
                "last_result",
                "next_due",
                "notes",
            ]
        )
        for area, last, category, next_due, _days in self._fall_board_rows(conn):
            writer.writerow(
                [
                    csv_cell(area["area_id"]),
                    csv_cell(area["site_name"]),
                    csv_cell(area["location"]),
                    csv_cell(area["protection_system"]),
                    csv_cell(area["competent_person"]),
                    area["check_interval_days"],
                    area["opened_date"],
                    category,
                    last["checked_date"] if last is not None else "",
                    last["result"] if last is not None else "",
                    next_due,
                    csv_cell(area["notes"]),
                ]
            )
        return self.download("fall-board.csv", out.getvalue())
