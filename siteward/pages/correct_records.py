"""Correction pages for general records, plus shared helpers."""

import json
import unicodedata
from datetime import date
from typing import Any

from .. import store
from ..forms import ARABIC_DIGITS
from .action_form_common import TextGuardMixin
from .common import Connection, Fields, Files, Response, esc
from .correct_action import CorrectActionMixin
from .correct_records_common import canonical_id as canonical_id
from .correct_records_common import identity_key as identity_key
from .correct_site import CorrectSiteMixin


class CorrectRecordsMixin(CorrectActionMixin, CorrectSiteMixin, TextGuardMixin):
    _control_char_tail = ", which is not text — nothing was saved."

    def _too_far_future(
        self, label: str, value: str | None, days: int | None, tail: str
    ) -> str | None:
        # days is the future-date horizon the user chose in
        # Settings; None means none chosen, so no date is refused
        # for being too far ahead.
        # Compare the difference, never today + days: a huge
        # chosen horizon (capped at 3,652,059 days) added to
        # today overflows the calendar and crashed the page
        # instead of refusing nothing.
        if (
            days is not None
            and value
            and self.valid_date(value)
            and (date.fromisoformat(value) - self.today_fn()).days > days
        ):
            return (
                f"{label} {value} is more than {days} days "
                "in the future, the future-date horizon you "
                f"chose in Settings, so {tail}. Correct the "
                "date; nothing was saved."
            )
        return None

    def batch_reverse(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        batch_id: str,
    ) -> Response:
        batch = conn.execute(
            "SELECT * FROM applied_files WHERE id=?", (batch_id,)
        ).fetchone()
        if batch is None:
            return self.html(
                "Not found",
                f"<h1>Import batch #{esc(batch_id)} not found</h1>"
                "<p>Nothing was reversed.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/import")
        if batch["reversed_date"]:
            return self.html(
                "Import",
                self.errors_block(
                    [
                        (
                            f"Batch #{batch_id} was already reversed on "
                            f"{batch['reversed_date']}. Nothing changed."
                        )
                    ]
                ),
            )
        changes: dict[str, Any] = json.loads(batch["reversal"] or "{}")
        # Reversing a roster batch deletes the workers it added.
        # Later records name a worker by employee ID as text (hours,
        # cases, training, permit lists) or, for a live case, by
        # full name alone, so no foreign key stops that delete
        # orphaning them: a case would keep counting in the injury
        # rate while its worker and hours left the records, exactly
        # what the worker-delete guard refuses. Re-check at this
        # final step, name every dependent, change nothing.
        blockers: list[str] = []
        for employee_id in changes.get("added_workers", []):
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?", (employee_id,)
            ).fetchone()
            if worker is None:
                continue
            key = identity_key(employee_id)
            name_key = " ".join(identity_key(worker["full_name"]).split())
            hours = sum(
                1
                for r in conn.execute("SELECT employee_id FROM hours_entries")
                if identity_key(r["employee_id"]) == key
            )
            cases = 0
            for r in conn.execute(
                "SELECT worker_employee_id, employee_name, withdrawn FROM incidents"
            ):
                if r["withdrawn"]:
                    continue
                linked = bool((r["worker_employee_id"] or "").strip())
                if (linked and identity_key(r["worker_employee_id"]) == key) or (
                    not linked
                    and " ".join(identity_key(r["employee_name"]).split()) == name_key
                ):
                    cases += 1
            training = sum(
                1
                for r in conn.execute("SELECT worker_id FROM training_records")
                if identity_key(r["worker_id"]) == key
            )
            permits = sum(
                1
                for r in conn.execute("SELECT workers FROM permits")
                if any(
                    identity_key(n.strip()) == key
                    for n in (r["workers"] or "").split(";")
                    if n.strip()
                )
            )
            attached: list[str] = []
            if hours:
                attached.append(f"{hours} hours row(s)")
            if cases:
                attached.append(f"{cases} injury case(s)")
            if training:
                attached.append(f"{training} training record(s)")
            if permits:
                attached.append(f"{permits} permit(s) naming them")
            if attached:
                blockers.append(
                    f"Worker {employee_id} ({worker['full_name']}) has "
                    + " and ".join(attached)
                    + " recorded after this batch, so reversing it "
                    "would orphan them."
                )
        # The same re-check for the rows this batch itself wrote:
        # restoring a worker it updated, deleting a worker it added
        # or deleting an hours entry it recorded would silently
        # discard any correction made on screen since the import.
        # The batch recorded the values it applied; where the
        # current record differs, name the worker/entry and the
        # field that changed and reverse nothing. A batch applied
        # before applied values were recorded cannot be verified
        # for updated workers or hours entries, so it is refused
        # by name too — correcting those rows on screen is the
        # way back, never a silent overwrite.
        applied_workers = changes.get("applied_workers")
        touched = list(changes.get("added_workers", [])) + [
            e
            for e in changes.get("updated_workers", {})
            if e not in changes.get("added_workers", [])
        ]
        for employee_id in touched:
            if applied_workers is None:
                if employee_id in changes.get("updated_workers", {}):
                    blockers.append(
                        f"Worker {employee_id} was updated by this "
                        "batch before applied values were recorded, "
                        "so reversing it cannot be checked against "
                        "later corrections."
                    )
                continue
            applied = applied_workers.get(employee_id)
            if applied is None:
                continue
            worker = conn.execute(
                "SELECT * FROM workers WHERE employee_id=?", (employee_id,)
            ).fetchone()
            if worker is None:
                if employee_id in changes.get("updated_workers", {}):
                    blockers.append(
                        f"Worker {employee_id} was updated by this "
                        "batch but is no longer recorded, so there "
                        "is nothing to restore the earlier values to."
                    )
                continue
            changed = [
                field
                for field in store.WORKER_FIELDS
                if field in applied and worker[field] != applied[field]
            ]
            if changed:
                blockers.append(
                    f"Worker {employee_id} ({worker['full_name']}) "
                    "was corrected after this batch: "
                    + ", ".join(changed)
                    + " no longer matches what the batch applied, "
                    "so reversing it would discard that correction."
                )
        if changes.get("hours_entry_ids") and "hours_entries" not in changes:
            blockers.append(
                "This hours batch was applied before applied values "
                "were recorded, so reversing it cannot be checked "
                "against later corrections to its entries."
            )
        for applied_entry in changes.get("hours_entries", []):
            entry = conn.execute(
                "SELECT * FROM hours_entries WHERE id=?",
                (applied_entry["id"],),
            ).fetchone()
            if entry is None:
                continue
            changed = [
                field
                for field in (
                    "employee_id",
                    "site_id",
                    "period_start",
                    "period_end",
                    "hours",
                )
                if entry[field] != applied_entry[field]
            ]
            if changed:
                blockers.append(
                    f"Hours entry #{applied_entry['id']} "
                    f"({entry['employee_id']} "
                    f"{entry['period_start']} to "
                    f"{entry['period_end']}) was corrected after "
                    "this batch: "
                    + ", ".join(changed)
                    + " no longer matches what the batch applied, "
                    "so reversing it would discard that correction."
                )
        if blockers:
            return self.html(
                "Import",
                self.errors_block(
                    [
                        *blockers,
                        (
                            "Nothing was reversed. Reverse or correct "
                            "those later records first, then reverse "
                            "this batch."
                        ),
                    ]
                ),
            )
        for entry_id in changes.get("hours_entry_ids", []):
            conn.execute("DELETE FROM hours_entries WHERE id=?", (entry_id,))
        for employee_id in changes.get("added_workers", []):
            conn.execute("DELETE FROM workers WHERE employee_id=?", (employee_id,))
        for employee_id, old in changes.get("updated_workers", {}).items():
            cols = [c for c in store.WORKER_FIELDS if c in old]
            conn.execute(
                f"UPDATE workers SET {','.join(c + '=?' for c in cols)} "
                "WHERE employee_id=?",
                [old[c] for c in cols] + [employee_id],
            )
        conn.execute(
            "UPDATE applied_files SET reversed_date=? WHERE id=?",
            (self.today_fn().isoformat(), batch_id),
        )
        store.audit(
            conn,
            "import batch",
            batch_id,
            "reversed",
            f"{batch['kind']} file {batch['filename']} reversed; "
            "its rows were removed/restored.",
        )
        return self.html(
            "Import",
            f"<div class='ok'>Batch #{batch_id} reversed. The file can be "
            "applied again if needed.</div><p><a href='/import'>Import</a></p>",
        )

    def incident_withdraw(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        incident_id: str,
        verb: str,
    ) -> Response:
        incident = conn.execute(
            "SELECT withdrawn, withdraw_reason FROM incidents WHERE id=?",
            (incident_id,),
        ).fetchone()
        if incident is None:
            return self.html(
                "Not found",
                f"<h1>Case #{esc(incident_id)} not found</h1><p>Nothing changed.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect(f"/incidents/{incident_id}")
        if verb == "withdraw":
            raw_reason = f.get("reason", "")
            reason = raw_reason.strip()
            if not reason:
                return self.html(
                    "Case",
                    self.errors_block(["A reason is required to withdraw a case."]),
                )
            problem = self._control_char(
                "Withdraw reason", raw_reason, long_text=True
            ) or self._too_long("Withdraw reason", reason, 10000)
            if problem:
                return self.html("Case", self.errors_block([problem]))
            if incident["withdrawn"]:
                return self.html(
                    "Case",
                    self.errors_block(
                        [
                            (
                                f"Case #{incident_id} was already withdrawn: "
                                f"{incident['withdraw_reason']}. Nothing was "
                                "saved; the original reason stands."
                            )
                        ]
                    ),
                )
            conn.execute(
                "UPDATE incidents SET withdrawn=1, withdraw_reason=? "
                "WHERE id=? AND withdrawn=0",
                (reason, incident_id),
            )
            store.audit(conn, "incident", incident_id, "withdrawn", reason)
        else:
            if not incident["withdrawn"]:
                return self.html(
                    "Case",
                    self.errors_block(
                        [
                            (
                                f"Case #{incident_id} is not withdrawn, so it "
                                "cannot be restored. Nothing was saved."
                            )
                        ]
                    ),
                )
            conn.execute(
                "UPDATE incidents SET withdrawn=0, withdraw_reason='' "
                "WHERE id=? AND withdrawn=1",
                (incident_id,),
            )
            store.audit(conn, "incident", incident_id, "restored")
        return self.redirect(f"/incidents/{incident_id}")

    # -- training + permits ----------------------------------------------
    @staticmethod
    def _canonical_asof(raw: str) -> str:
        return raw.strip(" \t").translate(ARABIC_DIGITS)

    def _asof(self, q: Fields) -> date:
        raw = self._canonical_asof(q.get("asof") or "")
        today: date = self.today_fn()
        return date.fromisoformat(raw) if self.valid_date(raw) else today

    def _bad_asof(self, q: Fields, title: str) -> Response | None:
        """Named refusal for a typed as-of date that is not a date:
        falling back to today showed today's counts under a date
        the manager never chose. No as-of at all still means
        today; a present blank as-of is read as typed and refused
        naming the blank field, and a control character is named
        by its code instead of hiding in the refusal. A parameter
        name the page does not read (a mistyped as-of name) is
        refused naming it, never ignored while today's counts are
        shown as the chosen date's."""
        if "asof" not in q:
            return None
        raw = q.get("asof") or ""
        bad = next(
            (ch for ch in raw if ch != "\t" and unicodedata.category(ch) == "Cc"),
            None,
        )
        if bad is not None:
            problem = (
                "Typed as-of date contains control character "
                f"U+{ord(bad):04X}, which is not text; "
                "no counts are shown for it."
            )
        elif not raw.strip(" \t"):
            problem = (
                "Typed as-of date is blank; name a date "
                "(YYYY-MM-DD) or leave the as-of date out for "
                "today. No counts are shown for a blank as-of."
            )
        elif self.valid_date(self._canonical_asof(raw)):
            return None
        else:
            problem = (
                f"As-of date '{raw}' is not a valid date "
                "(YYYY-MM-DD); no counts are shown for it."
            )
        return self.html(title, self.errors_block([problem]))

    def _upload_text(self, f: Fields, files: Files) -> tuple[str, list[str]]:
        """(text, errors): explicit encoding choice, strict decode."""
        if "file" not in files:
            return "", ["Choose a CSV file."]
        encoding = f.get("encoding", "")
        if encoding not in ("utf-8", "windows-1256"):
            # Read as typed: a control character around the choice
            # is named by its code, and an unoffered typed value is
            # named as typed, so the manager sees what to fix.
            if problem := self._control_char("Encoding", encoding):
                return "", [problem]
            if not encoding:
                return "", [
                    (
                        "Choose the file encoding (UTF-8 or "
                        "Windows-1256) — it is never guessed."
                    )
                ]
            return "", [
                (
                    f"Encoding '{encoding}' is not one of the "
                    "choices offered; choose UTF-8 or "
                    "Windows-1256 — it is never guessed."
                )
            ]
        try:
            return files["file"][2].decode(
                "utf-8" if encoding == "utf-8" else "cp1256"
            ), []
        except UnicodeDecodeError:
            return "", [
                (
                    f"The file is not valid {encoding}; nothing "
                    "was imported and no character was dropped."
                )
            ]
