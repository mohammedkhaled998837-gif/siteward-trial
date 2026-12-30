"""History and site-board page bodies shared by the as-of boards."""

from collections.abc import Callable
from datetime import date
from typing import cast

from .boards_common import (
    BoardCommonMixin,
    BoardSite,
    board_asof_body,
    board_no_asof_body,
    share,
)
from .common import Connection, Response, Row, esc


class EventType:
    """Per-event-type counts the history boards share."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.events = 0
        self.touched: set[int] = set()
        self.latest_key: tuple[str, int] = ("", 0)
        self.latest = ""
        self.latest_ref = ""
        self.latest_date = ""


def history_board_types(
    conn: Connection,
    asof: date | None,
    *,
    query: str,
    touched_column: str,
    ref_column: str,
    latest_text: Callable[[Row], str],
) -> tuple[list[EventType], int, int, int]:
    types: dict[str, EventType] = {}
    rows = list(conn.execute(query))
    for row in rows:
        types.setdefault(str(row["event"]), EventType(str(row["event"])))
    after = 0
    undated = 0
    counted = 0
    for row in rows:
        if not str(row["event_date"]):
            undated += 1
            continue
        if asof is not None and str(row["event_date"])[:10] > asof.isoformat():
            after += 1
            continue
        counted += 1
        kind = types[str(row["event"])]
        kind.events += 1
        kind.touched.add(int(row[touched_column]))
        key = (str(row["event_date"]), int(row["id"]))
        if key > kind.latest_key:
            kind.latest_key = key
            kind.latest = latest_text(cast(Row, row))
            kind.latest_ref = str(row[ref_column])
            kind.latest_date = str(row["event_date"])
    ordered = [types[name] for name in sorted(types)]
    return ordered, counted, after, undated


def history_board_card(
    type_count: int,
    counted: int,
    touched: int,
    noun: str,
    undated: int,
    after: int | None,
) -> str:
    card = (
        f"<div class='card'><b>event types: {type_count}</b>"
        f" · events: {counted}"
        f" · {noun} touched: {touched}"
    )
    if after is not None:
        card += f" · after as-of: {after}"
    return card + f" · undated: {undated}</div>"


def history_board_table(
    types: list[EventType], counted: int, asof: date | None, noun: str
) -> str:
    rows = ""
    for kind in types:
        state = "recorded" if kind.events else "none by then"
        counts = f"{kind.events} events · {len(kind.touched)} {noun}"
        share_text = "undefined" if asof is None else share(kind.events, counted)
        latest = ""
        if kind.latest:
            latest = f"{esc(kind.latest_ref)} {esc(kind.latest)}"
        rows += (
            f"<tr><td>{esc(kind.name)}</td>"
            f"<td>{esc(state)}</td>"
            f"<td>{counts}</td>"
            f"<td>{share_text}</td>"
            f"<td>{latest}</td></tr>"
        )
    return (
        "<table><tr><th>Event type</th><th>State</th>"
        "<th>Events</th><th>Share</th>"
        "<th>Latest event</th></tr>" + rows + "</table>"
    )


class HistoryBoardMixin(BoardCommonMixin):
    """CSV shape the two history boards share."""

    def _history_board_csv(
        self,
        asof: date,
        types: list[EventType],
        counted: int,
        *,
        noun: str,
        ref_header: str,
        filename: str,
    ) -> Response:
        header = [
            "asof",
            "event_type",
            "events",
            noun,
            "share",
            ref_header,
            "latest_event",
            "latest_date",
        ]
        rows: list[list[object]] = [
            [
                asof.isoformat(),
                kind.name,
                kind.events,
                len(kind.touched),
                share(kind.events, counted),
                kind.latest_ref,
                kind.latest,
                kind.latest_date,
            ]
            for kind in types
        ]
        return self._board_csv(filename, header, rows)


def site_board_page_body(
    intro: str,
    asof: date | None,
    form: str,
    csv_path: str,
    table: str,
    *,
    checks_noun: str,
    no_asof_card: str,
    asof_card: str,
) -> str:
    if asof is None:
        return board_no_asof_body(
            intro,
            "Enter the as-of date to read which "
            f"{checks_noun} are overdue, due today, or in date "
            "then; no date is assumed.",
            no_asof_card,
            form,
            table,
        )
    return board_asof_body(intro, asof, asof_card, form, csv_path, table)


def history_board_page_body(
    intro: str,
    asof: date | None,
    form: str,
    csv_path: str,
    table: str,
    *,
    type_count: int,
    counted: int,
    touched: int,
    noun: str,
    undated: int,
    after: int,
) -> str:
    if asof is None:
        return board_no_asof_body(
            intro,
            "Enter the as-of date to read which history events "
            "had happened by then; no date is assumed.",
            history_board_card(type_count, counted, touched, noun, undated, None),
            form,
            table,
        )
    return board_asof_body(
        intro,
        asof,
        history_board_card(type_count, counted, touched, noun, undated, after),
        form,
        csv_path,
        table,
    )


def site_board_table_row(
    site: BoardSite, state: str, asof: date | None, asof_counts: str, tail: str
) -> str:
    if asof is None:
        counts, share_text = f"{site.live} live", "undefined"
    else:
        counts, share_text = asof_counts, site.share
    return (
        f"<tr><td>{esc(site.name)}</td>"
        f"<td>{esc(state)}</td>"
        f"<td>{counts}</td>"
        f"<td>{share_text}</td>" + tail
    )
