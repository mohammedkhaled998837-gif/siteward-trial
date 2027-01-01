"""HTML tables for period figures and reconciliation."""

import html
from collections.abc import Iterable, Mapping
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any

from .rules import incidence_rate, reconciliation_lines


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _rate(cases: int, hours: Decimal) -> str:
    rate = incidence_rate(cases, hours)
    return "—" if rate is None else f"{rate:.2f}"


def display_hours(value: object, *, legacy: bool = False) -> str:
    """Round only at the presentation boundary. Preserve old issued copies."""
    hours = Decimal(str(value))
    if legacy:
        return f"{hours:.0f}" if hours == hours.to_integral_value() else str(hours)
    with localcontext() as ctx:
        ctx.rounding = ROUND_HALF_UP
        text = f"{hours:.2f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def figures_table(
    title: str,
    figures: Mapping[str, Any],
    trir_count: int | None,
    trir_label: str,
    *,
    legacy: bool = False,
) -> str:
    """One period's figures with inputs and labelled rates on the face.

    Quarter rates come from quarter cases and quarter hours here,
    never from averaging monthly rates.
    """
    hours = Decimal(str(figures.get("hours", "0")))
    hours_text = display_hours(hours, legacy=legacy)
    if trir_count is not None:
        trir_rows = (
            f"<th>TRIR ({_esc(trir_label)})</th>"
            f"<td><b>{_rate(trir_count, hours)}</b></td>"
        )
    else:
        hij = figures["H"] + figures["I"] + figures["J"]
        ghij = figures["total_cases"]
        trir_rows = (
            f"<th>TRIR (H + I + J = {hij})</th>"
            f"<td><b>{_rate(hij, hours)}</b></td></tr><tr>"
            f"<th>TRIR (G + H + I + J = {ghij}, including deaths)</th>"
            f"<td><b>{_rate(ghij, hours)}</b></td>"
        )
        trir_rows += (
            "</tr><tr><td colspan='4'>OSHA sources differ on "
            "whether deaths are in the TRIR numerator; both "
            "labelled rates are shown until the headline "
            "numerator is chosen in Settings.</td>"
        )
    return (
        f"<div class='card'><h2>{_esc(title)}</h2><table>"
        f"<tr><th>Hours worked</th><td>{hours_text}</td>"
        f"<th>G deaths</th><td>{figures['G']}</td>"
        f"<th>H days away</th><td>{figures['H']}</td>"
        f"<th>I restriction/transfer</th><td>{figures['I']}</td>"
        f"<th>J other recordable</th><td>{figures['J']}</td></tr>"
        f"<tr><th>K days away</th><td>{figures['K']}</td>"
        f"<th>L restricted days</th><td>{figures['L']}</td>"
        + "".join(
            f"<th>{key}</th><td>{figures[key]}</td>"
            for key in ("M1", "M2", "M3", "M4", "M5", "M6")
        )
        + f"</tr><tr><th>Total cases</th><td>{figures['total_cases']}</td>"
        f"<th>DART cases (H+I)</th><td>{figures['dart_cases']}</td>"
        + trir_rows
        + f"<th>DART rate</th><td><b>{_rate(figures['dart_cases'], hours)}"
        "</b></td></tr></table>"
        "<p class='small'>Rate = cases × 200,000 ÷ hours worked for "
        "this period; deaths (G) are shown separately.</p></div>"
    )


def reconciliation_table(
    issued_sum: Mapping[str, Any],
    current: Mapping[str, Any],
    causes: Mapping[str, Iterable[str]],
    title: str | None = None,
    issued_label: str = "Sum of issued monthlies",
    current_label: str = "Quarter (current)",
    frozen_text: str | None = None,
) -> str:
    """Quarter vs sum of issued monthlies, every line, caused diffs.

    causes: {line label: [cause text, ...]} naming the record behind
    each non-zero difference; a difference without a named cause is
    stated as unexplained, never absorbed silently.
    """
    rows = ""
    for label, issued, now, diff in reconciliation_lines(issued_sum, current):

        def fmt(value: int | Decimal) -> str:
            if isinstance(value, Decimal):
                return display_hours(value)
            return str(value)

        named = causes.get(label) or []
        if diff == 0:
            diff_text, cause = "0", "— reconciles"
            if named:
                cause += "; " + "; ".join(named)
        else:
            diff_text = ("+" if diff > 0 else "") + fmt(diff)
            cause = (
                "; ".join(named)
                if named
                else "UNEXPLAINED — no named cause found; investigate "
                "before relying on this report"
            )
        rows += (
            f"<tr><td>{_esc(label)}</td><td>{fmt(issued)}</td>"
            f"<td>{fmt(now)}</td><td>{diff_text}</td>"
            f"<td>{_esc(cause)}</td></tr>"
        )
    return (
        "<div class='card'><h2>"
        + _esc(title or "Reconciliation against issued monthlies")
        + "</h2><table><tr><th>Line</th>"
        f"<th>{_esc(issued_label)}</th><th>{_esc(current_label)}</th>"
        f"<th>Difference</th><th>Cause</th></tr>{rows}</table>"
        "<p class='small'>"
        + _esc(
            frozen_text
            or "Issued monthly reports are frozen as issued; a later "
            "correction appears here as a named, caused difference "
            "instead of rewriting the issued month."
        )
        + "</p></div>"
    )
