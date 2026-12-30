"""Scaffold actions: inspect, withdraw/restore an inspection,
correct the interval, withdraw/restore the scaffold, and CSV
export. Split from scaffolds.py by job; ScaffoldsMixin
inherits this."""

import csv
import io
from datetime import date, timedelta

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell


def next_due(scaffold: Row, latest: Row | None) -> str:
    start = date.fromisoformat(
        latest["inspected_date"] if latest else scaffold["erected_date"]
    )
    try:
        return (
            start + timedelta(days=int(scaffold["inspection_interval_days"]))
        ).isoformat()
    except OverflowError:
        return "after 9999-12-31"


def scaffold_status(scaffold: Row, latest: Row | None, today: str) -> str:
    if scaffold["withdrawn"]:
        return "withdrawn"
    if latest is not None and latest["result"] == "fail":
        return "do not use"
    due = next_due(scaffold, latest)
    if due < today:
        return "overdue"
    if due == today:
        return "due today"
    if latest is None:
        return "never inspected"
    return "in service"


class ScaffoldsActionsMixin(PageMixin):
    # ScaffoldsMixin provides these; declared for the checker.
    def _scaffold_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _scaffold_latest(self, conn: Connection, scaffold_pk: object) -> Row | None:
        raise NotImplementedError

    @staticmethod
    def _scaffold_interval_errors(value: str, erected_date: str) -> list[str]:
        raise NotImplementedError

    def _scaffold_refusal(self, scaffold: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _scaffold_action(self, conn: Connection, scaffold: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._scaffold_withdraw(conn, scaffold, f, form)
        if scaffold["withdrawn"]:
            return self._scaffold_refusal(
                scaffold,
                [
                    (
                        f"Scaffold {scaffold['tag_id']} is withdrawn; "
                        "restore it before recording anything on it."
                    )
                ],
            )
        if form == "inspect":
            return self._scaffold_inspect(conn, scaffold, f)
        if form in ("withdraw_inspection", "restore_inspection"):
            return self._scaffold_inspection_withdraw(conn, scaffold, f, form)
        if form == "correct":
            return self._scaffold_correct(conn, scaffold, f)
        return self._scaffold_refusal(scaffold, [f"Unknown form '{form}'."])

    def _scaffold_inspect(self, conn: Connection, scaffold: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in ("inspected_date", "competent_person", "result", "findings")
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("inspected_date", "competent_person")
            if not values[k]
        ]
        if values["result"] not in ("pass", "fail"):
            errors.append(
                f"result '{values['result']}' is not pass or fail; "
                "choose the result the competent person recorded — "
                "none is preselected."
            )
        if values["result"] == "fail" and not values["findings"]:
            errors.append(
                "findings is empty; a failed inspection names what "
                "failed, so the scaffold stays do-not-use for a "
                "stated reason."
            )
        if values["inspected_date"] and not self.valid_date(values["inspected_date"]):
            errors.append(
                f"inspected_date '{values['inspected_date']}' is not "
                "a valid YYYY-MM-DD date."
            )
        elif values["inspected_date"] and (
            values["inspected_date"] < scaffold["erected_date"]
        ):
            errors.append(
                f"inspected_date {values['inspected_date']} is before "
                f"the erected date {scaffold['erected_date']}."
            )
        if values["inspected_date"] and values["competent_person"]:
            duplicate = conn.execute(
                "SELECT id FROM scaffold_inspections WHERE scaffold_pk=? "
                "AND inspected_date=? AND lower(competent_person)=lower(?) "
                "AND withdrawn=0",
                (
                    scaffold["id"],
                    values["inspected_date"],
                    values["competent_person"],
                ),
            ).fetchone()
            if duplicate is not None:
                errors.append(
                    f"An inspection of {scaffold['tag_id']} on "
                    f"{values['inspected_date']} by "
                    f"{values['competent_person']} is already "
                    "recorded; the same inspection is not recorded "
                    "twice."
                )
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        conn.execute(
            "INSERT INTO scaffold_inspections(scaffold_pk, "
            "inspected_date, competent_person, result, findings) "
            "VALUES(?,?,?,?,?)",
            (
                scaffold["id"],
                values["inspected_date"],
                values["competent_person"],
                values["result"],
                values["findings"],
            ),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_inspection_withdraw(
        self, conn: Connection, scaffold: Row, f: Fields, form: str
    ) -> Response:
        raw_id = f.get("inspection_id", "").strip()
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        inspection = None
        if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 18:
            errors.append(f"inspection_id '{raw_id}' is not a recorded inspection.")
        else:
            inspection = conn.execute(
                "SELECT * FROM scaffold_inspections WHERE id=? AND scaffold_pk=?",
                (int(raw_id), scaffold["id"]),
            ).fetchone()
            if inspection is None:
                errors.append(
                    f"inspection_id '{raw_id}' is not a recorded "
                    f"inspection of {scaffold['tag_id']}."
                )
        if inspection is not None:
            if form == "withdraw_inspection" and inspection["withdrawn"]:
                errors.append("That inspection is already withdrawn.")
            if form == "restore_inspection" and not inspection["withdrawn"]:
                errors.append("That inspection is not withdrawn; nothing to restore.")
            if form == "restore_inspection" and inspection["withdrawn"]:
                duplicate = conn.execute(
                    "SELECT id FROM scaffold_inspections WHERE scaffold_pk=? "
                    "AND inspected_date=? AND lower(competent_person)=lower(?) "
                    "AND withdrawn=0 AND id<>?",
                    (
                        scaffold["id"],
                        inspection["inspected_date"],
                        inspection["competent_person"],
                        inspection["id"],
                    ),
                ).fetchone()
                if duplicate is not None:
                    errors.append(
                        "A standing inspection by the same competent "
                        "person on the same date was recorded while "
                        "this one was withdrawn; restoring would "
                        "count the inspection twice."
                    )
        if errors or inspection is None:
            return self._scaffold_refusal(scaffold, errors)
        if form == "withdraw_inspection":
            conn.execute(
                "UPDATE scaffold_inspections SET withdrawn=1, "
                "withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", inspection["id"]),
            )
        else:
            conn.execute(
                "UPDATE scaffold_inspections SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (inspection["id"],),
            )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_correct(self, conn: Connection, scaffold: Row, f: Fields) -> Response:
        value = f.get("inspection_interval_days", "").strip()
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        errors += self._scaffold_interval_errors(value, scaffold["erected_date"])
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        note = (
            f"inspection_interval_days "
            f"{scaffold['inspection_interval_days']} -> {int(value.lstrip('0'))} "
            f"on {event_date} by {actor}: {reason}"
        )
        conn.execute(
            "UPDATE scaffolds SET inspection_interval_days=?, "
            "correction_note=? WHERE id=?",
            (int(value.lstrip("0")), note, scaffold["id"]),
        )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    def _scaffold_withdraw(
        self, conn: Connection, scaffold: Row, f: Fields, form: str
    ) -> Response:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        if form == "withdraw" and scaffold["withdrawn"]:
            errors.append(f"Scaffold {scaffold['tag_id']} is already withdrawn.")
        if form == "restore" and not scaffold["withdrawn"]:
            errors.append(
                f"Scaffold {scaffold['tag_id']} is not withdrawn; "
                "there is nothing to restore."
            )
        if errors:
            return self._scaffold_refusal(scaffold, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE scaffolds SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", scaffold["id"]),
            )
        else:
            conn.execute(
                "UPDATE scaffolds SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (scaffold["id"],),
            )
        return self.redirect(f"/scaffolds/{scaffold['id']}")

    # -- export ---------------------------------------------------------
    def scaffolds_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "tag_id",
                "site",
                "location",
                "description",
                "erected_date",
                "competent_person",
                "inspection_interval_days",
                "last_inspection_date",
                "last_result",
                "next_inspection_due",
                "status",
                "overdue_days",
                "notes",
            ]
        )
        for r in self._scaffold_rows(conn):
            latest = self._scaffold_latest(conn, r["id"])
            status = scaffold_status(r, latest, today)
            due = next_due(r, latest)
            overdue_days = ""
            if status == "overdue":
                overdue_days = str(
                    (date.fromisoformat(today) - date.fromisoformat(due)).days
                )
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["tag_id"],
                        r["site_name"] or "",
                        r["location"],
                        r["description"],
                        r["erected_date"],
                        r["competent_person"],
                        r["inspection_interval_days"],
                        latest["inspected_date"] if latest else "",
                        latest["result"] if latest else "",
                        due,
                        status,
                        overdue_days,
                        r["notes"],
                    )
                ]
            )
        return self.download("scaffolds.csv", out.getvalue())
