"""Page-mixin registry: boards.

Record and role boards: actions, inspections, issued
reports, evidence, severity and location, operators,
presenters, attendance, contacts, inspectors, training.

The order of the mixins is the method-resolution order
SitewardApp has always had: where two mixins define the same
helper, the earlier one wins. Do not reorder.
"""

from .pages.action_board import ActionBoardMixin
from .pages.action_history_board import ActionHistoryBoardMixin
from .pages.air_tester_board import AirTesterBoardMixin
from .pages.assembly_point_board import AssemblyPointBoardMixin
from .pages.attendance_board import AttendanceBoardMixin
from .pages.attendee_board import AttendeeBoardMixin
from .pages.case_board import CaseBoardMixin
from .pages.chair_board import ChairBoardMixin
from .pages.conductor_board import ConductorBoardMixin
from .pages.contact_board import ContactBoardMixin
from .pages.crane_board import CraneBoardMixin
from .pages.custody_board import CustodyBoardMixin
from .pages.departure_recorder_board import DepartureRecorderBoardMixin
from .pages.emergency_board import EmergencyBoardMixin
from .pages.evidence_board import EvidenceBoardMixin
from .pages.gfci import GfciMixin
from .pages.gfci_board import GfciBoardMixin
from .pages.host_board import HostBoardMixin
from .pages.induction_confirmer_board import InductionConfirmerBoardMixin
from .pages.inspection_board import InspectionBoardMixin
from .pages.inspector_board import InspectorBoardMixin
from .pages.issued_board import IssuedBoardMixin
from .pages.issuer_board import IssuerBoardMixin
from .pages.lift_director_board import LiftDirectorBoardMixin
from .pages.location_board import LocationBoardMixin
from .pages.observer_board import ObserverBoardMixin
from .pages.operator_board import OperatorBoardMixin
from .pages.owner_board import OwnerBoardMixin
from .pages.pending_board import PendingBoardMixin
from .pages.presenter_board import PresenterBoardMixin
from .pages.readings_board import ReadingsBoardMixin
from .pages.reporter_board import ReporterBoardMixin
from .pages.returner_board import ReturnerBoardMixin
from .pages.reviewer_board import ReviewerBoardMixin
from .pages.reviser_board import ReviserBoardMixin
from .pages.scenario_board import ScenarioBoardMixin
from .pages.severity_board import SeverityBoardMixin
from .pages.signer_board import SignerBoardMixin
from .pages.submitter_board import SubmitterBoardMixin
from .pages.tester_board import TesterBoardMixin
from .pages.topic_board import TopicBoardMixin
from .pages.trainer_board import TrainerBoardMixin
from .pages.training_board import TrainingBoardMixin
from .pages.treatment_facility_board import TreatmentFacilityBoardMixin
from .pages.verifier_board import VerifierBoardMixin


class BoardPageMixins(
    ActionBoardMixin,
    OwnerBoardMixin,
    VerifierBoardMixin,
    ActionHistoryBoardMixin,
    EmergencyBoardMixin,
    InspectionBoardMixin,
    SubmitterBoardMixin,
    ReturnerBoardMixin,
    ReviewerBoardMixin,
    ReviserBoardMixin,
    SignerBoardMixin,
    IssuedBoardMixin,
    IssuerBoardMixin,
    PendingBoardMixin,
    ReadingsBoardMixin,
    AirTesterBoardMixin,
    EvidenceBoardMixin,
    CustodyBoardMixin,
    SeverityBoardMixin,
    LocationBoardMixin,
    ObserverBoardMixin,
    OperatorBoardMixin,
    CraneBoardMixin,
    LiftDirectorBoardMixin,
    PresenterBoardMixin,
    TopicBoardMixin,
    AssemblyPointBoardMixin,
    AttendeeBoardMixin,
    ReporterBoardMixin,
    AttendanceBoardMixin,
    ContactBoardMixin,
    ConductorBoardMixin,
    HostBoardMixin,
    DepartureRecorderBoardMixin,
    InductionConfirmerBoardMixin,
    InspectorBoardMixin,
    GfciMixin,
    GfciBoardMixin,
    TesterBoardMixin,
    TrainingBoardMixin,
    TrainerBoardMixin,
    CaseBoardMixin,
    ChairBoardMixin,
    TreatmentFacilityBoardMixin,
    ScenarioBoardMixin,
):
    """Record and role board mixins, combined."""
