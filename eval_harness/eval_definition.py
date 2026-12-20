"""Everything an eval's author supplies: cases, readers, scorers, metrics and the eval."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum

from eval_harness.measurement_states import Observation, ResponseAddress


@dataclass(frozen=True)
class Case:
    """One test case: one input sent into a read, and what is expected back for it.

    The harness never gives `expected` to the system under test. It gives it to the
    scorer or the calculation, on each observation.
    """

    id: str
    input: object
    expected: object = None  # none when the eval has no expected value for the case


# What a reader reports about one response. The harness turns the report into a state.
@dataclass(frozen=True)
class Here:
    """The response is here, in the expected shape."""

    value: object


@dataclass(frozen=True)
class WrongShape:
    """The response is here, but not in the expected shape."""

    kind: str | None = None


@dataclass(frozen=True)
class ReportedError:
    """The system reported an error for the response."""

    kind: str | None = None


@dataclass(frozen=True)
class LeftOutByTheSystem:
    """The response is not here, because the system chose not to run its step."""


@dataclass(frozen=True)
class DidNotComeBack:
    """The response was started, as what came back shows, and did not come back."""

    kind: str | None = None


@dataclass(frozen=True)
class NotHere:
    """The response is not here. The harness decides why from the case's two events."""


Finding = (
    Here | WrongShape | ReportedError | LeftOutByTheSystem | DidNotComeBack | NotHere
)
Reader = Callable[[object], Finding]  # it is given what the call returned


@dataclass(frozen=True)
class ResponseSpec:
    """One response the eval names, with the reader that finds it in what came back."""

    name: str
    read: Reader


@dataclass(frozen=True)
class PlannedObservation:
    """An observation a metric expects, and the responses it gathers."""

    id: str
    gathers: frozenset[ResponseAddress]


PlanObservations = Callable[[Sequence[Case], int], Sequence[PlannedObservation]]


@dataclass(frozen=True)
class Estimate:
    """A metric's number, and the lower bound of its interval if it has one."""

    number: float
    lower_bound: float | None = None


Calculate = Callable[[Sequence[Observation]], Estimate]  # Complete observations only


@dataclass(frozen=True)
class Score:
    """What a scorer gives one observation: its score, and the reason for it."""

    number: float
    reason: str | None = None


# It grades one Complete observation: 1.0 for a pass and 0.0 for a fail, or a number
# between. The higher score is always the better outcome, so `plan_read` refuses a
# scorer whose bar is "at or below". It returns the score alone or a `Score` that holds
# the reason too. The metric's number is then the mean of the scores.
Scorer = Callable[[Observation], Score | float]


@dataclass(frozen=True)
class Criterion:
    """One thing the data must meet before the number is compared with the target."""

    description: str
    is_met: Callable[[Sequence[Observation]], bool]  # Complete observations only


class Compared(Enum):
    NUMBER = "the number"
    LOWER_BOUND = "the lower bound of its interval"


class Direction(Enum):
    AT_OR_ABOVE = "at or above"
    AT_OR_BELOW = "at or below"


@dataclass(frozen=True)
class Bar:
    """A metric's target, how the number is compared with it, and the data criteria."""

    target: float
    compared: Compared
    direction: Direction
    words_when_met: str
    words_when_not_met: str
    criteria: tuple[Criterion, ...] = ()


# Keyword-only, so that a metric written with positional arguments for an earlier order
# of the fields is refused, and its values do not land in other fields.
@dataclass(frozen=True, kw_only=True)
class Metric:
    """One number an eval computes, with its planned observations, floor and bar.

    The number comes from a scorer or from a calculation, and a metric has exactly one
    of the two. A calculation is for a number that is not a mean of scores.
    """

    name: str
    plan_observations: PlanObservations
    completeness_floor: float  # from 0.0 to 1.0
    scorer: Scorer | None = None
    calculate: Calculate | None = None
    bar: Bar | None = None


ProcessCompleted = Callable[[object], bool]  # it is given what the call returned


@dataclass(frozen=True)
class Eval:
    """A set of metrics, with the cases, the runs and the responses they use."""

    name: str
    cases: tuple[Case, ...]
    runs: int
    responses: tuple[ResponseSpec, ...]
    process_completed: ProcessCompleted
    metrics: tuple[Metric, ...]


def one_observation_per_case_per_run(response_names: Sequence[str]) -> PlanObservations:
    """Plan one observation for each case in each run, gathering the named responses."""

    def plan(cases: Sequence[Case], runs: int) -> Sequence[PlannedObservation]:
        return [
            PlannedObservation(
                id=f"{case.id}, run {run}",
                gathers=frozenset(
                    ResponseAddress(run, case.id, name) for name in response_names
                ),
            )
            for run in range(1, runs + 1)
            for case in cases
        ]

    return plan


def one_observation_per_case(response_names: Sequence[str]) -> PlanObservations:
    """Plan one observation for each case, gathering the named responses of every run.

    A scorer can then grade a case over its runs: whether it passed in every run, or
    in one of them. A run whose response failed leaves the observation not Complete.
    """

    def plan(cases: Sequence[Case], runs: int) -> Sequence[PlannedObservation]:
        return [
            PlannedObservation(
                id=case.id,
                gathers=frozenset(
                    ResponseAddress(run, case.id, name)
                    for run in range(1, runs + 1)
                    for name in response_names
                ),
            )
            for case in cases
        ]

    return plan


def at_least_complete_observations(count: int) -> Criterion:
    """A criterion that is met by `count` or more Complete observations."""
    return Criterion(
        description=f"at least {count} Complete observations",
        is_met=lambda complete_observations: len(complete_observations) >= count,
    )
