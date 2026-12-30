"""Crane lift plan actions: approve, complete, correct,
withdraw/restore and CSV export. Split from lifts.py by job;
LiftsMixin inherits this.

29 CFR 1926.1417(o)(1) (Subpart CC): the equipment must not
be operated in excess of its rated capacity, so a plan over
the entered chart capacity is refused at recording and again
at correction. 1926.1417(o)(3) requires the load weight be
verified from a recognised source or calculation, or by
trial hoist where it exceeds 75 percent of the maximum rated
capacity at the longest radius; plans above 75 percent of
chart carry that flag. The critical-lift threshold percent
has no federal value, so the manager enters it per plan.
"""

import csv
import io
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

from .common import Connection, Fields, Files, Response, Row
from .drills_actions import csv_cell
from .lifts_checklist import LiftChecklistMixin, checklist_pending, pending_gate_error


def lift_ratio(plan: Row) -> Decimal:
    """Exact percent of chart; flags follow this, not the
    rounded percent shown (75.004% is above 75)."""
    load = Decimal(plan["load_weight"])
    capacity = Decimal(plan["chart_capacity"])
    with localcontext() as ctx:
        ctx.prec = 50
        return load * 100 / capacity


def lift_percent(plan: Row) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 50
        return lift_ratio(plan).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def percent_text(pct: Decimal) -> str:
    """Percent for display, rounded half-up like every board
    share (0.625% prints 0.63%, never half-even 0.62%)."""
    return f"{pct.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}%"


def lift_status(plan: Row) -> str:
    if plan["withdrawn"]:
        return "withdrawn"
    if plan["completed_date"]:
        return "completed"
    if plan["approved_by"]:
        return "approved"
    return "planned"


def lift_critical(plan: Row) -> bool:
    return lift_ratio(plan) >= Decimal(plan["critical_threshold_percent"])


def threshold_text(plan: Row) -> str:
    """Entered threshold at two places when that is exact
    (75 -> 75.00); a threshold entered with more places
    (75.555) prints as entered, never rounded into a
    different threshold. A stored value that cannot be
    quantized at two places (a huge exponent such as 1E+30,
    reachable only by editing the database directly) also
    prints as entered instead of raising."""
    entered = str(plan["critical_threshold_percent"])
    try:
        value = Decimal(entered)
        quantized = value.quantize(Decimal("0.01"))
    except InvalidOperation:
        return entered
    return str(quantized) if quantized == value else entered


def parse_positive(field: str, value: str) -> tuple[Decimal | None, str]:
    """A positive Decimal as entered, or a named refusal."""
    if not value:
        return None, f"{field} is empty; enter it — it is never filled in for you."
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None, f"{field} '{value}' is not a number; enter it as measured."
    digits = len(value.replace(".", "").replace("-", "").lstrip("0"))
    if not number.is_finite() or number <= 0 or digits > 18:
        return None, (
            f"{field} '{value}' is not a positive number that can be "
            "shown; enter it as measured."
        )
    return number, ""


def chart_error(load: Decimal, capacity: Decimal, unit: str) -> str:
    if load <= capacity:
        return ""
    return (
        f"load_weight {load} {unit} exceeds the chart_capacity "
        f"{capacity} {unit} at the entered radius; 29 CFR "
        "1926.1417(o)(1) does not allow operating in excess of "
        "the rated capacity, so this plan is not recorded."
    )


class LiftsActionsMixin(LiftChecklistMixin):
    # LiftsMixin provides these; declared for the type checker.
    def _lift_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _lift_refusal(self, plan: Row, errors: list[str]) -> Response:
        raise NotImplementedError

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
        pending = checklist_pending(conn, int(plan["id"]))
        if pending:
            errors.append(pending_gate_error(pending))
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
        if not actor:
            errors.append("actor is empty; enter who recorded completion.")
        pending = checklist_pending(conn, int(plan["id"]))
        if pending:
            errors.append(pending_gate_error(pending))
        if errors:
            return self._lift_refusal(plan, errors)
        conn.execute(
            "UPDATE lift_plans SET completed_date=?, completed_by=? WHERE id=?",
            (completed_date, actor, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _lift_correct(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        if status not in ("planned", "approved"):
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is {status}; its load and "
                        "capacity are no longer corrected."
                    )
                ],
            )
        errors = self._lift_event_errors(f, "event_date")
        load, err = parse_positive("load_weight", f.get("load_weight", "").strip())
        if err:
            errors.append(err)
        capacity, err = parse_positive(
            "chart_capacity", f.get("chart_capacity", "").strip()
        )
        if err:
            errors.append(err)
        if load is not None and capacity is not None:
            over = chart_error(load, capacity, plan["weight_unit"])
            if over:
                errors.append(over)
        if errors or load is None or capacity is None:
            return self._lift_refusal(plan, errors)
        note = (
            f"load_weight {plan['load_weight']} -> {load}, "
            f"chart_capacity {plan['chart_capacity']} -> {capacity} "
            f"on {f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if plan["correction_note"]:
            note = plan["correction_note"] + "; " + note
        # A corrected plan is approved again from scratch: the
        # approval was for the figures as first entered.
        conn.execute(
            "UPDATE lift_plans SET load_weight=?, chart_capacity=?, "
            "approved_by='', approved_date='', correction_note=? WHERE id=?",
            (str(load), str(capacity), note, plan["id"]),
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
        if errors:
            return self._lift_refusal(plan, errors)
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        if form == "withdraw":
            conn.execute(
                "UPDATE lift_plans SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", plan["id"]),
            )
        else:
            conn.execute(
                "UPDATE lift_plans SET withdrawn=0, withdraw_reason='' WHERE id=?",
                (plan["id"],),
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
                ]
            )
        return self.download("lifts.csv", out.getvalue())
