"""Observation correction page, split from correct_inspections."""

from typing import TYPE_CHECKING, cast

from .. import store
from ..importing_common import identity_key
from .common import (
    Connection,
    Fields,
    Files,
    PageMixin,
    Response,
    Row,
    esc,
    field_changes,
)


def identical_live_observation(
    conn: Connection,
    inspection_id: object,
    values: dict[str, str],
    exclude_id: object = None,
) -> Row | None:
    """The standing live observation identical to these values.

    One finding, one identity: a case/spacing respelling of the
    description, observer, location and severity on the same
    date in the same round is the same observation, never a
    second live one counted twice. A withdrawn observation does
    not block re-recording.
    """
    for row in conn.execute(
        "SELECT * FROM observations WHERE inspection_id=? AND withdrawn=0 ORDER BY id",
        (inspection_id,),
    ):
        if exclude_id is not None and str(row["id"]) == str(exclude_id):
            continue
        if str(row["observed_date"]) != values["observed_date"]:
            continue
        if all(
            identity_key(str(row[k] or "")) == identity_key(values[k])
            for k in ("description", "observer", "location", "severity")
        ):
            return cast(Row, row)
    return None


def identical_observation_error(other: Row) -> str:
    return (
        f"This observation is already recorded as #{other['id']} "
        f'"{other["description"]}" with the same date, observer, '
        "location and severity; the same finding is never recorded "
        "twice. Nothing was saved."
    )


class CorrectObservationsMixin(PageMixin):
    if TYPE_CHECKING:

        def _refusal(self, title: str, message: str) -> Response: ...

        def _already_withdrawn(
            self, conn: Connection, entity_id: str, label: str
        ) -> str: ...

        @staticmethod
        def _first_withdraw_reason(
            conn: Connection, entity: str, entity_id: str
        ) -> str: ...

        def _written_reason(self, f: Fields, verb: str) -> tuple[str, str | None]: ...

        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

        def _too_far_future(
            self, label: str, value: str | None, days: int | None, tail: str
        ) -> str | None: ...

    def observation_correct(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        observation_id: str,
        verb: str,
    ) -> Response:
        obs = conn.execute(
            "SELECT * FROM observations WHERE id=?", (observation_id,)
        ).fetchone()
        if obs is None:
            return self.html(
                "Not found",
                f"<h1>Observation #{esc(observation_id)} not found</h1>"
                "<p>Nothing changed.</p>",
                "404 Not Found",
            )
        if method != "POST":
            return self.redirect("/inspections")
        if verb in ("withdraw", "edit", "reopen") and obs["withdrawn"]:
            # A withdrawn observation is preserved as recorded;
            # restore it first, then correct or reopen it, so a
            # recorded closure is never cleared while withdrawn.
            return self._refusal(
                "Observation",
                self._already_withdrawn(conn, observation_id, "Observation"),
            )
        if obs["inspection_id"]:
            insp = conn.execute(
                "SELECT * FROM inspections WHERE id=?", (obs["inspection_id"],)
            ).fetchone()
            if insp is not None and self.round_read_only(insp):
                return self.round_refusal(insp)
        if verb == "edit":
            errors: list[str] = []
            if not f.get("description", "").strip():
                errors.append("Observation description is required.")
            for label, value, limit, long_text in (
                (
                    "Observation description",
                    f.get("description", ""),
                    10000,
                    True,
                ),
                ("Observer", f.get("observer", ""), 300, False),
                ("Where", f.get("location", ""), 300, False),
                ("Severity", f.get("severity", ""), 300, False),
            ):
                # Cap on the stripped value as before; the guard
                # reads the value as typed, because strip removes
                # VT/FF/NEL and would silently trim them away.
                problem = self._too_long(label, value.strip(), limit)
                if problem:
                    errors.append(problem)
                problem = self._control_char(label, value, long_text)
                if problem:
                    errors.append(problem)
            if not f.get("observed_date"):
                errors.append(
                    "Observation date is required — a cleared date is "
                    "not filled back in. Nothing changed."
                )
            elif not self.valid_date(f["observed_date"]):
                errors.append(
                    f"observed_date '{f['observed_date']}' is not a "
                    "valid date. Nothing was saved."
                )
            else:
                # Same chosen horizon as recording the finding.
                problem = self._too_far_future(
                    "observed_date",
                    f["observed_date"],
                    store.future_horizon_days(conn),
                    "this cannot already have been observed",
                )
                if problem:
                    errors.append(problem)
                if f["observed_date"] != obs["observed_date"]:
                    # Same site-life rule as recording the finding:
                    # a corrected date before the site opened (or
                    # after it closed) back-fills a period the site
                    # was not in. An edit leaving the date alone at
                    # a since-closed site still records.
                    problem = self.lifecycle_error(
                        conn.execute(
                            "SELECT * FROM sites WHERE id=?", (obs["site_id"],)
                        ).fetchone(),
                        f["observed_date"],
                        "observation",
                    )
                    if problem:
                        errors.append(problem)
                # A corrected date past a linked corrective
                # action's due date (or its closed date) would
                # leave that action due before the observation it
                # answers, the state action entry and correction
                # refuse; the observation date stands instead.
                for action in conn.execute(
                    "SELECT title, due_date, closed_date FROM actions "
                    "WHERE observation_id=? ORDER BY id",
                    (observation_id,),
                ).fetchall():
                    if str(action["due_date"]) < f["observed_date"]:
                        errors.append(
                            f"Observation date {f['observed_date']} is "
                            f"after corrective action '{action['title']}' "
                            f"is due {action['due_date']}; an action "
                            "cannot be due before the observation it "
                            "answers, so nothing changed."
                        )
                    elif (
                        action["closed_date"]
                        and str(action["closed_date"]) < f["observed_date"]
                    ):
                        errors.append(
                            f"Observation date {f['observed_date']} is "
                            f"after corrective action '{action['title']}' "
                            f"was closed {action['closed_date']}; an "
                            "action cannot close before the observation "
                            "it answers, so nothing changed."
                        )
            if errors:
                return self.html("Observation", self.errors_block(errors))
            new_values: dict[str, str | int] = {
                "description": f["description"].strip(),
                "location": f.get("location", "").strip(),
                "severity": f.get("severity", "").strip(),
                "observer": f.get("observer", "").strip(),
                "observed_date": f["observed_date"],
            }
            changes = field_changes(obs, new_values)
            if not changes:
                # Same rule as the round edit above: recorded
                # values resubmitted write no false audit line
                # and do not start rework on a returned round.
                return self._refusal(
                    "Observation",
                    (
                        f"Observation #{observation_id} already stands "
                        "with these values; nothing was changed."
                    ),
                )
            clash = identical_live_observation(
                conn,
                obs["inspection_id"],
                {k: str(v) for k, v in new_values.items()},
                exclude_id=observation_id,
            )
            if clash is not None:
                return self._refusal("Observation", identical_observation_error(clash))
            if obs["inspection_id"]:
                conn.execute(
                    "UPDATE inspections SET rework_started=1 WHERE id=? "
                    "AND review_status='returned'",
                    (obs["inspection_id"],),
                )
            conn.execute(
                "UPDATE observations SET description=?, location=?, "
                "severity=?, observer=?, observed_date=? WHERE id=?",
                (*new_values.values(), observation_id),
            )
            store.audit(
                conn,
                "observation",
                observation_id,
                "edited",
                "; ".join(changes),
                on=self.today_fn(),
            )
        elif verb == "withdraw":
            reason = f.get("reason", "").strip()
            # Guard as typed: strip would hide a trailing VT/FF/NEL.
            problem = self._too_long("Withdraw reason", reason, 10000) or (
                self._control_char("Withdraw reason", f.get("reason", ""), True)
            )
            if problem:
                return self.html("Observation", self.errors_block([problem]))
            if obs["withdrawn"]:
                return self._refusal(
                    "Observation",
                    self._already_withdrawn(conn, observation_id, "Observation"),
                )
            if not reason:
                return self._refusal(
                    "Observation",
                    (
                        "Withdraw reason is required — write why this "
                        "observation is being withdrawn. "
                        "Nothing was changed."
                    ),
                )
            # A live corrective action answers this observation;
            # withdrawing the observation would leave that work
            # standing on a withdrawn source, so deal with the
            # action on its screen first, like a converted hazard
            # report. A withdrawn action does not block.
            live_action = conn.execute(
                "SELECT id, title FROM actions WHERE observation_id=? "
                "AND status!='withdrawn' ORDER BY id LIMIT 1",
                (observation_id,),
            ).fetchone()
            if live_action is not None:
                return self._refusal(
                    "Observation",
                    (
                        f"Observation #{observation_id} has live "
                        f"corrective action '{live_action['title']}' "
                        f"(#{live_action['id']}); withdraw that action "
                        "on its screen instead, so the observation and "
                        "the work stay linked. Nothing was changed."
                    ),
                )
            cur = conn.execute(
                "UPDATE observations SET withdrawn=1 WHERE id=? AND withdrawn=0",
                (observation_id,),
            )
            if cur.rowcount != 1:
                return self._refusal(
                    "Observation",
                    self._already_withdrawn(conn, observation_id, "Observation"),
                )
            if obs["inspection_id"]:
                conn.execute(
                    "UPDATE inspections SET rework_started=1 WHERE id=? "
                    "AND review_status='returned'",
                    (obs["inspection_id"],),
                )
            store.audit(
                conn,
                "observation",
                observation_id,
                "withdrawn",
                reason,
                on=self.today_fn(),
            )
        elif verb in ("restore", "reopen"):
            if verb == "restore" and not obs["withdrawn"]:
                return self._refusal(
                    "Observation",
                    (
                        f"Observation #{observation_id} is not withdrawn, "
                        "so there is nothing to restore. "
                        "Nothing was changed."
                    ),
                )
            if verb == "reopen" and obs["status"] != "closed":
                return self._refusal(
                    "Observation",
                    (
                        f"Observation #{observation_id} is not closed "
                        f"(status: {obs['status']}), so there is nothing "
                        "to reopen. Nothing was changed."
                    ),
                )
            reason, problem = self._written_reason(
                f, "Restore" if verb == "restore" else "Reopen"
            )
            if problem:
                return self._refusal("Observation", problem)
            if verb == "restore":
                # Restoring brings the finding back live at its
                # site, so the same site-life rule as recording
                # it applies to its observed date: a finding
                # observed after the site closed (withdrawn
                # before closure, so closure was not blocked)
                # stays withdrawn.
                problem = self.lifecycle_error(
                    conn.execute(
                        "SELECT * FROM sites WHERE id=?", (obs["site_id"],)
                    ).fetchone(),
                    str(obs["observed_date"]),
                    "observation",
                )
                if problem:
                    return self._refusal("Observation", problem)
                clash = identical_live_observation(
                    conn,
                    obs["inspection_id"],
                    {
                        k: str(obs[k] or "")
                        for k in (
                            "description",
                            "observer",
                            "location",
                            "severity",
                            "observed_date",
                        )
                    },
                    exclude_id=observation_id,
                )
                if clash is not None:
                    return self._refusal(
                        "Observation", identical_observation_error(clash)
                    )
                cur = conn.execute(
                    "UPDATE observations SET withdrawn=0 WHERE id=? AND withdrawn=1",
                    (observation_id,),
                )
                event = "restored"
            else:
                # Reopening brings the finding back open at its
                # site today, so the same site-life rule as
                # restoring it applies: after the site closed a
                # closed observation stays closed, instead of
                # standing open where nobody works.
                problem = self.lifecycle_error(
                    conn.execute(
                        "SELECT * FROM sites WHERE id=?", (obs["site_id"],)
                    ).fetchone(),
                    self.today_fn().isoformat(),
                    "observation reopening",
                )
                if problem:
                    return self._refusal("Observation", problem)
                cur = conn.execute(
                    "UPDATE observations SET status='open', closure_note='' "
                    "WHERE id=? AND status='closed'",
                    (observation_id,),
                )
                event = "reopened"
            if cur.rowcount != 1:
                return self._refusal(
                    "Observation",
                    (
                        f"Observation #{observation_id} changed state "
                        "before this was recorded; nothing was changed."
                    ),
                )
            if obs["inspection_id"]:
                conn.execute(
                    "UPDATE inspections SET rework_started=1 WHERE id=? "
                    "AND review_status='returned'",
                    (obs["inspection_id"],),
                )
            if verb == "restore":
                first = self._first_withdraw_reason(conn, "observation", observation_id)
                detail = f"withdraw was: {first} — {reason}"
            else:
                detail = f"closure was: {obs['closure_note']} — {reason}"
            store.audit(
                conn, "observation", observation_id, event, detail, on=self.today_fn()
            )
        target = (
            f"/inspections/{obs['inspection_id']}"
            if obs["inspection_id"]
            else "/inspections"
        )
        return self.redirect(target)
