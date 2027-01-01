"""Fall protection board actions: validation, readiness checks,
correction, withdraw/restore and CSV export. Split from
fall_board.py by job; FallBoardMixin inherits this.
"""

from datetime import date, timedelta

from ..importing_common import identity_key
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    interval_days_value,
)
from .fall_board_check_actions import FallBoardCheckActionsMixin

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


class FallBoardActionsMixin(FallBoardCheckActionsMixin):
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
        row = next(
            (
                other
                for other in conn.execute(
                    "SELECT area_id, location FROM fall_areas "
                    "WHERE site_id=? AND withdrawn=0 AND id IS NOT ?",
                    (site_id, exclude_pk),
                )
                if identity_key(str(other["location"])) == identity_key(location)
            ),
            None,
        )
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

    def _fall_check_value_errors(
        self, conn: Connection, area: Row, values: dict[str, str]
    ) -> list[str]:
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
        else:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (area["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, checked, "fall check")
            if problem:
                errors.append(problem)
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

    def _fall_duplicate_check_errors(
        self,
        conn: Connection,
        area: Row,
        values: dict[str, str],
        exclude_pk: object = None,
    ) -> list[str]:
        rows = conn.execute(
            "SELECT * FROM fall_area_checks WHERE area_pk=? "
            "AND withdrawn=0 AND id IS NOT ? ORDER BY id",
            (area["id"], exclude_pk),
        ).fetchall()
        for other in rows:
            if (
                str(other["checked_date"]) == values["checked_date"]
                and identity_key(str(other["checked_by"]))
                == identity_key(values["checked_by"])
                and str(other["result"]) == values["result"]
                and identity_key(str(other["findings"] or ""))
                == identity_key(values["findings"])
            ):
                return [
                    (
                        f"check {other['check_id']} already stands "
                        "with this date, checker, result and "
                        "findings; the same check is not recorded "
                        "twice — nothing was stored."
                    )
                ]
        return []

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
        elif duplicate := duplicate_id_error(
            conn, "fall_area_checks", "check_id", check_id, "check ID", "check"
        ):
            errors.append(duplicate)
        errors += self._fall_check_value_errors(conn, area, values)
        errors += self._fall_duplicate_check_errors(conn, area, values)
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
        if area["withdrawn"] and form in ("check_correct", "check_restore"):
            # A check must not stand live on a withdrawn area:
            # restoring or correcting it there would revive it
            # the moment the area is restored, without anyone
            # restoring it on a live area. Withdrawing a check
            # stays allowed; it only removes a standing record.
            return self._fall_refusal(
                area,
                [
                    (
                        f"area {area['area_id']} is withdrawn; restore it "
                        "before restoring or correcting a check on it, so "
                        "no live check stands on a withdrawn area. "
                        "Nothing was saved."
                    )
                ],
            )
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
        if self.valid_date(values["opened_date"]):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (area["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["opened_date"], "fall-protection area"
            )
            if problem:
                errors.append(problem)
            # A check cannot stand before the area opened: moving
            # opened_date past a recorded check (withdrawn ones
            # restore) would leave it in a period the area was
            # not in, although recording it then is refused.
            check = conn.execute(
                "SELECT check_id, checked_date FROM fall_area_checks "
                "WHERE area_pk=? AND checked_date<? "
                "ORDER BY checked_date, id LIMIT 1",
                (area["id"], values["opened_date"]),
            ).fetchone()
            if check is not None:
                errors.append(
                    f"opened_date {values['opened_date']} is after "
                    f"check {check['check_id']} checked "
                    f"{check['checked_date']}; a check cannot stand "
                    "before the area opened — nothing was stored."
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
        if not changes:
            return self._fall_refusal(
                area,
                [
                    (
                        f"Area {area['area_id']} already stands with "
                        "these values; nothing was stored."
                    )
                ],
            )
        note = self._fall_note(
            area["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()} ({changes})",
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
