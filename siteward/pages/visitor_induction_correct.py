"""Visitor induction correction, withdraw/restore and CSV.

Split from visitor_induction_actions.py by job (direction-2340);
moved verbatim, VisitorInductionActionsMixin inherits this.
"""

import csv
import io
from collections.abc import Callable
from datetime import date, timedelta
from typing import TYPE_CHECKING, cast

from .. import importing
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    interval_days_value,
    recorded_site,
)
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

identity_key = cast(Callable[[object], str], importing.identity_key)

FIELDS = (
    "visitor_name",
    "organisation",
    "host_name",
    "inductor",
    "induction_date",
    "topics",
    "escort",
    "acknowledgement",
    "ack_date",
    "ack_method",
    "validity_days",
    "notes",
)


def valid_through(record: Row) -> str:
    start = date.fromisoformat(record["induction_date"])
    try:
        return (start + timedelta(days=int(record["validity_days"]))).isoformat()
    except OverflowError:
        # Stored before the written-validity refusal: the record
        # must still read so it can be corrected, not crash.
        return "after 9999-12-31"


def record_status(record: Row, today: date) -> str:
    if record["withdrawn"]:
        return "withdrawn"
    if record["acknowledgement"] != "acknowledged":
        return "pending acknowledgement"
    through = valid_through(record)
    if through.startswith("after "):
        return "acknowledged"
    overdue = (today - date.fromisoformat(through)).days
    if overdue > 0:
        return f"expired {overdue} days ago"
    return "acknowledged"


def induction_values(site_id: object, values: dict[str, str]) -> tuple[object, ...]:
    """The stored induction columns, in table order."""
    return (
        site_id,
        values["visitor_name"],
        values["organisation"],
        values["host_name"],
        values["inductor"],
        values["induction_date"],
        values["topics"],
        values["escort"],
        values["acknowledgement"],
        values["ack_date"],
        values["ack_method"],
        interval_days_value(values["validity_days"]),
        values["notes"],
    )


class VisitorInductionCorrectMixin(ReasonErrorsMixin):
    if TYPE_CHECKING:

        def _induction_rows(self, conn: Connection) -> list[Row]: ...

        def _induction_life_error(
            self,
            conn: Connection,
            site_id: int,
            day: str,
            what: str = "visitor induction",
        ) -> str: ...

        @staticmethod
        def _induction_values(f: Fields) -> dict[str, str]: ...

        def _induction_value_errors(self, values: dict[str, str]) -> list[str]: ...

        def _induction_duplicate_errors(
            self,
            conn: Connection,
            site_id: object,
            visitor_name: str,
            exclude_pk: object = None,
        ) -> list[str]: ...

        @staticmethod
        def _induction_note(old: str, addition: str) -> str: ...

        def _induction_refusal(self, record: Row, errors: list[str]) -> Response: ...

    def _induction_record_action(
        self, conn: Connection, record: Row, f: Fields
    ) -> Response:
        form = f.get("form", "")
        if form == "correct":
            return self._induction_record_correct(conn, record, f)
        if form in ("withdraw", "restore"):
            return self._induction_record_withdraw(conn, record, f, form)
        return self._induction_refusal(record, [f"form '{form}' is not known."])

    @staticmethod
    def _induction_same(record: Row, values: dict[str, str], key: str) -> bool:
        if key == "validity_days":
            return interval_days_value(values[key]) == int(record[key])
        return str(record[key]) == values[key]

    def _induction_record_correct(
        self, conn: Connection, record: Row, f: Fields
    ) -> Response:
        if record["withdrawn"]:
            return self._induction_refusal(
                record,
                ["this record is withdrawn; restore it before correcting."],
            )
        values = self._induction_values(f)
        errors = self._reason_errors(f) + self._induction_value_errors(values)
        # Absent site (an older form) keeps the recorded site; a
        # site sent blank or unknown is refused by name, through
        # the same recorded_site door as recording. Site life and
        # the one-live-induction-per-visitor guard read the
        # corrected site, so a wrong pick can be put right here
        # without losing the acknowledgement or the history.
        site_id = f.get("site_id", str(record["site_id"])).strip()
        site, site_problem = recorded_site(conn, site_id) if site_id else (None, "")
        if not site_id:
            errors.append(
                "site_id is empty; choose the site the induction "
                "was given at — it is never filled in for you."
            )
        elif site_problem:
            errors.append(site_problem)
        if site is not None and values["induction_date"]:
            life = self._induction_life_error(
                conn, site["id"], values["induction_date"]
            )
            if life:
                errors.append(life)
        if site is not None and self.valid_date(values["ack_date"]):
            life = self._induction_life_error(
                conn,
                site["id"],
                values["ack_date"],
                "visitor induction acknowledgement",
            )
            if life:
                errors.append(life)
        if site is not None:
            errors += self._induction_duplicate_errors(
                conn, site["id"], values["visitor_name"], record["id"]
            )
        if errors:
            return self._induction_refusal(record, errors)
        assert site is not None
        site_change = (
            [f"site {record['site_name']} -> {site['name']}"]
            if site["id"] != record["site_id"]
            else []
        )
        changes = "; ".join(
            site_change
            + [
                f"{k} {record[k]} -> {values[k]}"
                for k in FIELDS
                if not self._induction_same(record, values, k)
            ]
        )
        if not changes:
            return self._induction_refusal(
                record,
                [
                    (
                        f"induction {record['induction_id']} already stands "
                        "with these values; nothing was stored."
                    )
                ],
            )
        note = self._induction_note(
            record["correction_note"],
            f"Corrected {f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()} ({changes})",
        )
        conn.execute(
            "UPDATE visitor_inductions SET site_id=?, visitor_name=?, "
            "organisation=?, host_name=?, inductor=?, "
            "induction_date=?, topics=?, escort=?, "
            "acknowledgement=?, ack_date=?, ack_method=?, "
            "validity_days=?, notes=?, correction_note=? WHERE id=?",
            (*induction_values(site["id"], values), note, record["id"]),
        )
        conn.commit()
        return self.redirect(f"/visitor-inductions/{record['id']}")

    def _induction_record_withdraw(
        self, conn: Connection, record: Row, f: Fields, form: str
    ) -> Response:
        errors = self._reason_errors(f)
        if form == "withdraw" and record["withdrawn"]:
            errors.append("this record is already withdrawn.")
        if form == "restore" and not record["withdrawn"]:
            errors.append("this record is not withdrawn.")
        if form == "restore" and record["withdrawn"]:
            life = self._induction_life_error(
                conn, record["site_id"], str(record["induction_date"])
            )
            if life:
                errors.append(life)
            if record["ack_date"]:
                life = self._induction_life_error(
                    conn,
                    record["site_id"],
                    str(record["ack_date"]),
                    "visitor induction acknowledgement",
                )
                if life:
                    errors.append(life)
            errors += self._induction_duplicate_errors(
                conn, record["site_id"], record["visitor_name"], record["id"]
            )
        if errors:
            return self._induction_refusal(record, errors)
        note = self._induction_note(
            record["correction_note"],
            f"{'Withdrawn' if form == 'withdraw' else 'Restored'} "
            f"{f['event_date'].strip()} by "
            f"{f['actor'].strip()}: {f['reason'].strip()}",
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE visitor_inductions SET withdrawn=1, "
                "withdraw_reason=?, correction_note=? WHERE id=?",
                (f["reason"].strip(), note, record["id"]),
            )
        else:
            conn.execute(
                "UPDATE visitor_inductions SET withdrawn=0, "
                "withdraw_reason='', correction_note=? WHERE id=?",
                (note, record["id"]),
            )
        conn.commit()
        return self.redirect(f"/visitor-inductions/{record['id']}")

    # -- export -----------------------------------------------------------
    def visitor_inductions_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "induction_id",
                "site",
                "visitor_name",
                "organisation",
                "host_name",
                "inductor",
                "induction_date",
                "topics",
                "escort",
                "acknowledgement",
                "ack_date",
                "ack_method",
                "validity_days",
                "valid_through",
                "status",
                "correction_note",
            ]
        )
        for r in self._induction_rows(conn):
            writer.writerow(
                [
                    csv_cell(r["induction_id"]),
                    csv_cell(r["site_name"]),
                    csv_cell(r["visitor_name"]),
                    csv_cell(r["organisation"]),
                    csv_cell(r["host_name"]),
                    csv_cell(r["inductor"]),
                    r["induction_date"],
                    csv_cell(r["topics"]),
                    r["escort"],
                    r["acknowledgement"],
                    r["ack_date"],
                    csv_cell(r["ack_method"]),
                    r["validity_days"],
                    valid_through(r),
                    record_status(r, today),
                    csv_cell(r["correction_note"]),
                ]
            )
        return self.download("visitor-inductions.csv", out.getvalue())
