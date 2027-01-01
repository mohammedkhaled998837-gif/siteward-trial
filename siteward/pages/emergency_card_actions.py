"""Emergency card actions: correct / withdraw / restore the card
and its contacts, and the CSV export.  Split from
emergency_card.py by job; EmergencyCardMixin inherits this.
"""

from datetime import date, timedelta

from .common import Connection, Fields, Response, Row, interval_days_value
from .emergency_contact_actions import (
    EmergencyContactActionsMixin,
    card_status,
    contact_clash,
    contact_status,
    next_review,
)

__all__ = [
    "EmergencyCardActionsMixin",
    "card_status",
    "contact_clash",
    "contact_status",
    "next_review",
]


class EmergencyCardActionsMixin(EmergencyContactActionsMixin):
    # EmergencyCardMixin provides these; declared for the checker.
    def _card(self, conn: Connection, pk: str) -> Row | None:
        raise NotImplementedError

    def _card_contacts(self, conn: Connection, card_pk: object) -> list[Row]:
        raise NotImplementedError

    def _card_rows(self, conn: Connection) -> list[Row]:
        raise NotImplementedError

    def _card_refusal(self, card: Row, errors: list[str]) -> Response:
        return self.html(
            "Emergency card",
            self.errors_block(errors)
            + f"<p><a href='/emergency-card/{card['id']}'>Back to card</a></p>",
        )

    def _card_field_errors(self, values: dict[str, str]) -> list[str]:
        errors: list[str] = []
        if values["verified_date"] and not self.valid_date(values["verified_date"]):
            errors.append(
                f"verified_date '{values['verified_date']}' is not a "
                "valid YYYY-MM-DD date."
            )
        elif (
            values["verified_date"]
            and date.fromisoformat(values["verified_date"]) > self.today_fn()
        ):
            # Numbers are verified on a day that happened: dated
            # after today (one day late is the usual typo) it
            # records a verification nobody has done and pushes
            # the next review out past its real due date.
            errors.append(
                f"verified_date {values['verified_date']} is after "
                f"today {self.today_fn().isoformat()}; enter the "
                "date the numbers were verified."
            )
        interval = values["review_interval_days"]
        # Decimal digits in any script count and leading zeros are
        # padding, not size; a superscript is a digit int() cannot
        # read, and an Arabic-Indic zero is still zero.
        if interval and (not interval.isdecimal() or interval_days_value(interval) < 1):
            errors.append(
                f"review_interval_days '{interval}' is not a whole "
                "number of days of at least 1; enter the review "
                "interval your site uses."
            )
        elif interval:
            # The next review must be a date the program can show;
            # an interval that runs past the calendar is refused
            # by name instead of breaking the card list.
            try:
                if interval_days_value(interval) > 9_999_999:
                    raise OverflowError
                if self.valid_date(values["verified_date"]):
                    date.fromisoformat(values["verified_date"]) + timedelta(
                        days=interval_days_value(interval)
                    )
            except OverflowError:
                errors.append(
                    f"review_interval_days '{interval}' puts the next "
                    "review beyond a recordable date; enter the review "
                    "interval your site uses."
                )
        return errors

    # -- card correct / withdraw / restore ------------------------------
    def _card_correct(self, conn: Connection, card: Row, f: Fields) -> Response:
        keys = (
            "assembly_point",
            "reporting_means",
            "verified_date",
            "verified_by",
            "review_interval_days",
        )
        values = {k: f.get(k, "").strip() for k in keys}
        # Notes are optional at creation, so a submitted blank
        # clears them with the reason; an old form without the
        # field keeps the recorded notes.
        values["notes"] = (
            f.get("notes", "").strip() if "notes" in f else str(card["notes"])
        )
        errors = self._reason_errors(f)
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in keys
            if not values[k]
        ]
        errors += self._card_field_errors(values)
        if self.valid_date(values["verified_date"]) and (
            values["verified_date"] != card["verified_date"]
        ):
            # Same site-life rule as recording the card: a
            # corrected verified date before the site opened (or
            # after it closed) back-fills a period the site was
            # not in. An edit leaving the date alone at a
            # since-closed site still records.
            problem = self.lifecycle_error(
                conn.execute(
                    "SELECT * FROM sites WHERE id=?", (card["site_id"],)
                ).fetchone(),
                values["verified_date"],
                "emergency card",
            )
            if problem:
                errors.append(problem)
        if errors:
            return self._card_refusal(card, errors)
        values["review_interval_days"] = str(
            interval_days_value(values["review_interval_days"])
        )
        changes = [
            f"{k} {card[k]} -> {values[k]}"
            for k in (*keys, "notes")
            if str(card[k]) != values[k]
        ]
        if not changes:
            return self._card_refusal(
                card,
                [
                    (
                        f"Card {card['card_id']} already stands with "
                        "these values; a correction that changes "
                        "nothing is refused — nothing was saved."
                    )
                ],
            )
        note = "; ".join(changes) + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE emergency_cards SET assembly_point=?, "
            "reporting_means=?, verified_date=?, verified_by=?, "
            "review_interval_days=?, notes=?, correction_note=? WHERE id=?",
            (
                values["assembly_point"],
                values["reporting_means"],
                values["verified_date"],
                values["verified_by"],
                interval_days_value(values["review_interval_days"]),
                values["notes"],
                self._note(card["correction_note"], note),
                card["id"],
            ),
        )
        return self.redirect(f"/emergency-card/{card['id']}")

    def _card_withdraw(self, conn: Connection, card: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if card["withdrawn"]:
            errors.append(f"Card {card['card_id']} is already withdrawn.")
        if errors:
            return self._card_refusal(card, errors)
        conn.execute(
            "UPDATE emergency_cards SET withdrawn=1, withdraw_reason=?, "
            "correction_note=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                self._note(
                    card["correction_note"],
                    f"withdrawn: {f['reason'].strip()} "
                    f"({f['actor'].strip()}, {f['event_date'].strip()})",
                ),
                card["id"],
            ),
        )
        return self.redirect(f"/emergency-card/{card['id']}")

    def _card_restore(self, conn: Connection, card: Row, f: Fields) -> Response:
        errors = self._reason_errors(f)
        if not card["withdrawn"]:
            errors.append(f"Card {card['card_id']} is not withdrawn.")
        else:
            live = conn.execute(
                "SELECT card_id FROM emergency_cards WHERE site_id=? "
                "AND withdrawn=0 AND id<>?",
                (card["site_id"], card["id"]),
            ).fetchone()
            if live is not None:
                errors.append(
                    f"{card['site_name']} already has live card "
                    f"{live['card_id']}; withdraw that card before "
                    "restoring this one — one live card per site."
                )
            # Restoring brings the card back live at its site, so
            # the same site-life rule as recording it applies: a
            # card verified after the site closed (withdrawn
            # before closure, so closure was not blocked) stays
            # withdrawn.
            problem = self.lifecycle_error(
                conn.execute(
                    "SELECT * FROM sites WHERE id=?", (card["site_id"],)
                ).fetchone(),
                str(card["verified_date"]),
                "emergency card",
            )
            if problem:
                errors.append(problem)
        if errors:
            return self._card_refusal(card, errors)
        conn.execute(
            "UPDATE emergency_cards SET withdrawn=0, withdraw_reason='', "
            "correction_note=? WHERE id=?",
            (
                self._note(
                    card["correction_note"],
                    f"restored: {f['reason'].strip()} "
                    f"({f['actor'].strip()}, {f['event_date'].strip()})",
                ),
                card["id"],
            ),
        )
        return self.redirect(f"/emergency-card/{card['id']}")

    # -- contact correct / withdraw / restore ---------------------------
