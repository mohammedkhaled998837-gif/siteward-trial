"""Shared response and form helpers for the local web UI."""

from collections.abc import Iterable
from datetime import date
from typing import cast
from urllib.parse import quote

from .. import importing, store
from .common import (
    Connection,
    Fields,
    PageMixin,
    Response,
    Row,
    esc,
    page,
)


def withdraw_restore_form(form: str, heading: str) -> str:
    """Withdraw/restore card over the reason/actor/event_date fields.

    ``form`` is "withdraw" or "restore" and also names the button;
    ``heading`` is each register's exact card heading. The fields
    and labels are the ones every register has always shown.
    """
    return (
        f"<form method='post' class='card'><h2>{heading}</h2>"
        f"<input type='hidden' name='form' value='{form}'>"
        "<label>Reason</label><input name='reason'>"
        "<label>Actor</label><input name='actor'>"
        "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
        f"<button>{form.capitalize()}</button></form>"
    )


class AppHelpersMixin(PageMixin):
    # -- response helpers -------------------------------------------------
    def html(self, title: str, body: str, status: str = "200 OK") -> Response:
        return (
            status,
            [("Content-Type", "text/html; charset=utf-8")],
            page(
                title,
                body,
                getattr(self, "_csrf", ""),
                getattr(self, "_page_path", "/"),
            ),
        )

    def redirect(self, location: str) -> Response:
        return "303 See Other", [("Location", location)], b""

    def download(self, filename: str, text: str) -> Response:
        return (
            "200 OK",
            [
                ("Content-Type", "text/csv; charset=utf-8"),
                ("Content-Disposition", f'attachment; filename="{quote(filename)}"'),
            ],
            text.encode("utf-8"),
        )

    # -- shared fragments -------------------------------------------------
    def setup_warnings(self, conn: Connection) -> str:
        warnings = []
        if not store.get_setting(conn, "rule_set"):
            warnings.append(
                "Choose the country / recordkeeping regime in "
                "<a href='/settings'>Settings</a>."
            )
        if not store.get_setting(conn, "company_name"):
            warnings.append(
                "Enter the company legal name in "
                "<a href='/settings'>Settings</a> (needed on the "
                "300A and ITA file)."
            )
        if not store.get_setting(conn, "import_date_format"):
            warnings.append(
                "Choose the import date format in "
                "<a href='/settings'>Settings</a> — slash dates "
                "are never guessed."
            )
        if not store.get_setting(conn, "hours_grain"):
            warnings.append(
                "Choose how hours are supplied (per worker or "
                "per site) in <a href='/settings'>Settings</a>."
            )
        if conn.execute("SELECT COUNT(*) FROM sites").fetchone()[0] == 0:
            warnings.append(
                "Create your sites (establishments) under <a href='/sites'>Sites</a>."
            )
        if not warnings:
            return ""
        return (
            "<div class='warn'><b>Setup still needed:</b><ul>"
            + "".join(f"<li>{w}</li>" for w in warnings)
            + "</ul></div>"
        )

    def site_options(
        self,
        conn: Connection,
        selected: object = "",
        include_all: bool = False,
        choose: bool = False,
    ) -> str:
        opts = ""
        if choose:
            opts += "<option value=''>— choose —</option>"
        if include_all:
            opts += (
                f"<option value='all'"
                f"{' selected' if selected == 'all' else ''}>"
                "All sites</option>"
            )
        for s in conn.execute("SELECT * FROM sites ORDER BY name"):
            sel = " selected" if str(s["id"]) == str(selected) else ""
            opts += f"<option value='{s['id']}'{sel}>{esc(s['name'])}</option>"
        return opts

    def company_options(self, conn: Connection, selected: object = "") -> str:
        opts = "<option value=''>— no company assigned —</option>"
        for c in conn.execute(
            "SELECT * FROM companies ORDER BY (kind='own') DESC, name"
        ):
            sel = " selected" if str(c["id"]) == str(selected) else ""
            ended = f" (ended {c['ended_date']})" if c["ended_date"] else ""
            opts += (
                f"<option value='{c['id']}'{sel}>"
                f"{esc(c['name'])} ({esc(c['kind'])}){ended}</option>"
            )
        return opts

    def errors_block(self, errors: Iterable[object]) -> str:
        return (
            "<div class='err'><b>Nothing was saved. Fix these:</b><ul>"
            + "".join(f"<li>{esc(e)}</li>" for e in errors)
            + "</ul></div>"
        )

    @staticmethod
    def valid_date(value: object) -> bool:
        if not isinstance(value, str):
            return False
        try:
            return date.fromisoformat(value).isoformat() == value
        except (TypeError, ValueError):
            return False

    def lifecycle_error(self, site: Row | None, on_date: str, what: str) -> str:
        """Refusal text when a dated entry falls outside site life."""
        if site is None:
            return ""
        if on_date and not self.valid_date(on_date):
            return f"{what} date '{on_date}' is not a valid date."
        opened = site["opened_date"] or ""
        if opened and on_date and on_date < opened:
            return (
                f"{site['name']} opened {opened}; a {what} dated "
                f"{on_date}, before opening, is refused — it would "
                "back-fill an earlier period."
            )
        if store.site_is_closed(site, on_date):
            return (
                f"{site['name']} is closed ({site['closed_date']}); "
                f"a new {what} dated after closure is refused."
            )
        return ""

    @staticmethod
    def round_read_only(insp: Row) -> bool:
        return bool(insp["withdrawn"]) or insp["review_status"] in (
            "submitted",
            "superseded",
            "withdrawn",
        )

    def round_refusal(self, insp: Row) -> Response:
        return self.html(
            "Inspection",
            self.errors_block(
                [
                    (
                        f"Version {insp['version']} is "
                        f"{insp['review_status'] or 'withdrawn'} and preserved "
                        "read-only; correct it only through the current version "
                        "or a new return."
                    )
                ]
            ),
        )

    def log_site_ids(self, conn: Connection, site: Row) -> tuple[Row | None, list[Row]]:
        """Establishment whose log holds this site, plus shared sites."""
        if site["log_arrangement"] == "shared_log":
            main = store.site_by_name(conn, site["shared_log_with"])
            return main, []
        shared = conn.execute(
            "SELECT * FROM sites WHERE log_arrangement='shared_log' "
            "AND shared_log_with=? ORDER BY name",
            (site["name"],),
        ).fetchall()
        return site, shared

    def log_cases(self, conn: Connection, start: str, end: str, site: Row) -> list[Row]:
        main, shared = self.log_site_ids(conn, site)
        cases: list[Row] = []
        for holder in [main, *list(shared)]:
            if holder is not None:
                cases.extend(store.recordable_cases(conn, start, end, holder["id"]))
        return sorted(cases, key=lambda c: (c["incident_date"], c["id"]))

    def shared_log_refusal(
        self, conn: Connection, site: Row, year: object, what: str
    ) -> Response:
        main, _shared = self.log_site_ids(conn, site)
        main_link = (
            f"<p><a href='/year?site={main['id']}&amp;year={year}'>"
            f"Open {esc(main['name'])} year-end forms</a></p>"
            if main is not None
            else ""
        )
        return self.html(
            what,
            (
                f"<h1>{esc(what)} — shared log</h1><div class='warn'>"
                f"<b>{esc(site['name'])}</b> is a short-term establishment "
                f"whose records are kept with the 300 Log of "
                f"<b>{esc(site['shared_log_with'])}</b> (1904.30), so no "
                f"separate {esc(what)} is produced for it; its cases "
                "appear on that establishment's log, summary, and ITA "
                f"files.</div>{main_link}"
            ),
        )

    def find_duplicate_action(
        self,
        conn: Connection,
        title: str,
        owner: str,
        site_id: object,
        due_date: str,
        exclude_id: object = None,
    ) -> Row | None:
        """The identical open action, if one exists.

        Sameness ignores case, zero-width characters, NFC/NFD
        spelling and extra spaces: the same open action respelled
        is still the same action.
        """

        def action_key(value: str) -> str:
            return " ".join(importing.identity_key(value).split())

        sql = (
            "SELECT id, title, owner FROM actions WHERE "
            "status='open' AND site_id=? AND due_date=? "
        )
        params: list[object] = [site_id, due_date]
        if exclude_id is not None:
            sql += "AND id<>? "
            params.append(exclude_id)
        sql += "ORDER BY id"
        for row in conn.execute(sql, params):
            if action_key(row["title"]) == action_key(title) and action_key(
                row["owner"]
            ) == action_key(owner):
                return cast(Row, row)
        return None

    def site_target(
        self, conn: Connection, fields: Fields, errors: list[str]
    ) -> Row | None:
        """The site a correction moves a record to, or None with
        the refusal named in errors: a cleared site is never
        filled back in, and a ghost site is refused by number."""
        if not fields.get("site_id"):
            errors.append("Choose a site — a cleared site is not filled back in.")
            return None
        target = conn.execute(
            "SELECT * FROM sites WHERE id=?", (fields["site_id"],)
        ).fetchone()
        if target is None:
            errors.append(
                f"Site #{fields['site_id']} does not exist — choose "
                "an existing site from the list. Nothing was "
                "saved."
            )
        return cast(Row | None, target)

    def _shared_log_dependents(
        self, conn: Connection, site_id: object, site_name: str
    ) -> list[str]:
        """Short-term sites keeping their records with this site's
        log (1904.30), matched by name identity so a spelling
        variant still counts as the same holder."""
        key = importing.identity_key(site_name)
        return [
            r["name"]
            for r in conn.execute(
                "SELECT id, name, shared_log_with FROM sites "
                "WHERE log_arrangement='shared_log' ORDER BY name"
            )
            if r["id"] != site_id
            and importing.identity_key(r["shared_log_with"] or "") == key
        ]
