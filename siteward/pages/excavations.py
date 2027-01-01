"""Excavation daily-inspection register.

29 CFR 1926.651(k)(1) requires daily inspections of
excavations, the adjacent areas, and protective systems by a
competent person, before work begins and as needed
throughout the shift, and after every rainstorm or other
hazard-increasing occurrence. 1926.651(k)(2): where the
competent person finds evidence of a possible cave-in,
protective-system failure, hazardous atmosphere or other
hazardous condition, exposed employees are removed until
precautions have been taken to ensure their safety — here a
hazard finding flags the excavation do-not-enter until a
later safe inspection. 1926.652(a)(1) requires each employee
in an excavation be protected from cave-ins by an adequate
protective system, except entirely in stable rock
(652(a)(1)(i)) or less than 5 feet deep where a competent
person finds no indication of a potential cave-in
(652(a)(1)(ii)); sloping/benching is 652(b), shoring/shielding
652(c). The manager enters the depth in feet and the
protective system in place; nothing is preselected and no
depth or system is invented
(https://www.ecfr.gov/current/title-29/section-1926.651,
https://www.ecfr.gov/current/title-29/section-1926.652).
"""

from typing import cast

from .app_helpers import withdraw_restore_form
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    site_id_error,
)
from .excavations_actions import (
    SYSTEMS,
    ExcavationsActionsMixin,
    depth_errors,
    duplicate_excavation_error,
    duplicate_live_excavation,
    excavation_flags,
    last_inspection,
    system_errors,
)
from .person_board_common import excavation_inspection_fields

SYSTEM_LABELS = {
    "sloping": "sloping",
    "benching": "benching",
    "shoring": "shoring",
    "shielding": "shielding (trench box)",
    "stable_rock": "entirely in stable rock — 1926.652(a)(1)(i)",
    "none_under_5ft": (
        "none — under 5 ft, competent person found no cave-in "
        "indication, 1926.652(a)(1)(ii)"
    ),
}


class ExcavationsMixin(ExcavationsActionsMixin):
    def _excavation(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT e.*, s.name AS site_name FROM excavations e "
                "JOIN sites s ON s.id=e.site_id WHERE e.id=?",
                (pk,),
            ).fetchone(),
        )

    def _excavation_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT e.*, s.name AS site_name FROM excavations e "
                "JOIN sites s ON s.id=e.site_id "
                "ORDER BY e.opened_date, e.id"
            ).fetchall(),
        )

    def _inspections_by_excavation(self, conn: Connection) -> dict[int, list[Row]]:
        grouped: dict[int, list[Row]] = {}
        for row in conn.execute(
            "SELECT * FROM excavation_inspections ORDER BY inspected_date, id"
        ):
            grouped.setdefault(int(row["excavation_pk"]), []).append(cast(Row, row))
        return grouped

    @staticmethod
    def _excavation_status(flags: dict[str, object]) -> str:
        if not flags["live"]:
            return "withdrawn"
        if flags["do_not_enter"]:
            return "do-not-enter"
        if flags["never"]:
            return "never inspected"
        if flags["not_today"]:
            return "not inspected today"
        return "inspected today"

    # -- list + create --------------------------------------------------
    def excavations(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._excavation_create(conn, f)
        today = self.today_fn().isoformat()
        rows = self._excavation_rows(conn)
        inspections = self._inspections_by_excavation(conn)
        flagged = [
            (
                excavation,
                excavation_flags(
                    excavation,
                    inspections.get(int(excavation["id"]), []),
                    today,
                ),
            )
            for excavation in rows
        ]
        live = [(e, fl) for e, fl in flagged if fl["live"]]
        not_today = [(e, fl) for e, fl in live if fl["not_today"]]
        do_not_enter = [(e, fl) for e, fl in live if fl["do_not_enter"]]
        never = [(e, fl) for e, fl in live if fl["never"]]

        def named(items: list[tuple[Row, dict[str, object]]], extra: str) -> str:
            out = ""
            for excavation, flags in items:
                last = cast(Row | None, flags["last"])
                detail = extra.format(
                    findings=esc(last["findings"]) if last is not None else "",
                    last_date=(
                        esc(last["inspected_date"]) if last is not None else "never"
                    ),
                )
                out += (
                    f"<li><a href='/excavations/{excavation['id']}'>"
                    f"{esc(excavation['excavation_id'])}</a> "
                    f"{esc(excavation['location'])} "
                    f"({esc(excavation['site_name'])}), "
                    f"{esc(excavation['depth_feet'])} ft, "
                    f"{esc(SYSTEM_LABELS[str(excavation['protective_system'])])}"
                    f" — {detail}</li>"
                )
            return out

        rows_html = ""
        for excavation, flags in flagged:
            status = self._excavation_status(flags)
            last = cast(Row | None, flags["last"])
            last_text = (
                f"{esc(last['inspected_date'])} by "
                f"{esc(last['competent_person'])} — "
                f"{esc(last['result'])}"
                if last is not None
                else "never inspected"
            )
            rows_html += (
                f"<tr><td><a href='/excavations/{excavation['id']}'>"
                f"{esc(excavation['excavation_id'])}</a></td>"
                f"<td>{esc(excavation['site_name'])}</td>"
                f"<td>{esc(excavation['location'])}</td>"
                f"<td>{esc(excavation['depth_feet'])} ft</td>"
                f"<td>{esc(SYSTEM_LABELS[str(excavation['protective_system'])])}"
                f" {esc(excavation['system_detail'])}</td>"
                f"<td>{last_text}</td><td>{status}</td></tr>"
            )
        system_options = "".join(
            f"<option value='{name}'>{esc(SYSTEM_LABELS[name])}</option>"
            for name in SYSTEMS
        )
        body = (
            "<h1>Excavations</h1>"
            "<p>Each excavation with the depth in feet and the "
            "protective system you enter; nothing is preselected. "
            "29 CFR 1926.651(k)(1) requires daily inspections by "
            "a competent person before work begins and as needed "
            "throughout the shift; a hazard finding flags the "
            "excavation do-not-enter until a later safe "
            "inspection (1926.651(k)(2)).</p>"
            f"<div class='card'>Live excavations: {len(live)} · "
            f"not inspected today: {len(not_today)} · "
            f"do-not-enter: {len(do_not_enter)} · "
            f"never inspected: {len(never)} (as of {today})</div>"
            + (
                "<h2>Do not enter</h2><ul>"
                + named(
                    do_not_enter,
                    "<b class='overdue'>hazard found {last_date}: {findings}</b>",
                )
                + "</ul>"
                if do_not_enter
                else ""
            )
            + (
                "<h2>Not inspected today</h2><ul>"
                + named(not_today, "last inspected {last_date}")
                + "</ul>"
                if not_today
                else ""
            )
            + (
                "<h2>Never inspected</h2><ul>"
                + named(never, "opened, no inspection recorded")
                + "</ul>"
                if never
                else ""
            )
            + "<p><a href='/excavations.csv'>Export CSV</a></p>"
            "<form method='post' class='card'>"
            "<h2>Register excavation</h2>"
            "<label>Excavation ID</label><input name='excavation_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Location</label><input name='location'>"
            "<label>Depth in feet — as measured</label>"
            "<input name='depth_feet'>"
            "<label>Protective system in place</label>"
            "<select name='protective_system'>"
            "<option value=''>— choose —</option>" + system_options + "</select>"
            "<label>System detail (as installed)</label>"
            "<input name='system_detail'>"
            "<label>Opened date (YYYY-MM-DD)</label>"
            "<input name='opened_date'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Register excavation</button></form>"
            "<table><tr><th>Excavation</th><th>Site</th>"
            "<th>Location</th><th>Depth</th>"
            "<th>Protective system</th><th>Last inspection</th>"
            "<th>Status</th></tr>" + rows_html + "</table>"
        )
        return self.html("Excavations", body)

    def _excavation_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "excavation_id",
            "site_id",
            "location",
            "depth_feet",
            "protective_system",
            "system_detail",
            "opened_date",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("excavation_id", "site_id", "location", "opened_date")
            if not values[k]
        ]
        errors += system_errors(values["protective_system"])
        errors += depth_errors(values["depth_feet"], values["protective_system"])
        if values["opened_date"] and not self.valid_date(values["opened_date"]):
            errors.append(
                f"opened_date '{values['opened_date']}' is not a valid YYYY-MM-DD date."
            )
        future = self.future_event_date_error(values["opened_date"], "opened_date")
        if future:
            # An excavation is opened on a day that happened:
            # dated after today (one day late is the usual typo)
            # it reads never inspected while the not-inspected-
            # today chase stays muted, and no inspection dated
            # today can be recorded against it.
            errors.append(future)
        if values["site_id"]:
            site_error = site_id_error(conn, values["site_id"])
            if site_error:
                errors.append(site_error)
            elif values["site_id"].isdigit() and self.valid_date(values["opened_date"]):
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (int(values["site_id"]),)
                ).fetchone()
                problem = self.lifecycle_error(
                    site, values["opened_date"], "excavation"
                )
                if problem:
                    errors.append(problem)
        duplicate = duplicate_id_error(
            conn,
            "excavations",
            "excavation_id",
            values["excavation_id"],
            "Excavation ID",
            "excavation",
        )
        if duplicate:
            errors.append(duplicate)
        if not errors:
            other = duplicate_live_excavation(
                conn,
                site_id=int(values["site_id"]),
                location=values["location"],
                depth_feet=values["depth_feet"],
                protective_system=values["protective_system"],
                system_detail=values["system_detail"],
                opened_date=values["opened_date"],
                notes=values["notes"],
            )
            if other is not None:
                errors.append(duplicate_excavation_error(other))
        if errors:
            return self.html(
                "Excavations",
                self.errors_block(errors)
                + "<p><a href='/excavations'>Excavations</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO excavations(excavation_id, site_id, "
            "location, depth_feet, protective_system, "
            "system_detail, opened_date, notes) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                values["excavation_id"],
                int(values["site_id"]),
                values["location"],
                values["depth_feet"],
                values["protective_system"],
                values["system_detail"],
                values["opened_date"],
                values["notes"],
            ),
        )
        return self.redirect(f"/excavations/{cur.lastrowid}")

    # -- detail + actions -----------------------------------------------
    def excavation_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        excavation = self._excavation(conn, pk)
        if excavation is None:
            return self.html("Excavation", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._excavation_action(conn, excavation, f)
        today = self.today_fn().isoformat()
        inspections = self._inspections_by_excavation(conn).get(
            int(excavation["id"]), []
        )
        flags = excavation_flags(excavation, inspections, today)
        status = self._excavation_status(flags)
        last = last_inspection(inspections)
        body = (
            f"<h1>{esc(excavation['excavation_id'])} — excavation</h1>"
            f"<p>Site: {esc(excavation['site_name'])} · "
            f"location: {esc(excavation['location'])}<br>"
            f"Depth: {esc(excavation['depth_feet'])} ft as entered · "
            f"protective system: "
            f"{esc(SYSTEM_LABELS[str(excavation['protective_system'])])} "
            f"{esc(excavation['system_detail'])}<br>"
            f"Opened: {esc(excavation['opened_date'])}<br>"
            f"Status: <b>{status}</b>"
            + (
                f" ({esc(excavation['withdraw_reason'])})"
                if status == "withdrawn"
                else ""
            )
            + (
                f" — hazard: {esc(last['findings'])}"
                if status == "do-not-enter" and last is not None
                else ""
            )
            + "</p>"
            f"<p>{esc(excavation['notes'])}</p>"
            + (
                f"<p>{esc(excavation['correction_note'])}</p>"
                if excavation["correction_note"]
                else ""
            )
            + "<p><a href='/excavations'>All excavations</a></p>"
            "<h2>Daily inspections</h2><ul>"
        )
        for inspection in inspections:
            state = "withdrawn" if inspection["withdrawn"] else "standing"
            body += (
                f"<li>{esc(inspection['inspected_date'])} by "
                f"{esc(inspection['competent_person'])} — "
                f"{esc(inspection['result'])}"
                + (
                    f" (findings: {esc(inspection['findings'])})"
                    if inspection["findings"]
                    else ""
                )
                + (
                    f" (precautions: {esc(inspection['precautions'])})"
                    if inspection["precautions"]
                    else ""
                )
                + f" [{state}]"
                + (
                    f" {esc(inspection['withdraw_reason'])}"
                    if inspection["withdraw_reason"]
                    else ""
                )
                + (
                    f" ({esc(inspection['correction_note'])})"
                    if inspection["correction_note"]
                    else ""
                )
                + "</li>"
            )
        body += "</ul>"
        if not excavation["withdrawn"]:
            system_options = "".join(
                f"<option value='{name}'"
                + (" selected" if name == excavation["protective_system"] else "")
                + f">{esc(SYSTEM_LABELS[name])}</option>"
                for name in SYSTEMS
            )
            body += (
                "<form method='post' class='card'>"
                "<h2>Record daily inspection</h2>"
                "<input type='hidden' name='form' value='inspect'>"
                + excavation_inspection_fields()
                + "<form method='post' class='card'>"
                "<h2>Correct excavation</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Location</label>"
                f"<input name='location' "
                f"value='{esc(excavation['location'])}'>"
                "<label>Depth in feet</label>"
                f"<input name='depth_feet' "
                f"value='{esc(excavation['depth_feet'])}'>"
                "<label>Protective system</label>"
                "<select name='protective_system'>" + system_options + "</select>"
                "<label>System detail</label>"
                f"<input name='system_detail' "
                f"value='{esc(excavation['system_detail'])}'>"
                "<label>Opened date (YYYY-MM-DD)</label>"
                f"<input name='opened_date' "
                f"value='{esc(excavation['opened_date'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                "<button>Correct</button></form>"
                + withdraw_restore_form("withdraw", "Withdraw excavation")
            )
        else:
            body += withdraw_restore_form("restore", "Restore excavation")
        for inspection in inspections:
            if not inspection["withdrawn"] and not excavation["withdrawn"]:
                body += (
                    "<form method='post' class='card'>"
                    "<h2>Correct competent person "
                    f"{esc(inspection['inspected_date'])}</h2>"
                    "<input type='hidden' name='form' "
                    "value='correct_inspection_competent'>"
                    "<input type='hidden' name='inspection_id' "
                    f"value='{inspection['id']}'>"
                    "<label>Competent person</label>"
                    "<input name='competent_person' "
                    f"value='{esc(inspection['competent_person'])}'>"
                    "<label>Reason</label><input name='reason'>"
                    "<button>Correct competent person</button></form>"
                )
            form = (
                "restore_inspection"
                if inspection["withdrawn"]
                else "withdraw_inspection"
            )
            label = "Restore" if inspection["withdrawn"] else "Withdraw"
            body += (
                "<form method='post' class='card'>"
                f"<h2>{label} inspection "
                f"{esc(inspection['inspected_date'])}</h2>"
                f"<input type='hidden' name='form' value='{form}'>"
                f"<input type='hidden' name='inspection_id' "
                f"value='{inspection['id']}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label>"
                "<input name='event_date'>"
                f"<button>{label} inspection</button></form>"
            )
        return self.html(f"{excavation['excavation_id']} — excavation", body)

    def _excavation_refusal(
        self, excavation: Row, errors: list[str], back: str = ""
    ) -> Response:
        href = back or f"/excavations/{excavation['id']}"
        label = "Back to excavation board" if back else "Back to excavation"
        return self.html(
            "Excavation",
            self.errors_block(errors) + f"<p><a href='{href}'>{label}</a></p>",
        )
