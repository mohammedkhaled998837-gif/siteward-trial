"""site lifecycle pages."""

import unicodedata

from .. import rules
from .common import (
    Connection,
    Fields,
    Row,
    esc,
)
from .site_lifecycle_page import SiteLifecyclePageMixin


class SiteLifecycleMixin(SiteLifecyclePageMixin):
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
            "AND (learned_date!='' OR death=1) AND (recordable=1 OR death=1 "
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
                if rules.severe_event_hours(c) is not None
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
