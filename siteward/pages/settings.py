"""settings pages."""

from .. import rules, store
from .common import Connection, Fields, Files, Response, esc
from .control_chars import control_char_error as _control_char
from .settings_handover import SettingsHandoverMixin
from .settings_save import SettingsSaveMixin

__all__ = ["SettingsMixin", "_control_char"]


class SettingsMixin(SettingsHandoverMixin, SettingsSaveMixin):
    def settings(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        if method == "POST" and f.get("form") not in (None, "", "handover"):
            # Two POST doors share this page: the general settings
            # form (no form field) and the handover form
            # (form=handover). Any other typed value must not fall
            # through to the settings door in silence, saving
            # settings fields while handover fields are ignored.
            return self.html(
                "Settings",
                self.errors_block(
                    [
                        (
                            f"form '{f.get('form')}' is not a form on this "
                            "page; the forms are the general settings form "
                            "(no form value) and the handover form "
                            "(form=handover). Nothing was saved."
                        )
                    ]
                )
                + "<p><a href='/settings'>Settings</a></p>",
            )
        if method == "POST" and f.get("form") == "handover":
            return self._settings_handover(conn, f)
        if method == "POST":
            return self._settings_save(conn, f)
        rule = store.get_setting(conn, "rule_set")
        fmt = store.get_setting(conn, "import_date_format")
        grain = store.get_setting(conn, "hours_grain")
        allocation = store.get_setting(conn, "hours_allocation")
        trir_num = store.get_setting(conn, "trir_numerator")
        # Only the redirect after a real save carries saved=1; any
        # other typed value claims a save that never happened, so
        # refuse it by name instead of showing the banner. Read as
        # typed: a present blank saved value is refused naming the
        # blank, never silently the plain page, and a control
        # character is refused naming its code, never invisibly.
        saved = q.get("saved")
        saved_error = None
        if saved is not None:
            saved_error = _control_char("saved", saved)
            if saved_error is None and not saved.strip(" \t"):
                saved_error = (
                    "saved '' is blank; a blank saved value is not a "
                    "saved confirmation and nothing was saved by "
                    "opening this page."
                )
            elif saved_error is None and saved != "1":
                saved_error = (
                    f"saved '{saved}' is not a saved confirmation; "
                    "nothing was saved by opening this page."
                )
        if saved_error is not None:
            return self.html(
                "Settings",
                self.errors_block([saved_error])
                + "<p><a href='/settings'>Settings</a></p>",
                "400 Bad Request",
            )
        body = "<h1>Settings</h1>"
        if saved == "1":
            body += "<div class='ok'>Settings saved.</div>"
        body += f"""
        <form method='post' class='card'>
        <label>Country / recordkeeping regime</label>
        <select name='rule_set' required>
          <option value=''>— choose —</option>
          <option value='US-OSHA-1904'{" selected" if rule == "US-OSHA-1904" else ""}>
            United States — OSHA 29 CFR 1904</option>
        </select>
        <p class='small'>The recordability questions, OSHA forms 300/300A/301
        and the ITA file are this regime's rules
        (<a href='{rules.ECFR_1904}'>29 CFR Part 1904</a>).</p>
        <label>Company legal name</label>
        <input name='company_name' maxlength='300' value='{
            esc(store.get_setting(conn, "company_name"))
        }'>
        <label>Import date format for slash dates</label>
        <select name='import_date_format' required>
          <option value=''>— choose —</option>
          <option value='DMY'{
            " selected" if fmt == "DMY" else ""
        }>Day first — DD/MM/YYYY</option>
          <option value='MDY'{
            " selected" if fmt == "MDY" else ""
        }>Month first — MM/DD/YYYY</option>
        </select>
        <p class='small'>ISO dates (YYYY-MM-DD) are always accepted. Slash
        dates are read only in the format chosen here, never guessed.</p>
        <label>How hours are supplied</label>
        <select name='hours_grain' required>
          <option value=''>— choose —</option>
          <option value='worker'{
            " selected" if grain == "worker" else ""
        }>One row per worker per period</option>
          <option value='site'{
            " selected" if grain == "site" else ""
        }>One row per site per period</option>
        </select>
        <label>Cross-month hours allocation</label>
        <select name='hours_allocation'>
          <option value=''>— choose —</option>
          <option value='by_day'{" selected" if allocation == "by_day" else ""}>
            Split a cross-month period by calendar days in each month</option>
          <option value='period_start'{
            " selected" if allocation == "period_start" else ""
        }>
            Count the whole period in its start month</option>
          <option value='month_end'{" selected" if allocation == "month_end" else ""}>
            Hours are supplied ending at month end (cross-month rows refused)</option>
        </select>
        <p class='small'>A hours period crossing a month boundary
        (for example 25 January to 7 February) cannot be assigned to
        one month without a method. Until you choose, reports flag
        such periods and leave their share unallocated rather than
        counting the whole period in its start month. The chosen
        method is written in every report it affects.</p>
        <label>TRIR numerator (headline total recordable rate)</label>
        <select name='trir_numerator'>
          <option value=''>— choose —</option>
          <option value='HIJ'{" selected" if trir_num == "HIJ" else ""}>
            Columns H + I + J (OSHA forms-package worksheet)</option>
          <option value='GHIJ'{" selected" if trir_num == "GHIJ" else ""}>
            Columns G + H + I + J, including deaths (OSHA enforcement
            directive FAP 01-00-008)</option>
        </select>
        <p class='small'>OSHA sources differ on whether deaths (column G)
        are in the TRIR numerator. Until you choose, the month-end report
        shows both, labelled, whenever there is a death; deaths are always
        shown separately.</p>
        <label>Safety manager (issues monthly/quarterly/annual reports)</label>
        <input name='safety_manager_name'
        value='{esc(store.current_manager(conn))}'>
        <label>Safety manager effective from</label>
        <input type='date' name='safety_manager_since'
        value='{esc(store.get_setting(conn, "safety_manager_since"))}'>
        <p class='small'>Who the safety manager is, is your company's
        process; Part 1904 does not govern it. Reports already issued
        keep the name that issued them. Use the handover form below
        when the manager changes.</p>
        <label>Training alert horizon (days) — your choice, no default</label>
        <input name='training_alert_horizon_days' inputmode='numeric'
        value='{esc(store.get_setting(conn, "training_alert_horizon_days"))}'>
        <label><input type='checkbox' name='clear_training_alert_horizon_days'
        value='1'> Clear the horizon (back to not set)</label>
        <p class='small'>How far ahead expiring training is flagged.
        No OSHA section sets this; until you choose, Training asks
        instead of assuming.</p>
        <label>Future-date horizon (days) — your choice, no default</label>
        <input name='future_date_horizon_days' inputmode='numeric'
        value='{esc(store.get_setting(conn, "future_date_horizon_days"))}'>
        <label><input type='checkbox' name='clear_future_date_horizon_days'
        value='1'> Clear the future-date horizon (back to not set)</label>
        <p class='small'>How far ahead a recorded or planned date may
        lie before it is refused as a likely wrong year. No OSHA
        section sets this; until you choose, no date is refused for
        being too far ahead, so a planned opening years out records
        as entered.</p>
        <label>Hot-work fire watch after work ends (minutes)</label>
        <input name='hot_work_fire_watch_minutes' inputmode='numeric'
        value='{esc(store.get_setting(conn, "hot_work_fire_watch_minutes"))}'>
        <label><input type='checkbox' name='clear_hot_work_fire_watch_minutes'
        value='1'> Clear the fire watch (back to not set)</label>
        <p class='small'>Construction 1926.352 requires a fire watch
        for a sufficient period; the 30 minutes in general-industry
        1910.252 is yours to adopt or not — never preselected.</p>
        <button>Save settings</button></form>"""
        # A cleared first entry leaves a blank tenure row until
        # the next manager is recorded into it; a blank row is
        # no manager, never a current tenure in the history.
        tenure = conn.execute(
            "SELECT * FROM manager_tenure WHERE name<>'' ORDER BY effective_from, id"
        ).fetchall()
        if tenure:
            body += (
                "<div class='card'><h2>Safety manager history</h2>"
                "<ul>"
                + "".join(
                    f"<li>{esc(t['name'])} — from "
                    f"{esc(t['effective_from'])}"
                    + (
                        f" to {esc(t['effective_to'])}"
                        if t["effective_to"]
                        else " (current)"
                    )
                    + (f"; {esc(t['reason'])}" if t["reason"] else "")
                    + "</li>"
                    for t in tenure
                )
                + "</ul></div>"
            )
        open_owned = []
        if store.current_manager(conn):
            open_owned = conn.execute(
                "SELECT a.*, s.name site_name FROM actions a JOIN sites s "
                "ON s.id=a.site_id WHERE a.status='open' AND a.owner=? "
                "ORDER BY a.due_date",
                (store.current_manager(conn),),
            ).fetchall()
        owned_list = (
            "".join(
                f"<li><a href='/actions/{a['id']}'>{esc(a['title'])}</a> — "
                f"{esc(a['site_name'])}, due {esc(a['due_date'])}</li>"
                for a in open_owned
            )
            or "<li>None.</li>"
        )
        body += f"""
        <form method='post' class='card'>
        <input type='hidden' name='form' value='handover'>
        <h2>Safety manager handover</h2>
        <p>Current manager: <b>{
            esc(store.current_manager(conn)) or "(not recorded)"
        }</b>.
        Open actions they own:</p><ul>{owned_list}</ul>
        <label>New safety manager</label>
        <input name='new_manager_name' required>
        <label>Effective date</label>
        <input type='date' name='effective_date' required>
        <label>Reason</label><input name='reason' required>
        <label>Open actions owned by the outgoing manager</label>
        <select name='reassign_open_actions' required>
          <option value=''>— choose —</option>
          <option value='yes'>Reassign them to the new manager</option>
          <option value='no'>Leave owners as they are</option>
        </select>
        <p class='small'>Issued reports, certifications, and closed
        actions keep their original names; nothing is renamed
        backwards.</p>
        <button>Record handover</button></form>"""
        return self.html("Settings", body)
