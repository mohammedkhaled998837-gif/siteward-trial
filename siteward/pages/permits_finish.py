"""Permit close and cancel pages.

Split from permits.py by job: list, issue, and import stay there;
the close/cancel finish flow lives here. PermitsMixin inherits
this mixin, so the close and cancel routes are unchanged.
"""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast

from .. import importing, store
from .common import Connection, Fields, Files, PageMixin, Response, Row

# Typed view of a helper not annotated in its own module yet;
# the signature is the one the helper implements.
permit_datetime = cast(
    Callable[[str, str, Callable[[str], None]], datetime | None],
    importing._permit_datetime,
)


class PermitsFinishMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by CorrectRecordsMixin earlier in the app MRO.
        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

    def permit_close(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        permit_pk: str,
    ) -> Response:
        return self._permit_finish(conn, f, permit_pk, "close")

    def permit_cancel(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        permit_pk: str,
    ) -> Response:
        return self._permit_finish(conn, f, permit_pk, "cancel")

    def _permit_finish(
        self, conn: Connection, f: Fields, permit_pk: str, verb: str
    ) -> Response:
        """Close or cancel an open permit, with reason + actual time.

        Cancelling is its own screen verb for every permit type: the
        record is retained in state cancelled (confined-space:
        cancelled_retained, 1926.1205(e)(1)/(f)), never deleted and
        never recorded as a plain close.
        """
        p: Row | None = conn.execute(
            "SELECT * FROM permits WHERE id=?", (int(permit_pk),)
        ).fetchone()
        reason = f.get("reason", "").strip()
        at_field = "closed_at" if verb == "close" else "cancelled_at"
        closed_at = f.get(at_field, "").strip()
        errors: list[str] = []
        if p is None:
            errors.append("Permit not found.")
        elif p["state"] not in ("issued", "open", "suspended"):
            errors.append(
                f"{p['permit_id']} is already {p['state']}; "
                "a closed permit is never reopened — issue "
                "a new permit referencing it."
            )
        if not reason:
            errors.append(f"A written {verb} reason is required.")
        elif len(reason) > 10000:
            # The same close-note limit issue/import enforce: the
            # reason is stored as the close note on a permit that
            # is never reopened, so an over-limit paste would be
            # preserved whole with no screen correction.
            errors.append(
                f"The {verb} reason is too long: {len(reason)} "
                "characters; the limit is 10000, so nothing was "
                "saved."
            )
        elif control := self._control_char(
            f"The {verb} reason", f.get("reason", ""), True
        ):
            # As typed, not stripped: strip() would hide a
            # trailing VT/FF/NEL, and a closed permit is never
            # reopened to correct its close note.
            errors.append(control)
        closed_dt: datetime | None = None
        if not closed_at:
            errors.append(f"Enter the actual {at_field} date-time.")
        else:
            # A timezone offset is named, never compared against
            # the naive stored times (that used to error);
            # permit times are site-local.
            closed_dt = permit_datetime(closed_at, at_field, errors.append)
        horizon = store.future_horizon_days(conn)
        if (
            closed_dt is not None
            and horizon is not None
            and (closed_dt.date() - self.today_fn()).days > horizon
        ):
            # The actual finish time is a recorded date, refused
            # far ahead only past a horizon the user chose in
            # Settings; not an OSHA closure deadline.
            errors.append(
                f"{at_field} {closed_at} is more than {horizon} "
                "days ahead of today, the future-date horizon "
                "you chose in Settings — that is a likely wrong "
                "year for the actual finish time, so nothing "
                "was saved."
            )
        if not errors and verb == "close" and p is not None:
            # Closing before the permit starts is a wrong time,
            # named with both times; cancelling before the start
            # stays legitimate (rain called the work off).
            def ignore(_msg: str) -> None:
                return None

            starts_dt = permit_datetime(p["starts_at"], "starts_at", ignore)
            if starts_dt is None:
                # Stored before offsets were refused: compare the
                # entered wall time, never crash on it.
                from datetime import datetime as _dt

                try:
                    starts_dt = _dt.fromisoformat(p["starts_at"]).replace(tzinfo=None)
                except ValueError:
                    starts_dt = None
            if (
                starts_dt is not None
                and closed_dt is not None
                and closed_dt < starts_dt
            ):
                errors.append(
                    f"closed_at {closed_at} is before starts_at "
                    f"{p['starts_at']} — a permit cannot close "
                    "before it starts; nothing was saved."
                )
        if (
            not errors
            and verb == "close"
            and p is not None
            and p["type"] == "hot_work"
            and p["work_ended_at"]
        ):
            minutes = store.get_setting(conn, "hot_work_fire_watch_minutes")
            if not minutes.isdigit():
                errors.append(
                    "Hot-work fire-watch period is not set — choose "
                    "it in Settings; closure never assumes a period."
                )
            else:
                from datetime import datetime as _dt

                try:
                    # Stored before offsets were refused: the
                    # entered wall time is the evidence.
                    work_ended = _dt.fromisoformat(p["work_ended_at"]).replace(
                        tzinfo=None
                    )
                except ValueError:
                    work_ended = None
                    errors.append(
                        f"work_ended_at '{p['work_ended_at']}' "
                        "recorded on this permit is not an ISO "
                        "date-time, so the fire watch cannot be "
                        "checked; nothing was saved."
                    )
                if work_ended is not None and closed_dt is not None:
                    watch_end = work_ended + timedelta(minutes=int(minutes))
                    if closed_dt < watch_end:
                        errors.append(
                            f"Fire watch ends "
                            f"{watch_end.isoformat()}; closing at "
                            f"{closed_at} is before the fire watch "
                            "is complete."
                        )
        if not errors and verb == "close" and p is not None and p["type"] == "hot_work":
            # A standing fire-watch log that nobody signed off
            # blocks closure by name, rechecked here at the final
            # step: the watch the manager logged must be complete,
            # not merely past its minutes.
            watch = conn.execute(
                "SELECT * FROM fire_watches WHERE permit_pk=? "
                "AND withdrawn=0 AND completed_at=''",
                (p["id"],),
            ).fetchone()
            if watch is not None:
                from datetime import datetime as _dt

                try:
                    until = _dt.strptime(
                        watch["work_ended_at"], "%Y-%m-%d %H:%M"
                    ) + timedelta(minutes=int(watch["watch_minutes"]))
                    until_text = until.strftime("%Y-%m-%d %H:%M")
                except OverflowError:
                    until_text = "after 9999-12-31 23:59"
                except ValueError:
                    until_text = watch["work_ended_at"]
                errors.append(
                    f"Fire watch log for {p['permit_id']} stands "
                    f"incomplete: watcher {watch['watcher']} watches "
                    f"until {until_text} and nobody signed the watch "
                    "off; sign it off on the fire watch page before "
                    "closing the permit."
                )
        if errors:
            return self.html(
                "Permits",
                self.errors_block(errors) + "<p><a href='/permits'>Permits</a></p>",
            )
        assert p is not None  # the errors return above covers a missing permit
        # Confined-space completion/cancellation is a cancellation
        # retained a year (1926.1205(e)(1)/(f)), not a plain close.
        if p["type"] == "confined_space":
            state = "cancelled_retained"
        elif verb == "cancel":
            state = "cancelled"
        else:
            state = "closed"
        conn.execute(
            "UPDATE permits SET state=?, closed_at=?, close_note=? "
            "WHERE id=? AND state IN ('issued','open','suspended')",
            (state, closed_at, reason, p["id"]),
        )
        conn.execute(
            "INSERT INTO permit_events(permit_id,event,at,note) VALUES(?,?,?,?)",
            (p["id"], state, closed_at, reason),
        )
        store.audit(
            conn, "permit", p["permit_id"], state, f"closed_at: {closed_at} — {reason}"
        )
        return self.redirect("/permits")
