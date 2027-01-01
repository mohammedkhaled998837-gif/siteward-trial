"""Visitor induction acknowledgement: one record per visitor.

29 CFR 1926.21(b)(2) requires the employer to instruct each
employee in the recognition and avoidance of unsafe conditions
and in the regulations applicable to the work environment
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21).
No federal rule sets a visitor induction form, an escort rule or
a validity period, so the topics covered, whether the visitor is
escorted and how many days the induction stays valid are entered
by the manager for each visitor — nothing is assumed or
preselected, and a visitor who has not acknowledged is named as
pending, never counted as acknowledged.
"""

from typing import cast

from .boards_common import share as ack_percent
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    interval_days_value,
)
from .visitor_induction_actions import (
    VisitorInductionActionsMixin,
    record_status,
    valid_through,
)


class VisitorInductionMixin(VisitorInductionActionsMixin):
    def _induction(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT v.*, s.name AS site_name "
                "FROM visitor_inductions v "
                "JOIN sites s ON s.id=v.site_id WHERE v.id=?",
                (pk,),
            ).fetchone(),
        )

    def _induction_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT v.*, s.name AS site_name "
                "FROM visitor_inductions v "
                "JOIN sites s ON s.id=v.site_id ORDER BY v.id DESC"
            ).fetchall(),
        )

    # -- list + create ----------------------------------------------------
    def visitor_inductions(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._induction_create(conn, f)
        return self._induction_page(conn, [])

    def _induction_page(self, conn: Connection, errors: list[str]) -> Response:
        today = self.today_fn()
        rows = self._induction_rows(conn)
        live = [r for r in rows if not r["withdrawn"]]
        acked = [r for r in live if r["acknowledgement"] == "acknowledged"]
        pending = [r for r in live if r["acknowledgement"] != "acknowledged"]
        expired = [r for r in acked if record_status(r, today).startswith("expired")]
        summary = (
            f"<div class='card'><b>Live visitor inductions: "
            f"{len(live)}</b> · acknowledged: {len(acked)} · "
            f"pending acknowledgement: {len(pending)} · "
            f"expired: {len(expired)} · acknowledged "
            f"{ack_percent(len(acked), len(live))}</div>"
        )
        rows_html = ""
        for r in rows:
            rows_html += (
                f"<tr><td><a href='/visitor-inductions/{r['id']}'>"
                f"{esc(r['induction_id'])}</a></td>"
                f"<td>{esc(r['visitor_name'])}</td>"
                f"<td>{esc(r['organisation'])}</td>"
                f"<td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['induction_date'])}</td>"
                f"<td>{esc(r['escort'])}</td>"
                f"<td>{esc(r['acknowledgement'])}</td>"
                f"<td>{valid_through(r)}</td>"
                f"<td>{record_status(r, today)}</td></tr>"
            )
        body = (
            "<h1>Visitor inductions</h1>"
            "<p>One induction record per visitor: the topics "
            "covered, whether they are escorted, and whether they "
            "have acknowledged it. Anyone not yet acknowledged is "
            "named as pending, and an acknowledged induction past "
            "the validity entered for it is named as expired.</p>"
            + (self.errors_block(errors) if errors else "")
            + summary
            + "<p><a href='/visitor-inductions.csv'>Export CSV</a></p>"
            "<table><tr><th>ID</th><th>Visitor</th>"
            "<th>Organisation</th><th>Site</th><th>Induction</th>"
            "<th>Escort</th><th>Acknowledgement</th>"
            "<th>Valid through</th><th>Status</th></tr>" + rows_html + "</table>"
            "<form method='post' class='card'>"
            "<h2>New visitor induction</h2>"
            "<label>Induction ID</label><input name='induction_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Visitor name</label><input name='visitor_name'>"
            "<label>Organisation</label><input name='organisation'>"
            "<label>Host</label><input name='host_name'>"
            "<label>Inductor</label><input name='inductor'>"
            "<label>Induction date</label><input name='induction_date' "
            "placeholder='YYYY-MM-DD'>"
            "<label>Topics covered</label><input name='topics'>"
            "<label>Escort</label><select name='escort'>"
            "<option value=''>— choose —</option>"
            "<option value='escorted'>escorted</option>"
            "<option value='unescorted'>unescorted</option></select>"
            "<label>Acknowledgement</label>"
            "<select name='acknowledgement'>"
            "<option value=''>— choose —</option>"
            "<option value='acknowledged'>acknowledged</option>"
            "<option value='not_acknowledged'>not acknowledged</option>"
            "</select>"
            "<label>Acknowledgement date</label><input name='ack_date' "
            "placeholder='YYYY-MM-DD'>"
            "<label>Acknowledgement method</label>"
            "<input name='ack_method'>"
            "<label>Validity in days (entered by the manager)</label>"
            "<input name='validity_days'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record visitor induction</button></form>"
        )
        return self.html("Visitor inductions", body)

    def _induction_create(self, conn: Connection, f: Fields) -> Response:
        induction_id = f.get("induction_id", "").strip()
        site_id = f.get("site_id", "").strip()
        values = self._induction_values(f)
        errors = []
        if not induction_id:
            errors.append(
                "induction_id is empty; enter it — it is never filled in for you."
            )
        site = None
        if site_id.isdigit():
            site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            errors.append("site_id is not chosen; choose the site.")
        errors += self._induction_value_errors(values)
        if site is not None and values["induction_date"]:
            life = self.lifecycle_error(
                site, values["induction_date"], "visitor induction"
            )
            if life:
                errors.append(life)
        if site is not None and self.valid_date(values["ack_date"]):
            # The acknowledgement is given at the site too, so it
            # cannot be dated before opening or after closure, as
            # the induction itself cannot.
            life = self.lifecycle_error(
                site, values["ack_date"], "visitor induction acknowledgement"
            )
            if life:
                errors.append(life)
        duplicate = duplicate_id_error(
            conn,
            "visitor_inductions",
            "induction_id",
            induction_id,
            "Induction ID",
            "induction",
            extra=" Nothing was stored.",
        )
        if duplicate:
            errors.append(duplicate)
        if site is not None and values["visitor_name"]:
            errors += self._induction_duplicate_errors(
                conn, site["id"], values["visitor_name"]
            )
        if errors:
            return self._induction_page(conn, errors)
        assert site is not None
        cur = conn.execute(
            "INSERT INTO visitor_inductions(induction_id, site_id, "
            "visitor_name, organisation, host_name, inductor, "
            "induction_date, topics, escort, acknowledgement, "
            "ack_date, ack_method, validity_days, notes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                induction_id,
                site["id"],
                values["visitor_name"],
                values["organisation"],
                values["host_name"],
                values["inductor"],
                values["induction_date"],
                values["topics"],
                values["escort"],
                values["acknowledgement"],
                values["ack_date"],
                values["ack_method"],
                interval_days_value(values["validity_days"]),
                values["notes"],
            ),
        )
        conn.commit()
        return self.redirect(f"/visitor-inductions/{cur.lastrowid}")
