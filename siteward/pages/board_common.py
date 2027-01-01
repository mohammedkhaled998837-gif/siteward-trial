"""Shared mechanics for boards that read the same registers.

No board rule lives here: each caller supplies its own field
names, labels, href and title, and the helpers below only do
the counting, input reading and rendering those callers already
shared, so the attendant and entry-supervisor boards, the
trainer and training boards, and the induction and orientation
boards cannot drift apart in how a shared block behaves.
"""

import csv
import io
import unicodedata
from datetime import date

from ..importing_common import identity_key
from .boards_common import share
from .common import Connection, Fields, PageMixin, Response, esc
from .drills_actions import csv_cell

percent_share = share

_CSV_ASOF_EMPTY = (
    "asof is empty; enter the as-of date (YYYY-MM-DD) the board "
    "CSV is read at — it is named in every row."
)
_BOARD_ASOF_EMPTY = (
    "asof is empty; enter the as-of date (YYYY-MM-DD) the board "
    "is read at — it is named in every row."
)


def _asof_value(
    page: PageMixin, text: str, empty_error: str | None
) -> tuple[date | None, list[str]]:
    if not text:
        return None, [empty_error] if empty_error else []
    if not page.valid_date(text):
        return None, [
            (
                f"asof '{text}' is not a valid YYYY-MM-DD date; "
                "enter the date to read the board at. "
                "No counts are shown for it."
            )
        ]
    return date.fromisoformat(text), []


def _whole_days(text: str) -> tuple[int | None, int]:
    """Written whole days as (value, significant digit count).

    Decimal digits in any script count, and leading zeros in any
    script are padding, not size: 5000 zeros before 30 is 30.
    Superscripts are digits but not decimal, and int() cannot
    read them. More than 18 significant digits returns no value
    with the count, so the caller refuses by name instead of
    crashing on the integer conversion limit.
    """
    if not text.isdecimal():
        return None, 0
    significant = "".join(str(unicodedata.decimal(ch)) for ch in text).lstrip("0")
    if len(significant) > 18:
        return None, len(significant)
    return int(significant or "0"), len(significant)


def _board_error(page: PageMixin, errors: list[str], href: str, title: str) -> Response:
    body = page.errors_block(errors) + f"<p><a href='{href}'>{title}</a></p>"
    return page.html(title, body)


def entry_board_inputs(
    page: PageMixin, q: Fields, *, csv_export: bool, href: str, title: str
) -> tuple[date | None, Response | None]:
    text = q.get("asof", "").strip()
    asof, errors = _asof_value(page, text, _CSV_ASOF_EMPTY if csv_export else None)
    if errors:
        return None, _board_error(page, errors, href, title)
    return asof, None


def horizon_board_inputs(
    page: PageMixin, q: Fields, *, csv_export: bool, href: str, title: str
) -> tuple[date | None, int | None, Response | None]:
    text = q.get("asof", "").strip()
    horizon_text = q.get("horizon_days", "").strip()
    if not text and not horizon_text and not csv_export:
        return None, None, None
    asof, errors = _asof_value(page, text, _BOARD_ASOF_EMPTY)
    horizon: int | None = None
    if not horizon_text:
        errors.append(
            "horizon_days is empty; enter the alert horizon "
            "in days you choose — no horizon is assumed."
        )
    else:
        horizon, digits = _whole_days(horizon_text)
        if digits > 18:
            errors.append(
                f"horizon_days has {digits} digits; enter the "
                "alert horizon in days you choose. "
                "No counts are shown for it."
            )
        elif horizon is None:
            errors.append(
                f"horizon_days '{horizon_text}' is not a whole "
                "number of days; enter the alert horizon in days "
                "you choose. No counts are shown for it."
            )
    if errors:
        return None, None, _board_error(page, errors, href, title)
    return asof, horizon, None


def window_board_inputs(
    page: PageMixin,
    q: Fields,
    *,
    csv_export: bool,
    href: str,
    title: str,
    field: str,
    minimum: int,
    descriptor: str,
) -> tuple[date | None, int | None, Response | None]:
    text = q.get("asof", "").strip()
    asof, errors = _asof_value(page, text, _CSV_ASOF_EMPTY if csv_export else None)
    window_text = q.get(field, "").strip()
    window: int | None = None
    if window_text:
        window, digits = _whole_days(window_text)
        if digits > 18:
            errors.append(
                f"{field} has {digits} digits; enter the "
                f"{descriptor} window you choose — it is never "
                "filled in for you. No counts are shown for it."
            )
            window = None
        elif window is None or window < minimum:
            errors.append(
                f"{field} '{window_text}' is not a whole number "
                f"of days of {minimum} or more; enter the "
                f"{descriptor} window you choose — it is never "
                "filled in for you. No counts are shown for it."
            )
            window = None
    if errors:
        return None, None, _board_error(page, errors, href, title)
    return asof, window, None


class EntryBoardPerson:
    """One named person on a confined-space entry board.

    ``touched`` maps each counted column, in display order, to
    the distinct values that person touched; the caller decides
    which columns those are.
    """

    def __init__(self, name: str, touched_keys: tuple[str, ...]) -> None:
        self.name = name
        self.live = 0
        self.inside = 0
        self.past_end = 0
        self.closed = 0
        self.withdrawn = 0
        self.after = 0
        self.touched: dict[str, set[str]] = {key: set() for key in touched_keys}
        self.latest_id = ""
        self.latest_state = ""
        self.latest_date = ""
        self.oldest_open_id = ""
        self.oldest_open_date = ""

    @property
    def share(self) -> str:
        return percent_share(self.closed, self.live)


def entry_board_people(
    conn: Connection,
    asof: date | None,
    name_field: str,
    touched: tuple[tuple[str, str | None], ...],
) -> list[EntryBoardPerson]:
    """Per-person entry counts; a ``None`` touched field is the
    semicolon-separated entrants column."""
    people: dict[str, EntryBoardPerson] = {}
    keys = tuple(key for key, _field in touched)
    for row in conn.execute(
        "SELECT e.*, p.site AS permit_site, p.ends_at AS permit_ends_at "
        "FROM confined_entries e JOIN permits p ON p.id=e.permit_pk "
        "ORDER BY e.entered_at, e.id"
    ):
        name = str(row[name_field])
        # One person respelled (case/spacing) is one board row,
        # named as first entered; never two splitting the counts.
        person = people.get(identity_key(name))
        if person is None:
            person = EntryBoardPerson(name, keys)
            people[identity_key(name)] = person
        day = str(row["entered_at"])[:10]
        if asof is not None and day > asof.isoformat():
            person.after += 1
            continue
        if row["withdrawn"]:
            person.withdrawn += 1
            continue
        person.live += 1
        exited = str(row["exited_at"])[:10]
        if exited and (asof is None or exited <= asof.isoformat()):
            state = "closed"
            person.closed += 1
        elif asof is not None and str(row["permit_ends_at"])[:10] < asof.isoformat():
            state = "open past permit end"
            person.past_end += 1
        else:
            state = "inside now"
            person.inside += 1
        if state != "closed" and not person.oldest_open_id:
            person.oldest_open_id = str(row["entry_id"])
            person.oldest_open_date = day
        for key, field in touched:
            if field is None:
                for entrant in str(row["entrants"]).split(";"):
                    if entrant.strip():
                        person.touched[key].add(identity_key(entrant))
            else:
                person.touched[key].add(identity_key(str(row[field])))
        person.latest_id = str(row["entry_id"])
        person.latest_state = state
        person.latest_date = day
    return list(people.values())


def entry_board_table(
    people: list[EntryBoardPerson], asof: date | None, heading: str
) -> str:
    rows = ""
    for person in people:
        counts = " · ".join(
            [
                f"{person.live} live",
                f"{person.inside} inside now",
                f"{person.past_end} open past permit end",
                f"{person.closed} closed",
                f"{person.withdrawn} withdrawn",
                f"{person.after} after as-of",
            ]
            + [
                f"{len(values)} {key.replace('_', ' ')}"
                for key, values in person.touched.items()
            ]
        )
        share = "undefined" if asof is None else person.share
        if person.latest_id and asof is not None:
            days = (asof - date.fromisoformat(person.latest_date)).days
            latest = (
                f"{esc(person.latest_id)} {esc(person.latest_state)} on "
                f"{esc(person.latest_date)}, {days} days before"
            )
            if person.oldest_open_id:
                waiting = (asof - date.fromisoformat(person.oldest_open_date)).days
                latest += (
                    f"; oldest open {esc(person.oldest_open_id)} waiting {waiting} days"
                )
        elif person.latest_id:
            latest = (
                f"{esc(person.latest_id)} {esc(person.latest_state)} on "
                f"{esc(person.latest_date)}"
            )
        else:
            latest = "no live entry by then"
        rows += (
            f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
            f"<td>{counts}</td>"
            f"<td>{share}</td>"
            f"<td>{latest}</td></tr>"
        )
    return (
        f"<table><tr><th>{heading}</th><th>Entries</th>"
        "<th>Closed share</th><th>Latest live entry</th></tr>" + rows + "</table>"
    )


def entry_board_csv_text(
    people: list[EntryBoardPerson],
    asof: date,
    name_header: str,
    touched_keys: tuple[str, ...],
) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        [
            "asof",
            name_header,
            "live_entries",
            "inside_now",
            "open_past_permit_end",
            "closed",
            "withdrawn",
            "after_asof",
            "closed_share",
            *touched_keys,
            "latest_entry",
            "latest_state",
            "latest_date",
            "oldest_open",
            "oldest_open_date",
        ]
    )
    for person in people:
        values: list[object] = [
            asof.isoformat(),
            person.name if person.name else "not recorded",
            person.live,
            person.inside,
            person.past_end,
            person.closed,
            person.withdrawn,
            person.after,
            person.share,
            *[len(person.touched[key]) for key in touched_keys],
            person.latest_id,
            person.latest_state,
            person.latest_date,
            person.oldest_open_id,
            person.oldest_open_date,
        ]
        writer.writerow([csv_cell(v) for v in values])
    return out.getvalue()


class TrainingBoardGroup:
    """One trainer or site on a training board."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.expired = 0
        self.trigger_due = 0
        self.expiring = 0
        self.current = 0
        self.withdrawn = 0
        self.superseded = 0
        self.topics: set[str] = set()
        self.workers: set[str] = set()
        self.oldest_expired = ""
        self.oldest_record = ""

    @property
    def share(self) -> str:
        return percent_share(self.live - self.expired - self.trigger_due, self.live)
