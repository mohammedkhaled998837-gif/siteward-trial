"""Measurer board: WBGT readings per measurer at a moment.

A view over the heat readings register, not a second register.
OSHA's heat guidance (water, rest, shade) is guidance, not a
federal heat standard setting a WBGT limit or work/rest
minutes (https://www.osha.gov/heat-exposure/water-rest-shade),
so the board holds no limit and no schedule: bands stay as
entered from the site heat plan, and the board is read at a
moment the manager enters; nothing is assumed or preselected.
Per measurer as recorded it counts live readings measured by
then in a band (the highest entered band for that site and
unit at or below the effective WBGT, measured plus the
clothing adjustment as entered) and below the lowest band
entered or with no band entered, the in-band share in Decimal
(undefined with no live reading by then), sites and areas
touched, the highest live effective WBGT per unit named with
its reading, and the latest live reading named with minutes
before. Withdrawn readings are counted apart per measurer;
readings measured after the entered moment enter no live
count, and a measurer with no live reading by then is named.
No measurer quota is assumed. Recording, correcting,
withdrawing, or restoring a reading or band on the heat
screens moves the board.
"""

import csv
import io
from datetime import datetime
from decimal import Decimal
from typing import cast
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import share as _share
from .common import Connection, Fields, Files, PageMixin, Response, Row, esc
from .drills_actions import csv_cell
from .heat_actions import heat_band_for, heat_effective


class _Measurer:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.in_band = 0
        self.below = 0
        self.withdrawn = 0
        self.sites: set[int] = set()
        self.areas: set[str] = set()
        self.highest: dict[str, tuple[Decimal, str]] = {}
        self.latest_id = ""
        self.latest_at = ""
        self.latest_effective = ""
        self.latest_band = ""

    @property
    def share(self) -> str:
        return _share(self.in_band, self.live)

    @property
    def highest_text(self) -> str:
        parts = [
            f"highest effective WBGT {value} {unit} ({reading_id})"
            for unit, (value, reading_id) in sorted(self.highest.items())
        ]
        return "; ".join(parts)


class MeasurerBoardMixin(PageMixin):
    def _measurer_board_band(self, bands: list[Row], reading: Row) -> Row | None:
        return heat_band_for(bands, reading)

    def _measurer_board_rows(
        self, conn: Connection, as_of: str | None
    ) -> tuple[list[_Measurer], int]:
        measurers: dict[str, _Measurer] = {}
        bands = cast(
            list[Row], conn.execute("SELECT * FROM heat_bands ORDER BY id").fetchall()
        )
        after = 0
        rows = conn.execute(
            "SELECT * FROM heat_readings ORDER BY measured_at, id"
        ).fetchall()
        for row in rows:
            name = str(row["measured_by"])
            person = measurers.setdefault(identity_key(name), _Measurer(name))
            if as_of is not None and row["measured_at"] > as_of:
                after += 1
                continue
            if row["withdrawn"]:
                person.withdrawn += 1
                continue
            person.live += 1
            person.sites.add(int(row["site_id"]))
            person.areas.add(str(row["area"]))
            if as_of is None:
                continue
            effective = heat_effective(cast(Row, row))
            unit = str(row["unit"])
            current = person.highest.get(unit)
            if current is None or effective > current[0]:
                person.highest[unit] = (effective, str(row["reading_id"]))
            band = self._measurer_board_band(bands, cast(Row, row))
            if band is None:
                person.below += 1
                band_text = "below the lowest band entered — no schedule entered"
            else:
                person.in_band += 1
                band_text = (
                    f"band {band['band_id']}: {band['work_minutes']} work / "
                    f"{band['rest_minutes']} rest — {band['action']}"
                )
            person.latest_id = str(row["reading_id"])
            person.latest_at = str(row["measured_at"])
            person.latest_effective = f"effective WBGT {effective} {unit}"
            person.latest_band = band_text
        ordered = sorted(measurers.values(), key=lambda p: p.name)
        return ordered, after

    def _measurer_board_as_of(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[str | None, Response | None]:
        text = q.get("as_of", "").strip()
        if not text:
            if csv_export:
                body = (
                    self.errors_block(
                        [
                            (
                                "as_of is empty; enter the as-of moment "
                                "(YYYY-MM-DD HH:MM) the board CSV is read "
                                "at — it is named in every row."
                            )
                        ]
                    )
                    + "<p><a href='/measurer-board'>Measurer board</a></p>"
                )
                return None, self.html("Measurer board", body)
            return None, None
        try:
            parsed = datetime.strptime(text, "%Y-%m-%d %H:%M")
            valid = parsed.strftime("%Y-%m-%d %H:%M") == text
        except ValueError:
            valid = False
        if not valid:
            body = (
                self.errors_block(
                    [
                        (
                            f"as_of '{text}' is not a valid YYYY-MM-DD HH:MM "
                            "moment; enter the moment to read the board "
                            "at. No counts are shown for it."
                        )
                    ]
                )
                + "<p><a href='/measurer-board'>Measurer board</a></p>"
            )
            return None, self.html("Measurer board", body)
        return text, None

    def measurer_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._measurer_board_as_of(q, csv_export=False)
        if bad is not None:
            return bad
        people, after = self._measurer_board_rows(conn, as_of)
        live = sum(p.live for p in people)
        withdrawn = sum(p.withdrawn for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD HH:MM)</label>"
            f"<input name='as_of' value='{esc(q.get('as_of', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Measurer board</h1>"
            "<p>Live WBGT readings per measurer as recorded, from "
            "the <a href='/heat'>heat readings register</a>: each "
            "reading takes the highest band entered for its site "
            "and unit at or below its effective WBGT (measured "
            "WBGT plus the clothing adjustment as entered), and "
            "the in-band share is live readings in a band over "
            "live readings. OSHA's heat guidance is guidance, not "
            "a federal heat standard setting a WBGT limit or "
            "work/rest minutes, so no limit, schedule, or measurer "
            "quota is assumed here. Record, correct, withdraw, or "
            "restore a reading or band on the heat screens and the "
            "board moves.</p>"
        )
        if as_of is None:
            body = (
                intro + "<p>Enter the as-of moment to read which "
                "readings are in a band then; no moment is assumed.</p>"
                f"<div class='card'><b>measurers: {len(people)}</b>"
                f" · live: {live}"
                f" · in-band share: undefined"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._measurer_board_table(people, None)
            )
            return self.html("Measurer board", body)
        in_band = sum(p.in_band for p in people)
        below = sum(p.below for p in people)
        body = (
            intro + f"<p>As of {esc(as_of)}.</p>"
            f"<div class='card'><b>measurers: {len(people)}</b>"
            f" · live: {live}"
            f" · in a band: {in_band}"
            f" · below the lowest band or no band entered: {below}"
            f" · in-band share: {_share(in_band, live)}"
            f" · withdrawn: {withdrawn}"
            f" · measured after as-of: {after}</div>"
            + form
            + f"<p><a href='/measurer-board.csv?as_of={quote(as_of)}'>"
            "Download board CSV</a></p>" + self._measurer_board_table(people, as_of)
        )
        return self.html("Measurer board", body)

    def _measurer_board_table(self, people: list[_Measurer], as_of: str | None) -> str:
        rows = ""
        for person in people:
            if person.live == 0:
                state = "no live reading by then"
            elif as_of is None:
                state = "live"
            elif person.latest_band.startswith("below"):
                state = "latest below the lowest band"
            else:
                state = "latest in a band"
            if as_of is None:
                counts = f"{person.live} live"
                share = "undefined"
                latest = ""
            else:
                counts = (
                    f"{person.live} live · {person.in_band} in a band · "
                    f"{person.below} below the lowest band or no band entered"
                    f" · sites {len(person.sites)} · areas {len(person.areas)}"
                )
                share = person.share
                minutes = ""
                if person.latest_at:
                    delta = datetime.strptime(
                        as_of, "%Y-%m-%d %H:%M"
                    ) - datetime.strptime(person.latest_at, "%Y-%m-%d %H:%M")
                    minutes = f", {int(delta.total_seconds() // 60)} minutes before"
                latest = (
                    f"{esc(person.latest_id)} {esc(person.latest_at)} "
                    f"{esc(person.latest_effective)} — {esc(person.latest_band)}"
                    f"{esc(minutes)}"
                    + (f"<br>{esc(person.highest_text)}" if person.highest_text else "")
                    if person.latest_id
                    else ""
                )
            rows += (
                f"<tr><td>{esc(person.name)}</td>"
                f"<td>{esc(state)}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td>"
                f"<td>{person.withdrawn} withdrawn</td></tr>"
            )
        return (
            "<table><tr><th>Measurer</th><th>State</th>"
            "<th>Live readings</th><th>In-band share</th>"
            "<th>Latest live reading</th><th>Closed</th></tr>" + rows + "</table>"
        )

    def measurer_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._measurer_board_as_of(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        people, _after = self._measurer_board_rows(conn, as_of)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "measurer",
                "live",
                "in_band",
                "below_or_no_band",
                "in_band_share",
                "sites",
                "areas",
                "highest_effective",
                "latest_reading",
                "latest_at",
                "latest_effective",
                "latest_band",
                "withdrawn",
            ]
        )
        for person in people:
            values: list[object] = [
                as_of,
                person.name,
                person.live,
                person.in_band,
                person.below,
                person.share,
                len(person.sites),
                len(person.areas),
                person.highest_text,
                person.latest_id,
                person.latest_at,
                person.latest_effective,
                person.latest_band,
                person.withdrawn,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("measurer-board.csv", out.getvalue())
