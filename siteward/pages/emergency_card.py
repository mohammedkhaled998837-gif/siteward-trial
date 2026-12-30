"""Site emergency card: assembly point, reporting means, named
contacts with phones, manager-entered review interval, export.

29 CFR 1926.35(b)(5) requires the emergency action plan to state
the preferred means of reporting fires and other emergencies, and
(b)(6) the names or regular job titles of persons or departments
who can be contacted for further information or explanation of
duties under the plan; (b)(3) requires procedures to account for
all employees after evacuation, and (f) requires telephone
numbers of physicians, hospitals or ambulances to be
conspicuously posted where 911 is not available
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.35).
That text names no assembly point, no review interval and no
phone format, so the point and the interval are entered by the
manager for each site and a phone is stored as entered — nothing
is assumed or preselected.  One live card per site, and the same
person in the same role twice on one card, are refused by name
so the posted card never lists anyone twice.
"""

from datetime import date
from typing import cast

from .common import Connection, Fields, Files, Response, Row, esc
from .emergency_card_actions import (
    EmergencyCardActionsMixin,
    card_status,
    contact_status,
    next_review,
)


class EmergencyCardMixin(EmergencyCardActionsMixin):
    def _card(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT c.*, s.name AS site_name FROM emergency_cards c "
                "JOIN sites s ON s.id=c.site_id WHERE c.id=?",
                (pk,),
            ).fetchone(),
        )

    def _card_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT c.*, s.name AS site_name FROM emergency_cards c "
                "JOIN sites s ON s.id=c.site_id ORDER BY c.id DESC"
            ).fetchall(),
        )

    def _card_contacts(self, conn: Connection, card_pk: object) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT * FROM emergency_contacts WHERE card_id=? ORDER BY id",
                (card_pk,),
            ).fetchall(),
        )

    def _overdue_days(self, card: Row) -> int:
        due = date.fromisoformat(next_review(card))
        return max(0, (self.today_fn() - due).days)

    # -- list + create ----------------------------------------------------
    def emergency_card(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            return self._card_create(conn, f)
        cards = self._card_rows(conn)
        live = [c for c in cards if not c["withdrawn"]]
        live_contacts = conn.execute(
            "SELECT COUNT(*) FROM emergency_contacts ct "
            "JOIN emergency_cards c ON c.id=ct.card_id "
            "WHERE ct.withdrawn=0 AND c.withdrawn=0"
        ).fetchone()[0]
        overdue = [c for c in live if self._overdue_days(c) > 0]
        sites_total = conn.execute("SELECT COUNT(*) FROM sites").fetchone()[0]
        without = sites_total - len({c["site_id"] for c in live})
        summary = (
            f"<div class='card'><b>Live cards: {len(live)}</b> · "
            f"live contacts: {live_contacts} · overdue for review: "
            f"{len(overdue)} · sites without a live card: {without}</div>"
        )
        rows_html = ""
        for c in cards:
            days = self._overdue_days(c) if not c["withdrawn"] else 0
            flag = f" <b class='overdue'>{days} days overdue</b>" if days else ""
            count = sum(
                1 for ct in self._card_contacts(conn, c["id"]) if not ct["withdrawn"]
            )
            rows_html += (
                f"<tr><td><a href='/emergency-card/{c['id']}'>"
                f"{esc(c['card_id'])}</a></td>"
                f"<td>{esc(c['site_name'])}</td>"
                f"<td>{esc(c['assembly_point'])}</td>"
                f"<td>{esc(c['reporting_means'])}</td>"
                f"<td>{count}</td>"
                f"<td>{esc(c['verified_date'])} by {esc(c['verified_by'])}</td>"
                f"<td>{next_review(c)}{flag}</td>"
                f"<td>{card_status(c)}</td></tr>"
            )
        body = (
            "<h1>Emergency contacts &amp; assembly point</h1>"
            "<p>One card per site: where everyone assembles, how an "
            "emergency is reported, and who to call by name and "
            "role. The review interval is entered for each card — "
            "no period is assumed.</p>"
            + summary
            + "<p><a href='/emergency-card.csv'>Export CSV</a></p>"
            "<form method='post' class='card'><h2>New site card</h2>"
            "<label>Card ID</label><input name='card_id'>"
            "<label>Site</label><select name='site_id'>"
            + self.site_options(conn, choose=True)
            + "</select>"
            "<label>Assembly point</label><input name='assembly_point'>"
            "<label>Preferred means of reporting an emergency</label>"
            "<input name='reporting_means'>"
            "<label>Numbers verified on (YYYY-MM-DD)</label>"
            "<input name='verified_date'>"
            "<label>Verified by</label><input name='verified_by'>"
            "<label>Review interval in days (as your site sets it)</label>"
            "<input name='review_interval_days'>"
            "<label>Notes</label><input name='notes'>"
            "<button>Create card</button></form>"
            "<table><tr><th>Card</th><th>Site</th><th>Assembly point</th>"
            "<th>Reporting means</th><th>Live contacts</th>"
            "<th>Verified</th><th>Next review due</th><th>Status</th></tr>"
            + rows_html
            + "</table>"
        )
        return self.html("Emergency contacts & assembly point", body)

    def _card_create(self, conn: Connection, f: Fields) -> Response:
        keys = (
            "card_id",
            "site_id",
            "assembly_point",
            "reporting_means",
            "verified_date",
            "verified_by",
            "review_interval_days",
            "notes",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        errors = [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in keys
            if k != "notes" and not values[k]
        ]
        errors += self._card_field_errors(values)
        site: Row | None = None
        if values["site_id"]:
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (values["site_id"],)
            ).fetchone()
            if site is None:
                errors.append(f"site_id '{values['site_id']}' is not a recorded site.")
        if (
            site is not None
            and values["verified_date"]
            and self.valid_date(values["verified_date"])
        ):
            problem = self.lifecycle_error(
                site, values["verified_date"], "emergency card"
            )
            if problem:
                errors.append(problem)
        if values["card_id"]:
            existing = conn.execute(
                "SELECT card_id FROM emergency_cards WHERE lower(card_id)=lower(?)",
                (values["card_id"],),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"Card ID '{existing['card_id']}' is already "
                    "recorded; the same card is not recorded twice."
                )
        if site is not None:
            live = conn.execute(
                "SELECT card_id FROM emergency_cards WHERE site_id=? AND withdrawn=0",
                (values["site_id"],),
            ).fetchone()
            if live is not None:
                errors.append(
                    f"{site['name']} already has live card "
                    f"{live['card_id']}; correct that card, or "
                    "withdraw it before creating another — one live "
                    "card per site."
                )
        if errors:
            return self.html(
                "Emergency contacts & assembly point",
                self.errors_block(errors)
                + "<p><a href='/emergency-card'>Emergency card</a></p>",
            )
        cur = conn.execute(
            "INSERT INTO emergency_cards(card_id, site_id, "
            "assembly_point, reporting_means, verified_date, "
            "verified_by, review_interval_days, notes) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                values["card_id"],
                int(values["site_id"]),
                values["assembly_point"],
                values["reporting_means"],
                values["verified_date"],
                values["verified_by"],
                int(values["review_interval_days"]),
                values["notes"],
            ),
        )
        return self.redirect(f"/emergency-card/{cur.lastrowid}")

    # -- card screen + add contact + card actions -------------------------
    def emergency_card_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        card = self._card(conn, pk)
        if card is None:
            return self.html("Emergency card", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            form = f.get("form", "")
            if form == "add_contact":
                return self._contact_add(conn, card, f)
            if form == "correct":
                if card["withdrawn"]:
                    return self._card_refusal(
                        card,
                        [
                            (
                                f"Card {card['card_id']} is withdrawn "
                                f"({card['withdraw_reason']}); restore it "
                                "before correcting it."
                            )
                        ],
                    )
                return self._card_correct(conn, card, f)
            if form == "withdraw":
                return self._card_withdraw(conn, card, f)
            if form == "restore":
                return self._card_restore(conn, card, f)
            return self._card_refusal(card, [f"Unknown form '{form}'."])
        contacts = self._card_contacts(conn, card["id"])
        days = self._overdue_days(card) if not card["withdrawn"] else 0
        flag = f" <b class='overdue'>{days} days overdue</b>" if days else ""
        rows_html = ""
        for ct in contacts:
            action = f"/emergency-card/{card['id']}/contact/{ct['id']}"
            if ct["withdrawn"]:
                forms = self._reason_form(action, "Restore contact")
            elif card["withdrawn"]:
                forms = ""
            else:
                forms = (
                    "<form method='post' "
                    f"action='{action}' class='card'>"
                    "<h2>Correct contact</h2>"
                    "<input type='hidden' name='form' value='correct'>"
                    "<label>Person name</label>"
                    f"<input name='person_name' value='{esc(ct['person_name'])}'>"
                    "<label>Role / title</label>"
                    f"<input name='role' value='{esc(ct['role'])}'>"
                    "<label>Phone</label>"
                    f"<input name='phone' value='{esc(ct['phone'])}'>"
                    "<label>Duty note</label>"
                    f"<input name='duty_note' value='{esc(ct['duty_note'])}'>"
                    "<label>Reason</label><input name='reason'>"
                    "<label>Actor</label><input name='actor'>"
                    "<label>Date (YYYY-MM-DD)</label>"
                    "<input name='event_date'>"
                    "<button>Correct contact</button></form>"
                    + self._reason_form(action, "Withdraw contact")
                )
            rows_html += (
                f"<tr><td>{esc(ct['contact_id'])}</td>"
                f"<td>{esc(ct['person_name'])}</td>"
                f"<td>{esc(ct['role'])}</td>"
                f"<td>{esc(ct['phone'])}</td>"
                f"<td>{esc(ct['duty_note'])}</td>"
                f"<td>{contact_status(ct)}"
                + (f" ({esc(ct['withdraw_reason'])})" if ct["withdrawn"] else "")
                + "</td></tr>"
                + (
                    f"<tr><td colspan='6'>{esc(ct['correction_note'])}</td></tr>"
                    if ct["correction_note"]
                    else ""
                )
                + (f"<tr><td colspan='6'>{forms}</td></tr>" if forms else "")
            )
        body = (
            f"<h1>{esc(card['card_id'])} — {esc(card['site_name'])} "
            "emergency card</h1>"
            f"<div class='card'><b>Assembly point:</b> "
            f"{esc(card['assembly_point'])}<br>"
            f"<b>Report an emergency by:</b> "
            f"{esc(card['reporting_means'])}<br>"
            f"Numbers verified {esc(card['verified_date'])} by "
            f"{esc(card['verified_by'])} · review every "
            f"{card['review_interval_days']} days as entered · "
            f"next review due {next_review(card)}{flag}<br>"
            f"Status: <b>{card_status(card)}</b>"
            + (f" ({esc(card['withdraw_reason'])})" if card["withdrawn"] else "")
            + "</div>"
            + (f"<p>{esc(card['notes'])}</p>" if card["notes"] else "")
            + (
                f"<p>{esc(card['correction_note'])}</p>"
                if card["correction_note"]
                else ""
            )
            + "<table><tr><th>Contact</th><th>Name</th><th>Role</th>"
            "<th>Phone</th><th>Duty</th><th>Status</th></tr>" + rows_html + "</table>"
            "<p><a href='/emergency-card'>All emergency cards</a> · "
            "<a href='/emergency-card.csv'>Export CSV</a></p>"
        )
        if card["withdrawn"]:
            body += self._reason_form("", "Restore card")
        else:
            body += (
                "<form method='post' class='card'><h2>Add contact</h2>"
                "<input type='hidden' name='form' value='add_contact'>"
                "<label>Contact ID</label><input name='contact_id'>"
                "<label>Person name</label><input name='person_name'>"
                "<label>Role / title</label><input name='role'>"
                "<label>Phone</label><input name='phone'>"
                "<label>Duty note</label><input name='duty_note'>"
                "<button>Add contact</button></form>"
                "<form method='post' class='card'>"
                "<h2>Correct card / re-verify numbers</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Assembly point</label>"
                f"<input name='assembly_point' "
                f"value='{esc(card['assembly_point'])}'>"
                "<label>Preferred means of reporting an emergency</label>"
                f"<input name='reporting_means' "
                f"value='{esc(card['reporting_means'])}'>"
                "<label>Numbers verified on (YYYY-MM-DD)</label>"
                f"<input name='verified_date' "
                f"value='{esc(card['verified_date'])}'>"
                "<label>Verified by</label>"
                f"<input name='verified_by' value='{esc(card['verified_by'])}'>"
                "<label>Review interval in days</label>"
                f"<input name='review_interval_days' "
                f"value='{card['review_interval_days']}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct card</button></form>"
                + self._reason_form("", "Withdraw card")
            )
        return self.html(f"{card['card_id']} — emergency card", body)

    def _contact_add(self, conn: Connection, card: Row, f: Fields) -> Response:
        keys = ("contact_id", "person_name", "role", "phone", "duty_note")
        values = {k: f.get(k, "").strip() for k in keys}
        errors = []
        if card["withdrawn"]:
            errors.append(
                f"Card {card['card_id']} is withdrawn "
                f"({card['withdraw_reason']}); restore it before "
                "adding contacts."
            )
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("contact_id", "person_name", "role", "phone")
            if not values[k]
        ]
        if values["contact_id"]:
            existing = conn.execute(
                "SELECT contact_id FROM emergency_contacts "
                "WHERE lower(contact_id)=lower(?)",
                (values["contact_id"],),
            ).fetchone()
            if existing is not None:
                errors.append(
                    f"Contact ID '{existing['contact_id']}' is "
                    "already recorded; the same contact is not "
                    "recorded twice."
                )
        if values["person_name"] and values["role"]:
            clash = conn.execute(
                "SELECT contact_id FROM emergency_contacts WHERE card_id=? "
                "AND lower(person_name)=lower(?) AND lower(role)=lower(?) "
                "AND withdrawn=0",
                (card["id"], values["person_name"], values["role"]),
            ).fetchone()
            if clash is not None:
                errors.append(
                    f"{values['person_name']} ({values['role']}) is "
                    f"already on this card as {clash['contact_id']}; "
                    "one person is not listed twice in the same role."
                )
        if errors:
            return self._card_refusal(card, errors)
        conn.execute(
            "INSERT INTO emergency_contacts(contact_id, card_id, "
            "person_name, role, phone, duty_note) VALUES(?,?,?,?,?,?)",
            (
                values["contact_id"],
                card["id"],
                values["person_name"],
                values["role"],
                values["phone"],
                values["duty_note"],
            ),
        )
        return self.redirect(f"/emergency-card/{card['id']}")
