"""Hot-work fire watch log, completing the permits register.

29 CFR 1926.352 requires a fire watch for a sufficient period
after hot work where fire might develop
(https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.352);
it sets no number of minutes, so the manager enters the watch
period for each permit — nothing is preselected and the
general-industry period is not assumed.  Each log names the
watcher and the moment work ended; watch-until is computed, the
watch is signed off by name at or after that moment, and who is
overdue is computed at an as-of moment the manager enters, never
from a hidden clock.  One standing log per permit, so a watch is
never counted twice; a permit with an incomplete standing log
cannot close.
"""

from datetime import datetime
from typing import cast

from .common import Connection, Fields, Files, Response, Row, esc
from .fire_watch_actions import (
    _FMT,
    FireWatchActionsMixin,
    _moment,
    _status,
    _until,
    _until_text,
)
from .fire_watch_checks import FireWatchChecksMixin


class FireWatchMixin(FireWatchActionsMixin, FireWatchChecksMixin):
    def _fire_watch(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT fw.*, p.permit_id, p.site, p.location "
                "FROM fire_watches fw JOIN permits p ON p.id=fw.permit_pk "
                "WHERE fw.id=?",
                (pk,),
            ).fetchone(),
        )

    def _fire_watch_rows(self, conn: Connection) -> list[Row]:
        return cast(
            list[Row],
            conn.execute(
                "SELECT fw.*, p.permit_id, p.site, p.location "
                "FROM fire_watches fw JOIN permits p ON p.id=fw.permit_pk "
                "ORDER BY fw.work_ended_at, fw.id"
            ).fetchall(),
        )

    def fire_watch(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        if method == "POST" and f.get("form") == "check":
            return self._fire_watch_check(conn, f)
        if method == "POST":
            return self._fire_watch_create(conn, f)
        return self._fire_watch_page(conn, None)

    def _fire_watch_check(self, conn: Connection, f: Fields) -> Response:
        as_of_text = f.get("as_of", "").strip()
        as_of = _moment(as_of_text)
        if as_of is None:
            return self.html(
                "Fire watch",
                self.errors_block(
                    [
                        (
                            f"as_of '{as_of_text}' is not a valid "
                            "YYYY-MM-DD HH:MM moment; enter the moment "
                            "to check which watches are overdue."
                        )
                    ]
                )
                + "<p><a href='/fire-watch'>Fire watch</a></p>",
            )
        return self._fire_watch_page(conn, as_of)

    def _fire_watch_page(self, conn: Connection, as_of: datetime | None) -> Response:
        rows = self._fire_watch_rows(conn)
        watching = sum(1 for r in rows if _status(r) == "watching")
        completed = sum(1 for r in rows if _status(r) == "completed")
        withdrawn = sum(1 for r in rows if _status(r) == "withdrawn")
        overdue: list[tuple[Row, int]] = []
        if as_of is not None:
            for r in rows:
                if _status(r) != "watching":
                    continue
                until = _until(r)
                if until is not None and until < as_of:
                    overdue.append((r, int((as_of - until).total_seconds() // 60)))
            summary = (
                f"<div class='card'><b>As of {as_of.strftime(_FMT)}:</b> "
                f"watching: {watching} · overdue watches: {len(overdue)} "
                f"· completed: {completed} · withdrawn: {withdrawn}</div>"
            )
        else:
            summary = (
                f"<div class='card'><b>Watching:</b> {watching} · "
                f"completed: {completed} · withdrawn: {withdrawn}. "
                "Enter a moment below to list overdue watches then.</div>"
            )
        body = (
            "<h1>Hot-work fire watch</h1>"
            "<p>29 CFR 1926.352 requires a fire watch for a sufficient "
            "period after hot work; the minutes are the manager's "
            "entered period for each permit, never assumed. "
            "<a href='/permits'>Permits</a> · "
            "<a href='/fire-watch.csv'>Download CSV</a></p>" + summary
        )
        if as_of is not None:
            body += "<h2>Overdue watches</h2>"
            if overdue:
                body += (
                    "<table><tr><th>Permit</th><th>Site</th>"
                    "<th>Watcher</th><th>Watch until</th>"
                    "<th>Overdue</th></tr>"
                )
                for r, minutes in overdue:
                    body += (
                        f"<tr><td><a href='/fire-watch/{r['id']}'>"
                        f"{esc(r['permit_id'])}</a></td>"
                        f"<td>{esc(r['site'])}</td>"
                        f"<td>{esc(r['watcher'])}</td>"
                        f"<td>{_until_text(r)}</td>"
                        f"<td class='overdue'>{minutes} minutes overdue</td></tr>"
                    )
                body += "</table>"
            else:
                body += "<p>No watch is overdue at that moment.</p>"
        body += (
            "<form method='post' class='card'><h2>Check overdue</h2>"
            "<input type='hidden' name='form' value='check'>"
            "<label>As of (YYYY-MM-DD HH:MM)</label><input name='as_of'>"
            "<button>Check</button></form>"
            "<form method='post' class='card'><h2>Log a fire watch</h2>"
            "<label>Hot-work permit ID</label><input name='permit_id'>"
            "<label>Watcher</label><input name='watcher'>"
            "<label>Work ended at (YYYY-MM-DD HH:MM)</label>"
            "<input name='work_ended_at'>"
            "<label>Watch minutes after work (manager-entered)</label>"
            "<input name='watch_minutes'>"
            "<button>Log fire watch</button></form>"
        )
        body += (
            "<table><tr><th>Permit</th><th>Site</th><th>Watcher</th>"
            "<th>Work ended</th><th>Minutes</th><th>Watch until</th>"
            "<th>Status</th></tr>"
        )
        for r in rows:
            body += (
                f"<tr><td><a href='/fire-watch/{r['id']}'>"
                f"{esc(r['permit_id'])}</a></td>"
                f"<td>{esc(r['site'])}</td><td>{esc(r['watcher'])}</td>"
                f"<td>{esc(r['work_ended_at'])}</td>"
                f"<td>{esc(r['watch_minutes'])}</td>"
                f"<td>{_until_text(r)}</td>"
                f"<td>{_status(r)}"
                + (
                    f" at {esc(r['completed_at'])} by {esc(r['completed_by'])}"
                    if r["completed_at"]
                    else ""
                )
                + "</td></tr>"
            )
        body += "</table>"
        return self.html("Fire watch", body)

    def _fire_watch_create(self, conn: Connection, f: Fields) -> Response:
        permit_id = f.get("permit_id", "").strip()
        watcher = f.get("watcher", "").strip()
        ended_text = f.get("work_ended_at", "").strip()
        errors: list[str] = []
        permit: Row | None = None
        if not permit_id:
            errors.append(
                "permit_id is empty; enter it — it is never filled in for you."
            )
        else:
            permit = cast(
                Row | None,
                conn.execute(
                    "SELECT * FROM permits WHERE permit_id=?", (permit_id,)
                ).fetchone(),
            )
            if permit is None:
                errors.append(
                    f"Permit '{permit_id}' is not recorded; issue the "
                    "hot-work permit first, then log its fire watch."
                )
            elif permit["type"] != "hot_work":
                errors.append(
                    f"Permit {permit_id} is a {permit['type']} permit, "
                    "not a hot-work permit; a fire watch log belongs "
                    "to hot work (1926.352)."
                )
            elif permit["state"] == "draft":
                # The lifecycle is draft -> issued: a draft was
                # never issued, so it authorized no hot work for
                # a watch to follow.
                errors.append(
                    f"Permit {permit_id} is draft; it was never "
                    "issued, so no fire watch is logged against it. "
                    "Issue the permit first."
                )
            else:
                standing = conn.execute(
                    "SELECT id FROM fire_watches WHERE permit_pk=? AND withdrawn=0",
                    (permit["id"],),
                ).fetchone()
                if standing is not None:
                    errors.append(
                        f"Permit {permit_id} already has a fire watch "
                        "logged; correct or withdraw that log instead "
                        "of counting the watch twice."
                    )
        if not watcher:
            errors.append("watcher is empty; enter it — it is never filled in for you.")
        if not ended_text:
            errors.append(
                "work_ended_at is empty; enter it — it is never filled in for you."
            )
        elif _moment(ended_text) is None:
            errors.append(
                f"work_ended_at '{ended_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        else:
            future = self.future_event_date_error(ended_text[:10], "work_ended_at")
            if future:
                errors.append(future)
            if permit is not None and permit["type"] == "hot_work":
                life = self._fw_site_life_error(conn, permit["site"], ended_text)
                if life:
                    errors.append(life)
                before = self._fw_before_permit_error(
                    conn, permit["id"], permit_id, ended_text
                )
                if before:
                    errors.append(before)
        minutes = self._fw_minutes(f.get("watch_minutes", "").strip(), errors)
        if permit is not None and permit["type"] == "hot_work":
            two_sites = self._fw_two_sites_error(
                conn, watcher, str(permit["site"]), ended_text, minutes
            )
            if two_sites:
                errors.append(two_sites)
        if errors:
            return self.html(
                "Fire watch",
                self.errors_block(errors)
                + "<p><a href='/fire-watch'>Fire watch</a></p>",
            )
        assert permit is not None
        conn.execute(
            "INSERT INTO fire_watches(permit_pk, watcher, work_ended_at, "
            "watch_minutes) VALUES(?,?,?,?)",
            (permit["id"], watcher, ended_text, minutes),
        )
        return self.redirect("/fire-watch")
