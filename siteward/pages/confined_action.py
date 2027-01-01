"""Confined-space entry actions, split from
confined_actions.py by job; ConfinedActionsMixin inherits
this, so the combined class is unchanged.
"""

from typing import TYPE_CHECKING

from .. import store
from ..importing_common import identity_key
from .common import Connection, Fields, PageMixin, Response, Row
from .confined_helpers import _attendant_conflicts, _inside_conflicts, _moment


class ConfinedActionMixin(PageMixin):
    if TYPE_CHECKING:
        # Provided by ConfinedActionsMixin / ConfinedMixin.
        def _confined_site_error(
            self, conn: Connection, site_name: str, day: str, what: str
        ) -> str: ...

        def _confined_rows(self, conn: Connection) -> list[Row]: ...

        def _confined_readings(self, conn: Connection, pk: object) -> list[Row]: ...

        def _duplicate_live_entry(
            self,
            conn: Connection,
            permit_pk: object,
            values: dict[str, str],
            entrants: list[str],
            notes: str,
            readings: list[tuple[str, str, str, str, str, str, str]],
            exclude_pk: object = None,
        ) -> str: ...

    def _confined_action(self, conn: Connection, entry: Row, f: Fields) -> Response:
        form = f.get("form", "")
        errors: list[str] = []
        if form == "exit":
            exited_at = f.get("exited_at", "").strip()
            actor = f.get("actor", "").strip()
            exited = _moment(exited_at)
            entered = _moment(entry["entered_at"])
            if entry["withdrawn"] or entry["exited_at"]:
                errors.append("this entry is not open; exit is not recorded twice.")
            if exited is None:
                errors.append(
                    f"exited_at '{exited_at}' is not a valid YYYY-MM-DD HH:MM moment."
                )
            else:
                future = self.future_event_date_error(exited_at[:10], "exited_at")
                if future:
                    errors.append(future)
            if exited is not None and entered is not None and exited < entered:
                errors.append("exited_at is before the entry time; nothing was stored.")
            if exited is not None:
                permit = conn.execute(
                    "SELECT site FROM permits WHERE id=?", (entry["permit_pk"],)
                ).fetchone()
                if permit is not None:
                    site_error = self._confined_site_error(
                        conn, str(permit["site"]), exited_at[:10], "confined exit"
                    )
                    if site_error:
                        errors.append(site_error)
            if not actor:
                errors.append("actor is empty: name who recorded the exit.")
            if errors:
                return self.html(
                    "Confined-space entry",
                    self.errors_block(errors)
                    + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
                )
            conn.execute(
                "UPDATE confined_entries SET exited_at=?, exited_by=? WHERE id=?",
                (exited_at, actor, entry["id"]),
            )
        elif form == "attendant":
            attendant = f.get("attendant", "").strip()
            reason = f.get("reason", "").strip()
            if entry["withdrawn"] or entry["exited_at"]:
                errors.append("only an open entry can change attendant.")
            if not attendant:
                errors.append("attendant is empty: name who stays outside.")
            elif attendant == entry["attendant"]:
                errors.append(
                    f"attendant '{attendant}' is already the attendant "
                    f"for {entry['entry_id']}; nothing was stored."
                )
            elif identity_key(attendant) in {
                identity_key(part.strip())
                for part in entry["entrants"].split(";")
                if part.strip()
            }:
                errors.append(
                    f"attendant '{attendant}' is also listed as an "
                    "entrant; the attendant stays outside (1926.1204(f))."
                )
            else:
                errors += _attendant_conflicts(conn, [], attendant, entry["id"])
            if not reason:
                errors.append("reason is empty: an attendant change needs its reason.")
            if errors:
                return self.html(
                    "Confined-space entry",
                    self.errors_block(errors)
                    + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
                )
            conn.execute(
                "UPDATE confined_entries SET attendant=? WHERE id=?",
                (attendant, entry["id"]),
            )
            store.audit(
                conn,
                "confined_entry",
                entry["entry_id"],
                "attendant_changed",
                f"{entry['attendant']} -> {attendant}: {reason}",
                on=self.today_fn(),
            )
        elif form == "correct_attendant":
            attendant = f.get("attendant", "").strip()
            reason = f.get("reason", "").strip()
            if entry["withdrawn"]:
                errors.append("a withdrawn entry is not corrected.")
            if not attendant:
                errors.append("attendant is empty: name who stayed outside.")
            elif attendant == entry["attendant"]:
                errors.append(
                    f"attendant is already '{attendant}'; nothing was stored."
                )
            elif identity_key(attendant) in {
                identity_key(part.strip())
                for part in entry["entrants"].split(";")
                if part.strip()
            }:
                errors.append(
                    f"attendant '{attendant}' is also listed as an "
                    "entrant; the attendant stays outside (1926.1204(f))."
                )
            else:
                # A correction names who stayed outside for this
                # entry's recorded minutes, open or closed, so it
                # is cross-checked over [entered_at, exited_at)
                # like recording: a person inside another entry
                # over those minutes was not outside this one,
                # even if that entry has since closed. Touching
                # endpoints stand. (An attendant change on an open
                # entry names who is outside now and keeps the
                # open-entries check above.)
                errors += _attendant_conflicts(
                    conn,
                    [],
                    attendant,
                    entry["id"],
                    start=_moment(str(entry["entered_at"])),
                    end=(
                        _moment(str(entry["exited_at"])) if entry["exited_at"] else None
                    ),
                )
            if not reason:
                errors.append("reason is empty: a correction needs its reason.")
            if errors:
                return self.html(
                    "Confined-space entry",
                    self.errors_block(errors)
                    + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
                )
            conn.execute(
                "UPDATE confined_entries SET attendant=? WHERE id=?",
                (attendant, entry["id"]),
            )
            store.audit(
                conn,
                "confined_entry",
                entry["entry_id"],
                "attendant_changed",
                f"{entry['attendant']} -> {attendant}: {reason}",
                on=self.today_fn(),
            )
        elif form == "correct_supervisor":
            supervisor = f.get("entry_supervisor", "").strip()
            reason = f.get("reason", "").strip()
            if entry["withdrawn"]:
                errors.append("a withdrawn entry is not corrected.")
            if not supervisor:
                errors.append(
                    "entry supervisor is empty: name who supervised the entry."
                )
            elif supervisor == entry["entry_supervisor"]:
                errors.append(
                    f"entry supervisor is already '{supervisor}'; nothing was stored."
                )
            if not reason:
                errors.append("reason is empty: a correction needs its reason.")
            if errors:
                return self.html(
                    "Confined-space entry",
                    self.errors_block(errors)
                    + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
                )
            conn.execute(
                "UPDATE confined_entries SET entry_supervisor=? WHERE id=?",
                (supervisor, entry["id"]),
            )
            store.audit(
                conn,
                "confined_entry",
                entry["entry_id"],
                "supervisor_changed",
                f"{entry['entry_supervisor']} -> {supervisor}: {reason}",
                on=self.today_fn(),
            )
        elif form in ("withdraw", "restore", "reopen"):
            reason = f.get("reason", "").strip()
            if not reason:
                errors.append(f"reason is empty: a {form} needs its reason.")
            if form == "withdraw" and entry["withdrawn"]:
                errors.append("this entry is already withdrawn.")
            if form == "restore" and not entry["withdrawn"]:
                errors.append("this entry is not withdrawn.")
            if form == "reopen" and (entry["withdrawn"] or not entry["exited_at"]):
                errors.append("only a closed entry can be reopened.")
            if form == "restore" and entry["withdrawn"]:
                # Restoring an entry dated outside its site's
                # life would strand it there, like recording it
                # on that date at the create or exit door.
                permit = conn.execute(
                    "SELECT site FROM permits WHERE id=?", (entry["permit_pk"],)
                ).fetchone()
                if permit is not None:
                    # The readings were tested at the site too,
                    # so restoring rechecks their tested days
                    # against site life beside entry and exit.
                    moments = list(
                        dict.fromkeys(
                            [
                                (str(entry["entered_at"])[:10], "confined entry"),
                                (
                                    str(entry["exited_at"] or "")[:10],
                                    "confined exit",
                                ),
                            ]
                            + [
                                (str(r["tested_at"])[:10], "confined reading")
                                for r in self._confined_readings(conn, entry["id"])
                            ]
                        )
                    )
                    for day, what in moments:
                        if day:
                            site_error = self._confined_site_error(
                                conn, str(permit["site"]), day, what
                            )
                            if site_error:
                                errors.append(site_error)
                # Restoring beside a live identical copy would
                # count the same entry twice, like resubmitting
                # it under a new ID at the create door.
                readings = [
                    (
                        str(r["substance"]),
                        str(r["measured_value"]),
                        str(r["comparison"]),
                        str(r["limit_value"]),
                        str(r["unit"]),
                        str(r["tester"]),
                        str(r["tested_at"]),
                    )
                    for r in self._confined_readings(conn, entry["id"])
                ]
                duplicate = self._duplicate_live_entry(
                    conn,
                    entry["permit_pk"],
                    {
                        "space": str(entry["space"]),
                        "attendant": str(entry["attendant"]),
                        "entry_supervisor": str(entry["entry_supervisor"]),
                        "entered_at": str(entry["entered_at"]),
                        "rescue": str(entry["rescue"]),
                    },
                    [
                        part.strip()
                        for part in entry["entrants"].split(";")
                        if part.strip()
                    ],
                    str(entry["notes"] or ""),
                    readings,
                    exclude_pk=entry["id"],
                )
                if duplicate:
                    errors.append(
                        duplicate.replace(
                            "Record a different entry, or withdraw the "
                            "recorded one first if it was entered in error.",
                            "Withdraw the recorded one first if this "
                            "entry is the one that stands.",
                        )
                    )
            if form == "reopen" or (form == "restore" and not entry["exited_at"]):
                # Putting entrants back inside needs a permit
                # that still stands, like logging a new entry:
                # reopening an exit, or restoring a withdrawn
                # still-open entry, after the permit finished
                # would leave people inside under no live permit.
                permit = conn.execute(
                    "SELECT permit_id, state, ends_at FROM permits WHERE id=?",
                    (entry["permit_pk"],),
                ).fetchone()
                if permit is not None and permit["state"] in (
                    "draft",
                    "suspended",
                    "closed",
                    "cancelled",
                    "cancelled_retained",
                    "terminated",
                ):
                    errors.append(
                        f"permit '{permit['permit_id']}' is "
                        f"{permit['state']}; entry {entry['entry_id']} "
                        "is not put back inside under a permit that "
                        "does not stand issued, so nothing was saved."
                    )
                elif (
                    permit is not None
                    and str(permit["ends_at"])[:10] < self.today_fn().isoformat()
                ):
                    # A permit still stored issued whose window
                    # ended before today authorizes nobody inside
                    # today either, exactly as a finished permit:
                    # reopening or restoring would put entrants
                    # back inside outside the permit window, the
                    # state the create door refuses. A window
                    # ending today still stands.
                    errors.append(
                        f"permit '{permit['permit_id']}' ended "
                        f"{permit['ends_at']}; entry {entry['entry_id']} "
                        "is not put back inside outside the permit "
                        "window, so nothing was saved."
                    )
            if form in ("restore", "reopen"):
                # Restoring or reopening puts this entry's interval
                # back on the register: [entered_at, exited_at) for
                # a closed restore, open-ended for a reopen or a
                # still-open restore. It must not overlap another
                # standing entry holding the same person inside, or
                # inside-versus-attendant, over the same minutes —
                # including a closed entry recorded meanwhile.
                names = [
                    part.strip()
                    for part in entry["entrants"].split(";")
                    if part.strip()
                ]
                start = _moment(str(entry["entered_at"]))
                end = (
                    _moment(str(entry["exited_at"]))
                    if form == "restore" and entry["exited_at"]
                    else None
                )
                for name, other_id, interval in _inside_conflicts(
                    conn, names, entry["id"], start=start, end=end
                ):
                    errors.append(
                        f"entrant '{name}' is already inside on entry "
                        f"{other_id} ({interval}); this entry is not "
                        f"{'reopened' if form == 'reopen' else 'restored'} "
                        "over them, so the headcount does not double "
                        "and nothing was saved."
                    )
                # The attendant field names who attends now and a
                # change carries no effective moment, so restoring
                # or reopening cross-checks the attendant against
                # entries still open, as before; the entrants'
                # interval above is the recorded one.
                errors += _attendant_conflicts(
                    conn,
                    names,
                    str(entry["attendant"] or ""),
                    entry["id"],
                )
            if errors:
                return self.html(
                    "Confined-space entry",
                    self.errors_block(errors)
                    + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
                )
            if form in ("withdraw", "restore"):
                # Withdraw and restore stay named in the entry
                # history, like a reopen: a restored entry must
                # not read as never withdrawn.
                note = (
                    f"entry withdrawn: {reason}"
                    if form == "withdraw"
                    else f"entry restored: {reason}"
                )
                if entry["correction_note"]:
                    note = f"{entry['correction_note']}; {note}"
                if form == "withdraw":
                    conn.execute(
                        "UPDATE confined_entries SET withdrawn=1, "
                        "withdraw_reason=?, correction_note=? WHERE id=?",
                        (reason, note, entry["id"]),
                    )
                else:
                    conn.execute(
                        "UPDATE confined_entries SET withdrawn=0, "
                        "withdraw_reason='', correction_note=? WHERE id=?",
                        (note, entry["id"]),
                    )
            else:
                note = f"exit reopened: {reason}"
                if entry["correction_note"]:
                    note = f"{entry['correction_note']}; {note}"
                conn.execute(
                    "UPDATE confined_entries SET exited_at='', exited_by='', "
                    "correction_note=? WHERE id=?",
                    (note, entry["id"]),
                )
        else:
            return self.html(
                "Confined-space entry",
                self.errors_block([f"form '{form}' is not an entry action."])
                + f"<p><a href='/confined-entries/{entry['id']}'>Back</a></p>",
            )
        conn.commit()
        return self.redirect(f"/confined-entries/{entry['id']}")
