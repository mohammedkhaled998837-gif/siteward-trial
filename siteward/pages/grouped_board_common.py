"""Shared helpers for boards that group a register by one field.

The boards using these helpers are views over existing registers
(confined-space readings, inspection observations, and equipment
inspections; README sections for those registers). This module
holds no rule, limit, quota, or default of its own: each board
passes its own grouping field, labels, links, and latest-item
wording, and the helpers only do the counting and rendering the
boards already shared.
"""

from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import TypeVar, cast

from ..importing_common import identity_key
from .boards_common import share
from .common import Connection, Fields, PageMixin, Response, Row, esc

share_percent = share


def board_asof_form(q: Fields, field: str, fmt: str) -> str:
    return (
        "<form method='get' class='card'><h2>Read the board at</h2>"
        f"<label>As of ({fmt})</label>"
        f"<input name='{field}' value='{esc(q.get(field, ''))}'>"
        "<button>Read board</button></form>"
    )


def _board_input_error(
    page: PageMixin, message: str, href: str, title: str
) -> Response:
    body = page.errors_block([message]) + f"<p><a href='{href}'>{title}</a></p>"
    return page.html(title, body)


def date_board_inputs(
    page: PageMixin,
    q: Fields,
    *,
    csv_export: bool,
    href: str,
    title: str,
) -> tuple[date | None, Response | None]:
    text = q.get("asof", "").strip()
    if not text:
        if csv_export:
            return None, _board_input_error(
                page,
                "asof is empty; enter the as-of date "
                "(YYYY-MM-DD) the board CSV is read at — it "
                "is named in every row.",
                href,
                title,
            )
        return None, None
    if not page.valid_date(text):
        return None, _board_input_error(
            page,
            f"asof '{text}' is not a valid YYYY-MM-DD date; "
            "enter the date to read the board at. "
            "No counts are shown for it.",
            href,
            title,
        )
    return date.fromisoformat(text), None


def moment_board_inputs(
    page: PageMixin,
    q: Fields,
    *,
    csv_export: bool,
    href: str,
    title: str,
) -> tuple[datetime | None, Response | None]:
    text = q.get("as_of", "").strip()
    if not text:
        if csv_export:
            return None, _board_input_error(
                page,
                "as_of is empty; enter the as-of moment "
                "(YYYY-MM-DDTHH:MM) the board CSV is read "
                "at — it is named in every row.",
                href,
                title,
            )
        return None, None
    try:
        parsed = datetime.strptime(text, "%Y-%m-%dT%H:%M")
        valid = parsed.strftime("%Y-%m-%dT%H:%M") == text
    except ValueError:
        valid = False
    if not valid:
        return None, _board_input_error(
            page,
            f"as_of '{text}' is not a valid "
            "YYYY-MM-DDTHH:MM moment; enter the moment "
            "to read the board at. No counts are shown "
            "for it.",
            href,
            title,
        )
    return parsed, None


def reading_margin(measured: str, comparison: str, limit: str) -> Decimal | None:
    try:
        value = Decimal(measured)
        bound = Decimal(limit)
    except InvalidOperation:
        return None
    if not (value.is_finite() and bound.is_finite()):
        return None
    return bound - value if comparison == "at_most" else value - bound


class ReadingGroup:
    """Live confined-space readings grouped by tester or substance."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.readings = 0
        self.entries: set[int] = set()
        self.at_least = 0
        self.at_most = 0
        self.smallest_margin: Decimal | None = None
        self.latest_key: tuple[str, int] = ("", 0)
        self.latest = ""
        self.latest_entry = ""
        self.latest_tested = ""

    def record(self, row: Row, latest: Callable[[Row], str]) -> None:
        self.readings += 1
        self.entries.add(int(row["entry_pk"]))
        if row["comparison"] == "at_most":
            self.at_most += 1
        else:
            self.at_least += 1
        margin = reading_margin(
            str(row["measured_value"]),
            str(row["comparison"]),
            str(row["limit_value"]),
        )
        if margin is not None and (
            self.smallest_margin is None or margin < self.smallest_margin
        ):
            self.smallest_margin = margin
        key = (str(row["tested_at"]), int(row["id"]))
        if key > self.latest_key:
            self.latest_key = key
            self.latest = latest(row)
            self.latest_entry = str(row["entry_ref"])
            self.latest_tested = str(row["tested_at"])


ReadingT = TypeVar("ReadingT", bound=ReadingGroup)


def collect_reading_groups(
    conn: Connection,
    asof: date | None,
    field: str,
    make: Callable[[str], ReadingT],
    latest_text: Callable[[Row], str],
) -> tuple[list[ReadingT], int, int, int]:
    groups: dict[str, ReadingT] = {}
    rows = list(
        conn.execute(
            "SELECT r.*, e.entry_id AS entry_ref, "
            "e.withdrawn AS entry_withdrawn "
            "FROM confined_readings r "
            "JOIN confined_entries e ON e.id=r.entry_pk ORDER BY r.id"
        )
    )
    # One tester or substance respelled with different case or
    # spacing is the same row, never two splitting its readings;
    # the first recorded spelling stays the row name.
    for row in rows:
        groups.setdefault(identity_key(str(row[field])), make(str(row[field])))
    withdrawn = 0
    after = 0
    counted = 0
    for row in rows:
        if asof is not None and str(row["tested_at"])[:10] > asof.isoformat():
            after += 1
            continue
        if row["entry_withdrawn"]:
            withdrawn += 1
            continue
        counted += 1
        groups[identity_key(str(row[field]))].record(cast(Row, row), latest_text)
    ordered = [groups[name] for name in sorted(groups, key=lambda k: groups[k].name)]
    return ordered, counted, withdrawn, after


def reading_group_row(group: ReadingGroup, state: str, counts: str, share: str) -> str:
    margin = (
        f"smallest margin {group.smallest_margin}"
        if group.smallest_margin is not None
        else ""
    )
    latest = ""
    if group.latest:
        latest = (
            f"{esc(group.latest)} in {esc(group.latest_entry)} "
            f"tested {esc(group.latest_tested)}"
        )
    return (
        f"<tr><td>{esc(group.name)}</td>"
        f"<td>{esc(state)}</td>"
        f"<td>{counts}</td>"
        f"<td>{share}</td>"
        f"<td>{esc(margin)}</td>"
        f"<td>{latest}</td></tr>"
    )


class ObservationGroup:
    """Live inspection observations grouped by observer or severity."""

    def __init__(self) -> None:
        self.live = 0
        self.open = 0
        self.closed = 0
        self.sites: set[int] = set()
        self.oldest = ""
        self.oldest_since = ""
        self.oldest_days = -1

    @property
    def closed_share(self) -> str:
        return share_percent(self.closed, self.live)


ObservationT = TypeVar("ObservationT", bound=ObservationGroup)


def collect_observation_groups(
    conn: Connection,
    asof: date | None,
    field: str,
    make: Callable[[str], ObservationT],
) -> tuple[list[ObservationT], int, int]:
    groups: dict[str, ObservationT] = {}
    withdrawn = 0
    after = 0
    for row in conn.execute("SELECT * FROM observations ORDER BY observed_date, id"):
        # One observer respelled with different case or spacing is
        # the same row; the first recorded spelling stays its name.
        # A blank observer keys empty and never merges into a person.
        raw = str(row[field] or "")
        key = identity_key(raw)
        entry = groups.get(key)
        if entry is None:
            entry = make(raw)
            groups[key] = entry
        if int(row["withdrawn"]):
            withdrawn += 1
            continue
        observed = str(row["observed_date"])
        if asof is not None and observed > asof.isoformat():
            after += 1
            continue
        entry.live += 1
        entry.sites.add(int(row["site_id"]))
        if str(row["status"]) == "closed":
            entry.closed += 1
            continue
        entry.open += 1
        if asof is not None:
            days = (asof - date.fromisoformat(observed)).days
            if days > entry.oldest_days:
                entry.oldest_days = days
                entry.oldest = str(row["description"])
                entry.oldest_since = observed
    return list(groups.values()), withdrawn, after


def observation_group_row(
    entry: ObservationGroup, display: str, asof: date | None
) -> str:
    if entry.live == 0:
        state = "none by then"
    elif entry.open:
        state = "open remaining"
    else:
        state = "all closed"
    counts = (
        f"{entry.live} live · {entry.open} open · "
        f"{entry.closed} closed · {len(entry.sites)} sites"
    )
    share = "undefined" if asof is None else entry.closed_share
    oldest = ""
    if entry.oldest and asof is not None:
        oldest = (
            f"{esc(entry.oldest)} since "
            f"{esc(entry.oldest_since)}, "
            f"{entry.oldest_days} days"
        )
    return (
        f"<tr><td>{esc(display) if display else 'not recorded'}</td>"
        f"<td>{esc(state)}</td>"
        f"<td>{counts}</td>"
        f"<td>{share}</td>"
        f"<td>{oldest}</td></tr>"
    )


class EquipmentGroup:
    """Live equipment items grouped by site or kind."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.cleared = 0
        self.overdue = 0
        self.due_before_use = 0
        self.out_of_service = 0
        self.never = 0
        self.assigned = 0
        self.recall = 0
        self.retired = 0
        self.oldest_overdue = ""
        self.oldest_item = ""
        self.next_due = ""

    @property
    def share(self) -> str:
        return share_percent(self.cleared, self.live)

    def record_state(
        self,
        item_id: str,
        label: str,
        next_due: str,
        cleared: bool,
        *,
        assigned: bool,
    ) -> None:
        if len(next_due) == 10 and (not self.next_due or next_due < self.next_due):
            self.next_due = next_due
        if cleared:
            self.cleared += 1
        elif label.startswith("overdue"):
            self.overdue += 1
            if not self.oldest_overdue or next_due < self.oldest_overdue:
                self.oldest_overdue = next_due
                self.oldest_item = item_id
        elif label.startswith("due"):
            self.due_before_use += 1
        elif label.startswith("out of service"):
            self.out_of_service += 1
        elif label.startswith("never"):
            self.never += 1
        if assigned:
            self.assigned += 1
            if not cleared:
                self.recall += 1

    def state_at(self, asof: date | None) -> str:
        if self.live == 0:
            return "no live item"
        if asof is None:
            return "live"
        if self.overdue:
            days = (asof - date.fromisoformat(self.oldest_overdue)).days
            return f"overdue, oldest {days} days"
        if self.recall:
            return "recall"
        if self.out_of_service:
            return "out of service"
        if self.due_before_use:
            return "due before use"
        if self.never:
            return "never inspected"
        return "cleared"

    def counts_at(self, asof: date | None) -> tuple[str, str]:
        if asof is None:
            return f"{self.live} live", "undefined"
        counts = (
            f"{self.live} live · {self.cleared} cleared · "
            f"{self.overdue} overdue · "
            f"{self.due_before_use} due before use · "
            f"{self.out_of_service} out of service · "
            f"{self.never} never inspected · "
            f"{self.assigned} assigned · {self.recall} recall"
        )
        return counts, self.share


def equipment_inspections_and_assigned(
    conn: Connection, asof: date | None
) -> tuple[dict[int, list[Row]], set[int]]:
    inspections: dict[int, list[Row]] = {}
    for row in conn.execute(
        "SELECT * FROM equipment_inspections ORDER BY inspection_date, id"
    ):
        if row["void_reason"]:
            continue
        if asof is not None and row["inspection_date"] > asof.isoformat():
            continue
        inspections.setdefault(int(row["item_id"]), []).append(cast(Row, row))
    assigned: set[int] = set()
    if asof is not None:
        for row in conn.execute(
            "SELECT item_id FROM equipment_assignments "
            "WHERE assigned_date <= ? "
            "AND (returned_date = '' OR returned_date > ?)",
            (asof.isoformat(), asof.isoformat()),
        ):
            assigned.add(int(row["item_id"]))
    return inspections, assigned


def equipment_board_intro(title: str, per: str) -> str:
    return (
        f"<h1>{title}</h1>"
        f"<p>Live equipment items per {per}, from the "
        "<a href='/equipment'>equipment inspection register</a>: "
        "each item is judged at the entered date on the basis "
        "entered for it (before each use, or every entered "
        "number of days from its last standing inspection), "
        "and the cleared share is cleared live items over "
        "live items. Record an inspection, assign, return, "
        "correct, retire, or restore an item on the equipment "
        "screens and the board moves.</p>"
    )


EQUIPMENT_NO_DATE_PROMPT = (
    "<p>Enter the as-of date to read which "
    "items are cleared, overdue, due before use, out "
    "of service, or never inspected then; "
    "no date is assumed.</p>"
)
