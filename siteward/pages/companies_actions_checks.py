"""companies action pages."""

import unicodedata
from collections.abc import Callable
from typing import TYPE_CHECKING, cast

from ..importing import canonical_id as _canonical_id
from ..importing import identity_key as _identity_key
from .common import Connection, Fields, PageMixin

canonical_id = cast(Callable[[str | None], str], _canonical_id)
identity_key = cast(Callable[[str | None], str], _identity_key)


class CompaniesActionsChecksMixin(PageMixin):
    if TYPE_CHECKING:

        def _companies_body(self, conn: Connection, q: Fields) -> str: ...

    @staticmethod
    def _reason_control_error(label: str, raw: str) -> str | None:
        # Read as typed: strip would hide a trailing VT/FF/NEL.
        # A control character is not text; stored whole it would
        # freeze into the ended reason and audit history. Tab is
        # ordinary whitespace and a reason may span lines.
        control = next(
            (
                ch
                for ch in raw
                if ch not in "\t\r\n" and unicodedata.category(ch) == "Cc"
            ),
            None,
        )
        if control is None:
            return None
        return (
            f"{label} contains the control character "
            f"U+{ord(control):04X}, which is not text. "
            "Nothing was saved."
        )

    def _company_errors(
        self, conn: Connection, f: Fields, exclude_id: object = None
    ) -> tuple[list[str], str, str]:
        errors: list[str] = []
        # Stored spelling is canonical (NFC, zero-width removed); a
        # case/zero-width/NFD variant is the same company, never a
        # second one.
        name = canonical_id(f.get("name", "")).strip()
        kind = f.get("kind", "").strip()
        if not name:
            errors.append("Company name is required.")
        for label, value, raw, limit in (
            ("Company name", name, f.get("name", ""), 300),
            (
                "Contact",
                f.get("contact", "").strip(),
                f.get("contact", ""),
                300,
            ),
            (
                "Scope of work",
                f.get("scope", "").strip(),
                f.get("scope", ""),
                1000,
            ),
        ):
            if len(value) > limit:
                errors.append(
                    f"{label} is too long: {len(value)} characters, "
                    f"the limit is {limit}. Shorten it; nothing "
                    "was saved."
                )
            # A control character (NUL, BEL, ESC, DEL, ...) is not
            # text: canonicalisation removes invisible format
            # characters and collapses whitespace, but a control
            # character would be stored whole in the company name
            # printed on every by-company figure, and would split
            # this company from the same one typed cleanly. Read as
            # typed: strip would hide a trailing VT/FF/NEL and
            # silently record the clean spelling instead of naming
            # the character. Tab is ordinary whitespace; scope of
            # work may span lines.
            allowed = "\t\r\n" if label == "Scope of work" else "\t"
            control = next(
                (
                    ch
                    for ch in raw
                    if ch not in allowed and unicodedata.category(ch) == "Cc"
                ),
                None,
            )
            if control is not None:
                errors.append(
                    f"{label} contains the control character "
                    f"U+{ord(control):04X}, which is not text. "
                    "Nothing was saved."
                )
        # Kind is a closed choice read as typed: strip would hide a
        # whitespace control character (VT/FF/NEL) around own or
        # subcontractor and record a kind never typed cleanly, and
        # an unknown typed value must be named so the manager sees
        # where the fault is. Tab stays whitespace padding.
        raw_kind = f.get("kind", "")
        kind_control = next(
            (ch for ch in raw_kind if ch != "\t" and unicodedata.category(ch) == "Cc"),
            None,
        )
        if kind_control is not None:
            errors.append(
                "Company kind contains the control character "
                f"U+{ord(kind_control):04X}, which is not text. "
                "Nothing was saved."
            )
        elif not kind:
            errors.append(
                "Company kind is required: choose own or "
                "subcontractor — it is never guessed."
            )
        elif kind not in ("own", "subcontractor"):
            errors.append(
                f"Company kind '{kind}' is not one of own, "
                "subcontractor. Nothing was saved."
            )
        if name:
            key = identity_key(name)
            clash = next(
                (
                    c
                    for c in conn.execute("SELECT id, name FROM companies")
                    if identity_key(c["name"].strip()) == key
                    and str(c["id"]) != str(exclude_id)
                ),
                None,
            )
            if clash:
                errors.append(
                    f"A company named '{clash['name']}' already exists; "
                    "correct that record instead of creating a second "
                    "one. Nothing was saved."
                )
        return errors, name, kind
