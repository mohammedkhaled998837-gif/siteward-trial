"""Weather stoppage log: work stopped for weather, measured value
against a threshold the manager enters.

No federal paragraph sets one weather threshold for all
construction work (wind, lightning, rain and snow limits live in
site plans, crane charts and equipment manuals), so none is
invented here: the manager enters the threshold, its unit and
basis from the site plan, and chooses the comparison direction
explicitly — stop at or above, or at or below, the threshold.
OSHA weather-emergency guidance is at
https://www.osha.gov/emergency-preparedness/weather .
Threshold met/not, duration minutes and worker-minutes are
computed here from the entered values, never typed.  A stop
below its threshold is named as such, not hidden: precautionary
stops stay visible with their reason in the notes.
"""

from typing import cast

from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    recorded_site,
    written_whole_value,
)
from .weather_stops_actions import WeatherStopsActionsMixin
from .weather_stops_common import (
    COMPARISONS,
    NUMBER,
    duration_minutes,
    identical_live_weather_stop,
    threshold_met,
    when,
)

_COMPARISONS = COMPARISONS
_NUMBER = NUMBER
_when = when


class WeatherStopsMixin(WeatherStopsActionsMixin):
    def _weather_stop(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT w.*, s.name AS site_name FROM weather_stops w "
                "JOIN sites s ON s.id=w.site_id WHERE w.id=?",
                (pk,),
            ).fetchone(),
        )

    def _weather_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT w.*, s.name AS site_name FROM weather_stops w "
                "JOIN sites s ON s.id=w.site_id "
                "ORDER BY w.stopped_at DESC, w.id DESC"
            ).fetchall(),
        )

    def _value_errors(self, values: dict[str, str]) -> list[str]:
        errors = []
        for key in ("measured_value", "threshold_value"):
            if not _NUMBER.match(values[key]):
                errors.append(
                    f"{key} '{values[key]}' is not a plain number; "
                    "enter it as measured — it is never filled in "
                    "for you and no threshold is preselected."
                )
        if values["comparison"] not in _COMPARISONS:
            errors.append(
                f"comparison '{values['comparison']}' is not chosen; "
                "choose at_or_above or at_or_below — the direction "
                "is never assumed."
            )
        stopped = _when(values["stopped_at"]) if values["stopped_at"] else None
        if values["stopped_at"] and stopped is None:
            errors.append(
                f"stopped_at '{values['stopped_at']}' is not a valid "
                "YYYY-MM-DD HH:MM time."
            )
        resumed = _when(values["resumed_at"]) if values["resumed_at"] else None
        if values["resumed_at"] and resumed is None:
            errors.append(
                f"resumed_at '{values['resumed_at']}' is not a valid "
                "YYYY-MM-DD HH:MM time."
            )
        if stopped is not None and resumed is not None and resumed <= stopped:
            errors.append(
                f"resumed_at '{values['resumed_at']}' is not after "
                f"stopped_at '{values['stopped_at']}'; work cannot "
                "resume before it stopped."
            )
        today = self.today_fn()
        for key, moment in (("stopped_at", stopped), ("resumed_at", resumed)):
            if moment is not None and moment.date() > today:
                errors.append(
                    f"{key} {values[key]} is after today "
                    f"{today.isoformat()}; a weather stop or resume "
                    "is recorded when it happened, not before."
                )
        workers = values["workers_affected"]
        # Decimal digits in any script count and leading zeros
        # in any script are padding, not size; a superscript is
        # a digit but not decimal, and int() cannot read it.
        if not workers.isdecimal() or written_whole_value(workers) > 999_999_999:
            errors.append(
                f"workers_affected '{workers}' is not a whole "
                "number; enter how many workers the stop affected."
            )
        return errors

    def weather_stops(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._weather_create(conn, f)
        rows = self._weather_rows(conn)
        live = [r for r in rows if not r["withdrawn"]]
        met = sum(1 for r in live if threshold_met(r))
        still = sum(1 for r in live if not r["resumed_at"])
        minutes = sum(duration_minutes(r) or 0 for r in live)
        worker_minutes = sum(
            (duration_minutes(r) or 0) * int(r["workers_affected"]) for r in live
        )
        rows_html = ""
        for r in rows:
            mins = duration_minutes(r)
            status = (
                "withdrawn"
                if r["withdrawn"]
                else ("still stopped" if not r["resumed_at"] else "resumed")
            )
            verdict = "threshold met" if threshold_met(r) else "threshold not met"
            duration = f"{mins} minutes" if mins is not None else "still stopped"
            resumed = esc(r["resumed_at"] or "—")
            rows_html += (
                f"<tr><td><a href='/weather-stops/{r['id']}'>"
                f"{esc(r['stop_id'])}</a></td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['condition'])}</td>"
                f"<td>{esc(r['measured_value'])} {esc(r['unit'])} "
                f"vs {esc(r['comparison'])} "
                f"{esc(r['threshold_value'])} {esc(r['unit'])} — "
                f"{verdict}</td>"
                f"<td>{esc(r['work_stopped'])}</td>"
                f"<td>{esc(r['stopped_at'])} → {resumed}</td>"
                f"<td>{duration}</td>"
            )
            rows_html += (
                f"<td>{r['workers_affected']}</td><td>{status}</td>"
                f"<td>{esc(r['correction_note'] or '')}</td></tr>"
            )
        body = (
            "<h1>Weather stoppages</h1>"
            "<p>Work stopped for weather, the value as measured, "
            "and the threshold from your site plan that you enter "
            "with its basis — no threshold is preselected, and a "
            "stop that did not reach its threshold is named.</p>"
            f"<div class='card'>Live weather stops: {len(live)}"
            f" · threshold met: {met} · threshold not met: "
            f"{len(live) - met} · still stopped: {still} · "
            f"stopped minutes: {minutes} · worker-minutes: "
            f"{worker_minutes}</div>"
            "<p><a href='/weather-stops.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>New weather stop</h2>"
            "<label>Stop ID</label><input name='stop_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Condition, as written</label><input name='condition'>"
            "<label>Measured value, as measured</label>"
            "<input name='measured_value'>"
            "<label>Unit</label><input name='unit'>"
            "<label>Threshold value — you enter it</label>"
            "<input name='threshold_value'>"
            "<label>Comparison</label><select name='comparison'>"
            "<option value=''>— choose —</option>"
            "<option value='at_or_above'>stop at or above threshold</option>"
            "<option value='at_or_below'>stop at or below threshold</option>"
            "</select>"
            "<label>Threshold basis (site plan section)</label>"
            "<input name='threshold_basis'>"
            "<label>Work stopped</label><input name='work_stopped'>"
            "<label>Stopped at (YYYY-MM-DD HH:MM)</label>"
            "<input name='stopped_at'>"
            "<label>Resumed at (blank if still stopped)</label>"
            "<input name='resumed_at'>"
            "<label>Workers affected</label>"
            "<input name='workers_affected'>"
            "<label>Decided by</label><input name='decided_by'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record weather stop</button></form>"
            "<table><tr><th>Stop</th><th>Site</th><th>Condition</th>"
            "<th>Measured vs threshold</th><th>Work stopped</th>"
            "<th>Stopped → resumed</th><th>Duration</th>"
            "<th>Workers</th><th>Status</th><th>Correction</th></tr>"
            + rows_html
            + "</table>"
        )
        return self.html("Weather stoppages", body)

    def _weather_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "stop_id",
            "site_id",
            "condition",
            "measured_value",
            "unit",
            "threshold_value",
            "comparison",
            "threshold_basis",
            "work_stopped",
            "stopped_at",
            "resumed_at",
            "workers_affected",
            "decided_by",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "stop_id",
                "site_id",
                "condition",
                "unit",
                "threshold_basis",
                "work_stopped",
                "stopped_at",
                "decided_by",
            )
            if not values[k]
        ]
        errors += self._value_errors(values)
        site: Row | None = None
        if values["site_id"]:
            site, site_problem = recorded_site(conn, values["site_id"])
            if site_problem:
                errors.append(site_problem)
        if site is not None and _when(values["stopped_at"]) is not None:
            problem = self.lifecycle_error(
                site, values["stopped_at"][:10], "weather stop"
            )
            if problem:
                errors.append(problem)
        if site is not None and _when(values["resumed_at"]) is not None:
            problem = self.lifecycle_error(
                site, values["resumed_at"][:10], "weather resume"
            )
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn, "weather_stops", "stop_id", values["stop_id"], "Stop ID", "stop"
        )
        if duplicate:
            errors.append(duplicate)
        if site is not None and values["stopped_at"]:
            twin = identical_live_weather_stop(
                conn,
                int(site["id"]),
                values["stopped_at"],
                values["condition"],
                values["work_stopped"],
            )
            if twin is not None:
                errors.append(
                    f"{values['condition']} stopping "
                    f"{values['work_stopped']} at "
                    f"{values['stopped_at']} is already recorded "
                    f"as {twin}; the same stop is "
                    "not recorded twice, so nothing was saved."
                )
        if errors or site is None:
            return self.html(
                "Weather stoppages",
                self.errors_block(errors)
                + "<p><a href='/weather-stops'>Weather stoppages</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO weather_stops(stop_id, site_id, condition, "
            "measured_value, unit, threshold_value, comparison, "
            "threshold_basis, work_stopped, stopped_at, resumed_at, "
            "workers_affected, decided_by, notes) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                values["stop_id"],
                site["id"],
                values["condition"],
                values["measured_value"],
                values["unit"],
                values["threshold_value"],
                values["comparison"],
                values["threshold_basis"],
                values["work_stopped"],
                values["stopped_at"],
                values["resumed_at"],
                written_whole_value(values["workers_affected"]),
                values["decided_by"],
                values["notes"],
            ),
        )
        return self.redirect(f"/weather-stops/{cur.lastrowid}")

    def weather_stop_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        r = self._weather_stop(conn, pk)
        if r is None:
            return self.html("Weather stop", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._weather_action(conn, r, f)
        mins = duration_minutes(r)
        body = (
            f"<h1>{esc(r['stop_id'])} — {esc(r['condition'])}</h1>"
            f"<p>Site: {esc(r['site_name'])} · Measured "
            f"{esc(r['measured_value'])} {esc(r['unit'])} vs "
            f"{esc(r['comparison'])} {esc(r['threshold_value'])} "
            f"{esc(r['unit'])} ({esc(r['threshold_basis'])}) — "
            f"<b>{'threshold met' if threshold_met(r) else 'threshold not met'}</b><br>"
            f"Work stopped: {esc(r['work_stopped'])}<br>"
            f"Stopped {esc(r['stopped_at'])} · resumed "
            f"{esc(r['resumed_at'] or 'not yet')} · "
            + (f"{mins} minutes" if mins is not None else "still stopped")
            + f" · workers affected {r['workers_affected']}<br>"
            f"Decided by {esc(r['decided_by'])} · Status: "
            f"<b>{'withdrawn' if r['withdrawn'] else 'live'}</b>"
            + (f" ({esc(r['withdraw_reason'])})" if r["withdrawn"] else "")
            + "</p>"
            f"<p>{esc(r['notes'])}</p>"
            + (f"<p>{esc(r['correction_note'])}</p>" if r["correction_note"] else "")
            + "<p><a href='/weather-stops'>All weather stops</a></p>"
        )
        if not r["withdrawn"]:
            if not r["resumed_at"]:
                body += (
                    "<form method='post' class='card'><h2>Resume work</h2>"
                    "<input type='hidden' name='form' value='resume'>"
                    "<label>Resumed at (YYYY-MM-DD HH:MM)</label>"
                    "<input name='resumed_at'>"
                    "<label>Resumed by</label><input name='actor'>"
                    "<button>Resume</button></form>"
                )
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct measured/threshold/stopped/resumed</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Measured value</label>"
                f"<input name='measured_value' value='{esc(r['measured_value'])}'>"
                "<label>Threshold value</label>"
                f"<input name='threshold_value' value='{esc(r['threshold_value'])}'>"
                "<label>Stopped at (YYYY-MM-DD HH:MM)</label>"
                f"<input name='stopped_at' value='{esc(r['stopped_at'])}'>"
                "<label>Resumed at</label>"
                f"<input name='resumed_at' value='{esc(r['resumed_at'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct decided by</h2>"
                "<input type='hidden' name='form' value='correct_decider'>"
                "<label>Decided by</label>"
                f"<input name='decided_by' value='{esc(r['decided_by'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct decided by</button></form>"
                "<form method='post' class='card'><h2>Withdraw stop</h2>"
                "<input type='hidden' name='form' value='withdraw'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Withdraw</button></form>"
            )
        else:
            body += (
                "<form method='post' class='card'><h2>Restore stop</h2>"
                "<input type='hidden' name='form' value='restore'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Restore</button></form>"
            )
        return self.html(f"{r['stop_id']} — weather stop", body)
