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

from collections.abc import Callable
from decimal import Decimal
from typing import cast

from .. import importing
from .common import Connection, Fields, Response, Row
from .lifts_figures import (
    chart_error,
    identical_lift_error,
    lift_candidate,
    lift_critical,
    lift_numbers,
    lift_percent,
    lift_ratio,
    lift_status,
    parse_positive,
    percent_text,
    threshold_errors,
    threshold_text,
)
from .lifts_lifecycle import LiftsLifecycleMixin

__all__ = [
    "LiftsActionsMixin",
    "chart_error",
    "identical_lift_error",
    "lift_candidate",
    "lift_critical",
    "lift_numbers",
    "lift_percent",
    "lift_ratio",
    "lift_status",
    "parse_positive",
    "percent_text",
    "threshold_errors",
    "threshold_text",
]

identity_key = cast(Callable[[object], str], importing.identity_key)


class LiftsActionsMixin(LiftsLifecycleMixin):
    # LiftsMixin provides these; declared for the type checker.
    def _lift_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _lift_refusal(self, plan: Row, errors: list[str]) -> Response:
        raise NotImplementedError

    def _checklist_decided_after_error(
        self, conn: Connection, plan: Row, day: str, field: str
    ) -> str | None:
        # Approval and completion rest on the decided checklist:
        # neither can be dated before a live item was marked done
        # or not applicable (the day typed one early at sign-off).
        # A withdrawn item's decision is not live and does not count.
        if not self.valid_date(day):
            return None
        row = conn.execute(
            "SELECT item_id, checked_date FROM lift_checklist_items "
            "WHERE plan_pk=? AND withdrawn=0 AND checked_date>? "
            "ORDER BY checked_date, id LIMIT 1",
            (plan["id"], day),
        ).fetchone()
        if row is None:
            return None
        return (
            f"{field} {day} is before checklist item {row['item_id']} "
            f"was decided on {row['checked_date']}; a plan is not "
            "approved or recorded complete before its pre-lift "
            "checks were decided."
        )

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
        planned_date = f.get("planned_date", "").strip() or str(plan["planned_date"])
        if not self.valid_date(planned_date):
            errors.append(
                f"planned_date '{planned_date}' is not a valid YYYY-MM-DD date."
            )
        else:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (plan["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, planned_date, "lift plan")
            if problem:
                errors.append(problem)
        if (
            not errors
            and load is not None
            and capacity is not None
            and load == Decimal(plan["load_weight"])
            and capacity == Decimal(plan["chart_capacity"])
            and planned_date == plan["planned_date"]
        ):
            errors.append(
                f"Plan {plan['plan_id']} already stands with load "
                f"{plan['load_weight']} on chart "
                f"{plan['chart_capacity']} planned "
                f"{plan['planned_date']}; nothing was changed and "
                "the approval stands."
            )
        if not errors and load is not None and capacity is not None:
            identical = identical_lift_error(
                conn,
                lift_candidate(plan, planned_date=planned_date),
                lift_numbers(plan, load_weight=load, chart_capacity=capacity),
                int(plan["id"]),
            )
            if identical:
                errors.append(identical)
        if errors or load is None or capacity is None:
            return self._lift_refusal(plan, errors)
        note = (
            f"load_weight {plan['load_weight']} -> {load}, "
            f"chart_capacity {plan['chart_capacity']} -> {capacity}, "
            f"planned_date {plan['planned_date']} -> {planned_date} "
            f"on {f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if plan["correction_note"]:
            note = plan["correction_note"] + "; " + note
        # A corrected plan is approved again from scratch: the
        # approval was for the figures as first entered.
        conn.execute(
            "UPDATE lift_plans SET load_weight=?, chart_capacity=?, "
            "planned_date=?, approved_by='', approved_date='', "
            "correction_note=? WHERE id=?",
            (str(load), str(capacity), planned_date, note, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _lift_correct_approved_date(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        # A mistyped approval date is corrected on its own, under
        # the same guards as approving: a happened sign-off inside
        # the site's life, never before a decided checklist item,
        # and never after a recorded completion it approved.
        if status == "withdrawn":
            return self._lift_refusal(
                plan,
                [f"Plan {plan['plan_id']} is withdrawn; restore it first."],
            )
        if not plan["approved_by"]:
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is not approved yet; "
                        "there is no approval date to correct."
                    )
                ],
            )
        errors = self._lift_event_errors(f, "event_date")
        approved_date = f.get("approved_date", "").strip()
        if not approved_date:
            errors.append(
                "approved_date is empty; enter it — it is never filled in for you."
            )
        elif not self.valid_date(approved_date):
            errors.append(
                f"approved_date '{approved_date}' is not a valid YYYY-MM-DD date."
            )
        elif approved_date == plan["approved_date"]:
            errors.append(
                f"approved_date {approved_date} is unchanged; nothing changed."
            )
        else:
            future = self.future_event_date_error(approved_date, "approved_date")
            if future:
                errors.append(future)
            decided = self._checklist_decided_after_error(
                conn, plan, approved_date, "approved_date"
            )
            if decided:
                errors.append(decided)
            if plan["completed_date"] and approved_date > plan["completed_date"]:
                errors.append(
                    f"approved_date {approved_date} is after the "
                    f"completed_date {plan['completed_date']}; a plan "
                    "is not approved after the lift it approved."
                )
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (plan["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, approved_date, "lift approval")
            if problem:
                errors.append(problem)
        if errors:
            return self._lift_refusal(plan, errors)
        note = (
            f"approved_date {plan['approved_date']} -> {approved_date} "
            f"on {f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if plan["correction_note"]:
            note = plan["correction_note"] + "; " + note
        conn.execute(
            "UPDATE lift_plans SET approved_date=?, correction_note=? WHERE id=?",
            (approved_date, note, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _lift_correct_threshold(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        # A mistyped threshold hides or invents the critical
        # flag, so it is corrected on its own under the same
        # guards as recording it; the approval was given under
        # the wrong flag and resets, as at load correction.
        if status not in ("planned", "approved"):
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is {status}; its critical "
                        "threshold is no longer corrected."
                    )
                ],
            )
        errors = self._lift_event_errors(f, "event_date")
        threshold, threshold_errs = threshold_errors(
            f.get("critical_threshold_percent", "").strip()
        )
        errors.extend(threshold_errs)
        if (
            not errors
            and threshold is not None
            and threshold == Decimal(plan["critical_threshold_percent"])
        ):
            errors.append(
                f"critical_threshold_percent {threshold} is unchanged; "
                "nothing changed and the approval stands."
            )
        if not errors and threshold is not None:
            identical = identical_lift_error(
                conn,
                lift_candidate(plan),
                lift_numbers(plan, critical_threshold_percent=threshold),
                int(plan["id"]),
            )
            if identical:
                errors.append(identical)
        if errors or threshold is None:
            return self._lift_refusal(plan, errors)
        note = (
            f"critical_threshold_percent "
            f"{plan['critical_threshold_percent']} -> {threshold} "
            f"on {f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if plan["correction_note"]:
            note = plan["correction_note"] + "; " + note
        conn.execute(
            "UPDATE lift_plans SET critical_threshold_percent=?, "
            "approved_by='', approved_date='', correction_note=? "
            "WHERE id=?",
            (str(threshold), note, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _lift_correct_radius(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        # A mistyped radius leaves the approved plan standing at
        # a radius the chart capacity was not read at, so it is
        # corrected on its own under the same positive-number
        # door as recording; the approval was given at the typed
        # radius and resets, as at load correction.
        if status not in ("planned", "approved"):
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is {status}; its radius "
                        "is no longer corrected."
                    )
                ],
            )
        errors = self._lift_event_errors(f, "event_date")
        radius, err = parse_positive("radius", f.get("radius", "").strip())
        if err:
            errors.append(err)
        unit = f.get("radius_unit", "").strip()
        if not unit:
            errors.append(
                "radius_unit is empty; enter it — it is never filled in for you."
            )
        if (
            not errors
            and radius is not None
            and radius == Decimal(plan["radius"])
            and unit == plan["radius_unit"]
        ):
            errors.append(
                f"radius {radius} {unit} is unchanged; nothing "
                "changed and the approval stands."
            )
        if not errors and radius is not None:
            identical = identical_lift_error(
                conn,
                lift_candidate(plan, radius_unit=unit),
                lift_numbers(plan, radius=radius),
                int(plan["id"]),
            )
            if identical:
                errors.append(identical)
        if errors or radius is None:
            return self._lift_refusal(plan, errors)
        note = (
            f"radius {plan['radius']} {plan['radius_unit']} -> "
            f"{radius} {unit} "
            f"on {f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if plan["correction_note"]:
            note = plan["correction_note"] + "; " + note
        conn.execute(
            "UPDATE lift_plans SET radius=?, radius_unit=?, "
            "approved_by='', approved_date='', correction_note=? "
            "WHERE id=?",
            (str(radius), unit, note, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _lift_correct_crane(
        self, conn: Connection, plan: Row, f: Fields, status: str
    ) -> Response:
        # A mistyped crane name leaves the approved plan standing
        # for a crane that is not the one coming, and the chart
        # capacity was read from that crane's chart, so it is
        # corrected on its own; the approval resets, as at radius
        # correction.
        if status not in ("planned", "approved"):
            return self._lift_refusal(
                plan,
                [
                    (
                        f"Plan {plan['plan_id']} is {status}; its crane "
                        "is no longer corrected."
                    )
                ],
            )
        errors = self._lift_event_errors(f, "event_date")
        crane = f.get("crane", "").strip()
        if not crane:
            errors.append("crane is empty; enter it — it is never filled in for you.")
        elif crane == plan["crane"]:
            errors.append(
                f"crane {crane} is unchanged; nothing changed and the approval stands."
            )
        if not errors:
            identical = identical_lift_error(
                conn,
                lift_candidate(plan, crane=crane),
                lift_numbers(plan),
                int(plan["id"]),
            )
            if identical:
                errors.append(identical)
        if errors:
            return self._lift_refusal(plan, errors)
        note = (
            f"crane {plan['crane']} -> {crane} "
            f"on {f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if plan["correction_note"]:
            note = plan["correction_note"] + "; " + note
        conn.execute(
            "UPDATE lift_plans SET crane=?, "
            "approved_by='', approved_date='', correction_note=? "
            "WHERE id=?",
            (crane, note, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")

    def _lift_correct_name(
        self,
        conn: Connection,
        plan: Row,
        f: Fields,
        status: str,
        field: str,
        reset_approval: bool = False,
    ) -> Response:
        # A misspelled name is corrected on its own: the load,
        # capacity and approval were for the figures, and a name
        # spelling does not change them. The weight unit and
        # source are the exceptions: one is what the figures
        # mean, the other what verifies them, so their
        # approval resets.
        if status == "withdrawn":
            return self._lift_refusal(
                plan,
                [f"Plan {plan['plan_id']} is withdrawn; restore it first."],
            )
        errors = self._lift_event_errors(f, "event_date")
        name = f.get(field, "").strip()
        if not name:
            errors.append(
                f"{field} is empty; enter it — it is never filled in for you."
            )
        elif name == plan[field]:
            errors.append(f"{field} {name} is unchanged; nothing changed.")
        if not errors and field in ("operator", "weight_unit", "weight_source"):
            identical = identical_lift_error(
                conn,
                lift_candidate(plan, **{field: name}),
                lift_numbers(plan),
                int(plan["id"]),
            )
            if identical:
                errors.append(identical)
        if errors:
            return self._lift_refusal(plan, errors)
        note = (
            f"{field} {plan[field]} -> {name} "
            f"on {f.get('event_date', '').strip()} by "
            f"{f.get('actor', '').strip()}: {f.get('reason', '').strip()}"
        )
        if plan["correction_note"]:
            note = plan["correction_note"] + "; " + note
        reset = ", approved_by='', approved_date=''" if reset_approval else ""
        conn.execute(
            f"UPDATE lift_plans SET {field}=?{reset}, correction_note=? WHERE id=?",
            (name, note, plan["id"]),
        )
        return self.redirect(f"/lifts/{plan['id']}")
