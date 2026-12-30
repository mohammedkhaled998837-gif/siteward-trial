"""Emergency card actions: correct / withdraw / restore the card
and its contacts, and the CSV export.  Split from
emergency_card.py by job; EmergencyCardMixin inherits this.
"""

import csv
import io
from datetime import date, timedelta

from .common import Connection, Fields, Files, Response, Row, interval_days_value
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin


def next_review(card: Row) -> str:
    start = date.fromisoformat(card["verified_date"])
    return (start + timedelta(days=int(card["review_interval_days"]))).isoformat()


def card_status(card: Row) -> str:
    return "withdrawn" if card["withdrawn"] else "live"


def contact_status(contact: Row) -> str:
    return "withdrawn" if contact["withdrawn"] else "live"


class EmergencyCardActionsMixin(ReasonErrorsMixin):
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
        errors = self._reason_errors(f)
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in keys
            if not values[k]
        ]
        errors += self._card_field_errors(values)
        if errors:
            return self._card_refusal(card, errors)
        changes = [
            f"{k} {card[k]} -> {values[k]}" for k in keys if str(card[k]) != values[k]
        ]
        note = ("; ".join(changes) if changes else "no change") + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE emergency_cards SET assembly_point=?, "
            "reporting_means=?, verified_date=?, verified_by=?, "
            "review_interval_days=?, correction_note=? WHERE id=?",
            (
                values["assembly_point"],
                values["reporting_means"],
                values["verified_date"],
                values["verified_by"],
                interval_days_value(values["review_interval_days"]),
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
            "UPDATE emergency_cards SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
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
        if errors:
            return self._card_refusal(card, errors)
        conn.execute(
            "UPDATE emergency_cards SET withdrawn=0, withdraw_reason='' WHERE id=?",
            (card["id"],),
        )
        return self.redirect(f"/emergency-card/{card['id']}")

    # -- contact correct / withdraw / restore ---------------------------
    def emergency_contact_action(
        self,
        conn: Connection,
        method: str,
        q: Fields,
        f: Fields,
        files: Files,
        card_pk: str,
        contact_pk: str,
    ) -> Response:
        card = self._card(conn, card_pk)
        if card is None:
            return self.html("Emergency card", "<h1>Not found</h1>", "404 Not Found")
        contact = conn.execute(
            "SELECT * FROM emergency_contacts WHERE id=? AND card_id=?",
            (contact_pk, card_pk),
        ).fetchone()
        if contact is None:
            return self.html("Emergency contact", "<h1>Not found</h1>", "404 Not Found")
        if method != "POST":
            return self.redirect(f"/emergency-card/{card['id']}")
        form = f.get("form", "")
        if form == "restore":
            return self._contact_restore(conn, card, contact, f)
        if card["withdrawn"]:
            return self._card_refusal(
                card,
                [
                    (
                        f"Card {card['card_id']} is withdrawn "
                        f"({card['withdraw_reason']}); restore it before "
                        "changing its contacts."
                    )
                ],
            )
        if contact["withdrawn"]:
            return self._card_refusal(
                card,
                [
                    (
                        f"Contact {contact['contact_id']} is withdrawn "
                        f"({contact['withdraw_reason']}); restore it "
                        "before correcting or withdrawing it again."
                    )
                ],
            )
        if form == "correct":
            return self._contact_correct(conn, card, contact, f)
        if form == "withdraw":
            return self._contact_withdraw(conn, card, contact, f)
        return self._card_refusal(card, [f"Unknown form '{form}'."])

    def _contact_correct(
        self, conn: Connection, card: Row, contact: Row, f: Fields
    ) -> Response:
        keys = ("person_name", "role", "phone", "duty_note")
        values = {k: f.get(k, "").strip() for k in keys}
        errors = self._reason_errors(f)
        errors += [
            f"{k} is empty; enter it — it is never filled in for you."
            for k in ("person_name", "role", "phone")
            if not values[k]
        ]
        if values["person_name"] and values["role"]:
            clash = conn.execute(
                "SELECT contact_id FROM emergency_contacts WHERE card_id=? "
                "AND lower(person_name)=lower(?) AND lower(role)=lower(?) "
                "AND withdrawn=0 AND id<>?",
                (card["id"], values["person_name"], values["role"], contact["id"]),
            ).fetchone()
            if clash is not None:
                errors.append(
                    f"{values['person_name']} ({values['role']}) is "
                    f"already on this card as {clash['contact_id']}; "
                    "one person is not listed twice in the same role."
                )
        if errors:
            return self._card_refusal(card, errors)
        changes = [
            f"{k} {contact[k]} -> {values[k]}"
            for k in keys
            if str(contact[k]) != values[k]
        ]
        note = ("; ".join(changes) if changes else "no change") + (
            f" ({f['reason'].strip()}, {f['actor'].strip()}, {f['event_date'].strip()})"
        )
        conn.execute(
            "UPDATE emergency_contacts SET person_name=?, role=?, "
            "phone=?, duty_note=?, correction_note=? WHERE id=?",
            (
                values["person_name"],
                values["role"],
                values["phone"],
                values["duty_note"],
                self._note(contact["correction_note"], note),
                contact["id"],
            ),
        )
        return self.redirect(f"/emergency-card/{card['id']}")

    def _contact_withdraw(
        self, conn: Connection, card: Row, contact: Row, f: Fields
    ) -> Response:
        errors = self._reason_errors(f)
        if errors:
            return self._card_refusal(card, errors)
        conn.execute(
            "UPDATE emergency_contacts SET withdrawn=1, withdraw_reason=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                contact["id"],
            ),
        )
        return self.redirect(f"/emergency-card/{card['id']}")

    def _contact_restore(
        self, conn: Connection, card: Row, contact: Row, f: Fields
    ) -> Response:
        errors = self._reason_errors(f)
        if not contact["withdrawn"]:
            errors.append(f"Contact {contact['contact_id']} is not withdrawn.")
        else:
            clash = conn.execute(
                "SELECT contact_id FROM emergency_contacts WHERE card_id=? "
                "AND lower(person_name)=lower(?) AND lower(role)=lower(?) "
                "AND withdrawn=0 AND id<>?",
                (card["id"], contact["person_name"], contact["role"], contact["id"]),
            ).fetchone()
            if clash is not None:
                errors.append(
                    f"{contact['person_name']} ({contact['role']}) is "
                    f"already on this card as {clash['contact_id']}; "
                    "restoring this contact would list one person "
                    "twice in the same role."
                )
        if errors:
            return self._card_refusal(card, errors)
        conn.execute(
            "UPDATE emergency_contacts SET withdrawn=0, withdraw_reason='' WHERE id=?",
            (contact["id"],),
        )
        return self.redirect(f"/emergency-card/{card['id']}")

    # -- export -----------------------------------------------------------
    def emergency_card_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "card_id",
                "site",
                "assembly_point",
                "reporting_means",
                "verified_date",
                "verified_by",
                "review_interval_days",
                "next_review_due",
                "card_status",
                "contact_id",
                "person_name",
                "role",
                "phone",
                "duty_note",
                "contact_status",
            ]
        )
        for card in reversed(self._card_rows(conn)):
            contacts = self._card_contacts(conn, card["id"])
            if not contacts:
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in (
                            card["card_id"],
                            card["site_name"],
                            card["assembly_point"],
                            card["reporting_means"],
                            card["verified_date"],
                            card["verified_by"],
                            card["review_interval_days"],
                            next_review(card),
                            card_status(card),
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                        )
                    ]
                )
            for contact in contacts:
                writer.writerow(
                    [
                        csv_cell(v)
                        for v in (
                            card["card_id"],
                            card["site_name"],
                            card["assembly_point"],
                            card["reporting_means"],
                            card["verified_date"],
                            card["verified_by"],
                            card["review_interval_days"],
                            next_review(card),
                            card_status(card),
                            contact["contact_id"],
                            contact["person_name"],
                            contact["role"],
                            contact["phone"],
                            contact["duty_note"],
                            contact_status(contact),
                        )
                    ]
                )
        return self.download("emergency-card.csv", out.getvalue())
