"""Fall protection board: today's state per work-at-height area.

29 CFR 1926.501 requires fall protection where employees work
at height and 1926.502 sets the criteria for the systems
(guardrail, safety net, personal fall arrest and the rest);
1926.503 covers training. No paragraph sets a check interval
for an area or names the system a given edge must use, so each
area records the protection system as the manager names it,
the competent person, and the check interval in days the
manager enters — nothing is preselected and no interval is
invented (https://www.ecfr.gov/current/title-29/section-1926.501).
The board groups every area into one state for today from its
latest standing readiness check: not ready first, then
overdue, check due today and never checked, then ready.
Recording a check here or on the area screen writes the same
check record through the same validation.
"""

from typing import cast

from ..importing_common import identity_key
from .boards_common import share as ready_percent
from .common import Connection, Fields, Files, Response, Row, esc, interval_days_value
from .fall_board_actions import CATEGORIES, FallBoardActionsMixin, board_state


class FallBoardMixin(FallBoardActionsMixin):
    def _fall_area(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT a.*, s.name AS site_name FROM fall_areas a "
                "JOIN sites s ON s.id=a.site_id WHERE a.id=?",
                (pk,),
            ).fetchone(),
        )

    def _fall_checks(self, conn: Connection, area_pk: int) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT * FROM fall_area_checks WHERE area_pk=? "
                "ORDER BY checked_date DESC, id DESC",
                (area_pk,),
            ).fetchall(),
        )

    def _fall_board_rows(
        self, conn: Connection
    ) -> list[tuple[Row, Row | None, str, str, int | None]]:
        today = self.today_fn()
        areas = conn.execute(
            "SELECT a.*, s.name AS site_name FROM fall_areas a "
            "JOIN sites s ON s.id=a.site_id ORDER BY a.area_id"
        ).fetchall()
        rows: list[tuple[Row, Row | None, str, str, int | None]] = []
        for area in areas:
            last = conn.execute(
                "SELECT * FROM fall_area_checks WHERE area_pk=? "
                "AND withdrawn=0 ORDER BY checked_date DESC, id DESC "
                "LIMIT 1",
                (area["id"],),
            ).fetchone()
            category, next_due, days = board_state(area, last, today)
            rows.append((area, last, category, next_due, days))
        rows.sort(
            key=lambda row: (
                CATEGORIES.index(row[2]),
                str(row[0]["area_id"]).lower(),
            )
        )
        return rows

    # -- board + create -----------------------------------------------------
    def fall_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._fall_area_create(conn, f)
        return self._fall_board_page(conn, [])

    def _fall_board_page(self, conn: Connection, errors: list[str]) -> Response:
        rows = self._fall_board_rows(conn)
        counts = {category: 0 for category in CATEGORIES}
        for _area, _last, category, _due, _days in rows:
            counts[category] += 1
        live = sum(
            counts[c]
            for c in (
                "not ready",
                "overdue",
                "check due today",
                "never checked",
                "ready",
            )
        )
        summary = (
            f"<div class='card'><b>Live fall-protection areas: "
            f"{live}</b> · ready: {counts['ready']} · check due "
            f"today: {counts['check due today']} · overdue: "
            f"{counts['overdue']} · never checked: "
            f"{counts['never checked']} · not ready: "
            f"{counts['not ready']} · not yet opened: "
            f"{counts['not yet opened']} · withdrawn: "
            f"{counts['withdrawn']} · ready share: "
            f"{ready_percent(counts['ready'], live)}</div>"
        )
        rows_html = ""
        for area, last, category, next_due, days in rows:
            detail = ""
            if category == "not ready" and last is not None:
                detail = f"{esc(last['findings'])} ({days} days)"
            elif category == "overdue":
                detail = f"{days} days past due"
            elif category == "never checked":
                detail = f"waited {days} days"
            elif category == "ready":
                detail = f"{days} days left"
            elif category == "not yet opened":
                detail = f"opens in {days} days"
            rows_html += (
                f"<tr><td><a href='/fall-board/{area['id']}'>"
                f"{esc(area['area_id'])}</a></td>"
                f"<td>{esc(area['site_name'])}</td>"
                f"<td>{esc(area['location'])}</td>"
                f"<td>{esc(area['protection_system'])}</td>"
                f"<td>{esc(area['competent_person'])}</td>"
                f"<td>{esc(category)}</td>"
                f"<td>{esc(last['checked_date']) if last else '—'}</td>"
                f"<td>{esc(next_due) if next_due else '—'}</td>"
                f"<td>{detail}</td></tr>"
            )
        body = (
            "<h1>Fall protection board</h1>"
            "<p>Every work-at-height area in one state for today: "
            "not ready first, then overdue, check due today and "
            "never checked, then ready. 29 CFR 1926.501 requires "
            "fall protection and 1926.502 sets the system "
            "criteria; no paragraph sets a check interval for an "
            "area, so the system wording and the interval are "
            "yours to enter — nothing is preselected.</p>"
            + (self.errors_block(errors) if errors else "")
            + summary
            + "<p><a href='/fall-board.csv'>Export CSV</a></p>"
            "<table><tr><th>Area</th><th>Site</th><th>Location</th>"
            "<th>Protection system</th><th>Competent person</th>"
            "<th>Status</th><th>Last check</th><th>Next due</th>"
            "<th>Detail</th></tr>" + rows_html + "</table>"
            "<form method='post' class='card'>"
            "<h2>New fall-protection area</h2>"
            "<label>Area ID</label><input name='area_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Location</label><input name='location'>"
            "<label>Protection system (as you name it: guardrail, "
            "safety net, personal fall arrest, …)</label>"
            "<input name='protection_system'>"
            "<label>Competent person</label>"
            "<input name='competent_person'>"
            "<label>Check interval in days (your company rule)</label>"
            "<input name='check_interval_days'>"
            "<label>Opened date</label><input name='opened_date' "
            "placeholder='YYYY-MM-DD'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Add area</button></form>"
        )
        return self.html("Fall protection board", body)

    def _fall_area_create(self, conn: Connection, f: Fields) -> Response:
        area_id = f.get("area_id", "").strip()
        site_id = f.get("site_id", "").strip()
        values = self._fall_area_values(f)
        errors = []
        if not area_id:
            errors.append("area_id is empty; enter it — it is never filled in for you.")
        else:
            # Compare by identity, not lower() alone, so a respelled
            # area ID is the same area, never a second record
            # splitting its check history.
            standing = next(
                (
                    str(row["area_id"])
                    for row in conn.execute(
                        "SELECT area_id FROM fall_areas ORDER BY id"
                    )
                    if identity_key(str(row["area_id"])) == identity_key(area_id)
                ),
                None,
            )
            if standing is not None:
                errors.append(
                    f"area ID {standing} is already on the board; record "
                    "its check instead — nothing was stored."
                )
        site = None
        if site_id.isdigit():
            site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            errors.append("site_id is not chosen; choose the site.")
        errors += self._fall_area_value_errors(values)
        if site is not None and self.valid_date(values["opened_date"]):
            problem = self.lifecycle_error(
                site, values["opened_date"], "fall-protection area"
            )
            if problem:
                errors.append(problem)
        if site is not None and values["location"]:
            errors += self._fall_duplicate_location_errors(
                conn, site["id"], values["location"]
            )
        if errors:
            return self.html(
                "Fall protection board",
                self.errors_block(errors)
                + "<p><a href='/fall-board'>Fall protection board</a></p>",
                "400 Bad Request",
            )
        assert site is not None
        cur = conn.execute(
            "INSERT INTO fall_areas(area_id, site_id, location, "
            "protection_system, competent_person, "
            "check_interval_days, opened_date, notes) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                area_id,
                site["id"],
                values["location"],
                values["protection_system"],
                values["competent_person"],
                interval_days_value(values["check_interval_days"]),
                values["opened_date"],
                values["notes"],
            ),
        )
        conn.commit()
        return self.redirect(f"/fall-board/{cur.lastrowid}")

    # -- area detail ----------------------------------------------------------
    def fall_board_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        area = self._fall_area(conn, pk)
        if area is None:
            return self.html(
                "Fall protection area", "<h1>Not found</h1>", "404 Not Found"
            )
        if method == "POST":
            return self._fall_area_action(conn, area, f)
        today = self.today_fn()
        checks = self._fall_checks(conn, int(area["id"]))
        standing = [c for c in checks if not c["withdrawn"]]
        last = standing[0] if standing else None
        category, next_due, _days = board_state(area, last, today)
        body = (
            f"<h1>{esc(area['area_id'])} — fall-protection area</h1>"
            "<p><a href='/fall-board'>Fall protection board</a></p>"
            f"<p>Site: {esc(area['site_name'])} · location: "
            f"{esc(area['location'])}<br>Protection system: "
            f"{esc(area['protection_system'])}<br>Competent "
            f"person: {esc(area['competent_person'])} · check "
            f"interval: {area['check_interval_days']} days · "
            f"opened: {esc(area['opened_date'])}<br>Status: "
            f"{esc(category)}"
            + (f" · next due: {esc(next_due)}" if next_due else "")
            + "</p>"
        )
        if area["notes"]:
            body += f"<p>Notes: {esc(area['notes'])}</p>"
        if area["correction_note"]:
            body += f"<p>History: {esc(area['correction_note'])}</p>"
        if area["withdrawn"]:
            body += (
                f"<p>Withdrawn: {esc(area['withdraw_reason'])}</p>"
                + self._fall_reason_form("restore", "Restore area")
            )
        else:
            body += self._fall_check_form(area)
            body += self._fall_correct_form(area)
            body += self._fall_reason_form("withdraw", "Withdraw area")
        body += "<h2>Readiness checks</h2>"
        for check in checks:
            state = "withdrawn" if check["withdrawn"] else str(check["result"])
            body += (
                f"<div class='card'><b>{esc(check['check_id'])}</b> · "
                f"{esc(check['checked_date'])} · by "
                f"{esc(check['checked_by'])} · {esc(state)}"
                + (
                    f"<br>Findings: {esc(check['findings'])}"
                    if check["findings"]
                    else ""
                )
                + (
                    f"<br>History: {esc(check['correction_note'])}"
                    if check["correction_note"]
                    else ""
                )
                + "</div>"
            )
            if not area["withdrawn"]:
                if check["withdrawn"]:
                    body += self._fall_check_reason_form(
                        check, "check_restore", "Restore check"
                    )
                else:
                    body += self._fall_check_correct_form(check)
                    body += self._fall_check_reason_form(
                        check, "check_withdraw", "Withdraw check"
                    )
        return self.html(f"{area['area_id']} — fall-protection area", body)

    @staticmethod
    def _fall_check_form(area: Row) -> str:
        return (
            f"<form method='post' action='/fall-board/{area['id']}/check' "
            "class='card'><h2>Record readiness check</h2>"
            "<label>Check ID</label><input name='check_id'>"
            "<label>Checked date</label><input name='checked_date' "
            "placeholder='YYYY-MM-DD'>"
            "<label>Checked by</label><input name='checked_by'>"
            "<label>Result</label><select name='result'>"
            "<option value=''>— choose —</option>"
            "<option value='ready'>ready</option>"
            "<option value='not_ready'>not ready</option></select>"
            "<label>Findings (required if not ready)</label>"
            "<input name='findings'>"
            "<button>Record check</button></form>"
        )

    @staticmethod
    def _fall_reason_inputs() -> str:
        return (
            "<label>Reason</label><input name='reason'>"
            "<label>By whom</label><input name='actor'>"
            "<label>Date</label><input name='event_date' "
            "placeholder='YYYY-MM-DD'>"
        )

    def _fall_reason_form(self, form: str, title: str) -> str:
        return (
            "<form method='post' class='card'>"
            f"<h2>{title}</h2><input type='hidden' name='form' "
            f"value='{form}'>"
            + self._fall_reason_inputs()
            + f"<button>{title}</button></form>"
        )

    def _fall_check_reason_form(self, check: Row, form: str, title: str) -> str:
        return (
            "<form method='post' class='card'>"
            f"<h2>{title} {esc(check['check_id'])}</h2>"
            f"<input type='hidden' name='form' value='{form}'>"
            f"<input type='hidden' name='check_pk' value='{check['id']}'>"
            + self._fall_reason_inputs()
            + f"<button>{title}</button></form>"
        )

    def _fall_correct_form(self, area: Row) -> str:
        inputs = "".join(
            f"<label>{key}</label><input name='{key}' value='{esc(area[key])}'>"
            for key in (
                "location",
                "protection_system",
                "competent_person",
                "check_interval_days",
                "opened_date",
                "notes",
            )
        )
        return (
            "<form method='post' class='card'><h2>Correct area</h2>"
            "<input type='hidden' name='form' value='correct'>"
            + inputs
            + self._fall_reason_inputs()
            + "<button>Correct area</button></form>"
        )

    def _fall_check_correct_form(self, check: Row) -> str:
        result_options = "".join(
            f"<option value='{v}'"
            + (" selected" if v == check["result"] else "")
            + f">{v}</option>"
            for v in ("ready", "not_ready")
        )
        return (
            "<form method='post' class='card'>"
            f"<h2>Correct check {esc(check['check_id'])}</h2>"
            "<input type='hidden' name='form' value='check_correct'>"
            f"<input type='hidden' name='check_pk' value='{check['id']}'>"
            "<label>checked_date</label>"
            f"<input name='checked_date' value='{esc(check['checked_date'])}'>"
            "<label>checked_by</label>"
            f"<input name='checked_by' value='{esc(check['checked_by'])}'>"
            "<label>result</label><select name='result'>"
            "<option value=''>— choose —</option>" + result_options + "</select>"
            "<label>findings</label>"
            f"<input name='findings' value='{esc(check['findings'])}'>"
            + self._fall_reason_inputs()
            + "<button>Correct check</button></form>"
        )
