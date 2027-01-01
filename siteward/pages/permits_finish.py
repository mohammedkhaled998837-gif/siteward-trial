"""Permit close and cancel pages.

Split from permits.py by job: list, issue, and import stay there;
the close/cancel finish flow lives here. PermitsMixin inherits
this mixin, so the close and cancel routes are unchanged.
"""

from collections.abc import Callable, Iterable
from datetime import datetime
from typing import TYPE_CHECKING, cast

from .. import importing, store
from .common import Connection, Fields, Files, Response, Row
from .permits_finish_flow import PermitsFinishFlowMixin

# Typed view of a helper not annotated in its own module yet;
# the signature is the one the helper implements.
permit_datetime = cast(
    Callable[[str, str, Callable[[str], None]], datetime | None],
    importing._permit_datetime,
)


class PermitsFinishMixin(PermitsFinishFlowMixin):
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

    def permit_correct_issuer(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        permit_pk: str,
    ) -> Response:
        """Correct a misspelled issuer name, state and window standing."""
        return self._permit_correct(conn, f, permit_pk, "issued_by", "issuer")

    def permit_correct_location(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        permit_pk: str,
    ) -> Response:
        """Correct a misspelled location, state and window standing."""
        return self._permit_correct(conn, f, permit_pk, "location", "location")

    def permit_correct_start(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        permit_pk: str,
    ) -> Response:
        """Correct a mistyped start, state and end standing."""
        return self._permit_correct(conn, f, permit_pk, "starts_at", "start")

    def _permit_correct(
        self, conn: Connection, f: Fields, permit_pk: str, field: str, label: str
    ) -> Response:
        p: Row | None = conn.execute(
            "SELECT * FROM permits WHERE id=?", (int(permit_pk),)
        ).fetchone()
        value = f.get(field, "").strip()
        reason = f.get("reason", "").strip()
        errors: list[str] = []
        if p is None:
            errors.append("Permit not found.")
        if not value:
            errors.append(f"{field} is empty; nothing was saved.")
        elif p is not None and value == p[field]:
            errors.append(f"{field} is already {value}; nothing was saved.")
        elif control := self._control_char(field, f.get(field, "")):
            errors.append(control)
        if not reason:
            errors.append("reason is empty; nothing was saved.")
        if field == "starts_at" and p is not None and value and value != p[field]:
            errors.extend(self._permit_start_errors(conn, p, value))
        if p is not None and value and value != p[field]:
            # The same identity rule as recording a permit: a
            # correction must not make this standing permit
            # identical to another standing one, or one permit
            # would count twice in the open count. A closed or
            # cancelled permit does not block, matching the
            # recording door.
            candidate = {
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
            candidate[field] = value
            duplicate = self._duplicate_permit_error(conn, candidate)
            if duplicate:
                errors.append(duplicate)
        if errors or p is None:
            return self.html(
                "Permits",
                self.errors_block(errors) + "<p><a href='/permits'>Permits</a></p>",
            )
        note = f"{label} {p[field]} -> {value}: {reason}"
        kept = f"{p['correction_note']}; {note}" if p["correction_note"] else note
        conn.execute(
            f"UPDATE permits SET {field}=?, correction_note=? WHERE id=?",
            (value, kept, p["id"]),
        )
        store.audit(
            conn,
            "permit",
            p["permit_id"],
            f"{label} corrected",
            note,
            on=self.today_fn(),
        )
        return self.redirect("/permits")

    def _permit_start_errors(self, conn: Connection, p: Row, value: str) -> list[str]:
        """The issue rules a corrected start must still meet.

        The start is the authorization window's opening evidence,
        so correcting the typing never widens it past what issuing
        would have allowed: a standing permit only, a real moment
        before the entered end, inside the site's life, not before
        a named worker was hired, and not after work recorded
        under the permit (its own work-ended time, a confined
        entry, a fire watch) already happened.
        """
        errors: list[str] = []
        if p["state"] not in ("issued", "open", "suspended", "draft"):
            errors.append(
                f"{p['permit_id']} is already {p['state']}; a finished "
                "permit's start is never rewritten — issue a new "
                "permit referencing it. Nothing was saved."
            )

        def ignore(_msg: str) -> None:
            return None

        starts = permit_datetime(value, "starts_at", errors.append)
        if starts is None:
            return errors
        ends = permit_datetime(str(p["ends_at"]), "ends_at", ignore)
        if ends is not None and starts >= ends:
            errors.append(
                f"starts_at {value} is not before ends_at "
                f"{p['ends_at']} — a permit cannot start at or after "
                "it ends; nothing was saved."
            )
        site = conn.execute(
            "SELECT opened_date, closed_date FROM sites WHERE name=?",
            (p["site"],),
        ).fetchone()
        day = starts.date().isoformat()
        if site is not None and site["opened_date"] and day < site["opened_date"]:
            errors.append(
                f"starts_at {value} is before site '{p['site']}' "
                f"opened {site['opened_date']}; nothing was saved."
            )
        if site is not None and site["closed_date"] and day > site["closed_date"]:
            errors.append(
                f"starts_at {value} is after site '{p['site']}' "
                f"closed {site['closed_date']}; nothing was saved."
            )
        hire_by_key = {
            importing.identity_key(str(r["employee_id"])): (
                str(r["employee_id"]),
                str(r["hire_date"]),
            )
            for r in conn.execute(
                "SELECT employee_id, hire_date FROM workers WHERE hire_date<>''"
            )
        }
        for worker in str(p["workers"] or "").split(";"):
            found = hire_by_key.get(importing.identity_key(worker))
            if found is not None and day < found[1]:
                errors.append(
                    f"worker {found[0]} was hired {found[1]}; "
                    f"starts_at {value} is before they were hired, "
                    "so nothing was saved."
                )
        recorded = [
            (str(p["work_ended_at"] or ""), "its recorded work_ended_at"),
        ]
        recorded += [
            (str(r["entered_at"]), f"confined entry {r['entry_id']} entered_at")
            for r in conn.execute(
                "SELECT entry_id, entered_at FROM confined_entries "
                "WHERE permit_pk=? AND withdrawn=0",
                (p["id"],),
            )
        ]
        recorded += [
            (str(r["work_ended_at"]), "a fire watch work_ended_at")
            for r in conn.execute(
                "SELECT work_ended_at FROM fire_watches "
                "WHERE permit_pk=? AND withdrawn=0",
                (p["id"],),
            )
        ]
        for text, what in recorded:
            if not text:
                continue
            moment = permit_datetime(text.replace(" ", "T"), "starts_at", ignore)
            if moment is not None and starts > moment:
                errors.append(
                    f"starts_at {value} is after {what} {text}; work "
                    "recorded under this permit cannot predate its "
                    "start, so nothing was saved."
                )
        return errors
