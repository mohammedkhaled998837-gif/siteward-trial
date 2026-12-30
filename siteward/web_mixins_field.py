"""Page-mixin registry: field.

Field operations: lifts, fire watch, excavations, heat,
hours, electrical and tools, scaffolds, weather stops,
training matrix, follow-ups, ladders, fall, gate, muster.

The order of the mixins is the method-resolution order
SitewardApp has always had: where two mixins define the same
helper, the earlier one wins. Do not reorder.
"""

from .pages.agent_board import AgentBoardMixin
from .pages.certifier_board import CertifierBoardMixin
from .pages.counter_board import CounterBoardMixin
from .pages.decider_board import DeciderBoardMixin
from .pages.electrical_board import ElectricalBoardMixin
from .pages.excavation_board import ExcavationBoardMixin
from .pages.excavation_competent_board import ExcavationCompetentBoardMixin
from .pages.excavations import ExcavationsMixin
from .pages.fall_board import FallBoardMixin
from .pages.finding_closer_board import FindingCloserBoardMixin
from .pages.fire_watch import FireWatchMixin
from .pages.fire_watch_board import FireWatchBoardMixin
from .pages.fire_watch_checker_board import FireWatchCheckerBoardMixin
from .pages.followup_board import FollowupBoardMixin
from .pages.followup_doer_board import FollowupDoerBoardMixin
from .pages.gate_board import GateBoardMixin
from .pages.heat import HeatMixin
from .pages.heat_board import HeatBoardMixin
from .pages.heat_plan import HeatPlanMixin
from .pages.heat_plan_board import HeatPlanBoardMixin
from .pages.heat_plan_checker_board import HeatPlanCheckerBoardMixin
from .pages.hours_board import HoursBoardMixin
from .pages.incident_followups import IncidentFollowupsMixin
from .pages.ladders import LaddersMixin
from .pages.lift_board import LiftBoardMixin
from .pages.lifts import LiftsMixin
from .pages.matrix_board import MatrixBoardMixin
from .pages.measurer_board import MeasurerBoardMixin
from .pages.muster_board import MusterBoardMixin
from .pages.muster_point_board import MusterPointBoardMixin
from .pages.sampler_board import SamplerBoardMixin
from .pages.scaffold_board import ScaffoldBoardMixin
from .pages.scaffold_competent_board import ScaffoldCompetentBoardMixin
from .pages.scaffold_tags import ScaffoldTagsMixin
from .pages.scaffolds import ScaffoldsMixin
from .pages.tool_board import ToolBoardMixin
from .pages.training_matrix import TrainingMatrixMixin
from .pages.watcher_board import WatcherBoardMixin
from .pages.weather_board import WeatherBoardMixin
from .pages.weather_stops import WeatherStopsMixin
from .pages.worker_board import WorkerBoardMixin
from .pages.year_board import YearBoardMixin


class FieldPageMixins(
    LiftsMixin,
    LiftBoardMixin,
    FindingCloserBoardMixin,
    FireWatchMixin,
    FireWatchBoardMixin,
    FireWatchCheckerBoardMixin,
    ExcavationsMixin,
    ExcavationBoardMixin,
    ExcavationCompetentBoardMixin,
    HeatMixin,
    HeatBoardMixin,
    MeasurerBoardMixin,
    HeatPlanMixin,
    HeatPlanBoardMixin,
    HeatPlanCheckerBoardMixin,
    HoursBoardMixin,
    WorkerBoardMixin,
    ElectricalBoardMixin,
    ToolBoardMixin,
    ScaffoldsMixin,
    ScaffoldTagsMixin,
    ScaffoldBoardMixin,
    ScaffoldCompetentBoardMixin,
    WeatherStopsMixin,
    WatcherBoardMixin,
    WeatherBoardMixin,
    DeciderBoardMixin,
    TrainingMatrixMixin,
    MatrixBoardMixin,
    IncidentFollowupsMixin,
    FollowupBoardMixin,
    FollowupDoerBoardMixin,
    YearBoardMixin,
    CertifierBoardMixin,
    LaddersMixin,
    FallBoardMixin,
    GateBoardMixin,
    MusterBoardMixin,
    MusterPointBoardMixin,
    CounterBoardMixin,
    SamplerBoardMixin,
    AgentBoardMixin,
):
    """Field-operation page mixins, combined."""
