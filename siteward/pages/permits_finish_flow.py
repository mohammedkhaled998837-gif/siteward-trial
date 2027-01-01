"""Permit close and cancel pages.

Split from permits.py by job: list, issue, and import stay there;
the close/cancel finish flow lives here. PermitsMixin inherits
this mixin, so the close and cancel routes are unchanged.
"""

from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast

from .. import importing, store
from ..importing_permits import crane_certificate_error
from .common import Connection, Fields, Files, PageMixin, Response, Row

# Typed view of a helper not annotated in its own module yet;
# the signature is the one the helper implements.
permit_datetime = cast(
    Callable[[str, str, Callable[[str], None]], datetime | None],
    importing._permit_datetime,
)


class PermitsFinishFlowMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by CorrectRecordsMixin earlier in the app MRO.
        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

        # Provided by PermitsImportMixin in the combined app.
        def _crane_expiry(
            self, conn: Connection
        ) -> dict[str, list[tuple[str, str]]]: ...

        def _duplicate_permit_error(
            self,
            conn: Connection,
            candidate: dict[str, str],
            earlier: Iterable[dict[str, str]] | None = None,
        ) -> str | None: ...

    @staticmethod
    def _permit_candidate(p: Row) -> dict[str, str]:
        return {
            k: str(p[k] or "")
            for k in (
                "permit_id",
                "type",
                "site",
                "location",
                "company_id",
                "issued_by",
                "starts_at",
                "ends_at",
                "state",
                "workers",
                "controls",
            )
        }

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
        elif p["state"] == "draft" and verb == "close":
            # A draft was never issued, so there is no work to
            # close; cancelling it is the way out of the register.
            errors.append(
                f"{p['permit_id']} is still draft; it was never "
                "issued, so it cannot be closed — cancel the "
                "draft instead, with the reason."
            )
        elif p["state"] not in ("draft", "issued", "open", "suspended"):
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
        if not errors and p is not None and p["type"] == "hot_work":
            # A standing fire-watch log that nobody signed off
            # blocks closure and cancellation by name, rechecked
            # here at the final step: cancelling after the hot
            # work ended must not orphan the unsigned watch.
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
                    f"{'closing' if verb == 'close' else 'cancelling'} "
                    "the permit."
                )
        if not errors and p is not None and p["type"] == "confined_space":
            # A confined-space permit never finishes over people
            # still inside: an open entry on this permit blocks
            # close and cancel alike until the exit is recorded
            # on the entry screen (1926.1205(e)(1) cancellation
            # is for completed or suspended operations).
            inside = conn.execute(
                "SELECT entry_id, entrants FROM confined_entries "
                "WHERE permit_pk=? AND withdrawn=0 AND exited_at='' "
                "ORDER BY id",
                (p["id"],),
            ).fetchall()
            for entry in inside:
                errors.append(
                    f"{p['permit_id']} cannot {verb} while entry "
                    f"{entry['entry_id']} shows {entry['entrants']} "
                    "still inside with no exit recorded; record "
                    "the exit on the confined-space entries screen "
                    "first, so nothing was saved."
                )
            # The same people-inside state backdated: a finish
            # moment before a recorded exit finishes the permit
            # while the entrants were still in the space.
            # Finishing in the exit minute itself stands.
            if closed_dt is not None:
                exited = conn.execute(
                    "SELECT entry_id, entrants, exited_at "
                    "FROM confined_entries "
                    "WHERE permit_pk=? AND withdrawn=0 AND exited_at!='' "
                    "ORDER BY id",
                    (p["id"],),
                ).fetchall()
                for entry in exited:
                    from datetime import datetime as _dt

                    try:
                        exit_dt = _dt.fromisoformat(
                            str(entry["exited_at"]).replace(" ", "T")
                        ).replace(tzinfo=None)
                    except ValueError:
                        continue
                    if closed_dt.replace(tzinfo=None) < exit_dt:
                        errors.append(
                            f"{p['permit_id']} cannot {verb} at "
                            f"{closed_at} before entry "
                            f"{entry['entry_id']} shows "
                            f"{entry['entrants']} exited at "
                            f"{entry['exited_at']}; the entrants were "
                            "still inside at that moment, so nothing "
                            "was saved."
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
            "WHERE id=? AND state IN ('draft','issued','open','suspended')",
            (state, closed_at, reason, p["id"]),
        )
        conn.execute(
            "INSERT INTO permit_events(permit_id,event,at,note) VALUES(?,?,?,?)",
            (p["id"], state, closed_at, reason),
        )
        store.audit(
            conn,
            "permit",
            p["permit_id"],
            state,
            f"closed_at: {closed_at} — {reason}",
            on=self.today_fn(),
        )
        return self.redirect("/permits")

    def permit_extend(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        permit_pk: str,
    ) -> Response:
        """Extend an open permit to a later entered end, with reason.

        The issuer enters the new end; no validity is preselected
        or invented. The old end, new end, and reason stay in the
        permit history, and the morning list follows the new end.
        """
        p: Row | None = conn.execute(
            "SELECT * FROM permits WHERE id=?", (int(permit_pk),)
        ).fetchone()
        reason = f.get("reason", "").strip()
        ends_at = f.get("ends_at", "").strip()
        errors: list[str] = []
        if p is None:
            errors.append("Permit not found.")
        elif p["state"] not in ("issued", "open", "suspended"):
            errors.append(
                f"{p['permit_id']} is already {p['state']}; "
                "a finished permit is never extended — issue "
                "a new permit referencing it."
            )
        if not reason:
            errors.append("A written extension reason is required.")
        elif control := self._control_char(
            "The extension reason", f.get("reason", ""), True
        ):
            errors.append(control)
        new_dt: datetime | None = None
        if not ends_at:
            errors.append("Enter the new ends_at date-time.")
        else:
            new_dt = permit_datetime(ends_at, "ends_at", errors.append)
        if p is not None and new_dt is not None and not errors:

            def ignore(_msg: str) -> None:
                return None

            old_dt = permit_datetime(p["ends_at"], "ends_at", ignore)
            if old_dt is not None and old_dt.date() < self.today_fn():
                # The entered end has already passed: extending
                # now would retroactively cover the days since
                # it expired, when no permit authorized the work.
                # Ending today itself still extends.
                errors.append(
                    f"{p['permit_id']} ended at {p['ends_at']}, "
                    f"before today {self.today_fn().isoformat()}; "
                    "an expired permit is never extended — issue "
                    "a new permit referencing it. Nothing was saved."
                )
            if old_dt is not None and new_dt <= old_dt:
                errors.append(
                    f"New ends_at {ends_at} is not later than the "
                    f"current end {p['ends_at']} — an extension "
                    "moves the end later, so nothing was saved."
                )
            # Same site-life rule as issuing: an extension never
            # authorizes work after the establishment closed.
            # Ending on the closure day itself stands, like a
            # permit starting that day.
            site = conn.execute(
                "SELECT closed_date FROM sites WHERE name=?", (p["site"],)
            ).fetchone()
            if (
                site is not None
                and site["closed_date"]
                and new_dt.date().isoformat() > site["closed_date"]
            ):
                errors.append(
                    f"site '{p['site']}' is closed "
                    f"({site['closed_date']}); extending "
                    f"{p['permit_id']} to {ends_at} would authorize "
                    "work after the establishment closed — reopen "
                    "the site first if that closure was wrong. "
                    "Nothing was saved."
                )
            # An extension is new authorization, like extending
            # past a site closure above: it never authorizes work
            # after the permit's company, or a named worker's
            # company, ended its engagement. Ending on the
            # engagement's last day itself stands, as a permit
            # starting that day does; a permit that started before
            # the end may still be recorded and stands named until
            # closed, but it is not prolonged past the end.
            new_day = new_dt.date().isoformat()
            ended_by: dict[str, tuple[str, str]] = {}
            for row in conn.execute(
                "SELECT name, ended_date FROM companies "
                "WHERE ended_date<>'' AND ended_date<?",
                (new_day,),
            ):
                if importing.identity_key(str(row["name"])) == importing.identity_key(
                    str(p["company_id"] or "")
                ):
                    ended_by[str(row["name"])] = (str(row["ended_date"]), "")
            named = {
                importing.identity_key(entry)
                for entry in str(p["workers"] or "").split(";")
                if entry.strip()
            }
            for row in conn.execute(
                "SELECT w.employee_id, c.name, c.ended_date FROM workers w "
                "JOIN companies c ON c.id=w.company_id "
                "WHERE c.ended_date<>'' AND c.ended_date<?",
                (new_day,),
            ):
                if importing.identity_key(str(row["employee_id"])) in named:
                    ended_by.setdefault(
                        str(row["name"]),
                        (str(row["ended_date"]), str(row["employee_id"])),
                    )
            for name, (ended_date, worker_id) in ended_by.items():
                who = f" naming worker {worker_id} of" if worker_id else " of"
                errors.append(
                    f"company '{name}' ended its engagement "
                    f"{ended_date}; extending {p['permit_id']}{who} "
                    f"that company to {ends_at} would authorize work "
                    "after its engagement ended — reopen the "
                    "engagement first if that ending was wrong. "
                    "Nothing was saved."
                )
            # Same identity rule as issuing and correcting: an
            # extension must not make this standing permit
            # identical to another standing one, or one permit
            # would count twice in the open count.
            candidate = self._permit_candidate(p)
            candidate["ends_at"] = ends_at
            duplicate = self._duplicate_permit_error(conn, candidate)
            if duplicate:
                errors.append(duplicate)
            if p["type"] == "lifting":
                # Same certificate rule as issuing: the extension
                # must not carry the operator past the expiry of
                # the certificate covering the permit window.
                starts_dt = permit_datetime(p["starts_at"], "starts_at", ignore)
                if starts_dt is not None:
                    crane = self._crane_expiry(conn)
                    for worker in str(p["workers"]).split(";"):
                        intervals = crane.get(worker.strip())
                        if not intervals:
                            continue
                        problem = crane_certificate_error(
                            intervals,
                            starts_dt.date().isoformat(),
                            new_dt.date().isoformat(),
                        )
                        if problem:
                            errors.append(problem)
                            break
        if errors:
            return self.html(
                "Permits",
                self.errors_block(errors) + "<p><a href='/permits'>Permits</a></p>",
            )
        assert p is not None
        conn.execute(
            "UPDATE permits SET ends_at=? WHERE id=? "
            "AND state IN ('issued','open','suspended')",
            (ends_at, p["id"]),
        )
        conn.execute(
            "INSERT INTO permit_events(permit_id,event,at,note) VALUES(?,?,?,?)",
            (p["id"], "extended", ends_at, f"from {p['ends_at']}: {reason}"),
        )
        store.audit(
            conn,
            "permit",
            p["permit_id"],
            "extended",
            f"ends_at {p['ends_at']} -> {ends_at} — {reason}",
            on=self.today_fn(),
        )
        return self.redirect("/permits")
