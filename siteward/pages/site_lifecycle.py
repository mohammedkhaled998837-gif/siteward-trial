"""site lifecycle pages."""

import unicodedata
from datetime import date

from .. import store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
)


class SiteLifecycleMixin(PageMixin):
    @staticmethod
    def _closure_case_name(case: Row) -> str:
        # A privacy-concern case is "Privacy Case" at closure too,
        # in the form lines and the refusal errors; the name stays
        # only on the separate confidential list.
        return "Privacy Case" if case["privacy_case"] else str(case["employee_name"])

    def _closure_form(
        self, conn: Connection, site: Row, values: Fields | None = None
    ) -> str:
        values = values or {}

        def val(key: str) -> str:
            return esc(values.get(key, ""))

        open_actions = conn.execute(
            "SELECT * FROM actions WHERE site_id=? AND status='open' "
            "ORDER BY due_date, id",
            (site["id"],),
        ).fetchall()
        undecided = conn.execute(
            "SELECT * FROM incidents WHERE site_id=? AND decided=0 "
            "AND withdrawn=0 ORDER BY incident_date",
            (site["id"],),
        ).fetchall()
        window_cases = conn.execute(
            "SELECT * FROM incidents WHERE site_id=? AND withdrawn=0 "
            "AND learned_date!='' AND (recordable=1 OR death=1 "
            "OR inpatient=1 OR amputation=1 OR loss_of_eye=1) "
            "ORDER BY incident_date",
            (site["id"],),
        ).fetchall()
        action_fields = "".join(
            f"<p><b>Open action:</b> {esc(a['title'])} (owner "
            f"{esc(a['owner'])}, due {esc(a['due_date'])})</p>"
            f"<label>Transfer to named owner</label>"
            f"<input name='action_owner_{a['id']}' "
            f"value='{val('action_owner_' + str(a['id']))}'>"
            f"<label>Or close with evidence — closing note</label>"
            f"<input name='action_evidence_{a['id']}' "
            f"value='{val('action_evidence_' + str(a['id']))}'>"
            f"<label>Verified by (if closing)</label>"
            f"<input name='action_verified_{a['id']}' "
            f"value='{val('action_verified_' + str(a['id']))}'>"
            for a in open_actions
        )
        entry_fields = "".join(
            f"<p><b>Case {esc(c['case_number'] or '#' + str(c['id']))}</b> "
            f"{esc(self._closure_case_name(c))}, learned {esc(c['learned_date'])}"
            + (
                " — severe event (1904.39)"
                if (c["death"] or c["inpatient"] or c["amputation"] or c["loss_of_eye"])
                else ""
            )
            + "</p>"
            f"<label>Entry / reporting owner if closure falls inside "
            f"its 7-calendar-day entry window (1904.29(b)(3)) or "
            f"severe-event window (1904.39; only dates are known, "
            f"not hours)</label>"
            f"<input name='entry_owner_{c['id']}' "
            f"value='{val('entry_owner_' + str(c['id']))}'>"
            for c in window_cases
        )
        undecided_list = "".join(
            f"<li><a href='/incidents/{i['id']}'>"
            f"{esc(self._closure_case_name(i))}</a> — "
            f"{esc(i['incident_date'])}, classification undecided; "
            "decide it before closing</li>"
            for i in undecided
        )
        return f"""
        <form method='post' action='/sites/{site["id"]}/close' class='card'>
        <h2>Close this establishment</h2>
        <p>Closure ends operations, not record duties: records are
        retained 5 years following the year they cover and the stored
        300 Log is updated during that period (1904.33). Open items
        must be faced here — transferred to a named owner or closed
        with evidence, never silently dropped. Cases inside the
        7-calendar-day entry window (1904.29(b)(3)) or a severe-event
        reporting window (1904.39) need a named owner for that duty.</p>
        {
            "<p><b>Undecided cases block "
            "closure:</b></p><ul>" + undecided_list + "</ul>"
            if undecided
            else ""
        }
        {action_fields}
        {entry_fields}
        <label>Closure date</label>
        <input type='date' name='closed_date' required
        value='{val("closed_date")}'>
        <label>Closure reason</label>
        <input name='closure_reason' required
        value='{val("closure_reason")}'>
        <button>Close establishment</button></form>"""

    @staticmethod
    def _control_char(label: str, value: str, long_text: bool = False) -> str | None:
        # A control character (NUL, BEL, ESC, DEL, ...) is not text:
        # length caps guard size only, so a pasted binary column
        # shift would freeze control bytes into the closed site's
        # reason, a transferred action's owner and evidence, and
        # audit history printed on lists and reports, splitting an
        # owner's identity from the same owner typed cleanly.
        # Refuse by name, reading the value as typed (strip would
        # hide a trailing VT/FF/NEL); tab is whitespace and
        # allowed, and newline/CR stay allowed in long text.
        allowed = "\t\r\n" if long_text else "\t"
        control = next(
            (
                char
                for char in value
                if char not in allowed and unicodedata.category(char) == "Cc"
            ),
            None,
        )
        if control is not None:
            return (
                f"{label} contains the control character "
                f"U+{ord(control):04X}, which is not text "
                "— nothing was saved."
            )
        return None

    def site_lifecycle(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        site_id: str,
        verb: str,
    ) -> Response:
        site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            return self.html(
                "Not found",
                f"<h1>Site #{esc(site_id)} not found</h1><p>Nothing changed.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/sites")
        if verb == "reopen":
            reason = f.get("reason", "").strip()
            if not site["closed_date"]:
                return self.html(
                    "Sites",
                    self.errors_block(
                        [f"'{site['name']}' is not closed. Nothing changed."]
                    ),
                )
            if not reason:
                return self.html(
                    "Sites",
                    self.errors_block(
                        ["A reason is required to reopen a site. Nothing was saved."]
                    ),
                )
            control = self._control_char(
                "Reopen reason", f.get("reason", ""), long_text=True
            )
            if control:
                return self.html("Sites", self.errors_block([control]))
            if len(reason) > 10000:
                return self.html(
                    "Sites",
                    self.errors_block(
                        [
                            (
                                f"Reopen reason is too long — {len(reason)} "
                                "characters; the limit is 10000. "
                                "Nothing was saved."
                            )
                        ]
                    ),
                )
            conn.execute(
                "UPDATE sites SET closed_date='', closure_reason='' WHERE id=?",
                (site_id,),
            )
            store.audit(
                conn,
                "site",
                site_id,
                "reopened",
                f"{site['name']} reopened; was closed "
                f"{site['closed_date']} "
                f"({site['closure_reason']}). Reason: {reason}",
            )
            return self.redirect(f"/sites/{site_id}")
        # close
        closed_date = f.get("closed_date", "").strip()
        reason = f.get("closure_reason", "").strip()
        errors = []
        if site["closed_date"]:
            errors.append(
                f"'{site['name']}' is already closed ({site['closed_date']})."
            )
        if not closed_date:
            errors.append("Closure date is required.")
        elif not self.valid_date(closed_date):
            errors.append(f"Closure date '{closed_date}' is not a valid date.")
        elif site["opened_date"] and closed_date < site["opened_date"]:
            errors.append(
                f"Closure date {closed_date} is before this site "
                f"opened {site['opened_date']}; an establishment "
                "cannot close before it opens."
            )
        elif (horizon := store.future_horizon_days(conn)) is not None and (
            date.fromisoformat(closed_date) - self.today_fn()
        ).days > horizon:
            # Recording closes the site at once; only a horizon
            # the user chose in Settings refuses a far closure.
            errors.append(
                f"Closure date {closed_date} is more than {horizon} "
                f"days ahead of today ({self.today_fn().isoformat()}), "
                "the future-date horizon you chose in Settings; "
                "recording a closure closes the site at once."
            )
        control = self._control_char(
            "Closure reason", f.get("closure_reason", ""), long_text=True
        )
        if control:
            errors.append(control)
        if not reason:
            errors.append("Closure reason is required.")
        elif len(reason) > 10000:
            errors.append(
                f"Closure reason is too long — {len(reason)} "
                "characters; the limit is 10000."
            )
        if closed_date and self.valid_date(closed_date):
            # No record can be dated after closure, so closing
            # before records already there would strand them.
            stranded = store.site_records_outside(conn, site_id, closed=closed_date)
            if stranded:
                errors.append(
                    f"Closure date {closed_date} would leave "
                    f"{len(stranded)} existing record(s) at "
                    f"{site['name']} dated after closure (latest: "
                    f"{stranded[-1][0]} {stranded[-1][1]}); no "
                    "hours, inspection, observation, case, or "
                    "action can be dated after the site closes. "
                    "Close on or after the latest record, or "
                    "correct those records first. "
                    "Nothing was saved."
                )
        open_actions = conn.execute(
            "SELECT * FROM actions WHERE site_id=? AND status='open' "
            "ORDER BY due_date, id",
            (site_id,),
        ).fetchall()
        for action in open_actions:
            owner = f.get(f"action_owner_{action['id']}", "").strip()
            evidence = f.get(f"action_evidence_{action['id']}", "").strip()
            verified = f.get(f"action_verified_{action['id']}", "").strip()
            # Same text limits as closing/transferring an action
            # from its own screen: names 300, evidence 10000,
            # refused by name so a pasted column shift is never
            # stored whole into the action, history and audit.
            for label, value, limit, raw, long_text in (
                (
                    "Transfer owner",
                    owner,
                    300,
                    f.get(f"action_owner_{action['id']}", ""),
                    False,
                ),
                (
                    "Closure evidence",
                    evidence,
                    10000,
                    f.get(f"action_evidence_{action['id']}", ""),
                    True,
                ),
                (
                    "Verified by",
                    verified,
                    300,
                    f.get(f"action_verified_{action['id']}", ""),
                    False,
                ),
            ):
                control = self._control_char(
                    f"Open action '{action['title']}': {label}",
                    raw,
                    long_text=long_text,
                )
                if control:
                    errors.append(control)
                if len(value) > limit:
                    errors.append(
                        f"Open action '{action['title']}': {label} "
                        f"is too long — {len(value)} characters; "
                        f"the limit is {limit}. Nothing was saved."
                    )
            if owner and evidence:
                errors.append(
                    f"Open action '{action['title']}': choose transfer "
                    "to a named owner OR closure with evidence, not "
                    "both."
                )
            elif not owner and not (evidence and verified):
                errors.append(
                    f"Open action '{action['title']}' (owner "
                    f"{action['owner']}, due {action['due_date']}) has "
                    "no named new owner and no evidence closure; it "
                    "cannot be silently dropped at closure."
                )
        for key, value in sorted(f.items()):
            if key.startswith("entry_owner_"):
                control = self._control_char(
                    f"Entry/reporting owner for case {key.rsplit('_', 1)[1]}",
                    value,
                )
                if control:
                    errors.append(control)
            if key.startswith("entry_owner_") and len(value.strip()) > 300:
                errors.append(
                    f"Entry/reporting owner for case "
                    f"{key.rsplit('_', 1)[1]} is too long — "
                    f"{len(value.strip())} characters; the limit "
                    "is 300. Nothing was saved."
                )
        undecided = conn.execute(
            "SELECT * FROM incidents WHERE site_id=? AND decided=0 "
            "AND withdrawn=0 ORDER BY incident_date",
            (site_id,),
        ).fetchall()
        for case in undecided:
            errors.append(
                f"Case {self._closure_case_name(case)} "
                f"({case['incident_date']}) is undecided; walk the "
                "recordability decision before closing this site."
            )
        if closed_date:
            window_cases = conn.execute(
                "SELECT * FROM incidents WHERE site_id=? "
                "AND recordable=1 AND withdrawn=0 AND learned_date!='' "
                "AND learned_date<=? "
                "AND julianday(?) - julianday(learned_date) <= 7 "
                "ORDER BY incident_date",
                (site_id, closed_date, closed_date),
            ).fetchall()
            for case in window_cases:
                if not f.get(f"entry_owner_{case['id']}", "").strip():
                    errors.append(
                        f"Case {case['case_number']} "
                        f"({self._closure_case_name(case)}, learned "
                        f"{case['learned_date']}) is inside the "
                        "7-calendar-day entry window (1904.29(b)(3)) "
                        "at closure; name its entry owner in the "
                        "entry-owner field for this case below."
                    )
            severe = conn.execute(
                "SELECT * FROM incidents WHERE site_id=? "
                "AND withdrawn=0 AND learned_date!='' "
                "AND learned_date<=? AND (death=1 OR inpatient=1 "
                "OR amputation=1 OR loss_of_eye=1) "
                "AND julianday(?) - julianday(learned_date) <= 1 "
                "ORDER BY incident_date",
                (site_id, closed_date, closed_date),
            ).fetchall()
            for case in severe:
                if not f.get(f"entry_owner_{case['id']}", "").strip():
                    errors.append(
                        f"Severe-event case {self._closure_case_name(case)} "
                        f"(learned {case['learned_date']}) may still "
                        "be inside its 1904.39 reporting window at "
                        "closure (only dates are known, not hours); "
                        "name its reporting owner in the entry-owner "
                        "field for this case below."
                    )
        if errors:
            return self.html(
                site["name"],
                f"<h1>Close {esc(site['name'])} — refused</h1>"
                "<div class='err'><b>Nothing was saved. Face these "
                "open items first:</b><ul>"
                + "".join(f"<li>{esc(e)}</li>" for e in errors)
                + "</ul></div>"
                + self._closure_form(conn, site, f),
            )
        for action in open_actions:
            owner = f.get(f"action_owner_{action['id']}", "").strip()
            evidence = f.get(f"action_evidence_{action['id']}", "").strip()
            verified = f.get(f"action_verified_{action['id']}", "").strip()
            if owner:
                conn.execute(
                    "UPDATE actions SET owner=? WHERE id=?", (owner, action["id"])
                )
                store.log_action(
                    conn,
                    action["id"],
                    "transferred at site closure",
                    f"owner {action['owner']} -> {owner}; "
                    f"{site['name']} closed {closed_date}",
                )
            else:
                conn.execute(
                    "UPDATE actions SET status='closed', closed_date=?, "
                    "evidence_note=?, verified_by=? WHERE id=?",
                    (closed_date, evidence, verified, action["id"]),
                )
                store.log_action(
                    conn,
                    action["id"],
                    "closed at site closure",
                    f"Verified by {verified}. {evidence}",
                )
        conn.execute(
            "UPDATE sites SET closed_date=?, closure_reason=? WHERE id=?",
            (closed_date, reason, site_id),
        )
        owners = "; ".join(
            f"case {key.rsplit('_', 1)[1]} entry/reporting owner {value.strip()}"
            for key, value in sorted(f.items())
            if key.startswith("entry_owner_") and value.strip()
        )
        store.audit(
            conn,
            "site",
            site_id,
            "closed",
            f"{site['name']} closed {closed_date}: {reason}. "
            "Records retained (1904.33)." + (f" {owners}." if owners else ""),
        )
        return self.redirect(f"/sites/{site_id}")
