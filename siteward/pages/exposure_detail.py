"""Exposure sample detail page and its actions.

One sample in full: convert an exceedance into exactly one
corrective action, correct the recorded values, or withdraw the
sample with a reason — each step kept in the sample history.
"""

from decimal import Decimal, InvalidOperation
from typing import cast

from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .exposure_io import _percent, _status


def _number(text: str) -> Decimal | None:
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if not value.is_finite() or value <= 0 or value.adjusted() > 12:
        return None
    return value


class ExposureDetailMixin(PageMixin):
    # -- detail + actions -------------------------------------------------
    def _row(self, conn: Connection, pk: str) -> Row | None:
        return cast(
            Row | None,
            conn.execute(
                "SELECT e.*, s.name AS site_name, a.title AS action_title, "
                "a.status AS action_status FROM exposure_samples e "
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
                "<button>Convert to action</button></form>"
            )
        if not row["withdrawn"]:
            body += (
                "<form method='post' class='card'><h2>Correct values</h2>"
                "<input type='hidden' name='form' value='correct'>"
                "<label>Measured value</label>"
                f"<input name='measured_value' value='{esc(row['measured_value'])}'>"
                "<label>Limit value</label>"
                f"<input name='limit_value' value='{esc(row['limit_value'])}'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Correct</button></form>"
                "<form method='post' class='card'><h2>Withdraw sample</h2>"
                "<input type='hidden' name='form' value='withdraw'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Withdraw</button></form>"
            )
        else:
            body += (
                "<form method='post' class='card'><h2>Restore sample</h2>"
                "<input type='hidden' name='form' value='restore'>"
                "<label>Reason</label><input name='reason'>"
                "<label>Actor</label><input name='actor'>"
                "<label>Date (YYYY-MM-DD)</label><input name='event_date'>"
                "<button>Restore</button></form>"
            )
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
        return reason, actor, event_date, errors

    def _exposure_correct(self, conn: Connection, row: Row, f: Fields) -> Response:
        measured = f.get("measured_value", "").strip()
        limit = f.get("limit_value", "").strip()
        reason, actor, event_date, errors = self._event_fields(f)
        for key, value in (
            ("measured_value", measured),
            ("limit_value", limit),
        ):
            if not value:
                errors.append(f"{key} is empty; enter it.")
            elif _number(value) is None:
                errors.append(f"{key} '{value}' is not a positive number.")
        if errors:
            return self._exposure_refusal(row, errors)
        conn.execute(
            "UPDATE exposure_samples SET measured_value=?, limit_value=? WHERE id=?",
            (measured, limit, row["id"]),
        )
        self._history(
            conn,
            row,
            "corrected",
            f"Measured {row['measured_value']} -> {measured} {row['unit']}, "
            f"limit {row['limit_value']} -> {limit} {row['unit']}: "
            f"{reason} ({actor})",
            event_date,
        )
        return self.redirect(f"/exposure/{row['id']}")

    def _exposure_withdraw(
        self, conn: Connection, row: Row, f: Fields, form: str
    ) -> Response:
        reason, actor, event_date, errors = self._event_fields(f)
        if form == "withdraw" and row["withdrawn"]:
            errors.append(f"Sample {row['sample_id']} is already withdrawn.")
        if form == "restore" and not row["withdrawn"]:
            errors.append(f"Sample {row['sample_id']} is not withdrawn.")
        if errors:
            return self._exposure_refusal(row, errors)
        if form == "withdraw":
            conn.execute(
                "UPDATE exposure_samples SET withdrawn=1, withdraw_reason=? WHERE id=?",
                (f"{reason} ({actor}, {event_date})", row["id"]),
            )
        else:
            conn.execute(
                "UPDATE exposure_samples SET withdrawn=0, "
                "withdraw_reason='' WHERE id=?",
                (row["id"],),
            )
        self._history(conn, row, form, f"{reason} ({actor})", event_date)
        return self.redirect(f"/exposure/{row['id']}")
