"""Receiver board: lone-worker check-ins per receiver.

A view over the lone-worker check-in records, not a second
register. The source is guidance, labelled as such: HSE
lone-working guidance says to monitor lone workers and keep
in touch, with pre-agreed intervals of regular contact and a
reliable system to confirm the worker has returned to base
(README, Lone worker check-ins). It is not a US federal rule
and it sets no interval, so no interval, receiver quota, or
share target is assumed here. The board is read at an as-of
moment the manager enters and nothing is preselected. Per
receiver as recorded (who took the check-in) it shows live
check-ins by then (checked at or before the moment, on a
standing shift) split taken as the shift's named contact and
taken for another contact, the share of all live check-ins
in Decimal and undefined when there is no live check-in,
workers, sites, shifts and methods touched, and the latest
live check-in named. Check-ins after the entered moment and
check-ins on withdrawn shifts are counted apart in that
precedence and enter no live count; a receiver with no live
check-in by then is named, and an empty receiver reads not
recorded. Recording a check-in, or withdrawing or restoring
a shift, on the lone worker screens moves the board.
"""

import csv
import io
from datetime import datetime
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _receiver_share
from .common import Connection, Fields, Files, Response, esc
from .common import parse_moment as _receiver_moment
from .drills_actions import csv_cell


class _Receiver:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.as_contact = 0
        self.for_another = 0
        self.on_withdrawn = 0
        self.after = 0
        self.workers: set[str] = set()
        self.sites: set[str] = set()
        self.shifts: set[int] = set()
        self.methods: set[str] = set()
        self.latest_worker = ""
        self.latest_at = ""


class ReceiverBoardMixin(BoardCommonMixin):
    def _receiver_rows(
        self, conn: Connection, as_of: datetime | None
    ) -> list[_Receiver]:
        people: dict[str, _Receiver] = {}
        for row in conn.execute(
            "SELECT c.*, l.contact_name, l.withdrawn AS shift_withdrawn, "
            "w.employee_id, s.name AS site_name "
            "FROM lone_worker_checkins c "
            "JOIN lone_worker_shifts l ON l.id=c.shift_id "
            "JOIN workers w ON w.id=l.worker_id "
            "JOIN sites s ON s.id=l.site_id "
            "ORDER BY c.checked_at, c.id"
        ):
            name = str(row["taken_by"])
            person = people.get(identity_key(name))
            if person is None:
                person = _Receiver(name)
                people[identity_key(name)] = person
            at = str(row["checked_at"])
            if as_of is not None and at > as_of.strftime("%Y-%m-%dT%H:%M"):
                person.after += 1
                continue
            if row["shift_withdrawn"]:
                person.on_withdrawn += 1
                continue
            person.live += 1
            if identity_key(name) == identity_key(str(row["contact_name"])):
                person.as_contact += 1
            else:
                person.for_another += 1
            person.workers.add(identity_key(str(row["employee_id"])))
            person.sites.add(identity_key(str(row["site_name"])))
            person.shifts.add(int(row["shift_id"]))
            person.methods.add(identity_key(str(row["method"])))
            person.latest_worker = str(row["employee_id"])
            person.latest_at = at
        return list(people.values())

    def _receiver_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[datetime | None, Response | None]:
        return self._entered_board_value(
            q,
            csv_export=csv_export,
            title="Receiver board",
            href="/receiver-board",
            param="as_of",
            parse=_receiver_moment,
            empty_message=(
                "as_of is empty; enter the as-of moment "
                "(YYYY-MM-DDTHH:MM) the board CSV is read "
                "at — it is named in every row."
            ),
            invalid_message=lambda text: (
                f"as_of '{text}' is not a valid YYYY-MM-DDTHH:MM "
                "moment; enter the moment to read the board at. "
                "No counts are shown for it."
            ),
        )

    def receiver_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._receiver_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        people = self._receiver_rows(conn, as_of)
        live = sum(p.live for p in people)
        as_contact = sum(p.as_contact for p in people)
        for_another = sum(p.for_another for p in people)
        on_withdrawn = sum(p.on_withdrawn for p in people)
        after = sum(p.after for p in people)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DDTHH:MM)</label>"
            f"<input name='as_of' value='{esc(q.get('as_of', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Receiver board</h1>"
            "<p>Lone-worker check-ins per receiver as recorded, "
            "from the <a href='/lone-workers'>lone worker "
            "check-in records</a>: live check-ins by the moment "
            "you enter, split taken as the shift's named contact "
            "and taken for another contact, workers, sites, "
            "shifts and methods touched, and the latest live "
            "check-in. No interval, receiver quota, or share "
            "target is built in; the as-of moment is yours to "
            "enter. Record a check-in, or withdraw or restore a "
            "shift, on the lone worker screens and the board "
            "moves.</p>"
        )
        summary = (
            f"<div class='card'><b>receivers: {len(people)}</b>"
            f" · live check-ins: {live}"
            f" · as named contact: {as_contact}"
            f" · for another contact: {for_another}"
            f" · on withdrawn shift: {on_withdrawn}"
            f" · after as-of: {after}</div>"
        )
        if as_of is None:
            body = (
                intro + "<p>Enter the as-of moment to read who had "
                "taken check-ins by then; no moment is assumed, so "
                "every share is undefined.</p>"
                + summary
                + form
                + self._receiver_table(people, None, live)
            )
            return self.html("Receiver board", body)
        stamp = as_of.strftime("%Y-%m-%dT%H:%M")
        body = (
            intro
            + f"<p>As of {esc(stamp)}.</p>"
            + summary
            + form
            + f"<p><a href='/receiver-board.csv?as_of={quote(stamp)}'>"
            "Download board CSV</a></p>" + self._receiver_table(people, as_of, live)
        )
        return self.html("Receiver board", body)

    def _receiver_table(
        self, people: list[_Receiver], as_of: datetime | None, live: int
    ) -> str:
        rows = ""
        for person in people:
            counts = (
                f"{person.live} live · {person.as_contact} as named "
                f"contact · {person.for_another} for another contact · "
                f"{person.on_withdrawn} on withdrawn shift · "
                f"{person.after} after as-of · {len(person.workers)} workers · "
                f"{len(person.sites)} sites · {len(person.shifts)} shifts · "
                f"{len(person.methods)} methods"
            )
            share = "undefined" if as_of is None else _receiver_share(person.live, live)
            if person.latest_worker and as_of is not None:
                latest_moment = _receiver_moment(person.latest_at)
                minutes = (
                    int((as_of - latest_moment).total_seconds() // 60)
                    if latest_moment is not None
                    else 0
                )
                latest = (
                    f"{esc(person.latest_worker)} at "
                    f"{esc(person.latest_at)}, {minutes} minutes before"
                )
            elif person.latest_worker:
                latest = f"{esc(person.latest_worker)} at {esc(person.latest_at)}"
            else:
                latest = "no live check-in by then"
            rows += (
                f"<tr><td>{esc(person.name) if person.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Receiver</th><th>Check-ins</th>"
            "<th>Share of live</th><th>Latest live check-in</th></tr>"
            + rows
            + "</table>"
        )

    def receiver_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        as_of, bad = self._receiver_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert as_of is not None
        people = self._receiver_rows(conn, as_of)
        live = sum(p.live for p in people)
        stamp = as_of.strftime("%Y-%m-%dT%H:%M")
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "as_of",
                "receiver",
                "live_checkins",
                "as_named_contact",
                "for_another_contact",
                "on_withdrawn_shift",
                "after_asof",
                "share_of_live",
                "workers",
                "sites",
                "shifts",
                "methods",
                "latest_worker",
                "latest_at",
            ]
        )
        for person in people:
            values: list[object] = [
                stamp,
                person.name if person.name else "not recorded",
                person.live,
                person.as_contact,
                person.for_another,
                person.on_withdrawn,
                person.after,
                _receiver_share(person.live, live),
                len(person.workers),
                len(person.sites),
                len(person.shifts),
                len(person.methods),
                person.latest_worker,
                person.latest_at,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("receiver-board.csv", out.getvalue())
