"""One metric's report: completeness, the outcome, the number, the bar and the counts."""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from statistics import mean
from types import MappingProxyType

from eval_harness.eval_definition import (
    Bar,
    Compared,
    Direction,
    Estimate,
    Metric,
    Score,
)
from eval_harness.measurement_states import (
    FAILURE_STATES,
    Observation,
    ObservationState,
    Outcome,
    Response,
    ResponseState,
)


@dataclass(frozen=True)
class CountAndShare:
    """A number of observations, and its share of the planned observations."""

    count: int
    share: float


@dataclass(frozen=True)
class MetricReport:
    """What one read reports for one metric."""

    metric_name: str
    outcome: Outcome
    number: float | None  # only when Evaluable
    lower_bound: float | None  # only when Evaluable and the calculation gave one
    against_target: str | None  # the bar's words; only when Evaluable with a bar
    # By observation id, for each Complete observation; only when Evaluable with a scorer
    scores: Mapping[str, float]
    # By observation id, for each score that its scorer gave a reason for
    score_reasons: Mapping[str, str]
    completeness: float
    completeness_floor: float
    planned_count: int
    complete_count: int
    complete_with_none_succeeded_count: int  # Complete, and every response Skipped
    degraded: CountAndShare
    absent: CountAndShare
    response_failures: Mapping[ResponseState, int]  # the four failure states
    response_failure_kinds: Mapping[tuple[ResponseState, str], int]


def report_metric(metric: Metric, observations: Sequence[Observation]) -> MetricReport:
    """Report one metric from all its planned observations, as assembly built them."""
    if not observations:
        raise ValueError("a metric has at least one planned observation")
    complete = tuple(
        observation
        for observation in observations
        if observation.state is ObservationState.COMPLETE
    )
    # The planned observations of cases never sent are among `observations` and are
    # not Complete, so they count against completeness.
    completeness = len(complete) / len(observations)
    outcome = _outcome(metric, completeness, complete)
    number: float | None = None
    lower_bound: float | None = None
    against_target: str | None = None
    scores: dict[str, float] = {}
    score_reasons: dict[str, str] = {}
    if outcome is Outcome.EVALUABLE:
        if metric.scorer is not None:
            for observation in complete:
                score = metric.scorer(observation)
                if isinstance(score, Score):
                    scores[observation.id] = float(score.number)
                    if score.reason is not None:
                        score_reasons[observation.id] = score.reason
                else:
                    scores[observation.id] = float(score)
        estimate = _estimate(metric, complete, scores)
        number, lower_bound = estimate.number, estimate.lower_bound
        if metric.bar is not None:
            against_target = _words_against_target(metric.name, metric.bar, estimate)
    failed = _failed_responses(observations)
    return MetricReport(
        metric_name=metric.name,
        outcome=outcome,
        number=number,
        lower_bound=lower_bound,
        against_target=against_target,
        # Read-only, so that the scores stay those of the read.
        scores=MappingProxyType(scores),
        score_reasons=MappingProxyType(score_reasons),
        completeness=completeness,
        completeness_floor=metric.completeness_floor,
        planned_count=len(observations),
        complete_count=len(complete),
        complete_with_none_succeeded_count=sum(
            _none_succeeded(observation) for observation in complete
        ),
        degraded=_count_and_share(observations, ObservationState.DEGRADED),
        absent=_count_and_share(observations, ObservationState.ABSENT),
        # Read-only, so that the counts stay those of the read.
        response_failures=MappingProxyType(_count_by_state(failed)),
        response_failure_kinds=MappingProxyType(_count_by_state_and_kind(failed)),
    )


def _outcome(
    metric: Metric, completeness: float, complete: Sequence[Observation]
) -> Outcome:
    # No Complete observation is Ineligible whatever the floor, a floor of 0 included:
    # there is nothing to compute the number from.
    if not complete or completeness < metric.completeness_floor:
        return Outcome.INELIGIBLE
    criteria = metric.bar.criteria if metric.bar is not None else ()
    if not all(criterion.is_met(complete) for criterion in criteria):
        return Outcome.NOT_QUALIFIED
    return Outcome.EVALUABLE


def _estimate(
    metric: Metric, complete: Sequence[Observation], scores: Mapping[str, float]
) -> Estimate:
    """Give the mean of the scores, or what the metric's calculation returns."""
    if metric.scorer is not None:
        # `mean` adds the scores exactly and rounds once, so three scores of 0.1 give
        # 0.1. A sum divided by the count gives a number just above it.
        return Estimate(mean(scores.values()))
    if metric.calculate is None:
        # `plan_read` refuses such a metric, so this is reached only without a plan.
        raise ValueError(f"{metric.name!r} has neither a scorer nor a calculation")
    return metric.calculate(complete)


def _words_against_target(metric_name: str, bar: Bar, estimate: Estimate) -> str:
    """Give the bar's words for how the compared value stands to the target."""
    on_the_number = bar.compared is Compared.NUMBER
    compared = estimate.number if on_the_number else estimate.lower_bound
    if compared is None:
        # An error in the eval's own code, which ends the read: its bar and its
        # calculation do not fit each other.
        raise ValueError(
            f"the bar of {metric_name!r} compares the lower bound, "
            "and the metric gave no lower bound"
        )
    # A value equal to the target meets the bar, in both directions.
    if bar.direction is Direction.AT_OR_ABOVE:
        met = compared >= bar.target
    else:
        met = compared <= bar.target
    return bar.words_when_met if met else bar.words_when_not_met


def _none_succeeded(complete_observation: Observation) -> bool:
    return all(
        response.state is not ResponseState.SUCCEEDED
        for response in complete_observation.responses.values()
    )


def _count_and_share(
    observations: Sequence[Observation], state: ObservationState
) -> CountAndShare:
    count = sum(observation.state is state for observation in observations)
    return CountAndShare(count, count / len(observations))


def _failed_responses(observations: Sequence[Observation]) -> Collection[Response]:
    """The distinct failed responses that the observations gather."""
    # By address, so that a response two observations gather is counted once.
    by_address = {
        address: response
        for observation in observations
        for address, response in observation.responses.items()
        if response.state in FAILURE_STATES
    }
    return by_address.values()


def _count_by_state(failed: Collection[Response]) -> dict[ResponseState, int]:
    counts = Counter(response.state for response in failed)
    # All four failure states are in the report, those with no response included.
    return {state: counts[state] for state in ResponseState if state in FAILURE_STATES}


def _count_by_state_and_kind(
    failed: Collection[Response],
) -> dict[tuple[ResponseState, str], int]:
    return dict(
        Counter(
            (response.state, response.kind)
            for response in failed
            if response.kind is not None
        )
    )
