"""Incident follow-up actions: complete, reopen, correct,
withdraw/restore and CSV export. Split from incident_followups.py
by job; IncidentFollowupsMixin inherits this.
"""

import csv
import io

from .common import Connection, Fields, Files, PageMixin, Response, Row
from .drills_actions import csv_cell
from .incident_followups_common import (
    completion_days,
    done_date_error,
    due_date_error,
    incident_label,
    live_followup_item_id,
    median_completion_days,
    median_completion_text,
)


class IncidentFollowupsActionsMixin(PageMixin):
    # IncidentFollowupsMixin provides these; declared for the checker.
    def _followup_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _due_state(self, r: Row) -> str:
        raise NotImplementedError

    def _followup_done_life_error(
        self, conn: Connection, incident_id: object, done_date: str
    ) -> str:
        # A done date is work that happened at the incident's
        # site, like a safety finding's closure: recording,
        # completing or restoring one dated after the site closed
        # (or before it opened) is refused naming the site and
        # that date, so no live done item stands outside site
        # life. The due date is planned and binds nothing.
        if not done_date:
            return ""
        site = conn.execute(
            "SELECT s.* FROM sites s JOIN incidents i ON i.site_id=s.id WHERE i.id=?",
            (incident_id,),
        ).fetchone()
        return self.lifecycle_error(site, done_date, "incident follow-up done")

    def _followup_refusal(self, r: Row, errors: list[str]) -> Response:
        return self.html(
            "Incident follow-up",
            self.errors_block(errors)
            + f"<p><a href='/incident-followups/{r['id']}'>Back to item</a></p>",
        )

    def _followup_action(self, conn: Connection, r: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore", "reopen", "correct"):
            reason = f.get("reason", "").strip()
            actor = f.get("actor", "").strip()
            event_date = f.get("event_date", "").strip()
            errors = [
                f"{k} is empty; enter it — it is never filled in for you."
                for k, val in (
                    ("reason", reason),
                    ("actor", actor),
                    ("event_date", event_date),
                )
                if not val
            ]
            if event_date and not self.valid_date(event_date):
                errors.append(
                    f"event_date '{event_date}' is not a valid YYYY-MM-DD date."
                )
            elif event_date:
                future = self.future_event_date_error(event_date)
                if future:
                    errors.append(future)
            if form == "withdraw" and r["withdrawn"]:
                errors.append(f"Item {r['followup_id']} is already withdrawn.")
            if form == "restore" and not r["withdrawn"]:
                errors.append(f"Item {r['followup_id']} is not withdrawn.")
            if form == "restore" and r["withdrawn"]:
                incident = conn.execute(
                    "SELECT withdrawn FROM incidents WHERE id=?",
                    (r["incident_id"],),
                ).fetchone()
                if incident is not None and incident["withdrawn"]:
                    errors.append(
                        f"Item {r['followup_id']} belongs to a "
                        "withdrawn incident; restore the incident "
                        "before restoring this item — nothing was "
                        "stored."
                    )
                dup_id = live_followup_item_id(
                    conn, r["incident_id"], r["item"], r["id"]
                )
                if dup_id is not None:
                    errors.append(
                        f"Item '{r['item']}' is already live as "
                        f"{dup_id} on this incident; restoring "
                        "would count it twice."
                    )
                # The incident date may have been corrected later
                # while this item stood withdrawn (the edit door
                # names live items only), so restoring rechecks
                # the entry rule: due or done before the incident
                # stays withdrawn, naming both dates.
                if str(r["due_date"]) < str(r["incident_date"]):
                    errors.append(
                        f"Item {r['followup_id']} due_date "
                        f"{r['due_date']} is before the incident "
                        f"date {r['incident_date']}; there was "
                        "nothing to follow up yet. Nothing was "
                        "stored; correct the incident date first."
                    )
                problem = self._followup_done_life_error(
                    conn, r["incident_id"], str(r["done_date"] or "")
                )
                if problem:
                    errors.append(problem)
                if r["done_date"] and str(r["done_date"]) < str(r["incident_date"]):
                    errors.append(
                        f"Item {r['followup_id']} done_date "
                        f"{r['done_date']} is before the incident "
                        f"date {r['incident_date']}; there was "
                        "nothing to follow up yet. Nothing was "
                        "stored; correct the incident date first."
                    )
            if form in ("correct", "reopen") and r["withdrawn"]:
                errors.append(
                    f"Item {r['followup_id']} is withdrawn "
                    f"({r['withdraw_reason']}); restore it before "
                    "correcting or reopening it — nothing was stored."
                )
            if form == "reopen" and r["status"] != "done":
                errors.append(f"Item {r['followup_id']} is not done; it cannot reopen.")
            if form == "reopen" and event_date and self.valid_date(event_date):
                # Reopening puts the item back open at the incident's
                # site, so a reopening dated after that site closed
                # (or before it opened) is refused naming the site
                # and that date, as completing it then already is;
                # reopening on the closure day itself stands.
                site = conn.execute(
                    "SELECT s.* FROM sites s JOIN incidents i "
                    "ON i.site_id=s.id WHERE i.id=?",
                    (r["incident_id"],),
                ).fetchone()
                life = self.lifecycle_error(
                    site, event_date, "incident follow-up reopening"
                )
                if life:
                    errors.append(life)
            if form == "correct":
                item = f.get("item", "").strip()
                owner = f.get("owner", "").strip()
                due = f.get("due_date", "").strip()
                errors += [
                    f"{k} is empty; enter it — it is never filled in for you."
                    for k, val in (("item", item), ("owner", owner), ("due_date", due))
                    if not val
                ]
                # A done item's doer name is correctable here too: a
                # sent blank is refused by name, an old form without
                # the field keeps the recorded name.
                if (
                    "done_by" in f
                    and r["status"] == "done"
                    and not f.get("done_by", "").strip()
                ):
                    errors.append(
                        "done_by is empty; enter it — it is never filled in for you."
                    )
                if due and not self.valid_date(due):
                    errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
                elif due:
                    refusal = due_date_error(due, r["incident_date"])
                    if refusal:
                        errors.append(refusal)
                done_by = (
                    f.get("done_by", "").strip()
                    if "done_by" in f and r["status"] == "done"
                    else r["done_by"]
                )
                if (
                    item
                    and owner
                    and due
                    and (item, owner, due, done_by)
                    == (r["item"], r["owner"], r["due_date"], r["done_by"])
                ):
                    errors.append(
                        f"Item {r['followup_id']} already stands with "
                        "these values; nothing was stored."
                    )
                if item:
                    dup_id = live_followup_item_id(
                        conn, r["incident_id"], item, r["id"]
                    )
                    if dup_id is not None:
                        errors.append(
                            f"Item '{item}' is already live as "
                            f"{dup_id} on this incident."
                        )
            if errors:
                return self._followup_refusal(r, errors)
            note = f"{form} {event_date} by {actor}: {reason}. " + (
                r["correction_note"] or ""
            )
            if form == "withdraw":
                conn.execute(
                    "UPDATE incident_followups SET withdrawn=1, withdraw_reason=?, "
                    "correction_note=? WHERE id=?",
                    (f"{reason} — {actor}, {event_date}", note, r["id"]),
                )
            elif form == "restore":
                conn.execute(
                    "UPDATE incident_followups SET withdrawn=0, withdraw_reason='', "
                    "correction_note=? WHERE id=?",
                    (note, r["id"]),
                )
            elif form == "reopen":
                conn.execute(
                    "UPDATE incident_followups SET status='open', done_date='', "
                    "done_by='', evidence_note='', correction_note=? WHERE id=?",
                    (
                        f"Reopened {event_date} by {actor}: {reason} "
                        f"(was done {r['done_date']} by {r['done_by']}: "
                        f"{r['evidence_note']}). " + (r["correction_note"] or ""),
                        r["id"],
                    ),
                )
            else:
                item = f.get("item", "").strip()
                owner = f.get("owner", "").strip()
                due = f.get("due_date", "").strip()
                done_by = (
                    f.get("done_by", "").strip()
                    if "done_by" in f and r["status"] == "done"
                    else r["done_by"]
                )
                conn.execute(
                    "UPDATE incident_followups SET item=?, owner=?, due_date=?, "
                    "done_by=?, correction_note=? WHERE id=?",
                    (
                        item,
                        owner,
                        due,
                        done_by,
                        f"Corrected {event_date} by {actor}: item "
                        f"{r['item']} -> {item}, owner {r['owner']} -> {owner}, "
                        f"due {r['due_date']} -> {due}, "
                        f"done by {r['done_by']} -> {done_by} ({reason}). "
                        + (r["correction_note"] or ""),
                        r["id"],
                    ),
                )
            return self.redirect(f"/incident-followups/{r['id']}")
        if r["withdrawn"]:
            return self._followup_refusal(
                r,
                [
                    (
                        f"Item {r['followup_id']} is withdrawn "
                        f"({r['withdraw_reason']}); restore it first."
                    )
                ],
            )
        if form == "complete":
            done_date = f.get("done_date", "").strip()
            done_by = f.get("done_by", "").strip()
            evidence = f.get("evidence_note", "").strip()
            errors = [
                f"{k} is empty; a done item needs its {k} as evidence."
                for k, val in (
                    ("done_date", done_date),
                    ("done_by", done_by),
                    ("evidence_note", evidence),
                )
                if not val
            ]
            if done_date and not self.valid_date(done_date):
                errors.append(
                    f"done_date '{done_date}' is not a valid YYYY-MM-DD date."
                )
            if done_date and self.valid_date(done_date):
                refusal = done_date_error(
                    done_date, r["incident_date"], self.today_fn()
                )
                if refusal:
                    errors.append(refusal)
                problem = self._followup_done_life_error(
                    conn, r["incident_id"], done_date
                )
                if problem:
                    errors.append(problem)
            if r["status"] == "done":
                errors.append(f"Item {r['followup_id']} is already done.")
            if errors:
                return self._followup_refusal(r, errors)
            conn.execute(
                "UPDATE incident_followups SET status='done', done_date=?, "
                "done_by=?, evidence_note=? WHERE id=?",
                (done_date, done_by, evidence, r["id"]),
            )
            return self.redirect(f"/incident-followups/{r['id']}")
        return self._followup_refusal(r, [f"form '{form}' is not a known action."])

    def incident_followups_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            [
                "followup_id",
                "incident",
                "item",
                "owner",
                "due_date",
                "status",
                "state",
                "done_date",
                "done_by",
                "evidence_note",
                "notes",
                "correction_note",
                "median_completion_days",
            ]
        )
        rows = self._followup_rows(conn)
        median_text = median_completion_text(
            median_completion_days(completion_days(rows))
        )
        for r in rows:
            writer.writerow(
                [
                    csv_cell(r["followup_id"]),
                    csv_cell(incident_label(r)),
                    csv_cell(r["item"]),
                    csv_cell(r["owner"]),
                    r["due_date"],
                    "withdrawn" if r["withdrawn"] else r["status"],
                    csv_cell(self._due_state(r)),
                    r["done_date"],
                    csv_cell(r["done_by"]),
                    csv_cell(r["evidence_note"]),
                    csv_cell(r["notes"]),
                    csv_cell(r["correction_note"] or ""),
                    median_text,
                ]
            )
        return (
            "200 OK",
            [("Content-Type", "text/csv; charset=utf-8")],
            out.getvalue().encode(),
        )
