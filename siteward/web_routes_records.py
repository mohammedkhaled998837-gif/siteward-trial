"""Route table segment: records.

Record pages and their boards: actions, incidents, reports
and forms, ITA files, hazards, hours, training, permits,
equipment and ladders.

Entries keep their original order across the segments in
web_routing.AppRoutingMixin.route; the first matching pattern
wins, exactly as in the single table this was split from.
"""

from collections.abc import Callable
from typing import Any

from .pages.common import Response
from .web_address import (
    _ACTION_PARAMS,
    _ANNUAL_PARAMS,
    _HOURS_PARAMS,
    _INCIDENTS_PARAMS,
    _OWNER_PARAMS,
    _PERMITS_PARAMS,
    _QUARTER_PARAMS,
    _REPORT_PARAMS,
    _TRAINING_PARAMS,
    _YEAR_PARAMS,
    AddressParams,
)
from .web_params_boards_ad import (
    _COMPANY_BOARD_PARAMS,
)
from .web_params_boards_eh import (
    _EMERGENCY_BOARD_PARAMS,
    _EQUIPMENT_BOARD_PARAMS,
    _EQUIPMENT_KIND_BOARD_PARAMS,
    _HAZARD_BOARD_PARAMS,
    _HOURS_BOARD_PARAMS,
)
from .web_params_boards_il import (
    _INSPECTION_BOARD_PARAMS,
    _ISSUED_BOARD_PARAMS,
    _ISSUER_BOARD_PARAMS,
    _LADDER_BOARD_PARAMS,
)
from .web_params_boards_mp import (
    _PERMIT_EVENTS_BOARD_PARAMS,
)
from .web_params_boards_qz import (
    _RETURNER_BOARD_PARAMS,
    _REVIEWER_BOARD_PARAMS,
    _REVISER_BOARD_PARAMS,
    _SIGNER_BOARD_PARAMS,
    _SUBMITTER_BOARD_PARAMS,
)
from .web_routes_board import board_routes


def records_routes(
    app: Any,
) -> list[tuple[str, Callable[..., Response], AddressParams | None]]:
    return [
        (r"^/actions/(\d+)$", app.action_detail, _ACTION_PARAMS),
        (r"^/incidents$", app.incidents, _INCIDENTS_PARAMS),
        (r"^/incidents/new$", app.incident_new, None),
        (r"^/incidents/(\d+)$", app.incident_detail, None),
        (r"^/incidents/(\d+)/edit$", app.incident_edit, None),
        (r"^/incidents/(\d+)/301$", app.incident_301, None),
        (r"^/reports$", app.reports, _REPORT_PARAMS),
        (r"^/reports\.csv$", app.reports_csv, _REPORT_PARAMS),
        (r"^/reports/issue$", app.report_issue, None),
        (r"^/reports/issued/(\d+)$", app.report_issued, None),
        (r"^/reports/issued/(\d+)/withdraw$", app.report_issued_withdraw, None),
        (r"^/reports/quarter$", app.report_quarter, _QUARTER_PARAMS),
        (r"^/reports/quarter/issue$", app.report_quarter_issue, None),
        (r"^/reports/annual$", app.report_annual, _ANNUAL_PARAMS),
        (r"^/reports/annual/issue$", app.report_annual_issue, None),
        (r"^/reports/owner$", app.report_owner, _OWNER_PARAMS),
        (r"^/reports/owner\.csv$", app.report_owner_csv, _OWNER_PARAMS),
        (r"^/reports/owner/issue$", app.report_owner_issue, None),
        (r"^/reports/owner/issued/(\d+)$", app.report_owner_issued, None),
        (r"^/reports/owner/issued/(\d+)\.csv$", app.report_owner_issued_csv, None),
        (
            r"^/reports/owner/issued/(\d+)/withdraw$",
            app.report_owner_withdraw,
            None,
        ),
        (r"^/year$", app.year_page, _YEAR_PARAMS),
        (r"^/forms/300$", app.form_300, None),
        (r"^/forms/300a$", app.form_300a, None),
        (r"^/forms/privacy-list$", app.privacy_list, _YEAR_PARAMS),
        (r"^/ita/300a\.csv$", app.ita_300a, None),
        (r"^/ita/cases\.csv$", app.ita_cases, None),
        (r"^/ita/300a-all\.csv$", app.ita_300a_all, None),
        (r"^/ita/cases-all\.csv$", app.ita_cases_all, None),
        (r"^/ita/check$", app.ita_check, None),
        (r"^/import/batch/(\d+)/reverse$", app.batch_reverse, None),
        (r"^/incidents/(\d+)/(withdraw|restore)$", app.incident_withdraw, None),
        (
            r"^/inspections/(\d+)/(edit|withdraw|restore)$",
            app.inspection_correct,
            None,
        ),
        *board_routes(app, "hazard-board", _HAZARD_BOARD_PARAMS),
        *board_routes(app, "emergency-board", _EMERGENCY_BOARD_PARAMS),
        *board_routes(app, "company-board", _COMPANY_BOARD_PARAMS),
        *board_routes(app, "signer-board", _SIGNER_BOARD_PARAMS),
        (r"^/inspection-board$", app.inspection_board, _INSPECTION_BOARD_PARAMS),
        *board_routes(app, "submitter-board", _SUBMITTER_BOARD_PARAMS),
        *board_routes(app, "returner-board", _RETURNER_BOARD_PARAMS),
        *board_routes(app, "reviewer-board", _REVIEWER_BOARD_PARAMS),
        *board_routes(app, "reviser-board", _REVISER_BOARD_PARAMS),
        (
            r"^/inspection-board\.csv$",
            app.inspection_board_csv,
            _INSPECTION_BOARD_PARAMS,
        ),
        *board_routes(app, "issued-board", _ISSUED_BOARD_PARAMS),
        *board_routes(app, "issuer-board", _ISSUER_BOARD_PARAMS),
        (r"^/hazards$", app.hazards, None),
        (r"^/hazards\.csv$", app.hazards_csv, None),
        (r"^/hazards/import$", app.hazards_import, None),
        (r"^/hazards/(\d+)$", app.hazard_detail, None),
        (r"^/hazards/(\d+)/convert$", app.hazard_convert, None),
        (r"^/hazards/(\d+)/edit$", app.hazard_edit, None),
        (r"^/hazards/(\d+)/(withdraw|restore)$", app.hazard_withdraw, None),
        (
            r"^/observations/(\d+)/(edit|withdraw|restore|reopen)$",
            app.observation_correct,
            None,
        ),
        (r"^/photos/(\d+)/delete$", app.photo_delete, None),
        (r"^/actions/(\d+)/(edit|withdraw|restore)$", app.action_correct, None),
        # (.+) not ([^/]+): an employee_id may contain a slash;
        # the workers screen links it URL-quoted (%2F), which the
        # WSGI server unquotes back to a slash in PATH_INFO.
        (r"^/workers/(.+)/delete$", app.worker_delete, None),
        (r"^/workers/(.+)$", app.worker_edit, None),
        (r"^/hours$", app.hours_page, _HOURS_PARAMS),
        *board_routes(app, "hours-board", _HOURS_BOARD_PARAMS),
        (r"^/hours/(\d+)/(edit|delete)$", app.hours_correct, None),
        (r"^/sites/(\d+)/delete$", app.site_delete, None),
        (r"^/training$", app.training, _TRAINING_PARAMS),
        (r"^/training/import$", app.training_import, None),
        (r"^/training/(\d+)/withdraw$", app.training_withdraw, None),
        (r"^/training/(\d+)/correct-trainer$", app.training_correct_trainer, None),
        (r"^/permits$", app.permits, _PERMITS_PARAMS),
        *board_routes(app, "permit-board", _PERMITS_PARAMS),
        *board_routes(app, "permit-events-board", _PERMIT_EVENTS_BOARD_PARAMS),
        (r"^/permits/import$", app.permits_import, None),
        (r"^/permits/(\d+)/close$", app.permit_close, None),
        (r"^/permits/(\d+)/cancel$", app.permit_cancel, None),
        (r"^/permits/(\d+)/extend$", app.permit_extend, None),
        (r"^/permits/(\d+)/correct-issuer$", app.permit_correct_issuer, None),
        (r"^/permits/(\d+)/correct-location$", app.permit_correct_location, None),
        (r"^/permits/(\d+)/correct-start$", app.permit_correct_start, None),
        (r"^/equipment$", app.equipment, None),
        (r"^/equipment-board$", app.equipment_board, _EQUIPMENT_BOARD_PARAMS),
        *board_routes(app, "equipment-kind-board", _EQUIPMENT_KIND_BOARD_PARAMS),
        (
            r"^/equipment-board\.csv$",
            app.equipment_board_csv,
            _EQUIPMENT_BOARD_PARAMS,
        ),
        (r"^/equipment/import$", app.equipment_import, None),
        (r"^/equipment\.csv$", app.equipment_csv, None),
        (r"^/equipment/(\d+)/inspect$", app.equipment_inspect, None),
        (r"^/equipment/(\d+)/assign$", app.equipment_assign, None),
        (r"^/equipment/(\d+)/return$", app.equipment_return, None),
        (
            r"^/equipment/(\d+)/correct-assignment$",
            app.equipment_correct_assignment,
            None,
        ),
        (
            r"^/equipment/(\d+)/correct-return$",
            app.equipment_correct_return,
            None,
        ),
        (r"^/equipment/(\d+)/correct$", app.equipment_correct, None),
        (r"^/equipment/(\d+)/retire$", app.equipment_retire, None),
        (r"^/equipment/(\d+)/restore$", app.equipment_restore, None),
        (
            r"^/equipment/inspection/(\d+)/correct-inspector$",
            app.equipment_inspection_correct_inspector,
            None,
        ),
        (
            r"^/equipment/inspection/(\d+)/void$",
            app.equipment_inspection_void,
            None,
        ),
        (
            r"^/equipment/inspection/(\d+)/restore$",
            app.equipment_inspection_restore,
            None,
        ),
        *board_routes(app, "ladder-board", _LADDER_BOARD_PARAMS),
        (r"^/ladders$", app.ladders, None),
        (r"^/ladders\.csv$", app.ladders_csv, None),
        (r"^/ladders/(\d+)/inspect$", app.ladder_inspect, None),
        (
            r"^/ladders/inspection/(\d+)/void$",
            app.ladder_inspection_void,
            None,
        ),
        (
            r"^/ladders/inspection/(\d+)/restore$",
            app.ladder_inspection_restore,
            None,
        ),
        (
            r"^/ladders/inspection/(\d+)/correct-inspector$",
            app.ladder_inspection_correct_inspector,
            None,
        ),
    ]
