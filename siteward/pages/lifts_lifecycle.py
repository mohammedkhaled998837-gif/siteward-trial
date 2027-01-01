"""Crane lift figures and lifecycle actions.

Split from lifts_actions.py by job; LiftsActionsMixin inherits
this and re-exports the helpers.
"""

import csv
import io
from collections.abc import Callable
from typing import TYPE_CHECKING, cast

from .. import importing
from .common import Connection, Fields, Files, Response, Row
from .drills_actions import csv_cell
from .lifts_checklist import LiftChecklistMixin, checklist_pending, pending_gate_error
from .lifts_figures import (
    identical_lift_error,
    lift_candidate,
    lift_critical,
    lift_numbers,
    lift_percent,
    lift_status,
)

identity_key = cast(Callable[[object], str], importing.identity_key)


class LiftsLifecycleMixin(LiftChecklistMixin):
    if TYPE_CHECKING:

        def _checklist_decided_after_error(
            self, conn: Connection, plan: Row, day: str, field: str
        ) -> str | None: ...
        def _lift_rows(self, conn: Connection) -> list[Row]: ...
        def _lift_correct_name(
            self,
            conn: Connection,
            plan: Row,
            f: Fields,
            status: str,
            field: str,
            reset_approval: bool = False,
        ) -> Response: ...

        def _lift_correct(
            self, conn: Connection, plan: Row, f: Fields, status: str
        ) -> Response: ...
        def _lift_correct_approved_date(
            self, conn: Connection, plan: Row, f: Fields, status: str
        ) -> Response: ...
        def _lift_correct_threshold(
            self, conn: Connection, plan: Row, f: Fields, status: str
        ) -> Response: ...
        def _lift_correct_radius(
            self, conn: Connection, plan: Row, f: Fields, status: str
        ) -> Response: ...
        def _lift_correct_crane(
            self, conn: Connection, plan: Row, f: Fields, status: str
        ) -> Response: ...

    def _lift_approve(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        if status != "planned":
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is already {status}; "
                        "only a planned lift is approved."
                    )
                ],
            )
        approved_by = f.get("approved_by", "").strip()
        approved_date = f.get("approved_date", "").strip()
        errors = []
        if not approved_by:
            errors.append(
                "approved_by is empty; name the lift director who approved this plan."
            )
        if not approved_date:
            errors.append("approved_date is empty; enter it.")
        elif not self.valid_date(approved_date):
            errors.append(
                f"approved_date '{approved_date}' is not a valid YYYY-MM-DD date."
            )
        else:
            future = self.future_event_date_error(approved_date, "approved_date")
            if future:
                errors.append(future)
        pending = checklist_pending(conn, int(plan["id"]))
        if pending:
            errors.append(pending_gate_error(pending))
        decided = self._checklist_decided_after_error(
            conn, plan, approved_date, "approved_date"
        )
        if decided:
            errors.append(decided)
        if approved_date and self.valid_date(approved_date):
            # The director's approval is a happened sign-off at
            # the plan's site, so it cannot be dated before the
            # site opened or after it closed, as the planned
            # date, checklist decisions and completion cannot.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (plan["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, approved_date, "lift approval")
            if problem:
                errors.append(problem)
        if errors:
            return self._lift_refusal(plan, errors)
        conn.execute(
            "UPDATE lift_plans SET approved_by=?, approved_date=? WHERE id=?",
            (approved_by, approved_date, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _lift_complete(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        if status == "planned":
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is not approved; a named "
                        "lift director approves it before the lift is "
                        "recorded complete."
                    )
                ],
            )
        if status != "approved":
            return self._lift_refusal(
                plan,
                [f"Plan {plan['plan_id']} is already {status}."],
            )
        completed_date = f.get("completed_date", "").strip()
        actor = f.get("actor", "").strip()
        errors = []
        if not completed_date:
            errors.append("completed_date is empty; enter it.")
        elif not self.valid_date(completed_date):
            errors.append(
                f"completed_date '{completed_date}' is not a valid YYYY-MM-DD date."
            )
        elif completed_date < plan["approved_date"]:
            errors.append(
                f"completed_date {completed_date} is before the "
                f"approval date {plan['approved_date']}."
            )
        else:
            future = self.future_event_date_error(completed_date, "completed_date")
            if future:
                errors.append(future)
        if not actor:
            errors.append("actor is empty; enter who recorded completion.")
        pending = checklist_pending(conn, int(plan["id"]))
        if pending:
            errors.append(pending_gate_error(pending))
        decided = self._checklist_decided_after_error(
            conn, plan, completed_date, "completed_date"
        )
        if decided:
            errors.append(decided)
        if completed_date and self.valid_date(completed_date):
            # The lift itself happens at the plan's site, so its
            # completion cannot be dated before the site opened
            # or after it closed, as the planned date cannot.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (plan["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, completed_date, "lift completion")
            if problem:
                errors.append(problem)
        if errors:
            return self._lift_refusal(plan, errors)
        conn.execute(
            "UPDATE lift_plans SET completed_date=?, completed_by=? WHERE id=?",
            (completed_date, actor, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _lift_withdraw(
        self, conn: Connection, plan: Row, f: Fields, form: str
    ) -> Response:
        status = lift_status(plan)
        if form == "withdraw" and status == "completed":
            return self._lift_refusal(
                plan,
                [f"Plan {plan['plan_id']} is completed; it is not withdrawn."],
            )
        if form == "withdraw" and status == "withdrawn":
            return self._lift_refusal(
                plan, [f"Plan {plan['plan_id']} is already withdrawn."]
            )
        if form == "restore" and status != "withdrawn":
            return self._lift_refusal(
                plan, [f"Plan {plan['plan_id']} is not withdrawn."]
            )
        errors = self._lift_event_errors(f, "event_date")
        if form == "restore":
            # A withdrawn plan does not block closing its site,
            # so restoring one planned outside the site's life
            # would strand a live plan there; refuse by name,
            # as at create and correct.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (plan["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, str(plan["planned_date"]), "lift plan")
            if problem:
                errors.append(problem)
            if plan["approved_date"]:
                # A standing approval is a happened sign-off at
                # the site too: restoring a withdrawn approved
                # plan after closure would revive an approval
                # dated outside the site's life.
                problem = self.lifecycle_error(
                    site, str(plan["approved_date"]), "lift approval"
                )
                if problem:
                    errors.append(problem)
            identical = identical_lift_error(
                conn, lift_candidate(plan), lift_numbers(plan), int(plan["id"])
            )
            if identical:
                errors.append(identical)
        if errors:
            return self._lift_refusal(plan, errors)
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        verb = "withdrawn" if form == "withdraw" else "restored"
        entry = f"{verb}: {reason} ({actor}, {event_date})"
        note = (
            f"{plan['correction_note']}; {entry}" if plan["correction_note"] else entry
        )
        if form == "withdraw":
            conn.execute(
                "UPDATE lift_plans SET withdrawn=1, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", note, plan["id"]),
            )
        else:
            conn.execute(
                "UPDATE lift_plans SET withdrawn=0, withdraw_reason='', "
                "correction_note=? WHERE id=?",
                (note, plan["id"]),
            )
        return self.redirect(f"/lifts/{plan['id']}")

    def lifts_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "plan_id",
                "site",
                "crane",
                "load_description",
                "load_weight",
                "weight_unit",
                "weight_source",
                "radius",
                "radius_unit",
                "chart_capacity",
                "percent_of_chart",
                "critical_threshold_percent",
                "critical",
                "operator",
                "planned_date",
                "status",
                "approved_by",
                "completed_date",
                "correction_note",
            ]
        )
        for plan in self._lift_rows(conn):
            writer.writerow(
                [
                    csv_cell(plan["plan_id"]),
                    csv_cell(plan["site_name"]),
                    csv_cell(plan["crane"]),
                    csv_cell(plan["load_description"]),
                    csv_cell(plan["load_weight"]),
                    csv_cell(plan["weight_unit"]),
                    csv_cell(plan["weight_source"]),
                    csv_cell(plan["radius"]),
                    csv_cell(plan["radius_unit"]),
                    csv_cell(plan["chart_capacity"]),
                    f"{lift_percent(plan):.2f}",
                    csv_cell(plan["critical_threshold_percent"]),
                    "yes" if lift_critical(plan) else "no",
                    csv_cell(plan["operator"]),
                    csv_cell(plan["planned_date"]),
                    lift_status(plan),
                    csv_cell(plan["approved_by"]),
                    csv_cell(plan["completed_date"]),
                    csv_cell(plan["correction_note"]),
                ]
            )
        return self.download("lifts.csv", out.getvalue())

    def _lift_correct_operator(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        return self._lift_correct_name(conn, plan, f, status, "operator")

    def _lift_correct_weight_unit(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        # The unit is what the load and chart figures mean, so a
        # plan recorded in the wrong unit is corrected before
        # the lift, and the approval given for figures in the
        # typed unit resets, as at radius correction.
        if status not in ("planned", "approved"):
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is {status}; its "
                        "weight_unit is no longer corrected."
                    )
                ],
            )
        return self._lift_correct_name(
            conn, plan, f, status, "weight_unit", reset_approval=True
        )

    def _lift_correct_weight_source(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        # The source is what verifies the load weight under
        # 1926.1417(o)(3), so a plan recorded with the wrong
        # source is corrected before the lift, and the approval
        # given on the typed source resets, as at weight-unit
        # correction.
        if status not in ("planned", "approved"):
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is {status}; its "
                        "weight_source is no longer corrected."
                    )
                ],
            )
        return self._lift_correct_name(
            conn, plan, f, status, "weight_source", reset_approval=True
        )

    def _lift_correct_approved_by(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        if not plan["approved_by"]:
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is not approved yet; "
                        "there is no lift director name to correct."
                    )
                ],
            )
        return self._lift_correct_name(conn, plan, f, status, "approved_by")

    def _lift_action(self, conn: Connection, plan: Row, f: Fields) -> Response:
        form = f.get("form", "")
        status = lift_status(plan)
        if form in ("withdraw", "restore"):
            return self._lift_withdraw(conn, plan, f, form)
        if form == "approve":
            return self._lift_approve(conn, plan, f, status)
        if form == "complete":
            return self._lift_complete(conn, plan, f, status)
        if form == "correct":
            return self._lift_correct(conn, plan, f, status)
        if form == "correct_operator":
            return self._lift_correct_operator(conn, plan, f, status)
        if form == "correct_approved_by":
            return self._lift_correct_approved_by(conn, plan, f, status)
        if form == "correct_approved_date":
            return self._lift_correct_approved_date(conn, plan, f, status)
        if form == "correct_threshold":
            return self._lift_correct_threshold(conn, plan, f, status)
        if form == "correct_radius":
            return self._lift_correct_radius(conn, plan, f, status)
        if form == "correct_crane":
            return self._lift_correct_crane(conn, plan, f, status)
        if form == "correct_weight_unit":
            return self._lift_correct_weight_unit(conn, plan, f, status)
        if form == "correct_weight_source":
            return self._lift_correct_weight_source(conn, plan, f, status)
        if form.startswith("checklist_"):
            return self._checklist_action(conn, plan, f, status)
        return self._lift_refusal(plan, [f"Unknown form '{form}'."])

    def _lift_event_errors(self, f: Fields, date_field: str) -> list[str]:
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("reason", "actor", date_field)
            if not f.get(k, "").strip()
        ]
        value = f.get(date_field, "").strip()
        if value and not self.valid_date(value):
            errors.append(f"{date_field} '{value}' is not a valid YYYY-MM-DD date.")
        future = self.future_event_date_error(value, date_field)
        if future:
            errors.append(future)
        return errors
