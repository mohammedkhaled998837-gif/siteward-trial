"""Helpers shared by the as-of boards.

The first-aid, GFCI, action-history and JHA-history boards are
all read at an entered as-of date with the same refusals, form,
summary card and CSV shape. The wording each board has always
used is passed in by the caller, so unifying the code changes
no output.
"""

import csv
import io
from collections.abc import Callable, Iterable, Sequence
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import TypeVar, cast
from urllib.parse import quote

from .common import Connection, Fields, PageMixin, Response, Row, esc, moment
from .drills_actions import csv_cell


def share(part: int, whole: int) -> str:
    if not whole:
        return "undefined"
    pct = (Decimal(part) * 100 / Decimal(whole)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return f"{pct}%"


def share_undefined_nonpositive(part: int, total: int) -> str:
    if total <= 0:
        return "undefined"
    pct = (Decimal(part) * 100 / Decimal(total)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return f"{pct}%"


def _scaled_coefficient(value: Decimal, exponent: int) -> int:
    sign, digits, value_exponent = value.as_tuple()
    coefficient = int("".join(str(digit) for digit in digits) or "0")
    scaled = coefficient * 10 ** (cast(int, value_exponent) - exponent)
    return cast(int, -scaled if sign else scaled)


def exact_decimal_sum(values: Iterable[Decimal]) -> Decimal:
    """Sum Decimals exactly, past the default context's 28 digits.

    Printed lines must sum to the printed total however long the
    entered numbers are; plain ``+`` rounds silently past 28
    significant digits, so the sum is done on integer coefficients
    at a common exponent instead.
    """
    items = list(values)
    if not items:
        return Decimal(0)
    exponent = min(cast(int, value.as_tuple().exponent) for value in items)
    total = sum(_scaled_coefficient(value, exponent) for value in items)
    if not total:
        return Decimal(0)
    return Decimal(
        (
            1 if total < 0 else 0,
            tuple(int(digit) for digit in str(abs(total))),
            exponent,
        )
    )


def decimal_text(value: Decimal) -> str:
    """Exact plain text, trailing zeros trimmed without normalize().

    ``normalize()`` rounds under the default context, changing long
    entered numbers; trimming the formatted text cannot.
    """
    if not value:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def exact_share_text(part: Decimal, total: Decimal) -> str:
    """``part`` as a half-up two-place percent of ``total``, exactly."""
    if not total:
        return "undefined"
    exponent = min(
        cast(int, part.as_tuple().exponent),
        cast(int, total.as_tuple().exponent),
    )
    numerator = _scaled_coefficient(part, exponent) * 10000
    denominator = _scaled_coefficient(total, exponent)
    hundredths, remainder = divmod(abs(numerator), abs(denominator))
    if 2 * remainder >= abs(denominator):
        hundredths += 1
    sign = "-" if (numerator < 0) != (denominator < 0) and hundredths else ""
    return f"{sign}{hundredths // 100}.{hundredths % 100:02d}%"


def board_asof_form(q: Fields) -> str:
    return (
        "<form method='get' class='card'><h2>Read the board at</h2>"
        "<label>As of (YYYY-MM-DD)</label>"
        f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
        "<button>Read board</button></form>"
    )


def board_no_asof_body(
    intro: str, enter_text: str, card: str, form: str, table: str
) -> str:
    return intro + f"<p>{enter_text}</p>" + card + form + table


def board_asof_body(
    intro: str,
    asof: date,
    card: str,
    form: str,
    csv_path: str,
    table: str,
) -> str:
    return (
        intro
        + f"<p>As of {asof.isoformat()}.</p>"
        + card
        + form
        + f"<p><a href='{csv_path}?asof={quote(asof.isoformat())}'>"
        "Download board CSV</a></p>" + table
    )


ValueT = TypeVar("ValueT")


class BoardCommonMixin(PageMixin):
    """As-of reading and CSV download every board shares."""

    def _entered_board_value(
        self,
        q: Fields,
        *,
        csv_export: bool,
        title: str,
        href: str,
        param: str,
        parse: Callable[[str], ValueT | None],
        empty_message: str,
        invalid_message: Callable[[str], str],
    ) -> tuple[ValueT | None, Response | None]:
        """Read one entered board value, refusing exactly as told.

        The caller passes its own query-param name, parser and
        full refusal wording, so boards whose names, accepted
        formats or messages differ keep them byte for byte.
        Empty on the page means no value entered yet; empty on
        the CSV and any unparseable value are refusals.
        """
        text = q.get(param, "").strip()
        if not text:
            if not csv_export:
                return None, None
            body = (
                self.errors_block([empty_message])
                + f"<p><a href='{href}'>{title}</a></p>"
            )
            return None, self.html(title, body)
        value = parse(text)
        if value is None:
            body = (
                self.errors_block([invalid_message(text)])
                + f"<p><a href='{href}'>{title}</a></p>"
            )
            return None, self.html(title, body)
        return value, None

    def _entered_board_asof(
        self,
        q: Fields,
        *,
        csv_export: bool,
        title: str,
        href: str,
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_value(
            q,
            csv_export=csv_export,
            title=title,
            href=href,
            param="asof",
            parse=lambda text: (
                date.fromisoformat(text) if self.valid_date(text) else None
            ),
            empty_message=(
                "asof is empty; enter the as-of date "
                "(YYYY-MM-DD) the board CSV is read at — it "
                "is named in every row."
            ),
            invalid_message=lambda text: (
                f"asof '{text}' is not a valid YYYY-MM-DD date; "
                "enter the date to read the board at. "
                "No counts are shown for it."
            ),
        )

    def _entered_board_moment(
        self,
        q: Fields,
        *,
        csv_export: bool,
        title: str,
        href: str,
        param: str,
    ) -> tuple[datetime | None, Response | None]:
        """Entered as-of moment (YYYY-MM-DD HH:MM) a board reads at.

        Heat, lockout/tagout and visitor boards differed only in
        the query-param name, title and link; the refusal wording
        is the one each of them already used, with the param name
        filled in, so no output changes.
        """
        return self._entered_board_value(
            q,
            csv_export=csv_export,
            title=title,
            href=href,
            param=param,
            parse=moment,
            empty_message=(
                f"{param} is empty; enter the as-of moment "
                "(YYYY-MM-DD HH:MM) the board CSV is read "
                "at — it is named in every row."
            ),
            invalid_message=lambda text: (
                f"{param} '{text}' is not a valid YYYY-MM-DD HH:MM "
                "moment; enter the moment to read the board "
                "at. No counts are shown for it."
            ),
        )

    def _board_csv(
        self,
        filename: str,
        header: list[str],
        rows: Iterable[list[object]],
    ) -> Response:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(header)
        for values in rows:
            writer.writerow([csv_cell(v) for v in values])
        return self.download(filename, out.getvalue())


class BoardSite:
    """Per-site counts the first-aid and GFCI boards share."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.overdue = 0
        self.due_today = 0
        self.in_date = 0
        self.withdrawn = 0
        self.oldest_overdue = ""
        self.next_due = ""

    @property
    def share(self) -> str:
        return share(self.live - self.overdue, self.live)


SiteT = TypeVar("SiteT", bound=BoardSite)

SITE_BOARD_CSV_HEAD = ["asof", "site", "live", "overdue", "due_today", "in_date"]


def site_board_csv_head(asof: date, site: BoardSite) -> list[object]:
    return [
        asof.isoformat(),
        site.name,
        site.live,
        site.overdue,
        site.due_today,
        site.in_date,
    ]


def board_sites(conn: Connection, site_cls: type[SiteT]) -> dict[int, SiteT]:
    sites: dict[int, SiteT] = {}
    for row in conn.execute("SELECT id, name FROM sites ORDER BY name, id"):
        sites[int(row["id"])] = site_cls(str(row["name"]))
    return sites


def grouped_board_rows(
    conn: Connection,
    query: str,
    *,
    key_column: str,
    date_column: str,
    asof: date | None,
    skip_withdrawn: bool = False,
) -> dict[int, list[Row]]:
    grouped: dict[int, list[Row]] = {}
    for row in conn.execute(query):
        if skip_withdrawn and row["withdrawn"]:
            continue
        if asof is not None and row[date_column] > asof.isoformat():
            continue
        grouped.setdefault(int(row[key_column]), []).append(cast(Row, row))
    return grouped


def board_row_site(
    sites: dict[int, SiteT],
    row: Row,
    asof: date | None,
    date_column: str,
) -> tuple[SiteT | None, bool]:
    """(live site for a register row, row dated after as-of).

    A withdrawn row counts apart on its site and a row at a
    site that is not there counts nowhere; both return no
    site, as does a row placed after the entered date, which
    the caller counts apart.
    """
    if asof is not None and row[date_column] > asof.isoformat():
        return None, True
    site = sites.get(int(row["site_id"]))
    if site is None:
        return None, False
    if row["withdrawn"]:
        site.withdrawn += 1
        return None, False
    site.live += 1
    return site, False


def note_next_due(site: BoardSite, due: str) -> None:
    if not site.next_due or due < site.next_due:
        site.next_due = due


def classify_board_due(site: BoardSite, due: str, asof: date) -> tuple[str, bool]:
    """Count a live row overdue, due today or in date.

    Returns the state and whether this due date became the
    site's oldest overdue due date.
    """
    if due < asof.isoformat():
        site.overdue += 1
        if not site.oldest_overdue or due < site.oldest_overdue:
            site.oldest_overdue = due
            return "overdue", True
        return "overdue", False
    if due == asof.isoformat():
        site.due_today += 1
        return "due_today", False
    site.in_date += 1
    return "in_date", False


def site_board_card_head(sites: Sequence[BoardSite], live: int) -> str:
    overdue = sum(s.overdue for s in sites)
    return (
        f"<div class='card'><b>sites: {len(sites)}</b>"
        f" · live: {live}"
        f" · overdue: {overdue}"
        f" · due today: {sum(s.due_today for s in sites)}"
        f" · in date: {sum(s.in_date for s in sites)}"
        f" · not-overdue share: {share(live - overdue, live)}"
    )


def site_board_no_asof_card(site_count: int, live: int, withdrawn: int) -> str:
    return (
        f"<div class='card'><b>sites: {site_count}</b>"
        f" · live: {live}"
        f" · withdrawn: {withdrawn}</div>"
    )


def site_board_state(
    site: BoardSite, asof: date | None, *, empty_state: str, mid_state: str
) -> str:
    if site.live == 0:
        return empty_state
    if asof is None:
        return "live"
    if site.overdue:
        days = (asof - date.fromisoformat(site.oldest_overdue)).days
        return f"overdue, oldest {days} days"
    if mid_state:
        return mid_state
    if site.due_today:
        return "due today"
    return "in date"


# Re-exported at the bottom: boards_history imports the names above
# from this module, so it can only load once they are defined.
from .boards_history import (  # noqa: E402
    EventType,
    HistoryBoardMixin,
    history_board_card,
    history_board_page_body,
    history_board_table,
    history_board_types,
    site_board_page_body,
    site_board_table_row,
)

__all__ = [
    "EventType",
    "HistoryBoardMixin",
    "history_board_card",
    "history_board_page_body",
    "history_board_table",
    "history_board_types",
    "site_board_page_body",
    "site_board_table_row",
]
