"""Route table segment: core.

Core pages and the first boards: today, settings, sites,
role boards, import, workers, companies, plan, inspections
and action boards.

Entries keep their original order across the segments in
web_routing.AppRoutingMixin.route; the first matching pattern
wins, exactly as in the single table this was split from.
"""

from collections.abc import Callable
from typing import Any

from .pages.common import Response
from .web_address import (
    _ACTIONS_PARAMS,
    _COMPANIES_PARAMS,
    _IMPORT_PARAMS,
    _INSPECTIONS_PARAMS,
    _PLAN_PARAMS,
    _SETTINGS_PARAMS,
    _SITES_PARAMS,
    _TODAY_PARAMS,
    _WORKERS_PARAMS,
    AddressParams,
)
from .web_params_boards_ad import (
    _ACTION_BOARD_PARAMS,
    _ACTION_HISTORY_BOARD_PARAMS,
    _AGENT_BOARD_PARAMS,
    _AIR_TESTER_BOARD_PARAMS,
    _ASSEMBLY_POINT_BOARD_PARAMS,
    _ATTENDANCE_BOARD_PARAMS,
    _ATTENDEE_BOARD_PARAMS,
    _COMPLETER_BOARD_PARAMS,
    _CONDUCTOR_BOARD_PARAMS,
    _CONTACT_BOARD_PARAMS,
    _COUNTER_BOARD_PARAMS,
    _CUSTODY_BOARD_PARAMS,
    _DECISION_BOARD_PARAMS,
    _DEPARTURE_RECORDER_BOARD_PARAMS,
)
from .web_params_boards_eh import (
    _EVIDENCE_BOARD_PARAMS,
    _HOST_BOARD_PARAMS,
)
from .web_params_boards_il import (
    _IMPORT_BOARD_PARAMS,
    _INDUCTION_CONFIRMER_BOARD_PARAMS,
    _INSPECTOR_BOARD_PARAMS,
    _ITA_BOARD_PARAMS,
    _LOCATION_BOARD_PARAMS,
)
from .web_params_boards_mp import (
    _MANAGER_BOARD_PARAMS,
    _MUSTER_POINT_BOARD_PARAMS,
    _OBSERVER_BOARD_PARAMS,
    _OWNER_BOARD_PARAMS,
    _PENDING_BOARD_PARAMS,
    _PLAN_BOARD_PARAMS,
    _PRESENTER_BOARD_PARAMS,
)
from .web_params_boards_qz import (
    _READINGS_BOARD_PARAMS,
    _REPORTER_BOARD_PARAMS,
    _SAMPLER_BOARD_PARAMS,
    _SEVERITY_BOARD_PARAMS,
    _SITE_BOARD_PARAMS,
    _TOPIC_BOARD_PARAMS,
    _VERIFIER_BOARD_PARAMS,
    _WORKER_BOARD_PARAMS,
)
from .web_routes_board import board_routes


def core_routes(
    app: Any,
) -> list[tuple[str, Callable[..., Response], AddressParams | None]]:
    return [
        (r"^/$", app.dashboard, _TODAY_PARAMS),
        (r"^/settings$", app.settings, _SETTINGS_PARAMS),
        (r"^/sites$", app.sites, _SITES_PARAMS),
        (r"^/site-board$", app.site_board, _SITE_BOARD_PARAMS),
        (r"^/custody-board$", app.custody_board, _CUSTODY_BOARD_PARAMS),
        *board_routes(app, "severity-board", _SEVERITY_BOARD_PARAMS),
        *board_routes(app, "location-board", _LOCATION_BOARD_PARAMS),
        *board_routes(app, "observer-board", _OBSERVER_BOARD_PARAMS),
        (
            r"^/custody-board\.csv$",
            app.custody_board_csv,
            _CUSTODY_BOARD_PARAMS,
        ),
        *board_routes(app, "presenter-board", _PRESENTER_BOARD_PARAMS),
        *board_routes(app, "topic-board", _TOPIC_BOARD_PARAMS),
        *board_routes(app, "assembly-point-board", _ASSEMBLY_POINT_BOARD_PARAMS),
        *board_routes(app, "attendee-board", _ATTENDEE_BOARD_PARAMS),
        *board_routes(app, "reporter-board", _REPORTER_BOARD_PARAMS),
        *board_routes(app, "host-board", _HOST_BOARD_PARAMS),
        *board_routes(
            app, "departure-recorder-board", _DEPARTURE_RECORDER_BOARD_PARAMS
        ),
        *board_routes(
            app, "induction-confirmer-board", _INDUCTION_CONFIRMER_BOARD_PARAMS
        ),
        *board_routes(app, "muster-point-board", _MUSTER_POINT_BOARD_PARAMS),
        *board_routes(app, "counter-board", _COUNTER_BOARD_PARAMS),
        *board_routes(app, "sampler-board", _SAMPLER_BOARD_PARAMS),
        *board_routes(app, "agent-board", _AGENT_BOARD_PARAMS),
        *board_routes(app, "attendance-board", _ATTENDANCE_BOARD_PARAMS),
        *board_routes(app, "contact-board", _CONTACT_BOARD_PARAMS),
        *board_routes(app, "conductor-board", _CONDUCTOR_BOARD_PARAMS),
        *board_routes(app, "inspector-board", _INSPECTOR_BOARD_PARAMS),
        *board_routes(app, "evidence-board", _EVIDENCE_BOARD_PARAMS),
        (
            r"^/site-board\.csv$",
            app.site_board_csv,
            _SITE_BOARD_PARAMS,
        ),
        *board_routes(app, "decision-board", _DECISION_BOARD_PARAMS),
        *board_routes(app, "manager-board", _MANAGER_BOARD_PARAMS),
        *board_routes(app, "ita-board", _ITA_BOARD_PARAMS),
        (r"^/sites/(\d+)$", app.site_edit, None),
        (r"^/sites/(\d+)/(close|reopen)$", app.site_lifecycle, None),
        (r"^/import$", app.import_page, _IMPORT_PARAMS),
        *board_routes(app, "import-board", _IMPORT_BOARD_PARAMS),
        (r"^/import/(roster|hours)$", app.import_upload, None),
        (r"^/import/confirm/(\d+)$", app.import_confirm, None),
        *board_routes(app, "pending-board", _PENDING_BOARD_PARAMS),
        *board_routes(app, "readings-board", _READINGS_BOARD_PARAMS),
        *board_routes(app, "air-tester-board", _AIR_TESTER_BOARD_PARAMS),
        (r"^/workers$", app.workers, _WORKERS_PARAMS),
        *board_routes(app, "worker-board", _WORKER_BOARD_PARAMS),
        (r"^/companies$", app.companies, _COMPANIES_PARAMS),
        (r"^/subcontractors$", app.subcontractors_redirect, None),
        (
            r"^/companies/(\d+)/(edit|end|reopen|assign)$",
            app.company_correct,
            None,
        ),
        (r"^/plan$", app.plan_page, _PLAN_PARAMS),
        *board_routes(app, "plan-board", _PLAN_BOARD_PARAMS),
        *board_routes(app, "completer-board", _COMPLETER_BOARD_PARAMS),
        (r"^/plan/items$", app.plan_item_new, None),
        (r"^/plan/generate$", app.plan_generate, None),
        (r"^/plan/items/(\d+)/event$", app.plan_event, None),
        (
            r"^/plan/occurrences/(\d+)/(complete|missed|cancel|restore|move)$",
            app.plan_occurrence,
            None,
        ),
        (r"^/inspections$", app.inspections, _INSPECTIONS_PARAMS),
        (r"^/inspections/(\d+)$", app.inspection_detail, None),
        (
            (
                r"^/inspections/(\d+)/(submit|return|recall-return|"
                r"resubmit|withdraw-rework|spawned-actions|"
                r"correct-submitter)$"
            ),
            app.inspection_review,
            None,
        ),
        (r"^/observations/(\d+)/close$", app.observation_close, None),
        (r"^/photos/(\d+)$", app.photo, None),
        (r"^/actions$", app.actions, _ACTIONS_PARAMS),
        *board_routes(app, "action-board", _ACTION_BOARD_PARAMS),
        *board_routes(app, "owner-board", _OWNER_BOARD_PARAMS),
        *board_routes(app, "verifier-board", _VERIFIER_BOARD_PARAMS),
        *board_routes(app, "action-history-board", _ACTION_HISTORY_BOARD_PARAMS),
        (r"^/actions/new$", app.action_new, None),
    ]
