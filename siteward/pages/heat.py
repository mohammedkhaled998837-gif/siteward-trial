"""Heat WBGT readings and the manager's work/rest schedule.

OSHA's heat guidance (water, rest, shade) is guidance, not
a federal heat standard setting a WBGT limit or work/rest
minutes (https://www.osha.gov/heat-exposure/water-rest-shade):
rest breaks lengthen as heat stress rises, and NIOSH and
ACGIH recommend work/rest cycles as a function of workload
and WBGT. So the program holds no limit and no schedule.
The manager enters schedule bands from their own heat plan
— WBGT at-or-above, work minutes and rest minutes dividing
the hour, and the action — and each reading (WBGT plus the
clothing adjustment as entered) takes the highest entered
band for that site and unit at or below its effective WBGT.
A reading below the lowest entered band is named as such;
no schedule is invented for it.
"""

from decimal import Decimal
from typing import cast

from .common import Connection, Fields, Files, Response, Row, esc
from .heat_actions import HeatActionsMixin, heat_effective, heat_status


class HeatMixin(HeatActionsMixin):
    def _heat_readings(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT h.*, s.name AS site_name FROM heat_readings h "
                "LEFT JOIN sites s ON s.id=h.site_id "
                "ORDER BY h.measured_at, h.id"
            ).fetchall(),
        )

    def _heat_bands(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT b.*, s.name AS site_name FROM heat_bands b "
                "LEFT JOIN sites s ON s.id=b.site_id "
                "ORDER BY b.site_id, b.unit, CAST(b.wbgt_at_least AS REAL), b.id"
            ).fetchall(),
        )

    def _heat_band_for(self, conn: Connection, reading: Row) -> Row | None:
        effective = heat_effective(reading)
        best: Row | None = None
        for band in self._heat_bands(conn):
            if band["withdrawn"]:
                continue
            if band["site_id"] != reading["site_id"] or band["unit"] != reading["unit"]:
                continue
            threshold = Decimal(band["wbgt_at_least"])
            if threshold <= effective and (
                best is None or threshold > Decimal(best["wbgt_at_least"])
            ):
                best = band
        return best

    def _heat_refusal(self, errors: list[str]) -> Response:
        return self.html(
            "Heat readings",
            self.errors_block(errors) + "<p><a href='/heat'>Heat readings</a></p>",
        )

    def _heat_schedule_text(self, conn: Connection, reading: Row) -> str:
        band = self._heat_band_for(conn, reading)
        if band is None:
            return "below the lowest band entered — no schedule entered for it"
        return (
            f"band {esc(band['band_id'])}: {band['work_minutes']} work / "
            f"{band['rest_minutes']} rest — {esc(band['action'])}"
        )

    def heat(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            form = f.get("form", "")
            if form == "band":
                return self._heat_create_band(conn, f)
            if form == "reading":
                return self._heat_create_reading(conn, f)
            if form in ("band_withdraw", "band_restore"):
                return self._heat_band_action(conn, f, form)
            return self._heat_refusal([f"Unknown form '{esc(form)}'."])
        readings = self._heat_readings(conn)
        live = [r for r in readings if not r["withdrawn"]]
        in_band = [r for r in live if self._heat_band_for(conn, r) is not None]
        bands = self._heat_bands(conn)
        bands_html = ""
        for b in bands:
            state = "withdrawn" if b["withdrawn"] else "live"
            action_form = "band_restore" if b["withdrawn"] else "band_withdraw"
            bands_html += (
                f"<tr><td>{esc(b['band_id'])}</td>"
                f"<td>{esc(b['site_name'])}</td>"
                f"<td>WBGT {esc(b['unit'])} {esc(b['wbgt_at_least'])} or above</td>"
                f"<td>{b['work_minutes']} work / {b['rest_minutes']} rest</td>"
                f"<td>{esc(b['action'])}</td><td>{state}</td>"
                "<td><form method='post'>"
                f"<input type='hidden' name='form' value='{action_form}'>"
                f"<input type='hidden' name='band_pk' value='{b['id']}'>"
                "<input name='reason' placeholder='Reason'>"
                "<input name='actor' placeholder='Actor'>"
                "<input name='event_date' placeholder='YYYY-MM-DD'>"
                f"<button>{'Restore' if b['withdrawn'] else 'Withdraw'}</button>"
                "</form></td></tr>"
            )
        rows_html = ""
        for r in readings:
            rows_html += (
                f"<tr><td><a href='/heat/{r['id']}'>{esc(r['reading_id'])}</a></td>"
                f"<td>{esc(r['site_name'])}</td><td>{esc(r['area'])}</td>"
                f"<td>{esc(r['measured_at'])}</td>"
                f"<td>WBGT {esc(r['wbgt'])} {esc(r['unit'])} + adjustment "
                f"{esc(r['clothing_adjustment'])} = effective WBGT "
                f"{heat_effective(r)} {esc(r['unit'])}</td>"
                f"<td>{esc(r['workload'])}</td>"
                f"<td>{self._heat_schedule_text(conn, r)}</td>"
                f"<td>{heat_status(r)}</td></tr>"
            )
        body = (
            "<h1>Heat readings (WBGT)</h1>"
            "<p>OSHA's heat guidance is guidance, not a federal "
            "heat standard: no federal heat standard sets a WBGT "
            "limit or work/rest minutes here, so the schedule is "
            "yours — enter the bands from your heat plan and each "
            "reading takes the highest band at or below its "
            "effective WBGT (measured WBGT plus the clothing "
            "adjustment you enter). A reading below the lowest "
            "band entered is named, with no schedule invented "
            "for it.</p>"
            f"<div class='card'>Heat readings: {len(live)} · "
            f"in a band: {len(in_band)} · "
            f"below the lowest band entered: {len(live) - len(in_band)} · "
            f"schedule bands: {len([b for b in bands if not b['withdrawn']])}</div>"
            "<p><a href='/heat.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Add a schedule band</h2>"
            "<input type='hidden' name='form' value='band'>"
            "<label>Band ID</label><input name='band_id'>"
            "<label>Site</label><select name='site_id'>"
            "<option value=''>— choose —</option>"
            + self.site_options(conn)
            + "</select>"
            "<label>WBGT at or above</label><input name='wbgt_at_least'>"
            "<label>Unit (C or F)</label><input name='unit'>"
            "<label>Work minutes in the hour</label><input name='work_minutes'>"
            "<label>Rest minutes in the hour</label><input name='rest_minutes'>"
            "<label>Action (shade, water, stop work…)</label>"
            "<input name='action'>"
            "<button>Add band</button></form>"
            "<form method='post' class='card'><h2>Record a reading</h2>"
            "<input type='hidden' name='form' value='reading'>"
            "<label>Reading ID</label><input name='reading_id'>"
            "<label>Site</label><select name='site_id'>"
            "<option value=''>— choose —</option>"
            + self.site_options(conn)
            + "</select>"
            "<label>Area</label><input name='area'>"
            "<label>Measured at (YYYY-MM-DD HH:MM)</label>"
            "<input name='measured_at'>"
            "<label>WBGT as measured</label><input name='wbgt'>"
            "<label>Unit (C or F)</label><input name='unit'>"
            "<label>Workload as assessed</label><input name='workload'>"
            "<label>Clothing adjustment (enter 0 if none)</label>"
            "<input name='clothing_adjustment'>"
            "<label>Measured by</label><input name='measured_by'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record reading</button></form>"
            "<h2>Schedule bands as entered</h2>"
            "<table><tr><th>Band</th><th>Site</th><th>Threshold</th>"
            "<th>Work / rest</th><th>Action</th><th>Status</th><th></th></tr>"
            + bands_html
            + "</table>"
            "<h2>Readings</h2>"
            "<table><tr><th>Reading</th><th>Site</th><th>Area</th>"
            "<th>Measured</th><th>Effective WBGT</th><th>Workload</th>"
            "<th>Schedule</th><th>Status</th></tr>" + rows_html + "</table>"
        )
        return self.html("Heat readings", body)

    def heat_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        reading = cast(
            Row | None,
            conn.execute(
                "SELECT h.*, s.name AS site_name FROM heat_readings h "
                "LEFT JOIN sites s ON s.id=h.site_id WHERE h.id=?",
                (pk,),
            ).fetchone(),
        )
        if reading is None:
            return self.html("Heat reading", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._heat_reading_action(conn, reading, f)
        status = heat_status(reading)
        body = (
            f"<h1>{esc(reading['reading_id'])} — {esc(reading['area'])}</h1>"
            f"<p>Site: {esc(reading['site_name'])} · measured "
            f"{esc(reading['measured_at'])} by {esc(reading['measured_by'])}<br>"
            f"WBGT {esc(reading['wbgt'])} {esc(reading['unit'])} + "
            f"clothing adjustment {esc(reading['clothing_adjustment'])} = "
            f"<b>effective WBGT {heat_effective(reading)} "
            f"{esc(reading['unit'])}</b><br>"
            f"Workload: {esc(reading['workload'])}<br>"
            f"Schedule: <b>{self._heat_schedule_text(conn, reading)}</b><br>"
            f"Status <b>{status}</b>"
            + (f" ({esc(reading['withdraw_reason'])})" if status == "withdrawn" else "")
            + "</p>"
            f"<p>{esc(reading['notes'])}</p>"
            + (
                f"<p>{esc(reading['correction_note'])}</p>"
                if reading["correction_note"]
                else ""
            )
            + "<p><a href='/heat'>All heat readings</a></p>"
        )
        if status == "recorded":
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct WBGT / adjustment</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>WBGT as measured</label>"
                f"<input name='wbgt' value='{esc(reading['wbgt'])}'>"
                "<label>Clothing adjustment</label>"
                f"<input name='clothing_adjustment' "
                f"value='{esc(reading['clothing_adjustment'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                "<form method='post' class='card'><h2>Withdraw reading</h2>"
                "<input type='hidden' name='form' value='withdraw'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Withdraw</button></form>"
            )
        else:
            body += (
                "<form method='post' class='card'><h2>Restore reading</h2>"
                "<input type='hidden' name='form' value='restore'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Restore</button></form>"
            )
        return self.html(f"{reading['reading_id']} — heat reading", body)
