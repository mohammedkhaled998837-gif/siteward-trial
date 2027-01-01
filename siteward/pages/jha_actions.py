"""Job hazard analysis actions: steps, review, sign-off, revision,
withdraw/restore, and CSV export.  See pages/jha.py for sources."""

from ..importing_common import identity_key
from .common import Connection, Fields, PageMixin, Response, Row, esc
from .jha_action_forms import JhaActionFormsMixin
from .jha_action_withdraw import JhaActionWithdrawMixin

CONTROL_KINDS = (
    "elimination",
    "substitution",
    "engineering",
    "administrative",
    "ppe",
)


class JhaActionsMixin(JhaActionFormsMixin, JhaActionWithdrawMixin, PageMixin):
    def _jha(self, conn: Connection, jha_pk: str) -> Row | None:
        raise NotImplementedError

    def _jha_history(
        self,
        conn: Connection,
        jha_pk: int,
        revision: int,
        event: str,
        actor: str,
        event_date: str,
        detail: str,
    ) -> None:
        raise NotImplementedError

    def _jha_moment_lifecycle_error(
        self, conn: Connection, j: Row, on_date: str, what: str
    ) -> str:
        """Refusal when a review, sign-off or revision falls outside
        site life: all are happened moments at the analysis's site, like its
        prepared date, so neither can stand dated after the site
        closed (or before it opened)."""
        if not on_date or not self.valid_date(on_date):
            return ""
        site = conn.execute(
            "SELECT * FROM sites WHERE id=?", (j["site_id"],)
        ).fetchone()
        return self.lifecycle_error(site, on_date, what)

    def _jha_revision_floor_error(
        self, conn: Connection, j: Row, field: str, value: str
    ) -> str:
        """Refusal when a review or sign-off predates the revision.

        Revising keeps the original prepared_date, so that floor
        alone would let the new revision be reviewed or signed
        dated before the revision existed. The revised date stands
        in the history (event 'revised'); the revision day itself
        stands.
        """
        if not value or not self.valid_date(value):
            return ""
        row = conn.execute(
            "SELECT event_date FROM jha_history WHERE jha_id=? "
            "AND event='revised' ORDER BY id DESC LIMIT 1",
            (j["id"],),
        ).fetchone()
        if row is None or not row["event_date"]:
            return ""
        revised = str(row["event_date"])
        if value >= revised:
            return ""
        return (
            f"{field} {value} is before revised_date {revised}; "
            f"revision {j['revision']} of {j['jha_id']} did not "
            "exist before it was revised, so it cannot be "
            "reviewed or signed before that day. Nothing was saved."
        )

    def _jha_correction_date_errors(
        self,
        event_date: str,
        floor_date: str,
        floor_label: str,
        act: str = "a correction",
        undoes: str = "what it corrects",
    ) -> list[str]:
        """Refusals for a correction's event date.

        A correction has already happened, like a withdrawal, so
        it cannot be dated after today; and it cannot predate
        the moment it corrects (the review for a reviewer name,
        the preparation for a location), or the history would
        say the spelling was fixed before it existed. The same
        door dates a withdrawal (floor: the latest standing
        moment) and a restore (floor: the withdrawal), so the
        history never says the analysis left the register
        before it stood signed, or came back before it left.
        The floor day itself stands.
        """
        errors: list[str] = []
        if event_date and not self.valid_date(event_date):
            errors.append(f"event_date '{event_date}' is not a valid date.")
            return errors
        future = self.future_event_date_error(event_date)
        if future:
            errors.append(future)
        if (
            event_date
            and floor_date
            and self.valid_date(floor_date)
            and event_date < floor_date
        ):
            errors.append(
                f"event_date {event_date} is before {floor_label} "
                f"{floor_date}; {act} cannot be dated before "
                f"{undoes}. Nothing was saved."
            )
        return errors

    def _jha_refusal(self, j: Row, errors: list[str]) -> Response:
        return self.html(
            "Job hazard analysis",
            self.errors_block(errors)
            + f"<p><a href='/jha/{j['id']}'>Back to {esc(j['jha_id'])}</a></p>",
        )

    @staticmethod
    def _identical_live_jha_error(
        conn: Connection,
        j: Row,
        prepared_by: str | None = None,
        location: str | None = None,
    ) -> str | None:
        """Refusal naming a standing analysis identical to this one
        as corrected or restored, else None.

        Identity is the recording rule in pages/jha.py: same site,
        task, location, preparer, prepared date and review-due
        date, text compared by identity so respelling still counts
        as the same analysis; a withdrawn analysis never blocks.
        """
        want_preparer = str(j["prepared_by"]) if prepared_by is None else prepared_by
        want_location = str(j["location"] or "") if location is None else location
        for other in conn.execute(
            "SELECT * FROM job_hazard_analyses WHERE site_id=? "
            "AND prepared_date=? AND status != 'withdrawn' AND id != ? "
            "ORDER BY id",
            (j["site_id"], j["prepared_date"], j["id"]),
        ):
            if (
                identity_key(str(other["task"])) == identity_key(str(j["task"]))
                and identity_key(str(other["location"] or ""))
                == identity_key(want_location)
                and identity_key(str(other["prepared_by"]))
                == identity_key(want_preparer)
                and str(other["review_due_date"]) == str(j["review_due_date"])
            ):
                return (
                    f"This analysis is already recorded as "
                    f"{other['jha_id']} with the same site, task, "
                    f"location, preparer, prepared date and "
                    f"review due date; the same analysis is "
                    f"never recorded twice. Nothing was saved."
                )
        return None

    def _jha_action(self, conn: Connection, j: Row, f: Fields) -> Response:
        form = f.get("form", "").strip()
        if form == "add_step":
            return self._jha_action_add_step(conn, j, f, form)
        if form == "review":
            return self._jha_action_review(conn, j, f, form)
        if form == "sign":
            return self._jha_action_sign(conn, j, f, form)
        if form in ("correct_prepared_by", "correct_signer"):
            return self._jha_action_correct_person(conn, j, f, form)
        if form == "revise":
            return self._jha_action_revise(conn, j, f, form)
        if form == "correct_reviewer":
            return self._jha_action_correct_reviewer(conn, j, f, form)
        if form == "correct_location":
            return self._jha_action_correct_location(conn, j, f, form)
        if form in ("withdraw", "restore"):
            return self._jha_action_withdraw_restore(conn, j, f, form)
        return self._jha_refusal(j, [f"Unknown form '{form}'; nothing was saved."])
