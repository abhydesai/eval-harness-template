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
from eval_harness.interval_of_scores import (
    lower_bound_at_95_percent,
    standard_error_of_the_mean,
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
    # Only when Evaluable: of the 95% interval the harness works out from a scorer's
    # scores of two or more cases, or the one the calculation gave
    lower_bound: float | None
    against_target: str | None  # the bar's words; only when Evaluable with a bar
    has_bar: bool
    bar_met: bool | None  # only when Evaluable with a bar
    # By observation id, for each Complete observation; only when Evaluable with a scorer
    scores: Mapping[str, float]
    # By observation id, for each score that its scorer gave a reason for
    score_reasons: Mapping[str, str]
    # By observation id, for each score: the ids of the cases the observation gathers
    cases_of_scores: Mapping[str, tuple[str, ...]]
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
    bar_met: bool | None = None
    scores: dict[str, float] = {}
    score_reasons: dict[str, str] = {}
    cases_of_scores: dict[str, tuple[str, ...]] = {}
    if outcome is Outcome.EVALUABLE:
        if metric.scorer is not None:
            for observation in complete:
                cases_of_scores[observation.id] = tuple(sorted(_cases_of(observation)))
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
            bar = metric.bar
            bar_met = _bar_is_met(metric.name, bar, estimate)
            against_target = bar.words_when_met if bar_met else bar.words_when_not_met
    failed = _failed_responses(observations)
    return MetricReport(
        metric_name=metric.name,
        outcome=outcome,
        number=number,
        lower_bound=lower_bound,
        against_target=against_target,
        has_bar=metric.bar is not None,
        bar_met=bar_met,
        # Read-only, so that the scores stay those of the read.
        scores=MappingProxyType(scores),
        score_reasons=MappingProxyType(score_reasons),
        cases_of_scores=MappingProxyType(cases_of_scores),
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
    if _compares_the_lower_bound_of_scores(metric) and not _units_of_an_interval(
        complete
    ):
        # The harness's own criterion for such a bar: the data must give an interval.
        return Outcome.NOT_QUALIFIED
    return Outcome.EVALUABLE


def _compares_the_lower_bound_of_scores(metric: Metric) -> bool:
    on_the_lower_bound = (
        metric.bar is not None and metric.bar.compared is Compared.LOWER_BOUND
    )
    return metric.scorer is not None and on_the_lower_bound


def _units_of_an_interval(
    complete: Sequence[Observation],
) -> Sequence[Sequence[Observation]]:
    """Group the observations that gather responses of the same cases, as the units.

    With one observation per case per run, a unit is the runs of one case. It gives no
    unit when the observations cannot carry an interval: they are of one unit only, or
    two units share a case, so that their scores are not independent.
    """
    units: dict[frozenset[str], list[Observation]] = {}
    for observation in complete:
        units.setdefault(_cases_of(observation), []).append(observation)
    cases_of_all = frozenset().union(*units)
    share_a_case = sum(len(cases) for cases in units) > len(cases_of_all)
    if len(units) < 2 or share_a_case:
        return ()
    return tuple(units.values())


def _cases_of(observation: Observation) -> frozenset[str]:
    return frozenset(address.case_id for address in observation.responses)


def _estimate(
    metric: Metric, complete: Sequence[Observation], scores: Mapping[str, float]
) -> Estimate:
    """Give the mean of the scores and its lower bound, or the calculation's estimate."""
    if metric.scorer is not None:
        # `mean` adds the scores exactly and rounds once, so three scores of 0.1 give
        # 0.1. A sum divided by the count gives a number just above it.
        number = mean(scores.values())
        scores_of_each_case = [
            [scores[observation.id] for observation in unit]
            for unit in _units_of_an_interval(complete)
        ]
        if not scores_of_each_case:
            return Estimate(number)
        standard_error = standard_error_of_the_mean(scores_of_each_case)
        return Estimate(number, lower_bound_at_95_percent(number, standard_error))
    if metric.calculate is None:
        # `plan_read` refuses such a metric, so this is reached only without a plan.
        raise ValueError(f"{metric.name!r} has neither a scorer nor a calculation")
    return metric.calculate(complete)


def _bar_is_met(metric_name: str, bar: Bar, estimate: Estimate) -> bool:
    """Whether the compared value stands to the target as the bar's direction says."""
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
    # A built-in true or false, whatever kind of number the calculation returned, so
    # that the report can be saved.
    if bar.direction is Direction.AT_OR_ABOVE:
        return bool(compared >= bar.target)
    return bool(compared <= bar.target)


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
