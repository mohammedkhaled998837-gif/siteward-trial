"""Exposure sample detail page and its actions.

One sample in full: convert an exceedance into exactly one
corrective action, correct the recorded values, or withdraw the
sample with a reason — each step kept in the sample history.
"""

from decimal import Decimal, InvalidOperation
from typing import cast

from .. import store
from ..importing_common import identity_key
from .app_helpers import withdraw_restore_form
from .common import Connection, Fields, Files, Response, Row, esc
from .exposure_detail_actions import ExposureDetailActionsMixin
from .exposure_io import _percent, _status


def _number(text: str) -> Decimal | None:
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if not value.is_finite() or value <= 0 or value.adjusted() > 12:
        return None
    return value


class ExposureDetailMixin(ExposureDetailActionsMixin):
    # -- detail + actions -------------------------------------------------
    def _row(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT e.*, s.name AS site_name, a.title AS action_title, "
                "a.status AS action_status, a.due_date AS action_due_date "
                "FROM exposure_samples e "
                "JOIN sites s ON s.id=e.site_id "
                "LEFT JOIN actions a ON a.id=e.action_id WHERE e.id=?",
                (pk,),
            ).fetchone(),
        )

    def exposure_detail(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        pk: str,
    ) -> Response:
        row = self._row(conn, pk)
        if row is None:
            return self.html("Exposure sample", "<h1>Not found</h1>", "404 Not Found")
        if method == "POST":
            return self._exposure_action(conn, row, f)
        history = conn.execute(
            "SELECT * FROM exposure_history WHERE sample_pk=? ORDER BY id",
            (row["id"],),
        ).fetchall()
        body = (
            f"<h1>{esc(row['sample_id'])} — {esc(row['agent'])}</h1>"
            f"<p>Site: {esc(row['site_name'])} · {esc(row['task_area'])} · "
            f"{esc(row['sampled_date'])} · sampled by {esc(row['sampled_by'])}"
            f" · {esc(row['worker_or_area'])}<br>"
            f"Measured {esc(row['measured_value'])} {esc(row['unit'])} "
            f"against entered limit {esc(row['limit_value'])} "
            f"{esc(row['unit'])} ({esc(row['averaging_period'])}) — "
            f"<b>{_percent(row)}% of limit, {_status(row)}</b><br>"
            f"Limit basis as cited: {esc(row['limit_basis'])}<br>"
            + (
                f"Corrective action: <a href='/actions/{row['action_id']}'>"
                f"{esc(row['action_title'])}</a> ({esc(row['action_status'])})<br>"
                if row["action_id"]
                else ""
            )
            + (
                f"Withdrawn: {esc(row['withdraw_reason'])}<br>"
                if row["withdrawn"]
                else ""
            )
            + f"{esc(row['notes'])}</p>"
            "<p><a href='/exposure'>All samples</a></p>"
        )
        if (
            not row["withdrawn"]
            and _status(row) == "over limit"
            and not row["action_id"]
        ):
            body += (
                "<form method='post' class='card'>"
                "<h2>Convert exceedance to corrective action</h2>"
                "<input type='hidden' name='form' value='convert'>"
                "<label>Action title</label><input name='title'>"
                "<label>Owner</label><input name='owner'>"
                "<label>Due date (YYYY-MM-DD)</label><input name='due_date'>"
                "<label><input type='checkbox' "
                "name='confirm_duplicate_action' value='1'> "
                "Separate work from an identical open action</label>"
                "<input name='duplicate_action_reason' "
                "placeholder='Why it is separate work'>"
                "<button>Convert to action</button></form>"
            )
        if not row["withdrawn"]:
            body += (
                "<form method='post' class='card'>"
                "<h2>Correct sampler/values</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Sampled date (YYYY-MM-DD)</label>"
                f"<input name='sampled_date' value='{esc(row['sampled_date'])}'>"
                "<label>Sampled by</label>"
                f"<input name='sampled_by' value='{esc(row['sampled_by'])}'>"
                "<label>Measured value</label>"
                f"<input name='measured_value' value='{esc(row['measured_value'])}'>"
                "<label>Limit value</label>"
                f"<input name='limit_value' value='{esc(row['limit_value'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                + withdraw_restore_form("withdraw", "Withdraw sample")
            )
        else:
            body += withdraw_restore_form("restore", "Restore sample")
        body += (
            "<h2>History</h2><table><tr><th>Date</th><th>Event</th>"
            "<th>Detail</th></tr>"
            + "".join(
                f"<tr><td>{esc(h['event_date'])}</td><td>{esc(h['event'])}</td>"
                f"<td>{esc(h['detail'])}</td></tr>"
                for h in history
            )
            + "</table>"
        )
        return self.html(f"{row['sample_id']} — exposure sample", body)

    def _exposure_refusal(self, row: Row, errors: list[str]) -> Response:
        return self.html(
            "Exposure sample",
            self.errors_block(errors)
            + f"<p><a href='/exposure/{row['id']}'>Back to sample</a></p>",
            "400 Bad Request",
        )

    def _history(
        self, conn: Connection, row: Row, event: str, detail: str, when: str
    ) -> None:
        conn.execute(
            "INSERT INTO exposure_history(sample_pk, event_date, event, "
            "detail) VALUES(?,?,?,?)",
            (row["id"], when, event, detail),
        )

    def _exposure_action(self, conn: Connection, row: Row, f: Fields) -> Response:
        form = f.get("form", "")
        if form in ("withdraw", "restore"):
            return self._exposure_withdraw(conn, row, f, form)
        if row["withdrawn"]:
            return self._exposure_refusal(
                row,
                [
                    (
                        f"Sample {row['sample_id']} is withdrawn "
                        f"({row['withdraw_reason']}); restore it first."
                    )
                ],
            )
        if form == "convert":
            return self._exposure_convert(conn, row, f)
        if form == "correct":
            return self._exposure_correct(conn, row, f)
        return self._exposure_refusal(row, [f"Unknown form '{form}'."])

    def _exposure_convert(self, conn: Connection, row: Row, f: Fields) -> Response:
        title = f.get("title", "").strip()
        owner = f.get("owner", "").strip()
        due = f.get("due_date", "").strip()
        errors: list[str] = []
        if row["action_id"]:
            errors.append(
                "That exceedance is already converted to corrective "
                f"action '{row['action_title']}'; converting again "
                "would count the work twice."
            )
        elif _status(row) != "over limit":
            errors.append(
                f"Sample {row['sample_id']} is {_status(row)} "
                f"({_percent(row)}% of its entered limit), not over "
                "the limit; only an exceedance converts to an action."
            )
        errors += [
            f"{k} is empty; enter it."
            for k, v in (("title", title), ("owner", owner), ("due_date", due))
            if not v
        ]
        if due and not self.valid_date(due):
            errors.append(f"due_date '{due}' is not a valid YYYY-MM-DD date.")
        elif due and due < str(row["sampled_date"]):
            errors.append(
                f"due_date {due} is before sample {row['sample_id']} "
                f"was sampled on {row['sampled_date']}; an action for "
                "an exceedance cannot be due before the sample that "
                "found it, so nothing was converted."
            )
        if self.valid_date(due):
            # Same site-life rule as creating the action by hand
            # or converting a hazard report: an action due after
            # the site closed would stand open at a closed site,
            # never faced at closure. Due on the closure day
            # itself stands.
            site = conn.execute(
                "SELECT * FROM sites WHERE id=?", (row["site_id"],)
            ).fetchone()
            problem = self.lifecycle_error(site, due, "corrective action")
            if problem:
                errors.append(problem)
        duplicate_action = None
        if title and owner and self.valid_date(due):
            # Converting into an identical open action (same title,
            # site, owner and due date) would count the same work
            # twice, exactly as creating it by hand would; the same
            # separate-work tick and reason are required here.
            duplicate_action = self.find_duplicate_action(
                conn, title, owner, row["site_id"], due
            )
            if duplicate_action is not None:
                confirm = f.get("confirm_duplicate_action", "")
                if confirm not in ("", "1"):
                    errors.append(
                        "The separate-work confirmation box was sent as "
                        f"'{confirm}'; only a ticked box confirms the "
                        "action is genuinely separate work. Nothing was "
                        "saved."
                    )
                elif confirm != "1":
                    errors.append(
                        "An identical open action already exists "
                        f"(action #{duplicate_action['id']}: same "
                        "title, site, owner and due date). Nothing "
                        "was saved. If this is genuinely separate "
                        "work, tick the confirmation and write why."
                    )
                elif not f.get("duplicate_action_reason", "").strip():
                    errors.append(
                        "A reason is required to convert an exceedance "
                        "into a second identical action: write why it "
                        "is separate work."
                    )
        if errors:
            return self._exposure_refusal(row, errors)
        cur = conn.execute(
            "INSERT INTO actions(title, description, site_id, owner, "
            "due_date, exposure_sample_id, created_date) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                title,
                (
                    f"Exposure exceedance {row['sample_id']}: "
                    f"{row['agent']} measured {row['measured_value']} "
                    f"{row['unit']} against entered limit "
                    f"{row['limit_value']} {row['unit']} "
                    f"({_percent(row)}% of limit; {row['limit_basis']})."
                ),
                row["site_id"],
                owner,
                due,
                row["id"],
                self.today_fn().isoformat(),
            ),
        )
        conn.execute(
            "UPDATE exposure_samples SET action_id=? WHERE id=?",
            (cur.lastrowid, row["id"]),
        )
        conn.execute(
            "INSERT INTO action_history(action_id, event_date, event, "
            "detail) VALUES(?,?,?,?)",
            (
                cur.lastrowid,
                self.today_fn().isoformat(),
                "created",
                f"Converted from exposure sample {row['sample_id']}.",
            ),
        )
        if duplicate_action is not None:
            store.audit(
                conn,
                "action",
                cur.lastrowid,
                "separate action confirmed",
                f"Identical to open action "
                f"#{duplicate_action['id']}; converted as "
                "separate because: " + f["duplicate_action_reason"].strip(),
                on=self.today_fn(),
            )
        self._history(
            conn,
            row,
            "converted",
            f"Converted to corrective action '{title}'.",
            self.today_fn().isoformat(),
        )
        return self.redirect(f"/exposure/{row['id']}")

    def _event_fields(self, f: Fields) -> tuple[str, str, str, list[str]]:
        reason = f.get("reason", "").strip()
        actor = f.get("actor", "").strip()
        event_date = f.get("event_date", "").strip()
        errors = [
            f"{k} is empty; enter it."
            for k, v in (
                ("reason", reason),
                ("actor", actor),
                ("event_date", event_date),
            )
            if not v
        ]
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid date.")
        future = self.future_event_date_error(event_date)
        if future:
            errors.append(future)
        return reason, actor, event_date, errors

    def _identical_standing_sample(
        self,
        conn: Connection,
        row: Row,
        sampled_by: str,
        measured: Decimal,
        limit: Decimal,
        sampled_date: str | None = None,
    ) -> Row | None:
        """Another standing sample identical to this one as it would
        stand with the given sampler and values, or None. The same
        identity comparison the recording door refuses: one
        measurement never counts twice, however it arrives."""
        text_keys = (
            "agent",
            "task_area",
            "worker_or_area",
            "unit",
            "limit_basis",
            "averaging_period",
            "notes",
        )
        for other in conn.execute(
            "SELECT * FROM exposure_samples WHERE site_id=? "
            "AND sampled_date=? AND withdrawn=0 AND id<>? ORDER BY id",
            (row["site_id"], sampled_date or row["sampled_date"], row["id"]),
        ):
            if (
                identity_key(str(other["sampled_by"])) == identity_key(sampled_by)
                and all(
                    identity_key(str(other[key])) == identity_key(str(row[key]))
                    for key in text_keys
                )
                and Decimal(str(other["measured_value"])) == measured
                and Decimal(str(other["limit_value"])) == limit
            ):
                return cast(Row, other)
        return None
