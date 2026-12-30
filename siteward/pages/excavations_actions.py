"""Excavation actions: record/withdraw/restore a daily
inspection, correct an excavation, withdraw/restore it, and
CSV export. Split from excavations.py by job;
ExcavationsMixin inherits this.
"""

import csv
import io
from decimal import Decimal, InvalidOperation
from typing import cast

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell

SYSTEMS = (
    "sloping",
    "benching",
    "shoring",
    "shielding",
    "stable_rock",
    "none_under_5ft",
)


def depth_errors(value: str, system: str) -> list[str]:
    """Depth as entered, and the 1926.652(a)(1) exception
    boundary: no protective system only under 5 feet."""
    if not value:
        return [
            (
                "depth_feet is empty; enter the depth you measured "
                "— it is never filled in for you."
            )
        ]
    try:
        depth = Decimal(value)
    except InvalidOperation:
        return [f"depth_feet '{value}' is not a number of feet."]
    if not depth.is_finite() or depth <= 0 or len(value.replace(".", "")) > 18:
        return [f"depth_feet '{value}' is not a positive depth in feet."]
    if system == "none_under_5ft" and depth >= 5:
        return [
            (
                f"depth_feet {value} with no protective system: "
                "29 CFR 1926.652(a)(1) requires an adequate "
                "protective system, and the exception in "
                "1926.652(a)(1)(ii) covers only excavations less "
                "than 5 feet deep where a competent person finds "
                "no indication of a potential cave-in. Enter the "
                "protective system in place."
            )
        ]
    return []


def system_errors(value: str) -> list[str]:
    if not value:
        return [
            (
                "protective_system is empty; choose the system in "
                "place — none is preselected."
            )
        ]
    if value not in SYSTEMS:
        return [
            (
                f"protective_system '{value}' is not a protective "
                "system; choose sloping, benching, shoring, "
                "shielding, stable_rock or none_under_5ft."
            )
        ]
    return []


def standing_inspections(rows: list[Row]) -> list[Row]:
    return [r for r in rows if not r["withdrawn"]]


def last_inspection(rows: list[Row]) -> Row | None:
    standing = standing_inspections(rows)
    if not standing:
        return None
    return max(standing, key=lambda r: (r["inspected_date"], r["id"]))


def excavation_flags(
    excavation: Row, inspections: list[Row], today: str
) -> dict[str, object]:
    """Live/withdrawn, inspected today, do-not-enter and
    never-inspected for one excavation, from its standing
    inspections only. A hazard finding stands until a later
    safe inspection (1926.651(k)(2))."""
    live = not excavation["withdrawn"]
    last = last_inspection(inspections)
    opened = str(excavation["opened_date"])
    inspected_today = bool(
        live and last is not None and last["inspected_date"] == today
    )
    return {
        "live": live,
        "last": last,
        "inspected_today": inspected_today,
        "not_today": bool(live and opened <= today and not inspected_today),
        "do_not_enter": bool(
            live and last is not None and last["result"] == "hazard_found"
        ),
        "never": bool(live and last is None),
    }


class ExcavationsActionsMixin(PageMixin):
    # ExcavationsMixin provides these; declared for the checker.
    def _excavation_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _inspections_by_excavation(self, conn: Connection) -> dict[int, list[Row]]:
        raise NotImplementedError

    def _excavation_refusal(
        self, excavation: Row, errors: list[str], back: str = ""
    ) -> Response:
        raise NotImplementedError

    def _excavation_action(
        self, conn: Connection, excavation: Row, f: Fields
    ) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._excavation_withdraw(conn, excavation, f, form)
        if form in ("withdraw_inspection", "restore_inspection"):
            return self._inspection_withdraw(conn, excavation, f, form)
        if excavation["withdrawn"]:
            return self._excavation_refusal(
                excavation,
                [
                    (
                        f"Excavation {excavation['excavation_id']} is "
                        "withdrawn; it cannot be inspected or "
                        "corrected until it is restored."
                    )
                ],
            )
        if form == "inspect":
            return self._excavation_inspect(conn, excavation, f)
        if form == "correct":
            return self._excavation_correct(conn, excavation, f)
        return self._excavation_refusal(excavation, [f"Unknown form '{form}'."])

    def _excavation_inspect(
        self, conn: Connection, excavation: Row, f: Fields, back: str = ""
    ) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "inspected_date",
                "competent_person",
                "result",
                "findings",
                "precautions",
                "notes",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("inspected_date", "competent_person", "result")
            if not values[k]
        ]
        if values["inspected_date"] and not self.valid_date(values["inspected_date"]):
            errors.append(
                f"inspected_date '{values['inspected_date']}' is not "
                "a valid YYYY-MM-DD date."
            )
        elif (
            values["inspected_date"]
            and values["inspected_date"] < excavation["opened_date"]
        ):
            errors.append(
                f"inspected_date {values['inspected_date']} is before "
                f"the excavation was opened ({excavation['opened_date']})."
            )
        if values["result"] and values["result"] not in (
            "safe_to_enter",
            "hazard_found",
        ):
            errors.append(
                f"result '{values['result']}' is not an inspection "
                "result; choose safe_to_enter or hazard_found."
            )
        if values["result"] == "hazard_found" and not values["findings"]:
            errors.append(
                "findings is empty; name the evidence found — "
                "possible cave-in, protective-system failure, "
                "hazardous atmosphere or other hazardous "
                "condition (1926.651(k)(2))."
            )
        if errors:
            return self._excavation_refusal(excavation, errors, back)
        conn.execute(
            "INSERT INTO excavation_inspections(excavation_pk, "
            "inspected_date, competent_person, result, findings, "
            "precautions, notes) VALUES(?,?,?,?,?,?,?)",
            (
                excavation["id"],
                values["inspected_date"],
                values["competent_person"],
                values["result"],
                values["findings"],
                values["precautions"],
                values["notes"],
            ),
        )
        return self.redirect(back or f"/excavations/{excavation['id']}")

    def _inspection_withdraw(
        self, conn: Connection, excavation: Row, f: Fields, form: str
    ) -> Response:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        inspection_id = f.get("inspection_id", "").strip()
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k, v in (
                ("inspection_id", inspection_id),
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid YYYY-MM-DD date.")
        inspection = None
        if (
            inspection_id.isascii()
            and inspection_id.isdigit()
            and len(inspection_id) <= 18
        ):
            inspection = cast(
                Row | None,
                conn.execute(
                    "SELECT * FROM excavation_inspections "
                    "WHERE id=? AND excavation_pk=?",
                    (int(inspection_id), excavation["id"]),
                ).fetchone(),
            )
        if inspection_id and inspection is None:
            errors.append(
                f"inspection_id '{inspection_id}' is not an "
                "inspection of this excavation."
            )
        if inspection is not None:
            if form == "withdraw_inspection" and inspection["withdrawn"]:
                errors.append("That inspection is already withdrawn.")
            if form == "restore_inspection" and not inspection["withdrawn"]:
                errors.append("That inspection is standing, not withdrawn.")
        if errors or inspection is None:
            return self._excavation_refusal(excavation, errors)
        if form == "withdraw_inspection":
            conn.execute(
                "UPDATE excavation_inspections SET withdrawn=1, "
                "withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", inspection["id"]),
            )
        else:
            conn.execute(
                "UPDATE excavation_inspections SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (inspection["id"],),
            )
        return self.redirect(f"/excavations/{excavation['id']}")

    def _excavation_correct(
        self, conn: Connection, excavation: Row, f: Fields
    ) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "location",
                "depth_feet",
                "protective_system",
                "system_detail",
                "reason",
                "actor",
                "event_date",
            )
        }
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("location", "reason", "actor", "event_date")
            if not values[k]
        ]
        errors += system_errors(values["protective_system"])
        errors += depth_errors(values["depth_feet"], values["protective_system"])
        if values["event_date"] and not self.valid_date(values["event_date"]):
            errors.append(
                f"event_date '{values['event_date']}' is not a valid YYYY-MM-DD date."
            )
        if errors:
            return self._excavation_refusal(excavation, errors)
        note = (
            f"depth_feet {excavation['depth_feet']} -> "
            f"{values['depth_feet']}, protective_system "
            f"{excavation['protective_system']} -> "
            f"{values['protective_system']} on "
            f"{values['event_date']} by {values['actor']}: "
            f"{values['reason']}"
        )
        conn.execute(
            "UPDATE excavations SET location=?, depth_feet=?, "
            "protective_system=?, system_detail=?, "
            "correction_note=? WHERE id=?",
            (
                values["location"],
                values["depth_feet"],
                values["protective_system"],
                values["system_detail"],
                note,
                excavation["id"],
            ),
        )
        return self.redirect(f"/excavations/{excavation['id']}")

    def _excavation_withdraw(
        self, conn: Connection, excavation: Row, f: Fields, form: str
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
        if form == "withdraw" and excavation["withdrawn"]:
            errors.append(
                f"Excavation {excavation['excavation_id']} is already withdrawn."
            )
        if form == "restore" and not excavation["withdrawn"]:
            errors.append(
                f"Excavation {excavation['excavation_id']} is live, "
                "not withdrawn; there is nothing to restore."
            )
        if errors:
            return self._excavation_refusal(excavation, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE excavations SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", excavation["id"]),
            )
        else:
            conn.execute(
                "UPDATE excavations SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (excavation["id"],),
            )
        return self.redirect(f"/excavations/{excavation['id']}")

    # -- export ---------------------------------------------------------
    def excavations_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        today = self.today_fn().isoformat()
        inspections = self._inspections_by_excavation(conn)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "excavation_id",
                "site",
                "location",
                "depth_feet",
                "protective_system",
                "system_detail",
                "opened_date",
                "last_inspected",
                "competent_person",
                "last_result",
                "findings",
                "status",
                "notes",
            ]
        )
        for excavation in self._excavation_rows(conn):
            flags = excavation_flags(
                excavation,
                inspections.get(int(excavation["id"]), []),
                today,
            )
            last = cast(Row | None, flags["last"])
            if not flags["live"]:
                status = "withdrawn"
            elif flags["do_not_enter"]:
                status = "do-not-enter"
            elif flags["never"]:
                status = "never inspected"
            elif flags["not_today"]:
                status = "not inspected today"
            else:
                status = "inspected today"
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        excavation["excavation_id"],
                        excavation["site_name"],
                        excavation["location"],
                        excavation["depth_feet"],
                        excavation["protective_system"],
                        excavation["system_detail"],
                        excavation["opened_date"],
                        last["inspected_date"] if last is not None else "",
                        last["competent_person"] if last is not None else "",
                        last["result"] if last is not None else "",
                        last["findings"] if last is not None else "",
                        status,
                        excavation["notes"],
                    )
                ]
            )
        return self.download("excavations.csv", out.getvalue())
