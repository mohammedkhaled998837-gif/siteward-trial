"""Site lifecycle page, split from site_lifecycle.py move-only."""

from datetime import date
from typing import TYPE_CHECKING

from .. import rules, store
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
)


class SiteLifecyclePageMixin(PageMixin):
    if TYPE_CHECKING:

        @staticmethod
        def _closure_case_name(case: Row) -> str: ...
        def _closure_form(
            self, conn: Connection, site: Row, values: Fields | None = None
        ) -> str: ...
        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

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
                on=self.today_fn(),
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
                    "record of work that happened there can be "
                    "dated after the site closes. "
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
        # A site never closes over people still inside a confined
        # space: a live entry on a permit naming this site with no
        # exit recorded blocks closure until the exit is recorded
        # on the confined-space entries screen.
        inside = conn.execute(
            "SELECT e.entry_id, e.entrants, e.space "
            "FROM confined_entries e JOIN permits p ON p.id=e.permit_pk "
            "WHERE p.site=? AND e.withdrawn=0 AND e.exited_at='' "
            "ORDER BY e.id",
            (site["name"],),
        ).fetchall()
        for entry in inside:
            errors.append(
                f"Confined-space entry {entry['entry_id']} shows "
                f"{entry['entrants']} still inside {entry['space']} "
                "with no exit recorded; record the exit on the "
                "confined-space entries screen before closing "
                f"{site['name']}, so nothing was saved."
            )
        # The same for a visitor still on site: closing over an
        # entry with no sign-out strands it, because a sign-out
        # dated after closure is refused and the gate log would
        # count the visitor present at a closed site forever.
        if closed_date and self.valid_date(closed_date):
            on_site = conn.execute(
                "SELECT entry_id, person_name, entry_at "
                "FROM visitor_entries WHERE site_id=? "
                "AND withdrawn=0 AND departed_at='' "
                "AND substr(entry_at,1,10)<=? ORDER BY id",
                (site_id, closed_date),
            ).fetchall()
            for entry in on_site:
                errors.append(
                    f"Visitor entry {entry['entry_id']} shows "
                    f"{entry['person_name']} still on site since "
                    f"{entry['entry_at']} with no sign-out recorded; "
                    "record the sign-out on the visitors screen "
                    f"before closing {site['name']}, so nothing "
                    "was saved."
                )
        # The same for a lone worker who has not returned safe:
        # closing over the shift strands it, because the return
        # would be dated after closure and Today would keep
        # naming missed check-ins at a closed site.
        if closed_date and self.valid_date(closed_date):
            unreturned = conn.execute(
                "SELECT s.id, s.work_date, s.start_time, w.full_name "
                "FROM lone_worker_shifts s "
                "JOIN workers w ON w.id=s.worker_id "
                "WHERE s.site_id=? AND s.withdrawn=0 "
                "AND s.returned_at='' AND s.work_date<=? ORDER BY s.id",
                (site_id, closed_date),
            ).fetchall()
            for shift in unreturned:
                errors.append(
                    f"Lone shift #{shift['id']} shows "
                    f"{shift['full_name']} working alone on "
                    f"{shift['work_date']} from {shift['start_time']} "
                    "with no safe return recorded; record the return "
                    "on the lone-workers screen before closing "
                    f"{site['name']}, so nothing was saved."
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
                "AND withdrawn=0 AND (death=1 OR inpatient=1 "
                "OR amputation=1 OR loss_of_eye=1) "
                "ORDER BY incident_date",
                (site_id,),
            ).fetchall()
            for case in severe:
                if rules.severe_event_hours(case) is None:
                    continue
                # The window runs from finding out about the
                # severe event: for a late death that is the
                # death date, not the date the incident was
                # learned of (rules.severe_event_anchor).
                anchor = rules.severe_event_anchor(case)
                if anchor is None:
                    continue
                gap = (date.fromisoformat(closed_date) - anchor).days
                if not 0 <= gap <= 1:
                    continue
                if not f.get(f"entry_owner_{case['id']}", "").strip():
                    when = (
                        f"died {case['date_of_death']}"
                        if case["death"]
                        and str(case["date_of_death"]) == anchor.isoformat()
                        and str(case["date_of_death"]) != str(case["learned_date"])
                        else f"learned {case['learned_date']}"
                    )
                    errors.append(
                        f"Severe-event case {self._closure_case_name(case)} "
                        f"({when}) may still "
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
                    on=self.today_fn(),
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
                    on=self.today_fn(),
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
            on=self.today_fn(),
        )
        return self.redirect(f"/sites/{site_id}")
