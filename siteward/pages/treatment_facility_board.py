"""Treatment facility board: incident cases per facility.

A view over the incidents register, not a second register.
The treatment facility is a Form 301 field as recorded
(README, recording), and in-patient hospitalization is a
severe event reported separately under 29 CFR 1904.39, so
the board reads the facility, treated-in-ER and inpatient
flags exactly as entered and assumes no facility quota or
ER-share target. It is read at a date the manager enters;
nothing is assumed or preselected. Per facility as recorded
it counts live cases by then treated in ER, inpatient,
both ER and inpatient, and neither (ER and inpatient overlap:
a both case is counted in both lines, so ER + inpatient
- both + neither = live), the ER
share in Decimal and undefined when there is no live case,
sites and case types touched, and the latest live case named
by case number only (no employee name is shown). An empty
facility reads not recorded and is never merged into a
facility. Withdrawn cases and cases dated after the entered
date are counted apart in that precedence and enter no live
count; a facility with no live case by then is named.
Recording, editing, withdrawing, or restoring a case on the
case screens moves the board.
"""

import csv
import io
from datetime import date
from urllib.parse import quote

from ..importing_common import identity_key
from .boards_common import BoardCommonMixin
from .boards_common import share as _facility_share
from .common import Connection, Fields, Files, Response, esc
from .drills_actions import csv_cell


class _Facility:
    def __init__(self, name: str) -> None:
        self.name = name
        self.live = 0
        self.er = 0
        self.inpatient = 0
        self.neither = 0
        self.both = 0
        self.withdrawn = 0
        self.after = 0
        self.sites: set[int] = set()
        self.case_types: set[str] = set()
        self.latest_case = ""
        self.latest_date = ""

    @property
    def share(self) -> str:
        return _facility_share(self.er, self.live)


class TreatmentFacilityBoardMixin(BoardCommonMixin):
    def _facility_rows(self, conn: Connection, asof: date | None) -> list[_Facility]:
        facilities: dict[str, _Facility] = {}
        for row in conn.execute("SELECT * FROM incidents ORDER BY incident_date, id"):
            name = str(row["treatment_facility"] or "")
            key = identity_key(name)
            facility = facilities.get(key)
            if facility is None:
                facility = _Facility(name)
                facilities[key] = facility
            if asof is not None and row["incident_date"] > asof.isoformat():
                facility.after += 1
                continue
            if row["withdrawn"]:
                facility.withdrawn += 1
                continue
            facility.live += 1
            if row["treated_in_er"]:
                facility.er += 1
            if row["inpatient"]:
                facility.inpatient += 1
            if row["treated_in_er"] and row["inpatient"]:
                facility.both += 1
            if not row["treated_in_er"] and not row["inpatient"]:
                facility.neither += 1
            facility.sites.add(int(row["site_id"]))
            facility.case_types.add(identity_key(str(row["case_type"] or "")))
            facility.latest_case = str(row["case_number"] or "")
            facility.latest_date = str(row["incident_date"])
        return list(facilities.values())

    def treatment_facility_board(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._entered_board_asof(
            q,
            csv_export=False,
            title="Treatment facility board",
            href="/treatment-facility-board",
        )
        if bad is not None:
            return bad
        facilities = self._facility_rows(conn, asof)
        live = sum(x.live for x in facilities)
        er = sum(x.er for x in facilities)
        withdrawn = sum(x.withdrawn for x in facilities)
        form = (
            "<form method='get' class='card'><h2>Read the board at</h2>"
            "<label>As of (YYYY-MM-DD)</label>"
            f"<input name='asof' value='{esc(q.get('asof', ''))}'>"
            "<button>Read board</button></form>"
        )
        intro = (
            "<h1>Treatment facility board</h1>"
            "<p>Incident cases per treatment facility as recorded, "
            "from the <a href='/incidents'>incidents register</a>: "
            "live cases by the date you enter, treated in "
            "ER, inpatient, both ER and inpatient (counted in "
            "both lines, do not add), and neither, sites and "
            "case types "
            "touched, and the latest live case by case number "
            "only. The facility is a Form 301 field and "
            "in-patient hospitalization is reported separately "
            "under 1904.39; no facility quota or ER-share "
            "target is built in, and the as-of date is yours to "
            "enter. Record, edit, withdraw, or restore a case "
            "on the case screens and the board moves.</p>"
        )
        if asof is None:
            body = (
                intro + "<p>Enter the as-of date to read the cases "
                "then; no date is assumed.</p>"
                f"<div class='card'><b>facilities: {len(facilities)}</b>"
                f" · live cases: {live}"
                " · ER share: undefined"
                f" · withdrawn: {withdrawn}</div>"
                + form
                + self._facility_table(facilities, None)
            )
            return self.html("Treatment facility board", body)
        after = sum(x.after for x in facilities)
        body = (
            intro + f"<p>As of {asof.isoformat()}.</p>"
            f"<div class='card'><b>facilities: {len(facilities)}</b>"
            f" · live cases: {live}"
            f" · treated in ER: {er}"
            f" · inpatient: {sum(x.inpatient for x in facilities)}"
            f" · both ER and inpatient: "
            f"{sum(x.both for x in facilities)}"
            " (overlap, counted in both lines above, do not add)"
            f" · neither: {sum(x.neither for x in facilities)}"
            f" · withdrawn: {withdrawn}"
            f" · after as-of: {after}"
            f" · ER share: {_facility_share(er, live)}</div>"
            + form
            + f"<p><a href='/treatment-facility-board.csv"
            f"?asof={quote(asof.isoformat())}'>"
            "Download board CSV</a></p>" + self._facility_table(facilities, asof)
        )
        return self.html("Treatment facility board", body)

    def _facility_table(self, facilities: list[_Facility], asof: date | None) -> str:
        rows = ""
        for facility in facilities:
            counts = (
                f"{facility.live} live cases · "
                f"{facility.er} treated in ER · "
                f"{facility.inpatient} inpatient · "
                f"{facility.both} both ER and inpatient "
                "(overlap, do not add) · "
                f"{facility.neither} neither · "
                f"{facility.withdrawn} withdrawn · "
                f"{facility.after} after as-of · "
                f"{len(facility.sites)} sites · "
                f"{len(facility.case_types)} case types"
            )
            share = "undefined" if asof is None else facility.share
            if facility.latest_case and asof is not None:
                days = (asof - date.fromisoformat(facility.latest_date)).days
                latest = (
                    f"{esc(facility.latest_case)} "
                    f"{esc(facility.latest_date)}, {days} days before"
                )
            elif facility.latest_case:
                latest = f"{esc(facility.latest_case)} {esc(facility.latest_date)}"
            else:
                latest = "no live case by then"
            name = esc(facility.name) if facility.name else "not recorded"
            rows += (
                f"<tr><td>{name}</td>"
                f"<td>{counts}</td>"
                f"<td>{share}</td>"
                f"<td>{latest}</td></tr>"
            )
        return (
            "<table><tr><th>Treatment facility</th><th>Cases</th>"
            "<th>ER share</th><th>Latest live case</th></tr>" + rows + "</table>"
        )

    def treatment_facility_board_csv(
        self, conn: Connection, method: str, q: Fields, f: Fields, files: Files
    ) -> Response:
        asof, bad = self._entered_board_asof(
            q,
            csv_export=True,
            title="Treatment facility board",
            href="/treatment-facility-board",
        )
        if bad is not None:
            return bad
        assert asof is not None
        facilities = self._facility_rows(conn, asof)
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "asof",
                "treatment_facility",
                "live_cases",
                "treated_in_er",
                "inpatient",
                "both_er_and_inpatient",
                "neither",
                "withdrawn",
                "after_asof",
                "er_share",
                "sites",
                "case_types",
                "latest_case",
                "latest_incident_date",
            ]
        )
        for facility in facilities:
            values: list[object] = [
                asof.isoformat(),
                facility.name if facility.name else "not recorded",
                facility.live,
                facility.er,
                facility.inpatient,
                facility.both,
                facility.neither,
                facility.withdrawn,
                facility.after,
                facility.share,
                len(facility.sites),
                len(facility.case_types),
                facility.latest_case,
                facility.latest_date,
            ]
            writer.writerow([csv_cell(v) for v in values])
        return self.download("treatment-facility-board.csv", out.getvalue())
