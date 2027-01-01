"""companies page."""

import unicodedata
from datetime import date
from typing import TYPE_CHECKING

from .. import forms as formlib
from .. import store
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .companies_figures import CompanyFiguresData


class CompaniesPageMixin(PageMixin):
    if TYPE_CHECKING:

        def _company_figures(
            self,
            conn: Connection,
            start: str,
            end: str,
            site_id: int | None = None,
            include_names: bool = True,
        ) -> CompanyFiguresData: ...

        def _companies_html(
            self, data: CompanyFiguresData, heading: str, scope: str = "all sites"
        ) -> str: ...

        def _company_errors(
            self, conn: Connection, f: Fields, exclude_id: object = None
        ) -> tuple[list[str], str, str]: ...

    def _companies_body(self, conn: Connection, q: Fields) -> str:
        today: date = self.today_fn()
        start: str = q.get("start") or today.replace(day=1).isoformat()
        end: str = q.get("end") or today.isoformat()
        site_param = q.get("site", "all")
        # A typed period/site is read as typed and refused by name;
        # substituting the current month or all sites would show
        # figures for a period/site the manager never chose.
        errors: list[str] = list(self._address_errors)
        # Guard as typed, before any trimming: canonicalising the
        # site number strips a whitespace control character (VT,
        # FF, NEL) at either end, so a poisoned site value would
        # silently show that site's figures; in a period date the
        # character is invisible in the refusal. Name the field
        # and the character code instead. Tab stays whitespace.
        poisoned: set[str] = set()
        for field in ("start", "end", "site"):
            typed = q.get(field) or ""
            bad = next(
                (ch for ch in typed if ch != "\t" and unicodedata.category(ch) == "Cc"),
                None,
            )
            if bad is not None:
                poisoned.add(field)
                errors.append(
                    f"Typed {field} contains control character "
                    f"U+{ord(bad):04X}, which is not text; "
                    "no company figures are shown."
                )
            elif field in q and not typed.strip(" \t"):
                # Present but blank is typed, not absent: refusing
                # by name beats substituting the current month or
                # all sites for a choice never made.
                poisoned.add(field)
                errors.append(
                    f"Typed {field} is blank {field}; choose a "
                    f"{field} or leave it out of the address; "
                    "no company figures are shown."
                )
        for field, value in (("start", start), ("end", end)):
            if field not in poisoned and not self.valid_date(value):
                errors.append(
                    f"Period {field} '{value}' is not a valid date "
                    "(YYYY-MM-DD); no company figures are shown."
                )
        if (
            "start" not in poisoned
            and "end" not in poisoned
            and self.valid_date(start)
            and self.valid_date(end)
            and end < start
        ):
            errors.append(
                f"Period start {start} is after end {end}; the period "
                "is reversed, so no company figures are shown."
            )
        site_id: int | None = None
        if "site" not in poisoned and site_param not in ("all", ""):
            canonical = formlib.canonical_whole_number(site_param)
            site_id = int(canonical) if canonical is not None else None
            if (
                site_id is None
                or conn.execute(
                    "SELECT id FROM sites WHERE id=?", (site_id,)
                ).fetchone()
                is None
            ):
                errors.append(
                    f"Site '{site_param}' does not exist / is not a "
                    "site number; no company figures are shown."
                )
                site_id = None
        error = self.errors_block(errors) if errors else ""
        body = "<h1>Companies</h1>" + error + self.setup_warnings(conn)
        body += f"""
        <form method='get' class='card noprint'>
        <label>Site</label><select name='site'>
        {self.site_options(conn, site_param, include_all=True)}</select>
        <div class='grid'><div><label>Period start</label>
        <input type='date' name='start' value='{esc(start)}'></div>
        <div><label>Period end</label>
        <input type='date' name='end' value='{esc(end)}'></div></div>
        <button>Show company figures</button></form>"""
        if not errors:
            data = self._company_figures(conn, start, end, site_id)
            scope = "all sites"
            if site_id:
                row = conn.execute(
                    "SELECT name FROM sites WHERE id=?", (site_id,)
                ).fetchone()
                scope = f"{row['name']} site" if row else "all sites"
            body += self._companies_html(
                data,
                f"Hours, cases and rates by company — {start} to {end}",
                scope,
            )
        body += """
        <form method='post' action='/companies' class='card'>
        <h2>Add a company</h2>
        <p>Your own company and each subcontractor company. Create the
        company here first, then assign workers to it on the roster
        import (<code>company</code> column) or on a worker's edit
        screen.</p>
        <label>Company name (max 300 characters)</label><input name='name' required 
        maxlength='300'>
        <label>Kind</label><select name='kind' required>
          <option value=''>— choose —</option>
          <option value='own'>Own company</option>
          <option value='subcontractor'>Subcontractor</option></select>
        <label>Contact (max 300 characters)</label><input name='contact' 
        maxlength='300'>
        <label>Scope of work (max 1000 characters)</label><input name='scope' 
        maxlength='1000'>
        <button>Add company</button></form>"""
        for c in conn.execute(
            "SELECT * FROM companies ORDER BY (kind='own') DESC, name"
        ):
            n_workers = conn.execute(
                "SELECT COUNT(*) FROM workers WHERE company_id=?", (c["id"],)
            ).fetchone()[0]
            ended = (
                f"<p><b>Engagement ended {esc(c['ended_date'])}:</b> "
                f"{esc(c['ended_reason'])} — records are retained."
                "</p>"
                if c["ended_date"]
                else ""
            )
            lifecycle = (
                f"""<form method='post'
                action='/companies/{c["id"]}/reopen'>
                <label>Reason for reopening</label>
                <input name='reason' required>
                <button>Reopen engagement</button></form>"""
                if c["ended_date"]
                else f"""<form method='post' action='/companies/{c["id"]}/end'>
                <label>Engagement ended date</label>
                <input type='date' name='ended_date' required>
                <label>Reason</label><input name='reason' required>
                <button>End engagement (records retained)</button>
                </form>"""
            )
            worker_opts = "".join(
                f"<option value='{esc(w['employee_id'])}'>"
                f"{esc(w['full_name'])} ({esc(w['employee_id'])}, "
                f"{esc(w['employment_type'])})</option>"
                for w in conn.execute("SELECT * FROM workers ORDER BY full_name")
            )
            assign_form = (
                f"<form method='post' action='/companies/{c['id']}/assign'>"
                "<label>Assign a worker to this company</label>"
                f"<select name='employee_id'>{worker_opts}</select>"
                "<button>Assign worker</button></form>"
                if worker_opts
                else ""
            )
            own_selected = " selected" if c["kind"] == "own" else ""
            sub_selected = " selected" if c["kind"] == "subcontractor" else ""
            body += f"""
            <div class='card'><h2>{esc(c["name"])} ({esc(c["kind"])})</h2>
            <p>{n_workers} worker(s) assigned · contact
            {esc(c["contact"] or "(none recorded)")} · scope
            {esc(c["scope"] or "(none recorded)")}</p>{ended}
            <form method='post' action='/companies/{c["id"]}/edit'>
            <label>Company name</label>
            <input name='name' required value='{esc(c["name"])}'>
            <label>Kind</label><select name='kind'>
              <option value='own'{own_selected}>Own company</option>
              <option value='subcontractor'{sub_selected}>Subcontractor</option>
            </select>
            <label>Contact</label>
            <input name='contact' value='{esc(c["contact"])}'>
            <label>Scope of work</label>
            <input name='scope' value='{esc(c["scope"])}'>
            <button>Save company correction</button></form>
            {assign_form}{lifecycle}</div>"""
        return body

    def companies(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST":
            errors, name, kind = self._company_errors(conn, f)
            if errors:
                return self.html(
                    "Companies",
                    self.errors_block(errors) + self._companies_body(conn, q),
                )
            cur = conn.execute(
                "INSERT INTO companies(name,kind,contact,scope) VALUES(?,?,?,?)",
                (name, kind, f.get("contact", "").strip(), f.get("scope", "").strip()),
            )
            store.audit(
                conn,
                "company",
                cur.lastrowid,
                "created",
                f"{name} ({kind}) contact "
                f"{f.get('contact', '').strip() or '(none)'} "
                f"scope {f.get('scope', '').strip() or '(none)'}",
                on=self.today_fn(),
            )
            return self.redirect("/companies")
        return self.html("Companies", self._companies_body(conn, q))

    def subcontractors_redirect(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        return self.redirect("/companies")
