"""Emergency drill correction, split from drills_actions.py
by job; DrillsMusterMixin inherits this and DrillsActionsMixin
inherits that, so the combined class is unchanged.
"""

from typing import TYPE_CHECKING

from .common import (
    Connection,
    Fields,
    Response,
    Row,
    interval_days_value,
    recorded_site,
)
from .drills_csv import DrillsCsvMixin

# One kind list for the create and correction screens.
DRILL_KINDS = ("fire", "emergency evacuation")


class DrillsCorrectMixin(DrillsCsvMixin):
    if TYPE_CHECKING:
        # Provided by DrillsActionsMixin in the combined class.
        def _counts_errors(self, values: dict[str, str]) -> list[str]: ...

        def _drill_refusal(self, d: Row, errors: list[str]) -> Response: ...

        def _identical_live_drill(
            self,
            conn: Connection,
            *,
            exclude_pk: object,
            drill_id: str,
            site_id: object,
            drill_date: str,
            kind: str,
            conducted_by: str,
            scenario: str,
            assembly_point: str,
            evacuation_seconds: int,
            expected_headcount: int,
            accounted_headcount: int,
            cadence_days: int,
            notes: str,
        ) -> Row | None: ...

        @staticmethod
        def _identical_drill_error(other: Row) -> str: ...

    def _drill_correct(self, conn: Connection, d: Row, f: Fields) -> Response:
        values = {
            k: f.get(k, "").strip()
            for k in (
                "evacuation_seconds",
                "expected_headcount",
                "accounted_headcount",
            )
        }
        conducted_by = f.get("conducted_by", str(d["conducted_by"])).strip()
        # Absent kind (an older form) keeps the recorded kind; a
        # kind sent blank or unknown is refused by name below.
        kind = f.get("kind", str(d["kind"])).strip()
        # Absent site (an older form) keeps the recorded site; a
        # site sent blank or unknown is refused by name below,
        # through the same recorded_site door as recording.
        site_id = f.get("site_id", str(d["site_id"])).strip()
        site, site_problem = recorded_site(conn, site_id) if site_id else (None, "")
        # Absent fields (an older form) keep the recorded words; a
        # field sent blank is refused by name below, never filled in.
        scenario = f.get("scenario", str(d["scenario"])).strip()
        assembly_point = f.get("assembly_point", str(d["assembly_point"])).strip()
        # Absent notes (an older form) keep the recorded words;
        # notes sent blank clear them, as notes are optional at
        # recording and a note typed on the wrong drill must be
        # removable, with the old words kept in the note below.
        notes = f.get("notes", str(d["notes"] or "")).strip()
        # The drill date is entered at recording, so a mistyped one
        # is correctable here too; absent keeps the recorded date,
        # blank is refused by name below.
        drill_date = f.get("drill_date", str(d["drill_date"])).strip()
        reason, actor, event_date, event_errors = self._withdraw_fields(f)
        errors = self._counts_errors(values) + event_errors
        if not site_id:
            errors.append(
                "site_id is empty; choose the site the drill was "
                "held at — it is never filled in for you. "
                "Nothing changed."
            )
        elif site_problem:
            errors.append(site_problem + " Nothing changed.")
        if not drill_date:
            errors.append(
                "drill_date is empty; enter the day the drill was "
                "held — it is never filled in for you."
            )
        elif not self.valid_date(drill_date):
            errors.append(f"drill_date '{drill_date}' is not a valid YYYY-MM-DD date.")
        elif drill_date > self.today_fn().isoformat():
            errors.append(
                f"drill_date {drill_date} is after today "
                f"{self.today_fn().isoformat()}; a drill is corrected "
                "to the day it was held, not a day still to come."
            )
        else:
            if site is not None:
                problem = self.lifecycle_error(site, drill_date, "drill")
                if problem:
                    errors.append(problem)
            earliest = conn.execute(
                "SELECT MIN(due_date) AS due FROM drill_findings WHERE drill_id=?",
                (d["id"],),
            ).fetchone()
            if (
                earliest is not None
                and earliest["due"]
                and drill_date > earliest["due"]
            ):
                errors.append(
                    f"drill_date {drill_date} is after the standing "
                    f"finding due {earliest['due']}; a finding from "
                    "this drill cannot be due before the drill was held."
                )
        # Absent cadence (an older form) keeps the recorded one; a
        # cadence sent blank or below 1 is refused by name, never
        # filled in, as on the create screen.
        cadence = f.get("cadence_days", str(d["cadence_days"])).strip()
        if not cadence.isdecimal() or interval_days_value(cadence) < 1:
            errors.append(
                f"cadence_days '{cadence}' is not a whole number of "
                "days of at least 1; enter the cadence your site "
                "uses — none is preselected. Nothing changed."
            )
        if kind not in DRILL_KINDS:
            errors.append(
                f"kind '{kind}' is not chosen; choose fire or "
                "emergency evacuation — the kind is never assumed. "
                "Nothing changed."
            )
        elif kind != str(d["kind"]):
            converted = conn.execute(
                "SELECT a.title AS title FROM drill_findings f "
                "JOIN actions a ON a.id=f.action_id "
                "WHERE f.drill_id=? ORDER BY f.id LIMIT 1",
                (d["id"],),
            ).fetchone()
            if converted is not None:
                errors.append(
                    "The kind cannot be corrected after a finding "
                    f"converted to corrective action '{converted['title']}', "
                    "whose text names the recorded kind; correct the "
                    "other values, or withdraw that action first. "
                    "Nothing changed."
                )
        if site is not None and int(site["id"]) != int(d["site_id"]):
            converted = conn.execute(
                "SELECT a.title AS title FROM drill_findings f "
                "JOIN actions a ON a.id=f.action_id "
                "WHERE f.drill_id=? ORDER BY f.id LIMIT 1",
                (d["id"],),
            ).fetchone()
            if converted is not None:
                errors.append(
                    "The site cannot be corrected after a finding "
                    f"converted to corrective action '{converted['title']}', "
                    "which stands at the recorded site; correct the "
                    "other values, or withdraw that action first. "
                    "Nothing changed."
                )
        if not conducted_by:
            errors.append("Conducted by is required; nothing changed.")
        if not scenario:
            errors.append("Scenario is required; nothing changed.")
        if not assembly_point:
            errors.append("Assembly point is required; nothing changed.")
        if not errors and (
            interval_days_value(values["evacuation_seconds"]) == d["evacuation_seconds"]
            and interval_days_value(values["expected_headcount"])
            == d["expected_headcount"]
            and interval_days_value(values["accounted_headcount"])
            == d["accounted_headcount"]
            and conducted_by == d["conducted_by"]
            and scenario == d["scenario"]
            and assembly_point == d["assembly_point"]
            and drill_date == d["drill_date"]
            and kind == d["kind"]
            and site is not None
            and int(site["id"]) == int(d["site_id"])
            and interval_days_value(cadence) == d["cadence_days"]
            and notes == str(d["notes"] or "")
        ):
            errors.append(
                f"Drill {d['drill_id']} already stands with these "
                "values; a correction that changes nothing is not "
                "recorded."
            )
        if not errors and not d["withdrawn"]:
            other = self._identical_live_drill(
                conn,
                exclude_pk=d["id"],
                drill_id=str(d["drill_id"]),
                site_id=site["id"] if site is not None else d["site_id"],
                drill_date=drill_date,
                kind=kind,
                conducted_by=conducted_by,
                scenario=scenario,
                assembly_point=assembly_point,
                evacuation_seconds=interval_days_value(values["evacuation_seconds"]),
                expected_headcount=interval_days_value(values["expected_headcount"]),
                accounted_headcount=interval_days_value(values["accounted_headcount"]),
                cadence_days=interval_days_value(cadence),
                notes=notes,
            )
            if other is not None:
                errors.append(self._identical_drill_error(other))
        if errors:
            return self._drill_refusal(d, errors)
        note = (
            f"Corrected {event_date} by {actor}: {reason} "
            f"(evacuation {d['evacuation_seconds']} to "
            f"{interval_days_value(values['evacuation_seconds'])} seconds, expected "
            f"{d['expected_headcount']} to "
            f"{interval_days_value(values['expected_headcount'])}, "
            f"accounted {d['accounted_headcount']} to "
            f"{interval_days_value(values['accounted_headcount'])}"
            + (
                f", conducted by {d['conducted_by']} to {conducted_by}"
                if conducted_by != str(d["conducted_by"])
                else ""
            )
            + (
                f", scenario {d['scenario']} to {scenario}"
                if scenario != str(d["scenario"])
                else ""
            )
            + (
                f", assembly point {d['assembly_point']} to {assembly_point}"
                if assembly_point != str(d["assembly_point"])
                else ""
            )
            + (
                f", drill date {d['drill_date']} to {drill_date}"
                if drill_date != str(d["drill_date"])
                else ""
            )
            + (f", kind {d['kind']} to {kind}" if kind != str(d["kind"]) else "")
            + (
                f", site {d['site_name']} to {site['name']}"
                if site is not None and int(site["id"]) != int(d["site_id"])
                else ""
            )
            + (
                f", cadence {d['cadence_days']} to {interval_days_value(cadence)} days"
                if interval_days_value(cadence) != int(d["cadence_days"])
                else ""
            )
            + (
                f", notes '{d['notes'] or ''}' to '{notes}'"
                if notes != str(d["notes"] or "")
                else ""
            )
            + ")."
        )
        conn.execute(
            "UPDATE emergency_drills SET evacuation_seconds=?, "
            "expected_headcount=?, accounted_headcount=?, "
            "conducted_by=?, scenario=?, assembly_point=?, "
            "drill_date=?, cadence_days=?, kind=?, site_id=?, "
            "notes=?, correction_note=? WHERE id=?",
            (
                interval_days_value(values["evacuation_seconds"]),
                interval_days_value(values["expected_headcount"]),
                interval_days_value(values["accounted_headcount"]),
                conducted_by,
                scenario,
                assembly_point,
                drill_date,
                interval_days_value(cadence),
                kind,
                site["id"] if site is not None else d["site_id"],
                notes,
                (d["correction_note"] + " " + note).strip(),
                d["id"],
            ),
        )
        return self.redirect(f"/drills/{d['id']}")
