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


def core_routes(
    app: Any,
) -> list[tuple[str, Callable[..., Response], AddressParams | None]]:
    return [
        (r"^/$", app.dashboard, _TODAY_PARAMS),
        (r"^/settings$", app.settings, _SETTINGS_PARAMS),
        (r"^/sites$", app.sites, _SITES_PARAMS),
        (r"^/site-board$", app.site_board, _SITE_BOARD_PARAMS),
        (r"^/custody-board$", app.custody_board, _CUSTODY_BOARD_PARAMS),
        (r"^/severity-board$", app.severity_board, _SEVERITY_BOARD_PARAMS),
        (
            r"^/severity-board\.csv$",
            app.severity_board_csv,
            _SEVERITY_BOARD_PARAMS,
        ),
        (r"^/location-board$", app.location_board, _LOCATION_BOARD_PARAMS),
        (
            r"^/location-board\.csv$",
            app.location_board_csv,
            _LOCATION_BOARD_PARAMS,
        ),
        (r"^/observer-board$", app.observer_board, _OBSERVER_BOARD_PARAMS),
        (
            r"^/observer-board\.csv$",
            app.observer_board_csv,
            _OBSERVER_BOARD_PARAMS,
        ),
        (
            r"^/custody-board\.csv$",
            app.custody_board_csv,
            _CUSTODY_BOARD_PARAMS,
        ),
        (r"^/presenter-board$", app.presenter_board, _PRESENTER_BOARD_PARAMS),
        (
            r"^/presenter-board\.csv$",
            app.presenter_board_csv,
            _PRESENTER_BOARD_PARAMS,
        ),
        (r"^/topic-board$", app.topic_board, _TOPIC_BOARD_PARAMS),
        (
            r"^/topic-board\.csv$",
            app.topic_board_csv,
            _TOPIC_BOARD_PARAMS,
        ),
        (
            r"^/assembly-point-board$",
            app.assembly_point_board,
            _ASSEMBLY_POINT_BOARD_PARAMS,
        ),
        (
            r"^/assembly-point-board\.csv$",
            app.assembly_point_board_csv,
            _ASSEMBLY_POINT_BOARD_PARAMS,
        ),
        (r"^/attendee-board$", app.attendee_board, _ATTENDEE_BOARD_PARAMS),
        (
            r"^/attendee-board\.csv$",
            app.attendee_board_csv,
            _ATTENDEE_BOARD_PARAMS,
        ),
        (r"^/reporter-board$", app.reporter_board, _REPORTER_BOARD_PARAMS),
        (
            r"^/reporter-board\.csv$",
            app.reporter_board_csv,
            _REPORTER_BOARD_PARAMS,
        ),
        (r"^/host-board$", app.host_board, _HOST_BOARD_PARAMS),
        (
            r"^/host-board\.csv$",
            app.host_board_csv,
            _HOST_BOARD_PARAMS,
        ),
        (
            r"^/departure-recorder-board$",
            app.departure_recorder_board,
            _DEPARTURE_RECORDER_BOARD_PARAMS,
        ),
        (
            r"^/departure-recorder-board\.csv$",
            app.departure_recorder_board_csv,
            _DEPARTURE_RECORDER_BOARD_PARAMS,
        ),
        (
            r"^/induction-confirmer-board$",
            app.induction_confirmer_board,
            _INDUCTION_CONFIRMER_BOARD_PARAMS,
        ),
        (
            r"^/induction-confirmer-board\.csv$",
            app.induction_confirmer_board_csv,
            _INDUCTION_CONFIRMER_BOARD_PARAMS,
        ),
        (
            r"^/muster-point-board$",
            app.muster_point_board,
            _MUSTER_POINT_BOARD_PARAMS,
        ),
        (
            r"^/muster-point-board\.csv$",
            app.muster_point_board_csv,
            _MUSTER_POINT_BOARD_PARAMS,
        ),
        (r"^/counter-board$", app.counter_board, _COUNTER_BOARD_PARAMS),
        (
            r"^/counter-board\.csv$",
            app.counter_board_csv,
            _COUNTER_BOARD_PARAMS,
        ),
        (
            r"^/sampler-board$",
            app.sampler_board,
            _SAMPLER_BOARD_PARAMS,
        ),
        (
            r"^/sampler-board\.csv$",
            app.sampler_board_csv,
            _SAMPLER_BOARD_PARAMS,
        ),
        (r"^/agent-board$", app.agent_board, _AGENT_BOARD_PARAMS),
        (
            r"^/agent-board\.csv$",
            app.agent_board_csv,
            _AGENT_BOARD_PARAMS,
        ),
        (r"^/attendance-board$", app.attendance_board, _ATTENDANCE_BOARD_PARAMS),
        (
            r"^/attendance-board\.csv$",
            app.attendance_board_csv,
            _ATTENDANCE_BOARD_PARAMS,
        ),
        (r"^/contact-board$", app.contact_board, _CONTACT_BOARD_PARAMS),
        (
            r"^/contact-board\.csv$",
            app.contact_board_csv,
            _CONTACT_BOARD_PARAMS,
        ),
        (r"^/conductor-board$", app.conductor_board, _CONDUCTOR_BOARD_PARAMS),
        (
            r"^/conductor-board\.csv$",
            app.conductor_board_csv,
            _CONDUCTOR_BOARD_PARAMS,
        ),
        (r"^/inspector-board$", app.inspector_board, _INSPECTOR_BOARD_PARAMS),
        (
            r"^/inspector-board\.csv$",
            app.inspector_board_csv,
            _INSPECTOR_BOARD_PARAMS,
        ),
        (r"^/evidence-board$", app.evidence_board, _EVIDENCE_BOARD_PARAMS),
        (
            r"^/evidence-board\.csv$",
            app.evidence_board_csv,
            _EVIDENCE_BOARD_PARAMS,
        ),
        (
            r"^/site-board\.csv$",
            app.site_board_csv,
            _SITE_BOARD_PARAMS,
        ),
        (r"^/decision-board$", app.decision_board, _DECISION_BOARD_PARAMS),
        (
            r"^/decision-board\.csv$",
            app.decision_board_csv,
            _DECISION_BOARD_PARAMS,
        ),
        (r"^/manager-board$", app.manager_board, _MANAGER_BOARD_PARAMS),
        (
            r"^/manager-board\.csv$",
            app.manager_board_csv,
            _MANAGER_BOARD_PARAMS,
        ),
        (r"^/ita-board$", app.ita_board, _ITA_BOARD_PARAMS),
        (
            r"^/ita-board\.csv$",
            app.ita_board_csv,
            _ITA_BOARD_PARAMS,
        ),
        (r"^/sites/(\d+)$", app.site_edit, None),
        (r"^/sites/(\d+)/(close|reopen)$", app.site_lifecycle, None),
        (r"^/import$", app.import_page, _IMPORT_PARAMS),
        (r"^/import-board$", app.import_board, _IMPORT_BOARD_PARAMS),
        (
            r"^/import-board\.csv$",
            app.import_board_csv,
            _IMPORT_BOARD_PARAMS,
        ),
        (r"^/import/(roster|hours)$", app.import_upload, None),
        (r"^/import/confirm/(\d+)$", app.import_confirm, None),
        (r"^/pending-board$", app.pending_board, _PENDING_BOARD_PARAMS),
        (
            r"^/pending-board\.csv$",
            app.pending_board_csv,
            _PENDING_BOARD_PARAMS,
        ),
        (r"^/readings-board$", app.readings_board, _READINGS_BOARD_PARAMS),
        (
            r"^/readings-board\.csv$",
            app.readings_board_csv,
            _READINGS_BOARD_PARAMS,
        ),
        (r"^/air-tester-board$", app.air_tester_board, _AIR_TESTER_BOARD_PARAMS),
        (
            r"^/air-tester-board\.csv$",
            app.air_tester_board_csv,
            _AIR_TESTER_BOARD_PARAMS,
        ),
        (r"^/workers$", app.workers, _WORKERS_PARAMS),
        (r"^/worker-board$", app.worker_board, _WORKER_BOARD_PARAMS),
        (
            r"^/worker-board\.csv$",
            app.worker_board_csv,
            _WORKER_BOARD_PARAMS,
        ),
        (r"^/companies$", app.companies, _COMPANIES_PARAMS),
        (r"^/subcontractors$", app.subcontractors_redirect, None),
        (
            r"^/companies/(\d+)/(edit|end|reopen|assign)$",
            app.company_correct,
            None,
        ),
        (r"^/plan$", app.plan_page, _PLAN_PARAMS),
        (r"^/plan-board$", app.plan_board, _PLAN_BOARD_PARAMS),
        (
            r"^/plan-board\.csv$",
            app.plan_board_csv,
            _PLAN_BOARD_PARAMS,
        ),
        (r"^/completer-board$", app.completer_board, _COMPLETER_BOARD_PARAMS),
        (
            r"^/completer-board\.csv$",
            app.completer_board_csv,
            _COMPLETER_BOARD_PARAMS,
        ),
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
        (r"^/action-board$", app.action_board, _ACTION_BOARD_PARAMS),
        (
            r"^/action-board\.csv$",
            app.action_board_csv,
            _ACTION_BOARD_PARAMS,
        ),
        (r"^/owner-board$", app.owner_board, _OWNER_BOARD_PARAMS),
        (
            r"^/owner-board\.csv$",
            app.owner_board_csv,
            _OWNER_BOARD_PARAMS,
        ),
        (r"^/verifier-board$", app.verifier_board, _VERIFIER_BOARD_PARAMS),
        (
            r"^/verifier-board\.csv$",
            app.verifier_board_csv,
            _VERIFIER_BOARD_PARAMS,
        ),
        (
            r"^/action-history-board$",
            app.action_history_board,
            _ACTION_HISTORY_BOARD_PARAMS,
        ),
        (
            r"^/action-history-board\.csv$",
            app.action_history_board_csv,
            _ACTION_HISTORY_BOARD_PARAMS,
        ),
        (r"^/actions/new$", app.action_new, None),
    ]
