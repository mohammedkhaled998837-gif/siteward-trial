"""Weather stop actions: correct, resume, withdraw/restore and
CSV export.  Split from weather_stops.py by job;
WeatherStopsMixin inherits this.
"""

import csv
import io
from decimal import Decimal, InvalidOperation

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell
from .weather_stops_common import (
    duration_minutes,
    identical_live_weather_stop,
    threshold_met,
    when,
)


class WeatherStopsActionsMixin(PageMixin):
    # WeatherStopsMixin provides these; declared for the checker.
    def _weather_stop(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _weather_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _value_errors(self, values: dict[str, str]) -> list[str]:
        raise NotImplementedError

    def _resume_life_error(
        self, conn: Connection, site_id: object, resumed_at: str
    ) -> str:
        """Refusal when work resumes outside its site's life.

        The stop itself is guarded at create; the resume is a
        second happened moment at the same site, so resuming,
        correcting the resume, or restoring a stop whose resume
        falls after closure (or before opening) is refused
        naming the site and the opening or closure date.
        """
        if not resumed_at or when(resumed_at) is None:
            return ""
        site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        return self.lifecycle_error(site, resumed_at[:10], "weather resume")

    def _weather_refusal(self, r: Row, errors: list[str]) -> Response:
        return self.html(
            "Weather stop",
            self.errors_block(errors)
            + f"<p><a href='/weather-stops/{r['id']}'>Back to stop</a></p>",
        )

    def _weather_action(self, conn: Connection, r: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            reason, actor, event_date, errors = self._withdraw_fields(f)
            if form == "withdraw" and r["withdrawn"]:
                errors.append(f"Stop {r['stop_id']} is already withdrawn.")
            if form == "restore" and not r["withdrawn"]:
                errors.append(f"Stop {r['stop_id']} is not withdrawn.")
            if form == "restore" and r["withdrawn"]:
                twin = identical_live_weather_stop(
                    conn,
                    int(r["site_id"]),
                    str(r["stopped_at"]),
                    str(r["condition"]),
                    str(r["work_stopped"]),
                    exclude_id=int(r["id"]),
                )
                if twin is not None:
                    errors.append(
                        f"{r['condition']} stopping "
                        f"{r['work_stopped']} at {r['stopped_at']} "
                        f"is already recorded as {twin}; restoring "
                        f"{r['stop_id']} would record the same stop "
                        "twice, so nothing was saved."
                    )
            if form == "restore" and r["withdrawn"]:
                # Restoring brings the stop back live at its site,
                # so the same site-life rule as recording it
                # applies to when work stopped, not only to the
                # resume: a stop that began after the site closed
                # (withdrawn before closure, so closure was not
                # blocked, and never resumed) stays withdrawn.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (r["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, str(r["stopped_at"])[:10], "weather stop"
                )
                if problem:
                    errors.append(problem)
                problem = self._resume_life_error(
                    conn, r["site_id"], str(r["resumed_at"] or "")
                )
                if problem:
                    errors.append(problem)
            if errors:
                return self._weather_refusal(r, errors)
            # The event stays in the correction history: restoring
            # clears the standing withdraw reason, never the record
            # of why and by whom it was withdrawn and restored.
            verb = "Withdrawn" if form == "withdraw" else "Restored"
            note = f"{verb} {event_date} by {actor}: {reason}. " + (
                r["correction_note"] or ""
            )
            conn.execute(
                "UPDATE weather_stops SET withdrawn=?, withdraw_reason=?, "
                "correction_note=? WHERE id=?",
                (
                    1 if form == "withdraw" else 0,
                    f"{reason} — {actor}, {event_date}" if form == "withdraw" else "",
                    note,
                    r["id"],
                ),
            )
            return self.redirect(f"/weather-stops/{r['id']}")
        if r["withdrawn"]:
            return self._weather_refusal(
                r,
                [
                    (
                        f"Stop {r['stop_id']} is withdrawn "
                        f"({r['withdraw_reason']}); restore it first."
                    )
                ],
            )
        if form == "resume":
            resumed = f.get("resumed_at", "").strip()
            actor = f.get("actor", "").strip()
            values = {
                "measured_value": r["measured_value"],
                "threshold_value": r["threshold_value"],
                "comparison": r["comparison"],
                "stopped_at": r["stopped_at"],
                "resumed_at": resumed,
                "workers_affected": str(r["workers_affected"]),
            }
            errors = self._value_errors(values)
            if r["resumed_at"]:
                errors.append(
                    f"Stop {r['stop_id']} is already resumed at "
                    f"{r['resumed_at']}; use the correction form with a "
                    "reason to change that time."
                )
            if not resumed:
                errors.append("resumed_at is empty; enter when work resumed.")
            if not actor:
                errors.append("actor is empty; enter who resumed work.")
            problem = self._resume_life_error(conn, r["site_id"], resumed)
            if problem:
                errors.append(problem)
            if errors:
                return self._weather_refusal(r, errors)
            conn.execute(
                "UPDATE weather_stops SET resumed_at=?, correction_note=? WHERE id=?",
                (
                    resumed,
                    f"Resumed {resumed} by {actor}. " + (r["correction_note"] or ""),
                    r["id"],
                ),
            )
            return self.redirect(f"/weather-stops/{r['id']}")
        if form == "correct_decider":
            decided_by = f.get("decided_by", "").strip()
            # Same shared door as every other weather correction:
            # reason, actor and an event_date that has already
            # happened, never dated after today.
            reason, actor, event_date, errors = self._withdraw_fields(f)
            if not decided_by:
                errors.append(
                    "decided_by is empty; enter it — it is never filled in for you."
                )
            elif decided_by == r["decided_by"]:
                errors.append(
                    f"decided_by is already '{decided_by}'; enter the corrected name."
                )
            if errors:
                return self._weather_refusal(r, errors)
            note = (
                f"Decided by corrected {event_date} by {actor}: "
                f"{r['decided_by']} -> {decided_by} ({reason}). "
                + (r["correction_note"] or "")
            )
            conn.execute(
                "UPDATE weather_stops SET decided_by=?, correction_note=? WHERE id=?",
                (decided_by, note, r["id"]),
            )
            return self.redirect(f"/weather-stops/{r['id']}")
        if form == "correct":
            # stopped_at drives the duration, so a mistyped stop
            # moment is correctable here like the resume: an absent
            # field keeps the recorded moment, a blank one is
            # refused by name, never filled in.
            stopped_at = (
                f.get("stopped_at", "").strip()
                if "stopped_at" in f
                else str(r["stopped_at"])
            )
            values = {
                "measured_value": f.get("measured_value", "").strip(),
                "threshold_value": f.get("threshold_value", "").strip(),
                "comparison": r["comparison"],
                "stopped_at": stopped_at,
                "resumed_at": f.get("resumed_at", "").strip(),
                "workers_affected": str(r["workers_affected"]),
            }
            reason, actor, event_date, event_errors = self._withdraw_fields(f)
            errors = self._value_errors(values) + event_errors
            if not stopped_at:
                errors.append(
                    "stopped_at is empty; enter when work stopped — "
                    "it is never filled in for you."
                )
            if stopped_at and when(stopped_at) is not None:
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (r["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(site, stopped_at[:10], "weather stop")
                if problem:
                    errors.append(problem)
                twin = identical_live_weather_stop(
                    conn,
                    int(r["site_id"]),
                    stopped_at,
                    str(r["condition"]),
                    str(r["work_stopped"]),
                    exclude_id=int(r["id"]),
                )
                if twin is not None:
                    errors.append(
                        f"{r['condition']} stopping "
                        f"{r['work_stopped']} at {stopped_at} "
                        f"is already recorded as {twin}; correcting "
                        f"{r['stop_id']} into it would record the "
                        "same stop twice, so nothing was saved."
                    )
            problem = self._resume_life_error(conn, r["site_id"], values["resumed_at"])
            if problem:
                errors.append(problem)
            if not errors:
                try:
                    same = (
                        Decimal(values["measured_value"])
                        == Decimal(str(r["measured_value"]))
                        and Decimal(values["threshold_value"])
                        == Decimal(str(r["threshold_value"]))
                        and values["resumed_at"] == str(r["resumed_at"] or "")
                        and values["stopped_at"] == str(r["stopped_at"])
                    )
                except InvalidOperation:
                    same = False
                if same:
                    errors.append(
                        f"Stop {r['stop_id']} already stands with "
                        f"measured {values['measured_value']}, threshold "
                        f"{values['threshold_value']}, stopped "
                        f"{values['stopped_at']} and resumed "
                        f"{values['resumed_at'] or 'not yet'}; nothing "
                        "would change and nothing was stored."
                    )
            if errors:
                return self._weather_refusal(r, errors)
            note = (
                f"Corrected {event_date} by {actor}: measured "
                f"{r['measured_value']} -> {values['measured_value']}, "
                f"threshold {r['threshold_value']} -> "
                f"{values['threshold_value']}, stopped "
                f"{r['stopped_at']} -> {values['stopped_at']}, resumed "
                f"{r['resumed_at'] or 'not yet'} -> "
                f"{values['resumed_at'] or 'not yet'} ({reason}). "
                + (r["correction_note"] or "")
            )
            conn.execute(
                "UPDATE weather_stops SET measured_value=?, "
                "threshold_value=?, stopped_at=?, resumed_at=?, "
                "correction_note=? WHERE id=?",
                (
                    values["measured_value"],
                    values["threshold_value"],
                    values["stopped_at"],
                    values["resumed_at"],
                    note,
                    r["id"],
                ),
            )
            return self.redirect(f"/weather-stops/{r['id']}")
        return self._weather_refusal(r, [f"Unknown form '{form}'."])

    def weather_stops_csv(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "stop_id",
                "site",
                "condition",
                "measured_value",
                "unit",
                "threshold_value",
                "comparison",
                "threshold_basis",
                "threshold_met",
                "work_stopped",
                "stopped_at",
                "resumed_at",
                "duration_minutes",
                "workers_affected",
                "worker_minutes",
                "decided_by",
                "status",
                "notes",
                "correction_note",
            ]
        )
        for r in self._weather_rows(conn):
            mins = duration_minutes(r)
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["stop_id"],
                        r["site_name"],
                        r["condition"],
                        r["measured_value"],
                        r["unit"],
                        r["threshold_value"],
                        r["comparison"],
                        r["threshold_basis"],
                        "yes" if threshold_met(r) else "no",
                        r["work_stopped"],
                        r["stopped_at"],
                        r["resumed_at"],
                        "" if mins is None else mins,
                        r["workers_affected"],
                        "" if mins is None else mins * int(r["workers_affected"]),
                        r["decided_by"],
                        "withdrawn" if r["withdrawn"] else "live",
                        r["notes"],
                        r["correction_note"] or "",
                    )
                ]
            )
        return self.download("weather-stops.csv", out.getvalue())
