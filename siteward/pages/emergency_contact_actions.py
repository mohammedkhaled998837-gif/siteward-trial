"""Emergency contact actions and card CSV, split move-only."""

import csv
import io
from datetime import date, timedelta
from typing import TYPE_CHECKING, cast

from ..importing_common import identity_key
from .common import Connection, Fields, Files, Response, Row
from .drills_actions import csv_cell
from .person_board_common import ReasonErrorsMixin


def contact_clash(
    conn: Connection,
    card_id: object,
    person_name: str,
    role: str,
    exclude_id: object = None,
) -> Row | None:
    """The live contact that is already this person in this role.

    A respelled name or role (case, double space, invisible
    characters) is the same person in the same role, never a
    second listing; withdrawn contacts do not block.
    """
    for row in conn.execute(
        "SELECT id, contact_id, person_name, role FROM emergency_contacts "
        "WHERE card_id=? AND withdrawn=0 ORDER BY id",
        (card_id,),
    ):
        if row["id"] == exclude_id:
            continue
        if identity_key(str(row["person_name"] or "")) == identity_key(
            person_name
        ) and identity_key(str(row["role"] or "")) == identity_key(role):
            return cast(Row, row)
    return None


def next_review(card: Row) -> str:
    start = date.fromisoformat(card["verified_date"])
    return (start + timedelta(days=int(card["review_interval_days"]))).isoformat()


def card_status(card: Row) -> str:
    return "withdrawn" if card["withdrawn"] else "live"


def contact_status(contact: Row) -> str:
    return "withdrawn" if contact["withdrawn"] else "live"


class EmergencyContactActionsMixin(ReasonErrorsMixin):
    if TYPE_CHECKING:

        def _card(self, conn: Connection, pk: str) -> Row | None: ...
        def _card_contacts(self, conn: Connection, card_pk: object) -> list[Row]: ...
        def _card_rows(self, conn: Connection) -> list[Row]: ...
        def _card_refusal(self, card: Row, errors: list[str]) -> Response: ...
        def _card_field_errors(self, values: dict[str, str]) -> list[str]: ...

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
        # Restoring a contact changes the card's contacts too: on a
        # withdrawn card it would stand live the moment the card is
        # restored, without being restored on a live card.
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
        if form == "restore":
            return self._contact_restore(conn, card, contact, f)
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
            clash = contact_clash(
                conn,
                card["id"],
                values["person_name"],
                values["role"],
                exclude_id=contact["id"],
            )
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
        if not changes:
            return self._card_refusal(
                card,
                [
                    (
                        f"Contact {contact['contact_id']} already "
                        "stands with these values; a correction that "
                        "changes nothing is refused — nothing was saved."
                    )
                ],
            )
        note = "; ".join(changes) + (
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
            "UPDATE emergency_contacts SET withdrawn=1, withdraw_reason=?, "
            "correction_note=? WHERE id=?",
            (
                (
                    f"{f['reason'].strip()} ({f['actor'].strip()}, "
                    f"{f['event_date'].strip()})"
                ),
                self._note(
                    contact["correction_note"],
                    f"withdrawn: {f['reason'].strip()} "
                    f"({f['actor'].strip()}, {f['event_date'].strip()})",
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
            clash = contact_clash(
                conn,
                card["id"],
                str(contact["person_name"]),
                str(contact["role"]),
                exclude_id=contact["id"],
            )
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
            "UPDATE emergency_contacts SET withdrawn=0, withdraw_reason='', "
            "correction_note=? WHERE id=?",
            (
                self._note(
                    contact["correction_note"],
                    f"restored: {f['reason'].strip()} "
                    f"({f['actor'].strip()}, {f['event_date'].strip()})",
                ),
                contact["id"],
            ),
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
                "card_correction_note",
                "contact_correction_note",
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
                            card["correction_note"],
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
                            card["correction_note"],
                            contact["correction_note"],
                        )
                    ]
                )
        return self.download("emergency-card.csv", out.getvalue())
