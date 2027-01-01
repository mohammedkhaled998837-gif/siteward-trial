"""sites pages."""

import unicodedata
from datetime import date
from typing import TYPE_CHECKING, cast

from .. import importing, rules, store
from .common import (
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
)
from .sites_form import SitesFormMixin


class SitesMixin(SitesFormMixin):
    if TYPE_CHECKING:
        # Provided by SiteLifecycleMixin in the combined app.
        def _closure_form(
            self, conn: Connection, site: Row, values: Fields | None = None
        ) -> str: ...

    def _save_site(
        self, conn: Connection, f: Fields, site_id: int | None = None
    ) -> str:
        values: list[str | int] = [
            f.get(k, "").strip()
            for k in (
                "name",
                "street_address",
                "city",
                "state",
                "zip",
                "naics_code",
                "industry_description",
                "ein_number",
                "size_code",
                "establishment_type",
            )
        ]
        # A control character (NUL, BEL, ESC, DEL, ...) is not text:
        # canonicalisation strips invisible format characters and
        # collapses whitespace only, so a pasted binary column shift
        # would freeze control bytes into the establishment name --
        # splitting its identity from the same site typed cleanly --
        # and into the address/NAICS/EIN printed on the 300A and the
        # ITA file. Refuse by name; tab is whitespace and allowed.
        # Read the value as typed: strip would hide a trailing
        # VT/FF/NEL and silently record the clean text instead of
        # naming the refusal.
        for label, raw in (
            ("Site name", f.get("name", "")),
            ("Street address", f.get("street_address", "")),
            ("City", f.get("city", "")),
            ("State", f.get("state", "")),
            ("ZIP", f.get("zip", "")),
            ("NAICS code", f.get("naics_code", "")),
            ("Industry description", f.get("industry_description", "")),
            ("EIN", f.get("ein_number", "")),
            ("Shared log holder", f.get("shared_log_with", "")),
            ("Size", f.get("size_code", "")),
            ("Establishment type", f.get("establishment_type", "")),
            (
                "Whether this site is its own establishment",
                f.get("is_establishment", ""),
            ),
            ("Expected duration", f.get("expected_duration", "")),
            ("300 Log arrangement", f.get("log_arrangement", "")),
        ):
            control = next(
                (ch for ch in raw if ch != "\t" and unicodedata.category(ch) == "Cc"),
                None,
            )
            if control is not None:
                return (
                    f"{label} contains the control character "
                    f"U+{ord(control):04X}, which is not text "
                    "— nothing was saved."
                )
        # Size and establishment type carry the ITA codes (size
        # 1/21/22/3, type 1/2/3); a typed value that is not one of
        # its codes must not freeze into the site record to fail
        # at year-end as "not chosen". Empty stays not chosen.
        code_errors = []
        if values[8] and values[8] not in ("1", "21", "22", "3"):
            code_errors.append(
                f"Size '{values[8]}' is not a size category code "
                "(1, 21, 22 or 3 in the ITA file)"
            )
        if values[9] and values[9] not in ("1", "2", "3"):
            code_errors.append(
                f"Establishment type '{values[9]}' is not an "
                "establishment type code (1, 2 or 3 in the ITA file)"
            )
        if code_errors:
            return "; ".join(code_errors) + " — nothing was saved."
        # Stored spelling is canonical (NFC, zero-width removed); a
        # case/zero-width/NFD variant is the same establishment,
        # never a second one splitting its log and rates (1904.30).
        values[0] = importing.canonical_id(cast(str, values[0])).strip()
        # Address, NAICS and EIN print on the 300A summary and the
        # ITA file; cap them like every other form (short fields
        # 300, address and industry description 1000) so a pasted
        # column shift is refused by name instead of stored whole.
        for label, value, limit in (
            ("Street address", values[1], 1000),
            ("City", values[2], 300),
            ("State", values[3], 300),
            ("ZIP", values[4], 300),
            ("NAICS code", values[5], 300),
            ("Industry description", values[6], 1000),
            ("EIN", values[7], 300),
        ):
            if len(cast(str, value)) > limit:
                return (
                    f"{label} is {len(cast(str, value))} characters; "
                    f"the limit is {limit} — nothing was saved."
                )
        # The three determination selects are closed lists read as
        # typed above: an unknown typed value is refused naming it,
        # never trimmed or defaulted into a determination (1904.30).
        if f.get("is_establishment", "").strip() not in ("0", "1"):
            typed = f.get("is_establishment", "").strip()
            named = f" '{typed}'" if typed else ""
            return (
                "Answer whether this site is its own establishment "
                f"for OSHA recordkeeping (1904.30){named} "
                "— nothing was saved."
            )
        values.append(int(f["is_establishment"]))
        opened = f.get("opened_date", "").strip()
        duration = f.get("expected_duration", "").strip()
        arrangement = f.get("log_arrangement", "").strip()
        shared_with = f.get("shared_log_with", "").strip()
        if not opened:
            return (
                "Enter the first month of operation (opening date) — nothing was saved."
            )
        if not self.valid_date(opened):
            return f"Opening date '{opened}' is not a valid date — nothing was saved."
        horizon = store.future_horizon_days(conn)
        if (
            horizon is not None
            and (date.fromisoformat(opened) - self.today_fn()).days > horizon
        ):
            # Only a horizon the user chose in Settings refuses a
            # far planned opening; with none chosen it records as
            # entered.
            return (
                f"Opening date {opened} is more than {horizon} days "
                f"ahead of today ({self.today_fn().isoformat()}), "
                "the future-date horizon you chose in Settings; "
                "that is a likely wrong year, and no record could "
                "be dated before the site opens. Nothing was saved."
            )
        if duration not in ("one_year_or_longer", "short_term"):
            named = f" '{duration}'" if duration else ""
            return (
                "Answer the Expected duration (one year or longer, "
                f"or short-term) for 1904.30{named} "
                "— nothing was saved."
            )
        if arrangement not in ("own_log", "shared_log"):
            named = f" '{arrangement}'" if arrangement else ""
            return (
                "Answer the 300 Log arrangement (own log or shared "
                f"log) for 1904.30{named} — nothing was saved."
            )
        if duration == "one_year_or_longer" and arrangement == "shared_log":
            return (
                "An establishment expected to operate one year or "
                "longer keeps a separate 300 Log (1904.30); a "
                "shared log is only for short-term establishments "
                "— nothing was saved."
            )
        if arrangement == "shared_log" and not shared_with:
            return (
                "Name the establishment whose log this site's "
                "records are kept with — nothing was saved."
            )
        if arrangement == "shared_log":
            holder = store.site_by_name(conn, shared_with)
            if holder is None or holder["id"] == site_id:
                return (
                    f"'{shared_with}' is not an existing "
                    "establishment whose log this site's records "
                    "can be kept with (1904.30) — create it first "
                    "or name another. Nothing was saved."
                )
            if holder["log_arrangement"] == "shared_log":
                return (
                    f"'{shared_with}' itself keeps a shared log "
                    f"with {holder['shared_log_with']}; name the "
                    "establishment that keeps the log. "
                    "Nothing was saved."
                )
            # A spelling variant names the stored establishment;
            # keep the stored spelling so the shared log resolves.
            shared_with = holder["name"]
            if site_id:
                old = conn.execute(
                    "SELECT name FROM sites WHERE id=?", (site_id,)
                ).fetchone()
                dependents = (
                    self._shared_log_dependents(conn, site_id, old["name"])
                    if old
                    else []
                )
                if dependents:
                    # Chaining the holder to another log would
                    # leave the dependents pointing at an
                    # establishment that prints no log, and their
                    # cases would vanish from every 300 Log and
                    # ITA file (1904.30).
                    return (
                        f"{', '.join(dependents)} keep(s) records "
                        f"with '{old['name']}'s log (1904.30), so "
                        f"'{old['name']}' cannot itself become a "
                        "shared-log site — its dependents' cases "
                        "would appear on no 300 Log. Point each "
                        "dependent at the establishment that keeps "
                        "the log first. Nothing was saved."
                    )
        if arrangement == "own_log":
            shared_with = ""
        values += [opened, duration, arrangement, shared_with]
        if not values[0]:
            return "Site name is required."
        if len(cast(str, values[0])) > 300:
            return (
                f"Site name is {len(cast(str, values[0]))} characters; "
                "the limit is 300 — nothing was saved."
            )
        key = importing.identity_key(cast(str, values[0]))
        dupe = next(
            (
                s
                for s in conn.execute("SELECT id, name FROM sites")
                if importing.identity_key(s["name"].strip()) == key
                and s["id"] != site_id
            ),
            None,
        )
        if dupe:
            return (
                f"A site named '{dupe['name']}' already exists; "
                "correct that record instead of creating a "
                "second establishment — nothing was saved."
            )
        if site_id:
            old_site = conn.execute(
                "SELECT opened_date, closed_date FROM sites WHERE id=?",
                (site_id,),
            ).fetchone()
            if (
                old_site
                and old_site["closed_date"]
                and opened > old_site["closed_date"]
            ):
                # Closing before opening is refused at closure;
                # correcting the opening afterwards must not
                # leave the site closed before it opened.
                return (
                    f"Opening date {opened} is after this site "
                    f"closed {old_site['closed_date']}; an "
                    "establishment cannot close before it opens. "
                    "Reopen the site first or keep an opening "
                    "date on or before the closure. "
                    "Nothing was saved."
                )
            if old_site and opened != (old_site["opened_date"] or ""):
                # No record can predate opening, so moving the
                # opening later must not strand records already
                # dated before it.
                stranded = store.site_records_outside(conn, site_id, opened=opened)
                if stranded:
                    return (
                        f"Opening date {opened} would leave "
                        f"{len(stranded)} existing record(s) at "
                        f"{values[0]} dated before opening "
                        f"(earliest: {stranded[0][0]} "
                        f"{stranded[0][1]}); no record of work "
                        "that happened there can predate "
                        "the site's opening. Correct those records "
                        "or keep an opening date on or before them. "
                        "Nothing was saved."
                    )
        cols = (
            "name,street_address,city,state,zip,naics_code,"
            "industry_description,ein_number,size_code,"
            "establishment_type,is_establishment,opened_date,"
            "expected_duration,log_arrangement,shared_log_with"
        )
        if site_id:
            old = conn.execute(
                "SELECT name FROM sites WHERE id=?", (site_id,)
            ).fetchone()
            conn.execute(
                f"UPDATE sites SET {','.join(c + '=?' for c in cols.split(','))} "
                "WHERE id=?",
                [*values, site_id],
            )
            if old and old["name"] != values[0]:
                # Permits, equipment items and shared-log
                # references name the site as text; they follow
                # the rename (identity variants included) instead
                # of naming a site that no longer exists, which
                # would also drop the item out of every site-life
                # check that looks its site up by name.
                for permit in conn.execute("SELECT id, site FROM permits").fetchall():
                    if importing.identity_key(permit["site"]) == importing.identity_key(
                        old["name"]
                    ):
                        conn.execute(
                            "UPDATE permits SET site=? WHERE id=?",
                            (values[0], permit["id"]),
                        )
                for item in conn.execute(
                    "SELECT id, site FROM equipment_items"
                ).fetchall():
                    if importing.identity_key(item["site"]) == importing.identity_key(
                        old["name"]
                    ):
                        conn.execute(
                            "UPDATE equipment_items SET site=? WHERE id=?",
                            (values[0], item["id"]),
                        )
                for other in conn.execute(
                    "SELECT id, shared_log_with FROM sites WHERE shared_log_with<>''"
                ).fetchall():
                    if importing.identity_key(
                        other["shared_log_with"]
                    ) == importing.identity_key(old["name"]):
                        conn.execute(
                            "UPDATE sites SET shared_log_with=? WHERE id=?",
                            (values[0], other["id"]),
                        )
        else:
            conn.execute(
                f"INSERT INTO sites({cols}) VALUES({','.join('?' * len(values))})",
                values,
            )
        return ""

    def sites(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
    ) -> Response:
        error = ""
        if method == "POST":
            error = self._save_site(conn, f)
            if not error:
                return self.redirect("/sites")
        rows = "".join(
            f"<tr><td><a href='/sites/{s['id']}'>{esc(s['name'])}</a></td>"
            f"<td>{esc(s['city'])}, {esc(s['state'])}</td>"
            f"<td>{esc(s['naics_code'])}</td>"
            f"<td>{'yes' if s['is_establishment'] else 'no'}</td>"
            f"<td>{esc(s['opened_date'])}</td>"
            f"<td>{'closed ' + esc(s['closed_date']) if s['closed_date'] else 'open'}"
            "</td></tr>"
            for s in conn.execute("SELECT * FROM sites ORDER BY name")
        )
        body = (
            "<h1>Sites (establishments)</h1>"
            "<p>OSHA records are kept per establishment "
            f"(<a href='{rules.ECFR_1904}/subpart-D'>1904.30</a>). "
            "Address, NAICS and EIN go on the 300A summary and the ITA "
            "file; enter them here once.</p>"
        )
        if error:
            body += self.errors_block([error])
        body += (
            f"<div class='card'><table><tr><th>Name</th><th>City, state</th>"
            f"<th>NAICS</th><th>Own establishment</th><th>Opened</th>"
            f"<th>Status</th></tr>{rows}</table></div>"
            f"<form method='post' class='card'><h2>Add a site</h2>"
            f"{self._site_form()}<button>Add site</button></form>"
        )
        return self.html("Sites", body)

    def site_edit(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        site_id: str,
    ) -> Response:
        site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            return self.html("Not found", "<h1>Site not found</h1>", "404 Not Found")
        error = ""
        if method == "POST":
            before = dict(site)
            error = self._save_site(conn, f, int(site_id))
            if not error:
                after = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (site_id,)
                ).fetchone()
                changes = [
                    f"{k} {before[k]} -> {after[k]}"
                    for k in before
                    if k != "id" and before[k] != after[k]
                ]
                if not changes:
                    # A resubmitted edit form (second window,
                    # double submit) is not a correction: refuse
                    # by name instead of writing a false
                    # "edited / no fields changed" history line.
                    error = (
                        f"Site '{after['name']}' already stands "
                        "with these values; nothing was changed."
                    )
                else:
                    store.audit(
                        conn,
                        "site",
                        site_id,
                        "edited",
                        "; ".join(changes),
                        on=self.today_fn(),
                    )
                    return self.redirect("/sites")
            site = conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        body = f"<h1>{esc(site['name'])}</h1>"
        if error:
            body += self.errors_block([error])
        edits = conn.execute(
            "SELECT event_date, detail FROM audit_log WHERE "
            "entity='site' AND entity_id=? AND event='edited' "
            "ORDER BY event_date, id",
            (site_id,),
        ).fetchall()
        if edits:
            body += (
                "<div class='card'><h2>Corrections</h2>"
                + "".join(
                    f"<div>corrected {esc(e['event_date'])}: {esc(e['detail'])}</div>"
                    for e in edits
                )
                + "</div>"
            )
        if site["closed_date"]:
            body += (
                f"<div class='warn'><b>Closed "
                f"{esc(site['closed_date'])}:</b> "
                f"{esc(site['closure_reason'])}. Records are "
                "retained and stay in period totals; new hours, "
                "inspections, and cases dated after closure are "
                "refused. Retention duties continue for 5 years "
                "following the year the records cover "
                "(1904.33).</div>"
            )
        body += (
            f"<form method='post' class='card'>{self._site_form(site)}"
            "<button>Save site</button></form>"
        )
        if site["closed_date"]:
            body += f"""
        <form method='post' action='/sites/{site["id"]}/reopen' class='card'>
        <h2>Reopen this establishment</h2>
        <label>Reason for reopening</label><input name='reason' required>
        <button>Reopen site</button></form>"""
        else:
            body += self._closure_form(conn, site)
        body += (
            f"<form method='post' action='/sites/{site['id']}/delete' "
            "class='card'><p>Delete this site — only possible when "
            "no records are attached, and it cannot be undone "
            "from the screen.</p>"
            "<button>Delete site</button></form>"
        )
        return self.html(site["name"], body)
