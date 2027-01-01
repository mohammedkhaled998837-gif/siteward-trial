"""Validation shared by the action and inspection pages.

The create and edit pages validate the same form; the wording
each page has always used is passed in by the caller, so
unifying the code changes no output.
"""

from typing import TYPE_CHECKING, ClassVar, cast

from ..importing import canonical_id
from .common import Connection, Fields, PageMixin, Row
from .control_chars import first_control_char


def too_long(label: str, value: str, limit: int) -> str | None:
    if len(value) > limit:
        return (
            f"{label} is too long: {len(value)} characters, "
            f"the limit is {limit}. Shorten it; nothing "
            "was saved."
        )
    return None


def control_char(label: str, value: str, long_text: bool, *, tail: str) -> str | None:
    # A control character (NUL, BEL, ESC, DEL, ...) is not text:
    # canonicalisation strips invisible format characters and
    # collapses whitespace only, so a pasted binary column shift
    # would freeze control bytes into names and reasons printed
    # on lists and reports, splitting identity from the same
    # record typed cleanly. Refuse by name; tab is whitespace
    # and allowed, and newline/CR stay allowed in long text.
    # Each caller keeps the refusal tail its page has always
    # used.
    allowed = "\t\r\n" if long_text else "\t"
    control = first_control_char(value, allowed)
    if control is not None:
        return f"{label} contains the control character U+{ord(control):04X}{tail}"
    return None


class ActionGuardStubs(PageMixin):
    """Guards the combined app provides for the action pages."""

    if TYPE_CHECKING:
        # Provided by InspectionsMixin in the combined app.
        @staticmethod
        def _too_long(label: str, value: str, limit: int) -> str | None: ...

        @staticmethod
        def _control_char(
            label: str, value: str, long_text: bool = False
        ) -> str | None: ...

        # Provided by CorrectRecordsMixin in the combined app.
        def _too_far_future(
            self, label: str, value: str | None, days: int | None, tail: str
        ) -> str | None: ...


class ActionFormMixin(ActionGuardStubs):
    """Validation the create and edit action forms share."""

    def _action_form_head(
        self, f: Fields, *, owner_required: str
    ) -> tuple[str, str, list[str]]:
        errors: list[str] = []
        # The separate-work confirmation is a tick-box: it sends
        # "1" when ticked and nothing when not. Any other typed
        # value is the opposite of a confirmation, never a tick.
        confirm = f.get("confirm_duplicate_action", "")
        if confirm not in ("", "1"):
            errors.append(
                "The separate-work confirmation box was sent as "
                f"'{confirm}'; only a ticked box confirms the "
                "action is genuinely separate work. Nothing was "
                "saved."
            )
        # One action, one spelling: stored title/owner are NFC
        # with zero-width characters removed, so an invisible
        # variant cannot split or duplicate the record, on
        # creating or on editing.
        title = canonical_id(f.get("title", "")).strip()
        owner = canonical_id(f.get("owner", "")).strip()
        if not title:
            errors.append("What must be done is required.")
        if len(title) > 300:
            errors.append(
                "What must be done is "
                f"{len(title)} characters; the limit "
                "is 300 characters — put the detail in the Detail "
                "field."
            )
        if not owner:
            errors.append(owner_required)
        for label, value, limit in (
            ("Owner", owner, 300),
            ("Detail", f.get("description", "").strip(), 10000),
        ):
            problem = self._too_long(label, value, limit)
            if problem:
                errors.append(problem)
        for label, value, long_text in (
            # Raw values: canonicalisation collapses whitespace
            # control characters (FF/VT/NEL) to a space, which
            # would hide them from the guard.
            ("What must be done", f.get("title", ""), False),
            ("Owner", f.get("owner", ""), False),
            ("Detail", f.get("description", ""), True),
        ):
            problem = self._control_char(label, value, long_text)
            if problem:
                errors.append(problem)
        return title, owner, errors

    def _action_due_errors(
        self, f: Fields, errors: list[str], *, invalid_suffix: str
    ) -> None:
        if not f.get("due_date"):
            errors.append("Due date is required.")
        elif not self.valid_date(f["due_date"]):
            errors.append(
                f"Due date '{f['due_date']}' is not a valid date{invalid_suffix}."
            )
        else:
            # A due date decades ahead would never surface as
            # overdue; the same wrong-year guard on both forms.
            problem = self._too_far_future(
                "Due date",
                f["due_date"],
                3650,
                "this cannot be a corrective-action due date",
            )
            if problem:
                errors.append(problem)

    def _action_linked_due_errors(
        self,
        conn: Connection,
        due_date: str,
        links: tuple[tuple[str, object], ...],
        errors: list[str],
    ) -> None:
        # An action answering a record cannot be due before that
        # record happened: it would read overdue for work that
        # could not exist yet, on entry and on correction alike.
        if not due_date or not self.valid_date(due_date):
            return
        for noun, linked_id in links:
            if not linked_id:
                continue
            table, column = (
                ("observations", "observed_date")
                if noun == "Observation"
                else ("incidents", "incident_date")
            )
            row = conn.execute(
                f"SELECT {column} AS linked_date FROM {table} WHERE id=?",
                (linked_id,),
            ).fetchone()
            if row is not None and due_date < str(row["linked_date"]):
                errors.append(
                    f"Due date {due_date} is before the {noun.lower()} "
                    f"date {row['linked_date']}; a corrective action "
                    f"answering that {noun.lower()} cannot be due "
                    "before it happened. Nothing was saved."
                )

    def _duplicate_action_errors(
        self,
        f: Fields,
        duplicate_action: Row | None,
        errors: list[str],
        *,
        verb: str,
    ) -> None:
        if duplicate_action is None:
            return
        if f.get("confirm_duplicate_action") != "1":
            errors.append(
                "An identical open action already exists "
                f"(action #{duplicate_action['id']}: same "
                "title, site, owner and due date). Nothing "
                "was saved. If this is genuinely separate "
                "work, tick the confirmation and write why."
            )
        elif not f.get("duplicate_action_reason", "").strip():
            errors.append(
                f"A reason is required to {verb} a second "
                "identical action: write why it is separate "
                "work."
            )
        else:
            problem = self._too_long(
                "Reason why it is separate work",
                f["duplicate_action_reason"].strip(),
                10000,
            )
            if problem:
                errors.append(problem)
            problem = self._control_char(
                "Reason why it is separate work",
                f["duplicate_action_reason"],
                True,
            )
            if problem:
                errors.append(problem)


class TextGuardMixin(PageMixin):
    """Length and control-character guards, wording per page.

    Each page keeps the refusal tail it has always used in
    _control_char_tail; the scan itself is shared above.
    """

    _control_char_tail: ClassVar[str] = ""

    @staticmethod
    def _too_long(label: str, value: str, limit: int) -> str | None:
        return too_long(label, value, limit)

    @classmethod
    def _control_char(
        cls, label: str, value: str, long_text: bool = False
    ) -> str | None:
        return control_char(label, value, long_text, tail=cls._control_char_tail)


def fetch_site(conn: Connection, site_id: str) -> Row | None:
    return cast(
        Row | None,
        conn.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone(),
    )
