"""Contact board: emergency contacts per role at a date.

A view over the emergency contacts register, not a second
register. 29 CFR 1926.35(b)(6) requires the emergency action
plan to state the names or regular job titles of persons or
departments who can be contacted (README, Emergency contacts &
assembly point); it prescribes no role list, coverage quota or
review interval, so none is assumed and each role is read as
recorded, a blank one shown as not recorded. The board is read
at an as-of date the manager enters and nothing is preselected.
Per role it shows live contacts on live cards verified by then,
withdrawn contacts, contacts on withdrawn cards and contacts on
cards verified after the date counted apart, the live share of
contacts on live cards verified by then in Decimal (undefined
when there are none), the sites covered, and the latest live
contact with the card's verified date and days before the date;
a role with no live contact by then is named. Adding,
correcting, withdrawing, or restoring a card or contact on the
emergency screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Role:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.withdrawn = 0
        self.on_withdrawn_cards = 0
        self.after = 0
        self.sites: set[str] = set()
        self.latest_date = ""
        self.latest_person = ""
        self.latest_site = ""

    @property
    def share(self) -> str:
        return _share(self.live, self.live + self.withdrawn)


class ContactBoardMixin(BoardCommonMixin):
    def _contact_board_rows(self, conn: Connection, asof: date | None) -> list[_Role]:
        roles: dict[str, _Role] = {}
        for row in conn.execute(
            "SELECT ct.*, c.verified_date AS verified_date, "
            "c.withdrawn AS card_withdrawn, s.name AS site_name "
            "FROM emergency_contacts ct "
            "JOIN emergency_cards c ON c.id=ct.card_id "
            "JOIN sites s ON s.id=c.site_id "
            "ORDER BY c.verified_date, ct.id"
        ):
            name = str(row["role"])
            # One role respelled with different case or spacing is
            # the same row; the first recorded spelling stays its name.
            key = identity_key(name)
            role = roles.get(key)
            if role is None:
                role = _Role(name)
                roles[key] = role
            if asof is not None and str(row["verified_date"]) > asof.isoformat():
                role.after += 1
                continue
            if row["card_withdrawn"]:
                role.on_withdrawn_cards += 1
                continue
            if row["withdrawn"]:
                role.withdrawn += 1
                continue
            role.live += 1
            role.sites.add(identity_key(str(row["site_name"])))
            role.latest_date = str(row["verified_date"])
            role.latest_person = str(row["person_name"])
            role.latest_site = str(row["site_name"])
        return list(roles.values())

    def _contact_board_inputs(
        self, q: Fields, *, csv_export: bool
    ) -> tuple[date | None, Response | None]:
        return self._entered_board_asof(
            q,
            csv_export=csv_export,
            title="Contact board",
            href="/contact-board",
        )

    def contact_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._contact_board_inputs(q, csv_export=False)
        if bad is not None:
            return bad
        roles = self._contact_board_rows(conn, asof)
        live = sum(r.live for r in roles)
        withdrawn = sum(r.withdrawn for r in roles)
        on_withdrawn = sum(r.on_withdrawn_cards for r in roles)
        after = sum(r.after for r in roles)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Contact board</h1>"
            "<p>Emergency contacts per role or title as recorded, "
            "from the <a href='/emergency-card'>emergency contacts "
            "register</a>: live contacts on live cards verified by "
            "the date you enter, sites covered, and the latest live "
            "contact. No role list or coverage quota is built in; "
            "the as-of date is yours to enter. Add, correct, "
            "withdraw, or restore a card or contact on the "
            "emergency screens and the board moves.</p>"
        )
        share = "undefined" if asof is None else _share(live, live + withdrawn)
        summary = (
            f"<div class='card'><b>roles: {len(roles)}</b>"
            f" · live contacts: {live}"
            f" · withdrawn contacts: {withdrawn}"
            f" · on withdrawn cards: {on_withdrawn}"
            f" · after as-of: {after}"
            f" · live share: {share}</div>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read who could "
                "be contacted by then; no date is assumed.</p>"
                + summary
                + form
                + self._contact_board_table(roles, None)
            )
            return self.html("Contact board", body)
        body = (
            intro
            + f"<p>As of {asof.isoformat()}.</p>"
            + summary
            + form
            + f"<p><a href='/contact-board.csv?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._contact_board_table(roles, asof)
        )
        return self.html("Contact board", body)

    def _contact_board_table(self, roles: list[_Role], asof: date | None) -> str:
        rows = ""
        for role in roles:
            counts = (
                f"{role.live} live · {role.withdrawn} withdrawn · "
                f"{role.on_withdrawn_cards} on withdrawn cards · "
                f"{role.after} after as-of · {len(role.sites)} sites"
            )
            share = "undefined" if asof is None else role.share
            if role.latest_date and asof is not None:
                days = (asof - date.fromisoformat(role.latest_date)).days
                latest = (
                    f"{esc(role.latest_person)} at {esc(role.latest_site)}, "
                    f"card verified {esc(role.latest_date)}, {days} days before"
                )
            elif role.live:
                latest = (
                    f"{esc(role.latest_person)} at {esc(role.latest_site)}, "
                    f"card verified {esc(role.latest_date)}"
                )
            else:
                latest = "no live contact by then"
            rows += (
                f"<tr><td>{esc(role.name) if role.name else 'not recorded'}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Role</th><th>Contacts</th>"
            "<th>Live share</th><th>Latest live contact</th></tr>" + rows + "</table>"
        )

    def contact_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._contact_board_inputs(q, csv_export=True)
        if bad is not None:
            return bad
        assert asof is not None
        roles = self._contact_board_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "role",
                "live_contacts",
                "withdrawn_contacts",
                "on_withdrawn_cards",
                "after_asof",
                "live_share",
                "sites",
                "latest_live_person",
                "latest_live_site",
                "latest_card_verified_date",
            ]
        )
        for role in roles:
            values: list[object] = [
                asof.isoformat(),
                role.name if role.name else "not recorded",
                role.live,
                role.withdrawn,
                role.on_withdrawn_cards,
                role.after,
                role.share,
                len(role.sites),
                role.latest_person,
                role.latest_site,
                role.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("contact-board.csv", out.getvalue())
