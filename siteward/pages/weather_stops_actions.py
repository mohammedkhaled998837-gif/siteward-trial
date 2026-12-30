"""Weather stop actions: correct, resume, withdraw/restore and
CSV export.  Split from weather_stops.py by job;
WeatherStopsMixin inherits this.
"""

import csv
import io

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell
from .weather_stops_common import duration_minutes, threshold_met


class WeatherStopsActionsMixin(PageMixin):
    # WeatherStopsMixin provides these; declared for the checker.
    def _weather_stop(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _weather_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    @staticmethod
    def _value_errors(values: dict[str, str]) -> list[str]:
        raise NotImplementedError

    def _weather_refusal(self, r: Row, errors: list[str]) -> Response:
        return self.html(
            "Weather stop",
            self.errors_block(errors)
            + f"<p><a href='/weather-stops/{r['id']}'>Back to stop</a></p>",
        )

    def _weather_action(self, conn: Connection, r: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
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
                errors.append(
                    f"event_date '{event_date}' is not a valid YYYY-MM-DD date."
                )
            if form == "withdraw" and r["withdrawn"]:
                errors.append(f"Stop {r['stop_id']} is already withdrawn.")
            if form == "restore" and not r["withdrawn"]:
                errors.append(f"Stop {r['stop_id']} is not withdrawn.")
            if errors:
                return self._weather_refusal(r, errors)
            conn.execute(
                "UPDATE weather_stops SET withdrawn=?, withdraw_reason=? WHERE id=?",
                (
                    1 if form == "withdraw" else 0,
                    f"{reason} — {actor}, {event_date}" if form == "withdraw" else "",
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
            if not resumed:
                errors.append("resumed_at is empty; enter when work resumed.")
            if not actor:
                errors.append("actor is empty; enter who resumed work.")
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
        if form == "correct":
            values = {
                "measured_value": f.get("measured_value", "").strip(),
                "threshold_value": f.get("threshold_value", "").strip(),
                "comparison": r["comparison"],
                "stopped_at": r["stopped_at"],
                "resumed_at": f.get("resumed_at", "").strip(),
                "workers_affected": str(r["workers_affected"]),
            }
            reason = f.get("reason", "").strip()
            actor = f.get("actor", "").strip()
            event_date = f.get("event_date", "").strip()
            errors = self._value_errors(values)
            errors += [
                f"{k} is empty; enter it — it is never filled in for you."
                for k, v in (
                    ("reason", reason),
                    ("actor", actor),
                    ("event_date", event_date),
                )
                if not v
            ]
            if event_date and not self.valid_date(event_date):
                errors.append(
                    f"event_date '{event_date}' is not a valid YYYY-MM-DD date."
                )
            if errors:
                return self._weather_refusal(r, errors)
            note = (
                f"Corrected {event_date} by {actor}: measured "
                f"{r['measured_value']} -> {values['measured_value']}, "
                f"threshold {r['threshold_value']} -> "
                f"{values['threshold_value']}, resumed "
                f"{r['resumed_at'] or 'not yet'} -> "
                f"{values['resumed_at'] or 'not yet'} ({reason}). "
                + (r["correction_note"] or "")
            )
            conn.execute(
                "UPDATE weather_stops SET measured_value=?, "
                "threshold_value=?, resumed_at=?, correction_note=? "
                "WHERE id=?",
                (
                    values["measured_value"],
                    values["threshold_value"],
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
                    )
                ]
            )
        return self.download("weather-stops.csv", out.getvalue())
