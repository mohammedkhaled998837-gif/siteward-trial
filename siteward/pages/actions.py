"""actions pages."""

from typing import cast

from .. import forms as formlib
from .. import store
from .action_form_common import ActionFormMixin, fetch_site
from .common import Connection, Fields, Files, Response, Row, esc


class ActionsMixin(ActionFormMixin):
    def actions(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        today = self.today_fn().isoformat()
        view = q.get("view", "open")
        # Read as typed: a present blank view is a choice never
        # made, and a control character in the typed view would be
        # invisible in the refusal. Name the blank view, or the
        # field and character code; tab stays whitespace. Absence
        # alone opens the open list.
        problem = None
        if "view" in q:
            problem = self._control_char("View", view)
            if problem is None and not view.strip(" \t"):
                problem = (
                    "Typed view is blank view; use open, overdue "
                    "or all, or leave it out of the address. "
                    "No actions are shown."
                )
        if problem is not None:
            return self.html(
                "Actions",
                "<h1>Corrective actions</h1>" + self.errors_block([problem]),
                "400 Bad Request",
            )
        views = {
            "open": "a.status='open'",
            "overdue": "a.status='open' AND a.due_date<?",
            "all": "1=1",
        }
        if view not in views:
            # Never fall back to the open list in silence: the
            # manager would read it as the list they asked for.
            return self.html(
                "Actions",
                "<h1>Corrective actions</h1>"
                + self.errors_block(
                    [
                        (
                            f"view '{view}' is not a view; use open, "
                            "overdue or all. No actions are shown."
                        )
                    ]
                ),
                "400 Bad Request",
            )
        where = views[view]
        params = (today,) if view == "overdue" else ()
        rows = ""
        for a in conn.execute(
            "SELECT a.*, s.name site_name FROM actions a "
            "JOIN sites s ON s.id=a.site_id WHERE "
            + where
            + " ORDER BY a.due_date, a.id",
            params,
        ):
            css = "overdue" if a["status"] == "open" and a["due_date"] < today else ""
            rows += (
                f"<tr><td><a href='/actions/{a['id']}'>{esc(a['title'])}</a></td>"
                f"<td>{esc(a['site_name'])}</td><td>{esc(a['owner'])}</td>"
                f"<td class='{css}'>{esc(a['due_date'])}</td>"
                f"<td>{esc(a['status'])}</td></tr>"
            )
        body = (
            "<h1>Corrective actions</h1>"
            "<p><a href='/actions?view=open'>Open</a> · "
            "<a href='/actions?view=overdue'>Overdue</a> · "
            "<a href='/actions?view=all'>All</a> · "
            "<a href='/actions/new'>New action</a></p>"
            "<div class='card'><table><tr><th>Action</th><th>Site</th>"
            f"<th>Owner</th><th>Due</th><th>Status</th></tr>{rows}</table></div>"
        )
        return self.html("Actions", body)

    def action_new(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        # A typed link is read as typed: a ghost or malformed id
        # is refused by name here, never silently shown as a blank
        # unlinked form; Arabic-Indic digits read canonically.
        linked_rows: dict[str, Row | None] = {}
        linked_ids: dict[str, str] = {}
        link_errors: list[str] = []
        for field, table, noun in (
            ("observation_id", "observations", "Observation"),
            ("incident_id", "incidents", "Injury case"),
        ):
            typed = q.get(field, "")
            if not typed:
                linked_rows[field] = None
                linked_ids[field] = ""
                continue
            canonical = formlib.canonical_whole_number(typed)
            row = None
            if canonical is not None and len(canonical.lstrip("0")) <= 18:
                row = conn.execute(
                    f"SELECT * FROM {table} WHERE id=?", (int(canonical),)
                ).fetchone()
            if row is None:
                link_errors.append(
                    f"{noun} '{typed}' does not exist; no form is "
                    "shown for a link to a record that is not there."
                )
            elif row["withdrawn"]:
                # Live work must not stand on a withdrawn source:
                # withdrawing an observation with a live action is
                # refused for the same reason, so no form is shown
                # to create that state from the other side either.
                link_errors.append(
                    f"{noun} #{typed} is withdrawn; restore it "
                    "before creating a corrective action that "
                    "answers it. No form is shown."
                )
            linked_rows[field] = row
            linked_ids[field] = canonical or ""
        if link_errors and method != "POST":
            return self.html(
                "New action",
                "<h1>New corrective action</h1>" + self.errors_block(link_errors),
                "400 Bad Request",
            )
        observation = linked_rows["observation_id"]
        incident = linked_rows["incident_id"]
        error = ""
        if method == "POST":
            title, owner, errors = self._action_form_head(
                f, owner_required="Owner (a named person) is required."
            )
            posted_ids: dict[str, str] = {}
            for field, table, noun in (
                ("observation_id", "observations", "Observation"),
                ("incident_id", "incidents", "Injury case"),
            ):
                linked = f.get(field, "").strip()
                canonical = formlib.canonical_whole_number(linked)
                posted_ids[field] = canonical or ""
                row = (
                    conn.execute(
                        f"SELECT site_id, withdrawn FROM {table} WHERE id=?",
                        (int(canonical),),
                    ).fetchone()
                    if canonical is not None and len(canonical.lstrip("0")) <= 18
                    else None
                )
                if linked and row is None:
                    errors.append(
                        f"{noun} #{linked} does not exist; the "
                        "action was not linked to a record that is "
                        "not there. Nothing was saved."
                    )
                elif row is not None and row["withdrawn"]:
                    errors.append(
                        f"{noun} #{linked} is withdrawn; a live "
                        "corrective action cannot answer a withdrawn "
                        "record — restore it first, or create the "
                        "action unlinked. Nothing was saved."
                    )
                elif row is not None and f.get("site_id"):
                    # The linked record happened at its own site; an
                    # action saved at another site would count and be
                    # effectiveness-checked where it never happened.
                    chosen = conn.execute(
                        "SELECT id, name FROM sites WHERE id=?",
                        (f["site_id"],),
                    ).fetchone()
                    if chosen is not None and int(row["site_id"]) != int(chosen["id"]):
                        home = conn.execute(
                            "SELECT name FROM sites WHERE id=?",
                            (row["site_id"],),
                        ).fetchone()
                        errors.append(
                            f"{noun} #{linked} was recorded at "
                            f"{home['name'] if home else 'another site'}, "
                            f"not {chosen['name']}; the action belongs "
                            "at the site of the record it answers. "
                            "Nothing was saved."
                        )
            self._action_due_errors(f, errors, invalid_suffix="")
            self._action_linked_due_errors(
                conn,
                f.get("due_date", ""),
                (
                    ("Observation", posted_ids["observation_id"]),
                    ("Injury case", posted_ids["incident_id"]),
                ),
                errors,
            )
            if not f.get("site_id"):
                errors.append("Choose a site.")
            site = fetch_site(conn, f["site_id"]) if f.get("site_id") else None
            if f.get("site_id") and site is None:
                errors.append(
                    f"Site #{f['site_id']} does not exist — "
                    "choose an existing site from the list. "
                    "Nothing was saved."
                )
            elif site is not None and site["closed_date"]:
                errors.append(
                    f"{site['name']} is closed "
                    f"({site['closed_date']}); a new corrective "
                    "action at a closed establishment is refused "
                    "— transfer remaining work to an open site."
                )
            elif (
                site is not None
                and f.get("due_date")
                and self.valid_date(f["due_date"])
            ):
                problem = self.lifecycle_error(site, f["due_date"], "corrective action")
                if problem:
                    errors.append(problem)
            duplicate_action = None
            if not errors:
                duplicate_action = self.find_duplicate_action(
                    conn, title, owner, f["site_id"], f["due_date"]
                )
                self._duplicate_action_errors(
                    f, duplicate_action, errors, verb="create"
                )
            if errors:
                error = self.errors_block(errors)
            else:
                cur = conn.execute(
                    "INSERT INTO actions(title,description,site_id,owner,"
                    "due_date,observation_id,incident_id,created_date) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (
                        title,
                        f.get("description", "").strip(),
                        f["site_id"],
                        owner,
                        f["due_date"],
                        posted_ids["observation_id"] or None,
                        posted_ids["incident_id"] or None,
                        self.today_fn().isoformat(),
                    ),
                )
                store.log_action(
                    conn,
                    cast(int, cur.lastrowid),
                    "assigned",
                    f"Owner {owner}, due {f['due_date']}",
                    on=self.today_fn(),
                )
                if duplicate_action is not None:
                    store.audit(
                        conn,
                        "action",
                        cur.lastrowid,
                        "separate action confirmed",
                        f"Identical to open action "
                        f"#{duplicate_action['id']}; created as "
                        "separate because: " + f["duplicate_action_reason"].strip(),
                        on=self.today_fn(),
                    )
                return self.redirect(f"/actions/{cur.lastrowid}")
        site_id = ""
        prefill = ""
        if observation:
            site_id = observation["site_id"]
            prefill = observation["description"]
        if incident:
            site_id = incident["site_id"]
            prefill = (
                f"Follow up case {incident['case_number']}: {incident['description']}"
            )
        body = (
            "<h1>New corrective action</h1>"
            + error
            + f"""
        <form method='post' class='card'>
        <input type='hidden' name='observation_id'
        value='{esc(linked_ids["observation_id"])}'>
        <input type='hidden' name='incident_id'
        value='{esc(linked_ids["incident_id"])}'>
        <label>What must be done</label>
        <input name='title' required value='{esc(prefill)}'>
        <label>Detail</label><textarea name='description'></textarea>
        <label>Site</label><select name='site_id' required>
        {self.site_options(conn, site_id, choose=True)}</select>
        <label>Owner (named person)</label><input name='owner' required>
        <label>Due date</label><input type='date' name='due_date' required>
        <label><input type='checkbox' name='confirm_duplicate_action'
        value='1'> An identical open action exists but this is
        genuinely separate work</label>
        <label>Why it is separate work (required only then)</label>
        <input name='duplicate_action_reason'>
        <button>Assign action</button></form>"""
        )
        return self.html("New action", body)
