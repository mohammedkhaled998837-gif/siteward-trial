"""Visitor/contractor site entry log: induction gate, host,
expected departure, sign-out, overdue-on-site list, export.

No federal rule sets a visitor log or an induction form.
29 CFR 1926.21(b)(2) requires instructing employees in the
recognition and avoidance of unsafe conditions
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.21);
this log is the manager's own gate record built on that duty:
induction must be confirmed by a named person before entry is
recorded, the host is named, and the expected departure is
entered for each visit — no visit length is assumed and
nothing is preselected.  Who is overdue on site is computed
at an as-of moment the manager enters, never from a hidden
clock.  The same person already on site at any site at an
overlapping time, or the same entry ID twice, is refused by
name so nobody is counted twice in an evacuation headcount.
"""

from collections.abc import Callable
from datetime import datetime
from typing import cast

from .. import importing
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    duplicate_id_error,
    esc,
    recorded_site,
)
from .visitors_actions import _FMT, VisitorsActionsMixin, _moment, _status

identity_key = cast(Callable[[object], str], importing.identity_key)

_KINDS = ("visitor", "contractor")


class VisitorsMixin(VisitorsActionsMixin):
    def _visitor(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT v.*, s.name AS site_name FROM visitor_entries v "
                "JOIN sites s ON s.id=v.site_id WHERE v.id=?",
                (pk,),
            ).fetchone(),
        )

    def _visitor_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT v.*, s.name AS site_name FROM visitor_entries v "
                "JOIN sites s ON s.id=v.site_id "
                "ORDER BY v.entry_at DESC, v.id DESC"
            ).fetchall(),
        )

    @staticmethod
    def _on_site_at(entry: Row, as_of: datetime) -> bool:
        if entry["withdrawn"]:
            return False
        entered = _moment(entry["entry_at"])
        if entered is None or entered > as_of:
            return False
        if not entry["departed_at"]:
            return True
        departed = _moment(entry["departed_at"])
        return departed is not None and departed > as_of

    def _visitor_counts(
        self, conn: Connection, as_of: datetime
    ) -> tuple[int, list[tuple[Row, int]], int]:
        rows = self._visitor_rows(conn)
        on_site = [r for r in rows if self._on_site_at(r, as_of)]
        overdue = []
        for r in on_site:
            expected = _moment(r["expected_departure"])
            if expected is not None and expected < as_of:
                overdue.append((r, int((as_of - expected).total_seconds() // 60)))
        departed = sum(
            1
            for r in rows
            if not r["withdrawn"]
            and r["departed_at"]
            and (_moment(r["departed_at"]) or as_of) <= as_of
        )
        return len(on_site), overdue, departed

    # -- list + create + overdue check ----------------------------------
    def visitors(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST" and f.get("form") == "check":
            return self._visitor_check(conn, f)
        if method == "POST":
            return self._visitor_create(conn, f)
        return self._visitor_page(conn, None)

    def _visitor_check(self, conn: Connection, f: Fields) -> Response:
        as_of_text = f.get("as_of", "").strip()
        as_of = _moment(as_of_text)
        if as_of is None:
            return self.html(
                "Visitors & contractors",
                self.errors_block(
                    [
                        (
                            f"as_of '{as_of_text}' is not a valid "
                            "YYYY-MM-DD HH:MM moment; enter the moment "
                            "to check who is overdue on site."
                        )
                    ]
                )
                + "<p><a href='/visitors'>Visitors &amp; contractors</a></p>",
            )
        return self._visitor_page(conn, as_of)

    def _visitor_page(self, conn: Connection, as_of: datetime | None) -> Response:
        rows = self._visitor_rows(conn)
        if as_of is None:
            on_site = sum(1 for r in rows if _status(r) == "on site")
            departed = sum(1 for r in rows if _status(r) == "departed")
            summary = (
                f"<div class='card'><b>On site now (not signed out):</b> "
                f"{on_site} · departed: {departed}. Enter a moment "
                "below to list who is overdue on site then.</div>"
            )
            overdue_html = ""
        else:
            on_site, overdue, departed = self._visitor_counts(conn, as_of)
            summary = (
                f"<div class='card'><b>As of {as_of.strftime(_FMT)}:</b> "
                f"on site: {on_site} · overdue on site: {len(overdue)} "
                f"· departed: {departed}</div>"
            )
            overdue_html = "<h2>Overdue on site</h2>"
            if overdue:
                overdue_html += (
                    "<table><tr><th>Entry</th><th>Person</th><th>Site</th>"
                    "<th>Host</th><th>Expected departure</th>"
                    "<th>Overdue</th></tr>"
                )
                for r, minutes in overdue:
                    overdue_html += (
                        f"<tr><td><a href='/visitors/{r['id']}'>"
                        f"{esc(r['entry_id'])}</a></td>"
                        f"<td>{esc(r['person_name'])} ({esc(r['kind'])})</td>"
                        f"<td>{esc(r['site_name'])}</td>"
                        f"<td>{esc(r['host'])}</td>"
                        f"<td>{esc(r['expected_departure'])}</td>"
                        f"<td><b class='overdue'>{minutes} minutes "
                        "overdue</b></td></tr>"
                    )
                overdue_html += "</table>"
            else:
                overdue_html += "<p>Nobody is overdue on site at that moment.</p>"
        rows_html = ""
        for r in rows:
            rows_html += (
                f"<tr><td><a href='/visitors/{r['id']}'>{esc(r['entry_id'])}</a></td>"
                f"<td>{esc(r['person_name'])}</td><td>{esc(r['kind'])}</td>"
                f"<td>{esc(r['company'])}</td><td>{esc(r['site_name'])}</td>"
                f"<td>{esc(r['host'])}</td><td>{esc(r['entry_at'])}</td>"
                f"<td>{esc(r['expected_departure'])}</td>"
                f"<td>{esc(r['departed_at'])}</td><td>{_status(r)}</td></tr>"
            )
        kind_options = "".join(f"<option value='{k}'>{k}</option>" for k in _KINDS)
        body = (
            "<h1>Visitors &amp; contractors</h1>"
            "<p>Who is on site, who hosts them, and when they are "
            "expected to leave. Induction must be confirmed by a "
            "named person before entry is recorded; the expected "
            "departure is entered for each visit — no visit length "
            "is assumed.</p>"
            + summary
            + overdue_html
            + "<form method='post' class='card'><h2>Overdue check</h2>"
            "<input type='hidden' name='form' value='check'>"
            "<label>As of (YYYY-MM-DD HH:MM)</label><input name='as_of'>"
            "<button>List overdue on site</button></form>"
            "<p><a href='/visitors.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>Record entry</h2>"
            "<label>Entry ID (badge)</label><input name='entry_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Person name</label><input name='person_name'>"
            "<label>Kind</label><select name='kind'>"
            "<option value=''>— choose —</option>" + kind_options + "</select>"
            "<label>Company</label><input name='company'>"
            "<label>Host</label><input name='host'>"
            "<label>Purpose / area</label><input name='purpose'>"
            "<label>Entry time (YYYY-MM-DD HH:MM)</label>"
            "<input name='entry_at'>"
            "<label>Expected departure (YYYY-MM-DD HH:MM)</label>"
            "<input name='expected_departure'>"
            "<label>Site induction confirmed?</label>"
            "<select name='induction_confirmed'>"
            "<option value=''>— choose —</option>"
            "<option value='yes'>yes, confirmed</option>"
            "<option value='no'>not yet</option></select>"
            "<label>Induction confirmed by</label>"
            "<input name='induction_by'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Record entry</button></form>"
            "<table><tr><th>Entry</th><th>Person</th><th>Kind</th>"
            "<th>Company</th><th>Site</th><th>Host</th><th>In</th>"
            "<th>Expected out</th><th>Out</th><th>Status</th></tr>"
            + rows_html
            + "</table>"
        )
        return self.html("Visitors & contractors", body)

    def _overlapping_visit(
        self,
        conn: Connection,
        person: str,
        start_text: str,
        end_text: str,
        exclude_pk: object = 0,
    ) -> Row | None:
        # A live visit is the interval [entry_at, departed_at),
        # open-ended while not signed out. The same person cannot
        # be on site at two sites at once, so an overlapping visit
        # at any site blocks; touching endpoints (sign out 10:00,
        # sign in elsewhere 10:00) stand. Compare by identity, not
        # lower() alone, so a respelled name (case, extra spaces)
        # is the same person.
        start = _moment(start_text)
        if start is None:
            return None
        end = _moment(end_text) if end_text else None
        for r in conn.execute(
            "SELECT v.*, s.name AS site_name FROM visitor_entries v "
            "JOIN sites s ON s.id=v.site_id "
            "WHERE v.withdrawn=0 AND v.id<>? ORDER BY v.entry_at, v.id",
            (exclude_pk,),
        ):
            if identity_key(r["person_name"]) != identity_key(person):
                continue
            other_start = _moment(r["entry_at"])
            if other_start is None:
                continue
            other_end = _moment(r["departed_at"]) if r["departed_at"] else None
            if (end is None or other_start < end) and (
                other_end is None or start < other_end
            ):
                return cast(Row, r)
        return None

    def _visitor_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "entry_id",
            "site_id",
            "person_name",
            "kind",
            "company",
            "host",
            "purpose",
            "entry_at",
            "expected_departure",
            "induction_confirmed",
            "induction_by",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in (
                "entry_id",
                "site_id",
                "person_name",
                "company",
                "host",
                "purpose",
                "entry_at",
                "expected_departure",
                "induction_by",
            )
            if not values[k]
        ]
        if values["kind"] not in _KINDS:
            errors.append(
                f"kind '{values['kind']}' is not chosen; choose visitor "
                "or contractor — the kind is never assumed."
            )
        if values["induction_confirmed"] == "no":
            errors.append(
                "induction is not confirmed; complete the site "
                "induction and confirm it before recording entry — "
                "nobody is recorded on site without it."
            )
        elif values["induction_confirmed"] != "yes":
            errors.append(
                "induction_confirmed is not chosen; confirm the site "
                "induction explicitly — it is never assumed."
            )
        entered = _moment(values["entry_at"]) if values["entry_at"] else None
        expected = (
            _moment(values["expected_departure"])
            if values["expected_departure"]
            else None
        )
        if values["entry_at"] and entered is None:
            errors.append(
                f"entry_at '{values['entry_at']}' is not a valid "
                "YYYY-MM-DD HH:MM moment."
            )
        if values["expected_departure"] and expected is None:
            errors.append(
                f"expected_departure '{values['expected_departure']}' "
                "is not a valid YYYY-MM-DD HH:MM moment."
            )
        if entered is not None:
            future = self.future_event_date_error(values["entry_at"][:10], "entry_at")
            if future:
                errors.append(future)
        if entered is not None and expected is not None and expected <= entered:
            errors.append(
                f"expected_departure {values['expected_departure']} is "
                f"not after entry_at {values['entry_at']}; enter when "
                "this visit is expected to end."
            )
        site: Row | None = None
        if values["site_id"]:
            site, site_problem = recorded_site(conn, values["site_id"])
            if site_problem:
                errors.append(site_problem)
        if site is not None and entered is not None:
            problem = self.lifecycle_error(
                site, values["entry_at"][:10], "visitor entry"
            )
            if problem:
                errors.append(problem)
        duplicate = duplicate_id_error(
            conn, "visitor_entries", "entry_id", values["entry_id"], "Entry ID", "entry"
        )
        if duplicate:
            errors.append(duplicate)
        if values["person_name"] and entered is not None:
            present = self._overlapping_visit(
                conn, values["person_name"], values["entry_at"], ""
            )
            if present is not None:
                errors.append(
                    f"{present['person_name']} is already on site at "
                    f"{present['site_name']} under entry "
                    f"{present['entry_id']} since {present['entry_at']}"
                    + (
                        f" until {present['departed_at']}"
                        if present["departed_at"]
                        else " and has not signed out"
                    )
                    + "; one person is not on site at two sites at "
                    "once and is not counted twice. Nothing was saved."
                )
        if site is not None and entered is not None and expected is not None:
            # The identical live visit resubmitted under a new
            # badge is the same visit entered twice, even after
            # sign-out: it would double the departed count. A
            # withdrawn entry does not block re-recording.
            text_fields = (
                "person_name",
                "kind",
                "company",
                "host",
                "purpose",
                "induction_by",
                "notes",
            )
            for other in conn.execute(
                "SELECT * FROM visitor_entries WHERE site_id=? "
                "AND entry_at=? AND expected_departure=? "
                "AND withdrawn=0 ORDER BY id",
                (site["id"], values["entry_at"], values["expected_departure"]),
            ):
                if str(other["entry_id"]).lower() == values["entry_id"].lower():
                    continue
                if all(
                    identity_key(str(other[k] or "")) == identity_key(values[k])
                    for k in text_fields
                ):
                    errors.append(
                        f"This visit is already recorded as "
                        f"{other['entry_id']} with the same site, "
                        f"person, kind, company, host, purpose, "
                        f"entry and expected-departure times, "
                        f"induction confirmer and notes; the same "
                        f"visit is never recorded twice. "
                        f"Nothing was saved."
                    )
                    break
        if errors or site is None:
            return self.html(
                "Visitors & contractors",
                self.errors_block(errors)
                + "<p><a href='/visitors'>Visitors &amp; contractors</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO visitor_entries(entry_id, site_id, person_name, "
            "kind, company, host, purpose, entry_at, expected_departure, "
            "induction_by, notes) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (
                values["entry_id"],
                site["id"],
                values["person_name"],
                values["kind"],
                values["company"],
                values["host"],
                values["purpose"],
                values["entry_at"],
                values["expected_departure"],
                values["induction_by"],
                values["notes"],
            ),
        )
        return self.redirect(f"/visitors/{cur.lastrowid}")
