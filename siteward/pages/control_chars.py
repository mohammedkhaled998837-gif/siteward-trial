"""Control-character guard shared by the settings and incident pages."""

import unicodedata


def first_control_char(value: str, allowed: str = "\t") -> str | None:
    """The first control character in value that is not allowed, if any."""
    return next(
        (ch for ch in value if ch not in allowed and unicodedata.category(ch) == "Cc"),
        None,
    )


def control_char_error(
    label: str, value: str, *, long_text: bool = False
) -> str | None:
    # A control character (NUL, BEL, ESC, DEL, ...) is not text:
    # canonicalisation strips invisible format characters and
    # collapses whitespace only, so a pasted binary column shift
    # would freeze control bytes into the company legal name
    # printed on the 300A and the ITA file and into the safety
    # manager name carried by issued reports -- splitting the
    # manager's identity from the same person typed cleanly.
    # Refuse by name; tab is whitespace and allowed, and newline
    # stays allowed in the long-text handover reason.
    allowed = "\t\n\r" if long_text else "\t"
    control = first_control_char(value, allowed)
    if control is None:
        return None
    return (
        f"{label} contains the control character "
        f"U+{ord(control):04X}, which is not text "
        "— nothing was saved."
    )
