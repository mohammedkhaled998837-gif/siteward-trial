"""Fire watch detail actions: sign-off, correction, withdraw /
restore and CSV export.  Split from fire_watch.py by job;
FireWatchMixin inherits this.
"""

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from ..importing_common import identity_key
from .common import (
    MOMENT_FMT,
    Connection,
    Fields,
    Files,
    Response,
    Row,
    esc,
    moment,
    parse_moment,
)
from .fire_watch_finish import FireWatchFinishMixin, _status, _until, _until_text

__all__ = ["FireWatchActionsMixin", "_status", "_until", "_until_text"]

_FMT = MOMENT_FMT
_moment = moment


class FireWatchActionsMixin(FireWatchFinishMixin):
    # FireWatchMixin provides these; declared for the type checker.
    def _fire_watch(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _fire_watch_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def lifecycle_error(self, site: Row | None, on_date: str, what: str) -> str:
        raise NotImplementedError

    def _fw_site_life_error(
        self,
        conn: Connection,
        site_name: str,
        ended_text: str,
        what: str = "fire watch",
    ) -> str:
        """Refusal when a watch moment falls outside the site's life.

        Permits name their site in text, so resolve it by identity
        like the permit doors do; a respelled site is the same site.
        """
        site = next(
            (
                row
                for row in conn.execute("SELECT * FROM sites")
                if identity_key(row["name"]) == identity_key(site_name)
            ),
            None,
        )
        return self.lifecycle_error(site, ended_text[:10], what)

    def _fw_before_permit_error(
        self, conn: Connection, permit_pk: object, permit_id: str, ended_text: str
    ) -> str:
        """Refusal when work ended before the hot-work permit starts.

        The watch covers the period after hot work under that
        permit, so a work end earlier than the permit start (the
        usual yesterday typo) never stands; the start minute
        itself stands.
        """
        row = conn.execute(
            "SELECT starts_at FROM permits WHERE id=?", (permit_pk,)
        ).fetchone()
        if row is None:
            return ""
        starts = parse_moment(str(row["starts_at"]))
        ended = _moment(ended_text)
        if starts is None or ended is None or ended >= starts:
            return ""
        return (
            f"work_ended_at {ended_text} is before permit {permit_id} "
            f"starts {starts.strftime(_FMT)}; the fire watch covers "
            "hot work under that permit, so check the permit and "
            "the moment work ended — nothing was saved."
        )

    def _fw_two_sites_error(
        self,
        conn: Connection,
        watcher: str,
        site_name: str,
        ended_text: str,
        minutes: int,
        exclude_id: object = 0,
    ) -> str:
        """Refusal when the watcher already keeps a standing watch
        at another site over the same minutes.

        A watch is the interval [work ended, work ended + watch
        minutes). Adjacent hot-work areas at one site can share a
        watcher, so a same-site overlap stands; a watcher cannot
        be at two sites at once, so an overlapping standing watch
        at a different site is named and nothing is saved. A
        respelled watcher or site is the same person or site.
        """
        ended = _moment(ended_text)
        if not watcher or ended is None or minutes <= 0:
            return ""
        try:
            until = ended + timedelta(minutes=minutes)
        except OverflowError:
            until = datetime.max
        for other in conn.execute(
            "SELECT fw.id, fw.watcher, fw.work_ended_at, "
            "fw.watch_minutes, p.permit_id, p.site FROM fire_watches fw "
            "JOIN permits p ON p.id=fw.permit_pk "
            "WHERE fw.withdrawn=0 ORDER BY fw.work_ended_at, fw.id"
        ).fetchall():
            if other["id"] == exclude_id:
                continue
            if identity_key(str(other["watcher"])) != identity_key(watcher):
                continue
            if identity_key(str(other["site"])) == identity_key(site_name):
                continue
            other_ended = _moment(str(other["work_ended_at"]))
            if other_ended is None:
                continue
            try:
                other_until = other_ended + timedelta(
                    minutes=int(other["watch_minutes"])
                )
            except OverflowError:
                other_until = datetime.max
            if ended < other_until and other_ended < until:
                return (
                    f"{watcher} already keeps the fire watch for "
                    f"permit {other['permit_id']} at {other['site']} "
                    f"from {other_ended.strftime(_FMT)} to "
                    f"{other_until.strftime(_FMT)}; one watcher "
                    f"cannot keep a watch at {site_name} over the "
                    "same minutes — name the watcher who was there, "
                    "so nothing was saved."
                )
        return ""

    if TYPE_CHECKING:

        def _fw_checks_section(self, conn: Connection, watch: Row) -> str:
            raise NotImplementedError

        def _fw_record_check(self, conn: Connection, watch: Row, f: Fields) -> Response:
            raise NotImplementedError

        def _fw_withdraw_check(
            self, conn: Connection, watch: Row, f: Fields, restore: bool
        ) -> Response:
            raise NotImplementedError

        def _fw_correct_check(
            self, conn: Connection, watch: Row, f: Fields
        ) -> Response:
            raise NotImplementedError

    def fire_watch_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        watch = self._fire_watch(conn, pk)
        if watch is None:
            return self.html("Fire watch", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._fire_watch_action(conn, watch, f)
        body = (
            f"<h1>Fire watch — {esc(watch['permit_id'])}</h1>"
            f"<p>Site: {esc(watch['site'])} · {esc(watch['location'])}<br>"
            f"Watcher: {esc(watch['watcher'])}<br>"
            f"Work ended: {esc(watch['work_ended_at'])} · watch "
            f"{esc(watch['watch_minutes'])} minutes · watch until "
            f"{_until_text(watch) or '—'}<br>"
            f"Status: <b>{_status(watch)}</b>"
            + (
                f" at {esc(watch['completed_at'])} by {esc(watch['completed_by'])}"
                if watch["completed_at"]
                else ""
            )
            + (f" ({esc(watch['withdraw_reason'])})" if watch["withdrawn"] else "")
            + "</p>"
            + (
                f"<p>{esc(watch['correction_note'])}</p>"
                if watch["correction_note"]
                else ""
            )
            + "<p><a href='/fire-watch'>All fire watches</a> · "
            "<a href='/permits'>Permits</a></p>"
        )
        if watch["withdrawn"]:
            body += self._fw_form("restore", "Restore fire watch")
        elif not watch["completed_at"]:
            body += (
                "<form method='post' class='card'><h2>Sign off watch</h2>"
                "<input type='hidden' name='form' value='complete'>"
                "<label>Completed at (YYYY-MM-DD HH:MM)</label>"
                "<input name='completed_at'>"
                "<label>Completed by</label><input name='completed_by'>"
                "<button>Sign off</button></form>"
                + self._fw_correct_form(watch)
                + self._fw_form("withdraw", "Withdraw fire watch")
            )
        else:
            body += self._fw_correct_form(watch) + self._fw_form(
                "withdraw", "Withdraw fire watch"
            )
        body += self._fw_checks_section(conn, watch)
        return self.html(f"Fire watch {watch['permit_id']}", body)

    @staticmethod
    def _fw_correct_form(watch: Row) -> str:
        completed = bool(watch["completed_at"])
        title = (
            "Correct watcher / signer spelling"
            if completed
            else "Correct watcher / work end / minutes"
        )
        signer = (
            "<label>Completed by</label>"
            f"<input name='completed_by' value='{esc(watch['completed_by'])}'>"
            if completed
            else ""
        )
        timing = (
            f"<input type='hidden' name='work_ended_at' "
            f"value='{esc(watch['work_ended_at'])}'>"
            f"<input type='hidden' name='watch_minutes' "
            f"value='{esc(watch['watch_minutes'])}'>"
            if completed
            else (
                "<label>Work ended at (YYYY-MM-DD HH:MM)</label>"
                f"<input name='work_ended_at' "
                f"value='{esc(watch['work_ended_at'])}'>"
                "<label>Watch minutes (manager-entered)</label>"
                f"<input name='watch_minutes' "
                f"value='{esc(watch['watch_minutes'])}'>"
            )
        )
        return (
            "<form method='post' class='card'>"
            f"<h2>{title}</h2>"
            "<input type='hidden' name='form' value='correct'>"
            "<label>Watcher</label>"
            f"<input name='watcher' value='{esc(watch['watcher'])}'>"
            + signer
            + timing
            + "<label>Reason</label><input name='reason'>"
            "<label>Actor</label><input name='actor'>"
            "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
            "<button>Correct</button></form>"
        )

    @staticmethod
    def _fw_form(form: str, title: str) -> str:
        inputs = "".join(
            f"<label>{label}</label><input name='{name}'>"
            for name, label in (
                ("reason", "Reason"),
                ("actor", "Actor"),
                ("event_date", "Date (YYYY-MM-DD)"),
            )
        )
        return (
            "<form method='post' class='card'>"
            f"<h2>{title}</h2>"
            f"<input type='hidden' name='form' value='{form}'>"
            + inputs
            + f"<button>{title}</button></form>"
        )

    def _fw_refusal(self, watch: Row, errors: list[str]) -> Response:
        return self.html(
            "Fire watch",
            self.errors_block(errors)
            + f"<p><a href='/fire-watch/{watch['id']}'>Back to fire watch</a></p>",
        )

    def _fire_watch_action(self, conn: Connection, watch: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form == "restore":
            return self._fw_restore(conn, watch, f)
        if watch["withdrawn"]:
            return self._fw_refusal(
                watch,
                [
                    (
                        f"Fire watch for {watch['permit_id']} is withdrawn "
                        f"({watch['withdraw_reason']}); restore it before "
                        "signing off or correcting it."
                    )
                ],
            )
        if form == "record_check":
            return self._fw_record_check(conn, watch, f)
        if form == "withdraw_check":
            return self._fw_withdraw_check(conn, watch, f, restore=False)
        if form == "restore_check":
            return self._fw_withdraw_check(conn, watch, f, restore=True)
        if form == "correct_check":
            return self._fw_correct_check(conn, watch, f)
        if form == "complete":
            return self._fw_complete(conn, watch, f)
        if form == "correct":
            return self._fw_correct(conn, watch, f)
        if form == "withdraw":
            return self._fw_withdraw(conn, watch, f)
        return self._fw_refusal(watch, [f"Unknown form '{form}'."])
