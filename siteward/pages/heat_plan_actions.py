"""Heat-plan check actions: validation, detail, correction,
withdraw/restore and CSV export. Split from heat_plan.py by job;
HeatPlanMixin inherits this.
"""

import csv
import io

from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, Row, esc
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

ELEMENTS = ("water", "shade", "rest", "emergency")
FIELDS = (
    "check_date",
    "shift",
    "checked_by",
    "water_status",
    "shade_status",
    "rest_status",
    "emergency_status",
    "corrective_action",
    "notes",
)


def gaps(record: Row) -> list[str]:
    return [e for e in ELEMENTS if record[f"{e}_status"] != "ready"]


def check_status(record: Row) -> str:
    if record["withdrawn"]:
        return "withdrawn"
    missing = gaps(record)
    if not missing:
        return "all-ready"
    return "gaps: " + ", ".join(missing)


class HeatPlanActionsMixin(ReasonErrorsMixin):
    # HeatPlanMixin provides these; declared for the checker.
    def _heat_plan_check(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _heat_plan_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    @staticmethod
    def _heat_plan_values(f: Fields) -> dict[str, str]:
        return {k: f.get(k, "").strip() for k in FIELDS}

    def _heat_plan_value_errors(self, values: dict[str, str]) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("check_date", "shift", "checked_by")
            if not values[k]
        ]
        if values["check_date"] and not self.valid_date(values["check_date"]):
            errors.append(
                f"check_date '{values['check_date']}' is not a valid YYYY-MM-DD date."
            )
        elif future := self.future_event_date_error(values["check_date"], "check_date"):
            # A check records what was found: dated after today
            # it has not happened yet.
            errors.append(future)
        for element in ELEMENTS:
            key = f"{element}_status"
            if values[key] not in ("ready", "not_ready"):
                errors.append(
                    f"{key} is not chosen; choose ready or not_ready "
                    "for the site heat plan as you found it — it is "
                    "never chosen for you."
                )
        not_ready = [e for e in ELEMENTS if values[f"{e}_status"] == "not_ready"]
        if not_ready and not values["corrective_action"]:
            errors.append(
                "corrective_action is empty; "
                + ", ".join(not_ready)
                + " not ready needs the corrective action named — "
                "it is never filled in for you."
            )
        return errors

    def _heat_plan_duplicate_errors(
        self,
        conn: Connection,
        site_id: object,
        values: dict[str, str],
        exclude_pk: object = None,
    ) -> list[str]:
        rows = conn.execute(
            "SELECT check_id, shift FROM heat_plan_checks "
            "WHERE site_id=? AND check_date=? "
            "AND withdrawn=0 AND id IS NOT ?",
            (site_id, values["check_date"], exclude_pk),
        ).fetchall()
        row = next(
            (
                r
                for r in rows
                if identity_key(str(r[1])) == identity_key(values["shift"])
            ),
            None,
        )
        if row:
            return [
                (
                    "this site already has a live heat-plan check "
                    f"for {values['check_date']} shift "
                    f"{values['shift']} ({row[0]}); correct that "
                    "check or withdraw it first — nothing was stored."
                )
            ]
        return []

    @staticmethod
    def _heat_plan_note(old: str, addition: str) -> str:
        return addition if not old else old + " " + addition

    def _heat_plan_refusal(self, record: Row, errors: list[str]) -> Response:
        return self.html(
            "Heat-plan check",
            self.errors_block(errors) + f"<p><a href='/heat-plan/{record['id']}'>"
            "Back to check</a></p>",
        )

    # -- detail -----------------------------------------------------------
    def heat_plan_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        record = self._heat_plan_check(conn, pk)
        if record is None:
            return self.html("Heat-plan check", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._heat_plan_record_action(conn, record, f)
        elements = " · ".join(f"{e}: {esc(record[f'{e}_status'])}" for e in ELEMENTS)
        body = (
            f"<h1>{esc(record['check_id'])} — heat-plan check</h1>"
            "<p><a href='/heat-plan'>All heat-plan checks</a></p>"
            f"<p>Site: {esc(record['site_name'])} · date: "
            f"{esc(record['check_date'])} · shift: "
            f"{esc(record['shift'])}<br>"
            f"Checked by: {esc(record['checked_by'])}<br>"
            f"{elements}<br>Status: {check_status(record)}</p>"
        )
        if record["corrective_action"]:
            body += f"<p>Corrective action: {esc(record['corrective_action'])}</p>"
        if record["notes"]:
            body += f"<p>Notes: {esc(record['notes'])}</p>"
        if record["correction_note"]:
            body += f"<p>History: {esc(record['correction_note'])}</p>"
        if record["withdrawn"]:
            body += (
                f"<p>Withdrawn: {esc(record['withdraw_reason'])}</p>"
                + self._heat_plan_action_form("restore", "Restore check")
            )
        else:
            body += self._heat_plan_correct_form(record)
            body += self._heat_plan_action_form("withdraw", "Withdraw check")
        return self.html(f"{record['check_id']} — heat-plan check", body)

    @staticmethod
    def _heat_plan_action_form(form: str, title: str) -> str:
        return (
            "<form method='post' class='card'>"
            f"<h2>{title}</h2><input type='hidden' name='form' "
            f"value='{form}'>"
            "<label>Reason</label><input name='reason'>"
            "<label>By whom</label><input name='actor'>"
            "<label>Date</label><input name='event_date' "
            "placeholder='YYYY-MM-DD'>"
            f"<button>{title}</button></form>"
        )

    def _heat_plan_correct_form(self, record: Row) -> str:
        inputs = ""
        for key in FIELDS:
            if key.endswith("_status"):
                current = esc(record[key])
                inputs += (
                    f"<label>{key}</label><select name='{key}'>"
                    "<option value=''>— choose —</option>"
                    + "".join(
                        f"<option value='{v}'"
                        + (" selected" if v == current else "")
                        + f">{v}</option>"
                        for v in ("ready", "not_ready")
                    )
                    + "</select>"
                )
            else:
                inputs += (
                    f"<label>{key}</label>"
                    f"<input name='{key}' value='{esc(record[key])}'>"
                )
        return (
            "<form method='post' class='card'><h2>Correct check</h2>"
            "<input type='hidden' name='form' value='correct'>"
            + inputs
            + "<label>Reason</label><input name='reason'>"
            "<label>By whom</label><input name='actor'>"
            "<label>Date</label><input name='event_date' "
            "placeholder='YYYY-MM-DD'>"
            "<button>Correct check</button></form>"
        )

    def _heat_plan_record_action(
        self, conn: Connection, record: Row, f: Fields
    ) -> Response:
        form = f.get("form", "")
        if form == "correct":
            return self._heat_plan_record_correct(conn, record, f)
        if form in ("withdraw", "restore"):
            return self._heat_plan_record_withdraw(conn, record, f, form)
        return self._heat_plan_refusal(record, [f"form '{form}' is not known."])

    def _heat_plan_record_correct(
        self, conn: Connection, record: Row, f: Fields
    ) -> Response:
        if record["withdrawn"]:
            return self._heat_plan_refusal(
                record,
                ["this check is withdrawn; restore it before correcting."],
            )
        values = self._heat_plan_values(f)
        errors = self._reason_errors(f)
        errors += self._heat_plan_value_errors(values)
        if values["check_date"] != record["check_date"] and self.valid_date(
            values["check_date"]
        ):
            # Moving the check rechecks the site's life: a date
            # before opening back-fills a period before the site
            # existed. An edit leaving the date unchanged at a
            # since-closed site still works.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (record["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["check_date"], "heat-plan check"
            )
            if problem:
                errors.append(problem)
        errors += self._heat_plan_duplicate_errors(
            conn, record["site_id"], values, record["id"]
        )
        changes = "; ".join(
            f"{k} {record[k]} -> {values[k]}"
            for k in FIELDS
            if str(record[k] or "") != values[k]
        )
        if not changes:
            errors.append(
                f"{record['check_id']} already stands with these values; "
                "nothing was changed."
            )
        if errors:
            return self._heat_plan_refusal(record, errors)
        note = self._heat_plan_note(
            record["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()} ({changes})",
        )
        conn.execute(
            "UPDATE heat_plan_checks SET check_date=?, shift=?, "
            "checked_by=?, water_status=?, shade_status=?, "
            "rest_status=?, emergency_status=?, "
            "corrective_action=?, notes=?, correction_note=? "
            "WHERE id=?",
            (
                values["check_date"],
                values["shift"],
                values["checked_by"],
                values["water_status"],
                values["shade_status"],
                values["rest_status"],
                values["emergency_status"],
                values["corrective_action"],
                values["notes"],
                note,
                record["id"],
            ),
        )
        conn.commit()
        return self.redirect(f"/heat-plan/{record['id']}")

    def _heat_plan_record_withdraw(
        self, conn: Connection, record: Row, f: Fields, form: str
    ) -> Response:
        errors = self._reason_errors(f)
        if form == "withdraw" and record["withdrawn"]:
            errors.append("this check is already withdrawn.")
        if form == "restore" and not record["withdrawn"]:
            errors.append("this check is not withdrawn.")
        if form == "restore" and record["withdrawn"]:
            values = {k: str(record[k]) for k in FIELDS}
            errors += self._heat_plan_duplicate_errors(
                conn, record["site_id"], values, record["id"]
            )
            # Restoring brings the check back live at its site, so
            # the same site-life rule as recording it applies: a
            # check dated after the site closed (withdrawn before
            # closure, so closure was not blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (record["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(record["check_date"]), "heat-plan check"
            )
            if problem:
                errors.append(problem)
        if errors:
            return self._heat_plan_refusal(record, errors)
        note = self._heat_plan_note(
            record["correction_note"],
            f"{'Withdrawn' if form == 'withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()}",
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE heat_plan_checks SET withdrawn=1, "
                "withdraw_reason=?, correction_note=? WHERE id=?",
                (f["reason"].strip(), note, record["id"]),
            )
        else:
            conn.execute(
                "UPDATE heat_plan_checks SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, record["id"]),
            )
        conn.commit()
        return self.redirect(f"/heat-plan/{record['id']}")

    # -- export -----------------------------------------------------------
    def heat_plan_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "check_id",
                "site",
                "check_date",
                "shift",
                "checked_by",
                "water_status",
                "shade_status",
                "rest_status",
                "emergency_status",
                "status",
                "corrective_action",
                "notes",
                "correction_note",
            ]
        )
        for r in self._heat_plan_rows(conn):
            writer.writerow(
                [
                    csv_cell(r["check_id"]),
                    csv_cell(r["site_name"]),
                    r["check_date"],
                    csv_cell(r["shift"]),
                    csv_cell(r["checked_by"]),
                    r["water_status"],
                    r["shade_status"],
                    r["rest_status"],
                    r["emergency_status"],
                    check_status(r),
                    csv_cell(r["corrective_action"]),
                    csv_cell(r["notes"]),
                    csv_cell(r["correction_note"]),
                ]
            )
        return self.download("heat-plan.csv", out.getvalue())
