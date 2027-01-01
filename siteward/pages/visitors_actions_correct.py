"""Visitor correction, withdraw/restore and CSV actions.

Split from visitors_actions.py by job (direction-2340); moved
verbatim, VisitorsActionsMixin inherits this.
"""

import csv
import io
from typing import TYPE_CHECKING

from ..importing import identity_key as _identity_key
from .common import Connection, Fields, Files, Response, Row, moment
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin

_moment = moment


def _status(entry: Row) -> str:
    if entry["withdrawn"]:
        return "withdrawn"
    return "departed" if entry["departed_at"] else "on site"


class VisitorsActionsCorrectMixin(ReasonErrorsMixin):
    if TYPE_CHECKING:

        def _visitor_rows(self, conn: Connection) -> list[Row]: ...

        def _overlapping_visit(
            self,
            conn: Connection,
            person: str,
            start_text: str,
            end_text: str,
            exclude_pk: object = 0,
        ) -> Row | None: ...

        def _visitor_refusal(self, entry: Row, errors: list[str]) -> Response: ...

    def _visitor_correct(self, conn: Connection, entry: Row, f: Fields) -> Response:
        # Absent field (old form) keeps the recorded name; a
        # blank one sent is refused by name below.
        person_name = (
            f["person_name"].strip()
            if "person_name" in f
            else str(entry["person_name"])
        )
        host = f.get("host", "").strip()
        # Absent fields (old form) keep the recorded kind and
        # company; blank or unchosen ones sent are refused by
        # name below, the same rule as recording the entry.
        kind = f["kind"].strip() if "kind" in f else str(entry["kind"])
        company = f["company"].strip() if "company" in f else str(entry["company"])
        # Absent field (old form) keeps the recorded purpose; a
        # blank one sent is refused by name below.
        purpose = f["purpose"].strip() if "purpose" in f else str(entry["purpose"])
        expected_text = f.get("expected_departure", "").strip()
        # Absent field (old form) keeps the recorded confirmer;
        # a blank one sent is refused by name below.
        induction_by = (
            f["induction_by"].strip()
            if "induction_by" in f
            else str(entry["induction_by"])
        )
        # Absent field (old form) keeps the recorded entry time;
        # a blank one sent is refused by name below.
        entry_text = (
            f["entry_at"].strip() if "entry_at" in f else str(entry["entry_at"])
        )
        # Absent fields (old form) keep the recorded sign-out; a
        # blank one sent is refused by name below. Correcting a
        # departure on an entry still on site is refused: the
        # correction form is not a back-door sign-out.
        departed_text = (
            f["departed_at"].strip()
            if "departed_at" in f
            else str(entry["departed_at"])
        )
        departed_by = (
            f["departed_by"].strip()
            if "departed_by" in f
            else str(entry["departed_by"])
        )
        errors = self._reason_errors(f)
        if not entry["departed_at"] and (
            departed_text != str(entry["departed_at"])
            or departed_by != str(entry["departed_by"])
        ):
            errors.append(
                f"{entry['person_name']} has not signed out under "
                f"entry {entry['entry_id']}; sign them out before "
                "correcting a departure."
            )
        if not person_name:
            errors.append(
                "person_name is empty; enter it — it is never filled in for you."
            )
        if kind not in ("visitor", "contractor"):
            errors.append(
                f"kind '{kind}' is not chosen; choose visitor "
                "or contractor — the kind is never assumed."
            )
        if not company:
            errors.append("company is empty; enter it — it is never filled in for you.")
        if not host:
            errors.append("host is empty; enter it — it is never filled in for you.")
        if not purpose:
            errors.append("purpose is empty; enter it — it is never filled in for you.")
        if not induction_by:
            errors.append(
                "induction_by is empty; enter it — it is never filled in for you."
            )
        expected = _moment(expected_text) if expected_text else None
        if not expected_text:
            errors.append(
                "expected_departure is empty; enter it — it is never filled in for you."
            )
        elif expected is None:
            errors.append(
                f"expected_departure '{expected_text}' is not a valid "
                "YYYY-MM-DD HH:MM moment."
            )
        entered = _moment(entry_text) if entry_text else None
        if not entry_text:
            errors.append(
                "entry_at is empty; enter it — it is never filled in for you."
            )
        elif entered is None:
            errors.append(
                f"entry_at '{entry_text}' is not a valid YYYY-MM-DD HH:MM moment."
            )
        if entered is not None:
            future = self.future_event_date_error(entry_text[:10], "entry_at")
            if future:
                errors.append(future)
            if entry_text != entry["entry_at"]:
                # Same site-life rule as recording the entry: a
                # corrected entry dated outside the site's life
                # back-fills a visit the site was not open for.
                # An edit leaving the entry time alone at a
                # since-closed site still records.
                site = conn.execute(
                    "SELECT * FROM sites WHERE id=?", (entry["site_id"],)
                ).fetchone()
                problem = self.lifecycle_error(site, entry_text[:10], "visitor entry")
                if problem:
                    errors.append(problem)
        if expected is not None and entered is not None and expected <= entered:
            errors.append(
                f"expected_departure {expected_text} is not after "
                f"entry_at {entry_text}."
            )
        departed = _moment(entry["departed_at"]) if entry["departed_at"] else None
        if (
            departed is not None
            and entered is not None
            and departed < entered
            and departed_text == entry["departed_at"]
        ):
            errors.append(
                f"entry_at {entry_text} is after the recorded "
                f"departure {entry['departed_at']}; check the entry "
                "time — the departure stands."
            )
        if entered is not None and (
            entry_text != entry["entry_at"] or person_name != entry["person_name"]
        ):
            # A corrected name is rechecked against the same
            # already-on-site rule as recording the entry: the
            # guard keys on the name, so fixing a spelling onto
            # a person already on site elsewhere would count
            # one person twice.
            present = self._overlapping_visit(
                conn,
                person_name,
                entry_text,
                departed_text,
                entry["id"],
            )
            if present is not None:
                errors.append(
                    f"{present['person_name']} is already on site at "
                    f"{present['site_name']} under entry "
                    f"{present['entry_id']} since {present['entry_at']}"
                    + (
                        f" until {present['departed_at']}"
                        if present["departed_at"]
                        else " and has not signed out"
                    )
                    + f"; entry_at {entry_text} for {person_name} would "
                    "put one person "
                    "on site at two sites at once and count them "
                    "twice. Nothing was saved."
                )
        new_departed = _moment(departed_text) if departed_text else None
        if entry["departed_at"]:
            if not departed_text:
                errors.append(
                    "departed_at is empty; enter it — it is never filled in for you."
                )
            elif new_departed is None:
                errors.append(
                    f"departed_at '{departed_text}' is not a valid "
                    "YYYY-MM-DD HH:MM moment."
                )
            if not departed_by:
                errors.append(
                    "departed_by is empty; enter it — it is never filled in for you."
                )
            if new_departed is not None:
                future = self.future_event_date_error(departed_text[:10], "departed_at")
                if future:
                    errors.append(future)
                if departed_text != entry["departed_at"]:
                    # Same site-life rule as signing out: a
                    # corrected departure dated outside the
                    # site's life records a leaving the site
                    # was not open for.
                    site = conn.execute(
                        "SELECT * FROM sites WHERE id=?", (entry["site_id"],)
                    ).fetchone()
                    problem = self.lifecycle_error(
                        site, departed_text[:10], "visitor sign-out"
                    )
                    if problem:
                        errors.append(problem)
                if entered is not None and new_departed < entered:
                    errors.append(
                        f"departed_at {departed_text} is before "
                        f"entry_at {entry_text}; check the sign-out "
                        "time."
                    )
                if departed_text != entry["departed_at"]:
                    present = self._overlapping_visit(
                        conn,
                        person_name,
                        entry_text,
                        departed_text,
                        entry["id"],
                    )
                    if present is not None:
                        errors.append(
                            f"{present['person_name']} is already "
                            f"on site at {present['site_name']} "
                            f"under entry {present['entry_id']} "
                            f"since {present['entry_at']}; "
                            f"departed_at {departed_text} would "
                            "put one person on site at two sites "
                            "at once and count them twice. "
                            "Nothing was saved."
                        )
        if entered is not None and expected is not None:
            # The corrected visit must not become the identical
            # live visit already recorded under another badge,
            # the same rule as recording it twice at create.
            corrected = {
                "person_name": person_name,
                "kind": kind,
                "company": company,
                "host": host,
                "purpose": purpose,
                "induction_by": induction_by,
                "notes": entry["notes"],
            }
            for other in conn.execute(
                "SELECT * FROM visitor_entries WHERE site_id=? "
                "AND entry_at=? AND expected_departure=? "
                "AND withdrawn=0 AND id<>? ORDER BY id",
                (entry["site_id"], entry_text, expected_text, entry["id"]),
            ):
                if all(
                    _identity_key(str(other[k] or ""))
                    == _identity_key(str(corrected[k] or ""))
                    for k in corrected
                ):
                    errors.append(
                        f"This visit is already recorded as "
                        f"{other['entry_id']} with the same site, "
                        "person, kind, company, host, purpose, entry "
                        "and expected-departure times, induction "
                        "confirmer and notes; the same visit is never "
                        "recorded twice. Nothing was saved."
                    )
                    break
        if errors:
            return self._visitor_refusal(entry, errors)
        changes = []
        if person_name != entry["person_name"]:
            changes.append(f"person_name {entry['person_name']} -> {person_name}")
        if entry_text != entry["entry_at"]:
            changes.append(f"entry_at {entry['entry_at']} -> {entry_text}")
        if kind != entry["kind"]:
            changes.append(f"kind {entry['kind']} -> {kind}")
        if company != entry["company"]:
            changes.append(f"company {entry['company']} -> {company}")
        if host != entry["host"]:
            changes.append(f"host {entry['host']} -> {host}")
        if purpose != entry["purpose"]:
            changes.append(f"purpose {entry['purpose']} -> {purpose}")
        if expected_text != entry["expected_departure"]:
            changes.append(
                f"expected_departure {entry['expected_departure']} -> {expected_text}"
            )
        if induction_by != entry["induction_by"]:
            changes.append(f"induction_by {entry['induction_by']} -> {induction_by}")
        if departed_text != entry["departed_at"]:
            changes.append(f"departed_at {entry['departed_at']} -> {departed_text}")
        if departed_by != entry["departed_by"]:
            changes.append(f"departed_by {entry['departed_by']} -> {departed_by}")
        if not changes:
            return self._visitor_refusal(
                entry,
                [
                    (
                        f"Entry {entry['entry_id']} already stands with "
                        f"person {person_name}, kind {kind}, "
                        f"company {company}, entry time {entry_text}, "
                        f"host {host}, purpose {purpose}, expected "
                        f"departure {expected_text}, induction "
                        f"confirmed by {induction_by} and departure "
                        f"{departed_text} recorded by {departed_by}; "
                        "nothing changed."
                    )
                ],
            )
        note = "; ".join(changes) + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE visitor_entries SET person_name=?, kind=?, company=?, "
            "entry_at=?, host=?, purpose=?, "
            "expected_departure=?, induction_by=?, departed_at=?, "
            "departed_by=?, "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || ' ' || ? END WHERE id=?",
            (
                person_name,
                kind,
                company,
                entry_text,
                host,
                purpose,
                expected_text,
                induction_by,
                departed_text,
                departed_by,
                note,
                note,
                entry["id"],
            ),
        )
        return self.redirect(f"/visitors/{entry['id']}")

    def _visitor_withdraw(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if errors:
            return self._visitor_refusal(entry, errors)
        note = (
            f"withdrawn: {f['reason'].strip()} "
            f"({f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE visitor_entries SET withdrawn=1, withdraw_reason=?, "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || '; ' || ? END WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                note,
                note,
                entry["id"],
            ),
        )
        return self.redirect(f"/visitors/{entry['id']}")

    def _visitor_restore(self, conn: Connection, entry: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not entry["withdrawn"]:
            errors.append(f"Entry {entry['entry_id']} is not withdrawn.")
        present = (
            self._overlapping_visit(
                conn,
                entry["person_name"],
                entry["entry_at"],
                entry["departed_at"],
                entry["id"],
            )
            if entry["withdrawn"]
            else None
        )
        if present is not None:
            errors.append(
                f"{present['person_name']} is already on site at "
                f"{present['site_name']} under entry "
                f"{present['entry_id']} since {present['entry_at']}; "
                "restoring this entry would put one person on site "
                "at two sites at once and count them twice."
            )
        if entry["withdrawn"]:
            # Restoring brings the entry back live at its site, so
            # the same site-life rule as recording it applies: an
            # entry dated after the site closed (withdrawn before
            # closure, so closure was not blocked) stays withdrawn.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (entry["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(
                site, str(entry["entry_at"])[:10], "visitor entry"
            )
            if problem:
                errors.append(problem)
            elif entry["departed_at"]:
                # The recorded departure is an actual event at the
                # site too: a sign-out dated after the site closed
                # (withdrawn before closure, so closure was not
                # blocked) stays withdrawn, as signing out then
                # would have been refused.
                problem = self.lifecycle_error(
                    site, str(entry["departed_at"])[:10], "visitor sign-out"
                )
                if problem:
                    errors.append(problem)
        if errors:
            return self._visitor_refusal(entry, errors)
        note = (
            f"restored: {f['reason'].strip()} "
            f"({f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE visitor_entries SET withdrawn=0, withdraw_reason='', "
            "correction_note=CASE WHEN correction_note='' THEN ? "
            "ELSE correction_note || '; ' || ? END WHERE id=?",
            (note, note, entry["id"]),
        )
        return self.redirect(f"/visitors/{entry['id']}")

    # -- export -----------------------------------------------------------
    def visitors_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "entry_id",
                "site",
                "person_name",
                "kind",
                "company",
                "host",
                "purpose",
                "entry_at",
                "expected_departure",
                "departed_at",
                "departed_by",
                "induction_confirmed_by",
                "status",
                "notes",
                "correction_note",
            ]
        )
        for r in reversed(self._visitor_rows(conn)):
            writer.writerow(
                [
                    csv_cell(v)
                    for v in (
                        r["entry_id"],
                        r["site_name"],
                        r["person_name"],
                        r["kind"],
                        r["company"],
                        r["host"],
                        r["purpose"],
                        r["entry_at"],
                        r["expected_departure"],
                        r["departed_at"],
                        r["departed_by"],
                        r["induction_by"],
                        _status(r),
                        r["notes"],
                        r["correction_note"],
                    )
                ]
            )
        return self.download("visitors.csv", out.getvalue())
