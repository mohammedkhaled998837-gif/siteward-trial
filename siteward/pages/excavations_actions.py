"""Excavation actions: record/withdraw/restore a daily
inspection, correct an excavation, withdraw/restore it, and
CSV export. Split from excavations.py by job;
ExcavationsMixin inherits this.
"""

from decimal import Decimal

from ..importing_common import identity_key
from .common import Connection, Fields, Response, Row
from .excavations_helpers import SYSTEMS as SYSTEMS
from .excavations_helpers import depth_errors as depth_errors
from .excavations_helpers import (
    duplicate_excavation_error as duplicate_excavation_error,
)
from .excavations_helpers import duplicate_live_excavation as duplicate_live_excavation
from .excavations_helpers import excavation_flags as excavation_flags
from .excavations_helpers import last_inspection as last_inspection
from .excavations_helpers import standing_inspections as standing_inspections
from .excavations_helpers import system_errors as system_errors
from .excavations_inspection_actions import ExcavationsInspectionActionsMixin


class ExcavationsActionsMixin(ExcavationsInspectionActionsMixin):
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
        if form == "correct_inspection_competent":
            return self._inspection_correct_competent(conn, excavation, f)
        return self._excavation_refusal(excavation, [f"Unknown form '{form}'."])

    def _identical_standing_inspection_error(
        self,
        conn: Connection,
        excavation: Row,
        values: dict[str, str],
        exclude_id: int = 0,
    ) -> str | None:
        """Refusal naming a standing inspection identical to the
        one being recorded, corrected into or restored, else
        None. A withdrawn inspection does not block."""
        for other in conn.execute(
            "SELECT * FROM excavation_inspections "
            "WHERE excavation_pk=? AND inspected_date=? "
            "AND withdrawn=0 AND id<>? ORDER BY id",
            (excavation["id"], values["inspected_date"], exclude_id),
        ):
            if all(
                identity_key(str(other[k] or "")) == identity_key(values[k])
                for k in (
                    "competent_person",
                    "result",
                    "findings",
                    "precautions",
                    "notes",
                )
            ):
                return (
                    f"This inspection is already recorded for "
                    f"{excavation['excavation_id']} on "
                    f"{other['inspected_date']} by "
                    f"{other['competent_person']} with the same "
                    f"result, findings, precautions and notes; "
                    f"the same inspection is never recorded "
                    f"twice. Nothing was saved."
                )
        return None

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
        future = self.future_event_date_error(
            values["inspected_date"], "inspected_date"
        )
        if future:
            errors.append(future)
        if self.valid_date(values["inspected_date"]):
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (excavation["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, values["inspected_date"], "excavation inspection"
            )
            if problem:
                errors.append(problem)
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
        if not errors:
            # The identical standing inspection resubmitted is
            # the same daily inspection entered twice: it would
            # double the standing-inspection count.
            duplicate = self._identical_standing_inspection_error(
                conn, excavation, values
            )
            if duplicate:
                errors.append(duplicate)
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
        # The opened date is entered on the create screen, so it is
        # correctable here too: a mistyped date otherwise strands
        # every inspection dated before it. A post without the field
        # (an older form) keeps the recorded date; a blank one is an
        # error, never filled in.
        values["opened_date"] = (
            f.get("opened_date", "").strip()
            if "opened_date" in f
            else str(excavation["opened_date"])
        )
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("location", "reason", "actor", "event_date", "opened_date")
            if not values[k]
        ]
        errors += system_errors(values["protective_system"])
        errors += depth_errors(values["depth_feet"], values["protective_system"])
        if values["event_date"] and not self.valid_date(values["event_date"]):
            errors.append(
                f"event_date '{values['event_date']}' is not a valid YYYY-MM-DD date."
            )
        future = self.future_event_date_error(values["event_date"])
        if future:
            errors.append(future)
        if values["opened_date"] and not self.valid_date(values["opened_date"]):
            errors.append(
                f"opened_date '{values['opened_date']}' is not a valid YYYY-MM-DD date."
            )
        elif values["opened_date"]:
            future = self.future_event_date_error(values["opened_date"], "opened_date")
            if future:
                errors.append(future)
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (excavation["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, values["opened_date"], "excavation")
            if problem:
                errors.append(problem)
            earliest = conn.execute(
                "SELECT MIN(inspected_date) AS day FROM "
                "excavation_inspections WHERE excavation_pk=? "
                "AND withdrawn=0",
                (excavation["id"],),
            ).fetchone()
            if (
                earliest is not None
                and earliest["day"]
                and values["opened_date"] > str(earliest["day"])
            ):
                errors.append(
                    f"opened_date {values['opened_date']} is after the "
                    f"standing inspection on {earliest['day']}; an "
                    "excavation cannot open after it was inspected — "
                    "correct the inspection first, or withdraw it."
                )
        if (
            not errors
            and values["opened_date"] == str(excavation["opened_date"])
            and values["location"] == str(excavation["location"])
            and Decimal(values["depth_feet"]) == Decimal(str(excavation["depth_feet"]))
            and values["protective_system"] == str(excavation["protective_system"])
            and values["system_detail"] == str(excavation["system_detail"])
        ):
            errors.append(
                f"Excavation {excavation['excavation_id']} already "
                "stands with these values; a correction that "
                "changes nothing is refused and no history row "
                "is written."
            )
        if not errors:
            other = duplicate_live_excavation(
                conn,
                site_id=int(excavation["site_id"]),
                location=values["location"],
                depth_feet=values["depth_feet"],
                protective_system=values["protective_system"],
                system_detail=values["system_detail"],
                opened_date=values["opened_date"],
                notes=str(excavation["notes"] or ""),
                exclude_pk=int(excavation["id"]),
            )
            if other is not None:
                errors.append(duplicate_excavation_error(other))
        if errors:
            return self._excavation_refusal(excavation, errors)
        note = (
            (excavation["correction_note"] + "; ")
            if excavation["correction_note"]
            else ""
        ) + (
            f"location {excavation['location']} -> {values['location']}, "
            f"depth_feet {excavation['depth_feet']} -> "
            f"{values['depth_feet']}, protective_system "
            f"{excavation['protective_system']} -> "
            f"{values['protective_system']}, system_detail "
            f"{excavation['system_detail']} -> {values['system_detail']}, "
            f"opened_date {excavation['opened_date']} -> "
            f"{values['opened_date']} on "
            f"{values['event_date']} by {values['actor']}: "
            f"{values['reason']}"
        )
        conn.execute(
            "UPDATE excavations SET location=?, depth_feet=?, "
            "protective_system=?, system_detail=?, opened_date=?, "
            "correction_note=? WHERE id=?",
            (
                values["location"],
                values["depth_feet"],
                values["protective_system"],
                values["system_detail"],
                values["opened_date"],
                note,
                excavation["id"],
            ),
        )
        return self.redirect(f"/excavations/{excavation['id']}")

    def _excavation_withdraw(
        self, conn: Connection, excavation: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._withdraw_fields(f)
        if form == "withdraw" and excavation["withdrawn"]:
            errors.append(
                f"Excavation {excavation['excavation_id']} is already withdrawn."
            )
        if form == "restore" and not excavation["withdrawn"]:
            errors.append(
                f"Excavation {excavation['excavation_id']} is live, "
                "not withdrawn; there is nothing to restore."
            )
        if form == "restore" and not errors:
            other = duplicate_live_excavation(
                conn,
                site_id=int(excavation["site_id"]),
                location=str(excavation["location"]),
                depth_feet=str(excavation["depth_feet"]),
                protective_system=str(excavation["protective_system"]),
                system_detail=str(excavation["system_detail"] or ""),
                opened_date=str(excavation["opened_date"]),
                notes=str(excavation["notes"] or ""),
                exclude_pk=int(excavation["id"]),
            )
            if other is not None:
                errors.append(duplicate_excavation_error(other))
            # Restoring brings the excavation back live at its
            # site, so the same site-life rule as recording it
            # applies: one opened after the site closed
            # (withdrawn before closure, so closure was not
            # blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (excavation["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(excavation["opened_date"]), "excavation"
            )
            if problem:
                errors.append(problem)
            # Restoring the excavation also revives its
            # standing inspections, so each binds to the
            # site's life like recording or restoring that
            # inspection: one dated after the site closed
            # (excavation withdrawn before closure, so closure
            # was not blocked) stays out with the excavation.
            for inspection in conn.execute(
                "SELECT inspected_date FROM excavation_inspections "
                "WHERE excavation_pk=? AND withdrawn=0 "
                "ORDER BY inspected_date",
                (excavation["id"],),
            ):
                problem = self.lifecycle_error(
                    site,
                    str(inspection["inspected_date"]),
                    "excavation inspection",
                )
                if problem:
                    errors.append(problem)
                    break
        if errors:
            return self._excavation_refusal(excavation, errors)
        verb = "withdrawn" if form == "withdraw" else "restored"
        note = (
            (excavation["correction_note"] + "; ")
            if excavation["correction_note"]
            else ""
        ) + f"{verb}: {reason} (by {actor} on {event_date})"
        if form == "withdraw":
            conn.execute(
                "UPDATE excavations SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f"{reason} (by {actor} on {event_date})", note, excavation["id"]),
            )
        else:
            conn.execute(
                "UPDATE excavations SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (note, excavation["id"]),
            )
        return self.redirect(f"/excavations/{excavation['id']}")

    # -- export ---------------------------------------------------------
