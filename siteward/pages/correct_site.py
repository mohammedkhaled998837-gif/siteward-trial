"""Site deletion correction page."""

from .. import store
from .common import Connection, Fields, Files, PageMixin, Response, esc
from .correct_records_common import identity_key


class CorrectSiteMixin(PageMixin):
    def site_delete(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        site_id: str,
    ) -> Response:
        if method != "POST":
            return self.redirect("/sites")
        site = conn.execute("SELECT name FROM sites WHERE id=?", (site_id,)).fetchone()
        if site is None:
            return self.html(
                "Not found", f"<h1>Site {esc(site_id)} not found</h1>", "404 Not Found"
            )
        # Every register table carrying site_id counts, read from
        # the schema itself: a hand-written list omitted tables
        # such as chemicals, so deleting a site carrying only a
        # chemical reached the foreign key and crashed instead of
        # refusing by name.
        refs = 0
        for table_row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ):
            table = str(table_row["name"])
            quoted = '"' + table.replace('"', '""') + '"'
            columns = {
                str(column["name"])
                for column in conn.execute(f"PRAGMA table_info({quoted})")
            }
            if "site_id" in columns:
                refs += conn.execute(
                    f"SELECT COUNT(*) FROM {quoted} WHERE site_id=?",
                    (site_id,),
                ).fetchone()[0]
        # Permits and equipment items name the site as text and an
        # issued owner report scopes to the site ID as text, so
        # none is counted by the site_id tables above — deleting
        # would leave an open permit or a registered item naming
        # a site that no longer exists, and the item's site-life
        # checks would then find no site and pass anything.
        # Renaming a site already carries both registers with it.
        permits = sum(
            1
            for r in conn.execute("SELECT site FROM permits")
            if identity_key(r["site"] or "") == identity_key(site["name"])
        )
        equipment = sum(
            1
            for r in conn.execute("SELECT site FROM equipment_items")
            if identity_key(r["site"] or "") == identity_key(site["name"])
        )
        issued = conn.execute(
            "SELECT COUNT(*) FROM issued_reports WHERE scope=?", (str(site_id),)
        ).fetchone()[0]
        # Short-term sites keeping records with this site's log
        # name it as text; deleting the holder would leave them
        # pointing at an establishment that no longer exists and
        # their cases on no 300 Log (1904.30).
        dependents = self._shared_log_dependents(conn, int(site_id), site["name"])
        if refs or permits or equipment or issued or dependents:
            attached: list[str] = []
            if refs:
                attached.append(f"{refs} record(s)")
            if permits:
                attached.append(f"{permits} permit(s)")
            if equipment:
                attached.append(f"{equipment} equipment item(s)")
            if issued:
                attached.append(f"{issued} issued report(s)")
            if dependents:
                attached.append(
                    f"{len(dependents)} shared-log site(s) keeping "
                    f"records with its log ({', '.join(dependents)})"
                )
            return self.html(
                "Sites",
                self.errors_block(
                    [
                        f"'{site['name']}' has "
                        + ", ".join(attached)
                        + " attached and cannot be deleted. Rename or "
                        "correct it instead; nothing was deleted."
                    ]
                ),
            )
        conn.execute("DELETE FROM sites WHERE id=?", (site_id,))
        store.audit(
            conn,
            "site",
            site_id,
            "deleted",
            site["name"] if site else "",
            on=self.today_fn(),
        )
        return self.redirect("/sites")
