"""Rules 16 to 25 and 30: completeness, the outcome, the number, the bar, the counts
and the scores."""

from collections.abc import MutableMapping, Sequence

import pytest

from eval_harness.assemble_observations import assemble_observations
from eval_harness.eval_definition import (
    Bar,
    Compared,
    Criterion,
    Direction,
    Estimate,
    Metric,
    PlannedObservation,
    Score,
    at_least_complete_observations,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import (
    Observation,
    ObservationState,
    Outcome,
    Response,
    ResponseAddress,
    ResponseState,
)
from eval_harness.report_metric import CountAndShare, report_metric

SUCCEEDED = ResponseState.SUCCEEDED
SKIPPED = ResponseState.SKIPPED
ERRORED = ResponseState.ERRORED
MALFORMED = ResponseState.MALFORMED
NOT_RETURNED = ResponseState.NOT_RETURNED
NOT_REACHED = ResponseState.NOT_REACHED

COMPLETE = ObservationState.COMPLETE

INELIGIBLE = Outcome.INELIGIBLE
NOT_QUALIFIED = Outcome.NOT_QUALIFIED
EVALUABLE = Outcome.EVALUABLE

# One observation of each state, by the states of the two responses it gathers.
A_COMPLETE = (SUCCEEDED, SUCCEEDED)
A_DEGRADED = (SUCCEEDED, ERRORED)
AN_ABSENT = (NOT_REACHED, NOT_REACHED)


def observations_with(*states_of_each: tuple[ResponseState, ...]) -> list[Observation]:
    """One observation per tuple of states, each gathering its own responses."""
    responses: dict[ResponseAddress, Response] = {}
    planned = []
    for number, states in enumerate(states_of_each, start=1):
        gathered = [
            Response(ResponseAddress(1, f"case-{number}", f"response-{position}"), state)
            for position, state in enumerate(states)
        ]
        responses.update({response.address: response for response in gathered})
        planned.append(
            PlannedObservation(f"case-{number}", frozenset(r.address for r in gathered))
        )
    expected = {address.case_id: None for address in responses}
    return list(assemble_observations(planned, responses, expected))


class RecordingCalculation:
    """A calculation that keeps what it was given, and returns the same estimate."""

    def __init__(self, estimate: Estimate) -> None:
        self.estimate = estimate
        self.given: list[Sequence[Observation]] = []

    def __call__(self, complete_observations: Sequence[Observation]) -> Estimate:
        self.given.append(complete_observations)
        return self.estimate


class RecordingCriterion:
    """A criterion's check that keeps what it was given, and returns the same answer."""

    def __init__(self, met: bool) -> None:
        self.met = met
        self.given: list[Sequence[Observation]] = []

    def __call__(self, complete_observations: Sequence[Observation]) -> bool:
        self.given.append(complete_observations)
        return self.met


class RecordingScorer:
    """A scorer that keeps what it was given, and gives each observation its score."""

    def __init__(self, score_by_observation_id: dict[str, float]) -> None:
        self.score_by_observation_id = score_by_observation_id
        self.given: list[Observation] = []

    def __call__(self, complete_observation: Observation) -> float:
        self.given.append(complete_observation)
        return self.score_by_observation_id[complete_observation.id]


def metric_with_scorer(scorer: RecordingScorer, bar: Bar | None = None) -> Metric:
    return Metric(
        name="made-up",
        plan_observations=one_observation_per_case_per_run(["response-0"]),
        scorer=scorer,
        completeness_floor=0.5,
        bar=bar,
    )


def bar_with(
    *criteria: Criterion,
    target: float = 0.5,
    compared: Compared = Compared.NUMBER,
    direction: Direction = Direction.AT_OR_ABOVE,
) -> Bar:
    return Bar(target, compared, direction, "meets it", "misses it", criteria)


def metric_with(
    floor: float = 0.0,
    bar: Bar | None = None,
    calculate: RecordingCalculation | None = None,
) -> Metric:
    return Metric(
        name="made-up",
        # The report is given observations, so the plan is not used in these tests.
        plan_observations=one_observation_per_case_per_run(["response-0"]),
        calculate=calculate or RecordingCalculation(Estimate(0.5)),
        completeness_floor=floor,
        bar=bar,
    )


def test_completeness_is_the_complete_share_of_all_the_planned_observations() -> None:
    # The Absent ones stand for cases the read never sent.
    observations = observations_with(A_COMPLETE, A_DEGRADED, AN_ABSENT, AN_ABSENT)

    report = report_metric(metric_with(floor=0.2), observations)

    assert report.completeness == 0.25
    assert report.completeness_floor == 0.2
    assert (report.planned_count, report.complete_count) == (4, 1)


@pytest.mark.parametrize(
    ("floor", "outcome"), [(0.75, EVALUABLE), (0.76, INELIGIBLE), (0.0, EVALUABLE)]
)
def test_the_outcome_is_ineligible_below_the_floor_and_not_at_the_floor(
    floor: float, outcome: Outcome
) -> None:
    observations = observations_with(A_COMPLETE, A_COMPLETE, A_COMPLETE, A_DEGRADED)

    assert report_metric(metric_with(floor=floor), observations).outcome is outcome


def test_no_complete_observation_is_ineligible_even_with_a_floor_of_zero() -> None:
    observations = observations_with(A_DEGRADED, AN_ABSENT)

    report = report_metric(metric_with(floor=0.0), observations)

    assert report.outcome is INELIGIBLE
    assert report.completeness == 0.0


def test_a_criterion_that_is_not_met_gives_not_qualified() -> None:
    observations = observations_with(A_COMPLETE, A_COMPLETE, A_DEGRADED)
    enough = at_least_complete_observations(2)
    too_few = at_least_complete_observations(3)

    met = report_metric(metric_with(bar=bar_with(enough)), observations)
    not_met = report_metric(metric_with(bar=bar_with(enough, too_few)), observations)

    assert met.outcome is EVALUABLE
    assert not_met.outcome is NOT_QUALIFIED


def test_a_metric_with_no_bar_is_evaluable_at_its_floor_with_one_complete() -> None:
    observations = observations_with(A_COMPLETE, AN_ABSENT)

    assert report_metric(metric_with(floor=0.5), observations).outcome is EVALUABLE


def test_the_calculation_and_the_criteria_are_given_only_complete_observations() -> None:
    observations = observations_with(
        A_COMPLETE, A_DEGRADED, (SKIPPED, SKIPPED), AN_ABSENT
    )
    calculate = RecordingCalculation(Estimate(0.5))
    is_met = RecordingCriterion(met=True)
    metric = metric_with(bar=bar_with(Criterion("any", is_met)), calculate=calculate)

    report_metric(metric, observations)

    (given_to_calculation,) = calculate.given
    (given_to_criterion,) = is_met.given
    assert [o.id for o in given_to_calculation] == ["case-1", "case-3"]
    assert [o.id for o in given_to_criterion] == ["case-1", "case-3"]
    assert all(o.state is COMPLETE for o in given_to_calculation)


def test_an_ineligible_metric_calls_neither_a_criterion_nor_the_calculation() -> None:
    observations = observations_with(A_COMPLETE, A_DEGRADED)
    calculate = RecordingCalculation(Estimate(0.5))
    is_met = RecordingCriterion(met=True)
    bar = bar_with(Criterion("any", is_met))

    report = report_metric(metric_with(0.9, bar, calculate), observations)

    assert report.outcome is INELIGIBLE
    assert (calculate.given, is_met.given) == ([], [])


def test_a_metric_that_is_not_qualified_does_not_call_the_calculation() -> None:
    observations = observations_with(A_COMPLETE)
    calculate = RecordingCalculation(Estimate(0.5))
    bar = bar_with(Criterion("never met", RecordingCriterion(met=False)))

    report = report_metric(metric_with(0.0, bar, calculate), observations)

    assert report.outcome is NOT_QUALIFIED
    assert calculate.given == []


@pytest.mark.parametrize(
    ("floor", "criterion_is_met", "outcome"),
    [(1.0, True, INELIGIBLE), (0.0, False, NOT_QUALIFIED), (0.0, True, EVALUABLE)],
)
def test_the_number_and_the_words_of_the_bar_are_set_only_when_evaluable(
    floor: float, criterion_is_met: bool, outcome: Outcome
) -> None:
    observations = observations_with(A_COMPLETE, A_DEGRADED)
    calculate = RecordingCalculation(Estimate(0.7, lower_bound=0.6))
    bar = bar_with(Criterion("any", RecordingCriterion(criterion_is_met)))

    report = report_metric(metric_with(floor, bar, calculate), observations)

    assert report.outcome is outcome
    reported = (report.number, report.lower_bound, report.against_target)
    assert reported == ((0.7, 0.6, "meets it") if outcome is EVALUABLE else (None,) * 3)
    # The bar is there whatever the outcome, and met or not only with a number.
    assert report.has_bar
    assert report.bar_met is (True if outcome is EVALUABLE else None)


def test_an_evaluable_metric_with_no_bar_has_a_number_and_no_words() -> None:
    report = report_metric(metric_with(), observations_with(A_COMPLETE))

    assert (report.number, report.lower_bound, report.against_target) == (0.5, None, None)
    assert (report.has_bar, report.bar_met) == (False, None)


@pytest.mark.parametrize(
    ("direction", "compared_value", "words"),
    [
        (Direction.AT_OR_ABOVE, 0.6, "meets it"),
        (Direction.AT_OR_ABOVE, 0.5, "meets it"),
        (Direction.AT_OR_ABOVE, 0.4, "misses it"),
        (Direction.AT_OR_BELOW, 0.4, "meets it"),
        (Direction.AT_OR_BELOW, 0.5, "meets it"),
        (Direction.AT_OR_BELOW, 0.6, "misses it"),
    ],
)
def test_the_bar_is_met_when_the_number_stands_to_the_target_as_the_direction_says(
    direction: Direction, compared_value: float, words: str
) -> None:
    calculate = RecordingCalculation(Estimate(compared_value))
    metric = metric_with(bar=bar_with(direction=direction), calculate=calculate)

    report = report_metric(metric, observations_with(A_COMPLETE))

    assert report.against_target == words
    assert report.bar_met is (words == "meets it")


@pytest.mark.parametrize(
    ("compared", "words"),
    [(Compared.NUMBER, "meets it"), (Compared.LOWER_BOUND, "misses it")],
)
def test_the_bar_compares_the_number_or_the_lower_bound_as_it_says(
    compared: Compared, words: str
) -> None:
    calculate = RecordingCalculation(Estimate(0.6, lower_bound=0.4))
    metric = metric_with(bar=bar_with(compared=compared), calculate=calculate)

    report = report_metric(metric, observations_with(A_COMPLETE))

    assert report.against_target == words


def test_a_bar_on_the_lower_bound_with_no_lower_bound_ends_with_an_error() -> None:
    bar = bar_with(compared=Compared.LOWER_BOUND)

    with pytest.raises(ValueError, match="'made-up'.*lower bound"):
        report_metric(metric_with(bar=bar), observations_with(A_COMPLETE))


def test_the_degraded_and_absent_counts_and_shares_add_up_with_the_complete() -> None:
    observations = observations_with(
        A_COMPLETE, (SKIPPED, SKIPPED), A_DEGRADED, AN_ABSENT, AN_ABSENT
    )

    report = report_metric(metric_with(), observations)

    assert report.degraded == CountAndShare(count=1, share=0.2)
    assert report.absent == CountAndShare(count=2, share=0.4)
    assert report.complete_count == 2
    assert report.complete_count + 1 + 2 == report.planned_count


def test_complete_observations_in_which_no_response_succeeded_are_counted() -> None:
    observations = observations_with(
        (SKIPPED, SKIPPED), (SKIPPED,), (SUCCEEDED, SKIPPED), AN_ABSENT
    )

    report = report_metric(metric_with(), observations)

    assert (report.complete_count, report.complete_with_none_succeeded_count) == (3, 2)


def test_response_failures_are_counted_for_each_of_the_four_failure_states() -> None:
    observations = observations_with(
        A_COMPLETE, (SUCCEEDED, ERRORED), (ERRORED, NOT_REACHED), (NOT_RETURNED,)
    )

    report = report_metric(metric_with(), observations)

    assert report.response_failures == {
        ERRORED: 2,
        MALFORMED: 0,
        NOT_RETURNED: 1,
        NOT_REACHED: 1,
    }


def test_a_failed_response_gathered_by_two_observations_is_counted_once() -> None:
    shared = Response(ResponseAddress(1, "case-1", "a"), ERRORED, kind="refused")
    first = Response(ResponseAddress(1, "case-1", "b"), MALFORMED, kind="not a list")
    second = Response(ResponseAddress(2, "case-1", "b"), MALFORMED)
    responses = {r.address: r for r in (shared, first, second)}
    planned = [
        PlannedObservation("first", frozenset({shared.address, first.address})),
        PlannedObservation("second", frozenset({shared.address, second.address})),
    ]

    observations = assemble_observations(planned, responses, {"case-1": None})

    report = report_metric(metric_with(), observations)

    assert report.response_failures[ERRORED] == 1
    assert report.response_failures[MALFORMED] == 2
    assert report.response_failure_kinds == {
        (ERRORED, "refused"): 1,
        (MALFORMED, "not a list"): 1,
    }


def test_the_counts_of_a_report_cannot_be_replaced() -> None:
    report = report_metric(metric_with(), observations_with(A_DEGRADED))

    assert not isinstance(report.response_failures, MutableMapping)
    assert not isinstance(report.response_failure_kinds, MutableMapping)
    assert not isinstance(report.scores, MutableMapping)


def test_a_scorer_scores_each_complete_observation_and_the_number_is_the_mean() -> None:
    observations = observations_with(A_COMPLETE, A_DEGRADED, A_COMPLETE, A_COMPLETE)
    scorer = RecordingScorer({"case-1": 1.0, "case-3": 0.0, "case-4": 0.5})

    report = report_metric(metric_with_scorer(scorer), observations)

    # The Degraded observation is not given to the scorer and has no score.
    assert [observation.id for observation in scorer.given] == [
        "case-1",
        "case-3",
        "case-4",
    ]
    assert report.scores == {"case-1": 1.0, "case-3": 0.0, "case-4": 0.5}
    assert report.number == 0.5


def test_a_scorer_that_says_pass_or_fail_gives_the_pass_rate() -> None:
    observations = observations_with(A_COMPLETE, A_COMPLETE, A_COMPLETE, A_COMPLETE)
    passes = RecordingScorer(
        {"case-1": True, "case-2": False, "case-3": True, "case-4": True}
    )

    report = report_metric(metric_with_scorer(passes), observations)

    assert report.number == 0.75
    assert report.scores["case-2"] == 0.0


@pytest.mark.parametrize(
    ("observations", "bar", "outcome"),
    [
        (observations_with(A_COMPLETE, A_DEGRADED, AN_ABSENT), None, INELIGIBLE),
        (
            observations_with(A_COMPLETE),
            bar_with(Criterion("never met", lambda complete_observations: False)),
            NOT_QUALIFIED,
        ),
    ],
    ids=["ineligible", "not qualified"],
)
def test_a_scorer_is_not_called_and_no_score_is_kept_unless_the_metric_is_evaluable(
    observations: list[Observation], bar: Bar | None, outcome: Outcome
) -> None:
    scorer = RecordingScorer({})

    report = report_metric(metric_with_scorer(scorer, bar), observations)

    assert report.outcome is outcome
    assert scorer.given == []
    assert (report.scores, report.number) == ({}, None)
    assert report.cases_of_scores == {}


def test_the_cases_of_a_score_are_those_its_observation_gathers_in_order() -> None:
    addresses = [ResponseAddress(1, case_id, "a") for case_id in ("zoe", "amy", "zoe")]
    addresses[2] = ResponseAddress(2, "zoe", "a")
    responses = {address: Response(address, SUCCEEDED) for address in addresses}
    planned = [PlannedObservation("all three", frozenset(addresses))]
    observations = assemble_observations(planned, responses, {"amy": None, "zoe": None})

    report = report_metric(
        metric_with_scorer(RecordingScorer({"all three": 1.0})), observations
    )

    # Each case once, sorted, whatever order the set of addresses is walked in.
    assert report.cases_of_scores == {"all three": ("amy", "zoe")}


def test_the_mean_of_scores_is_not_moved_by_rounding_as_they_are_added() -> None:
    observations = observations_with(A_COMPLETE, A_COMPLETE, A_COMPLETE)
    scorer = RecordingScorer({"case-1": 0.1, "case-2": 0.1, "case-3": 0.1})
    # A mean moved up by rounding would still be at or above 0.1, so the number itself
    # is compared too.
    bar = bar_with(target=0.1, direction=Direction.AT_OR_ABOVE)

    report = report_metric(metric_with_scorer(scorer, bar), observations)

    assert (report.number, report.against_target) == (0.1, "meets it")


def test_a_reason_a_scorer_gives_is_kept_beside_its_score() -> None:
    observations = observations_with(A_COMPLETE, A_COMPLETE, A_COMPLETE)
    verdicts = {"case-1": Score(1.0), "case-2": Score(0.0, "too long"), "case-3": 0.5}

    def scorer(complete_observation: Observation) -> Score | float:
        return verdicts[complete_observation.id]

    metric = Metric(
        name="made-up",
        plan_observations=one_observation_per_case_per_run(["response-0"]),
        scorer=scorer,
        completeness_floor=0.5,
    )

    report = report_metric(metric, observations)

    assert report.scores == {"case-1": 1.0, "case-2": 0.0, "case-3": 0.5}
    # Only the score that came with a reason has one.
    assert report.score_reasons == {"case-2": "too long"}
    assert report.number == 0.5
    assert not isinstance(report.score_reasons, MutableMapping)


def test_a_metric_with_a_calculation_has_no_scores() -> None:
    report = report_metric(metric_with(), observations_with(A_COMPLETE))

    assert report.outcome is EVALUABLE
    assert (report.scores, report.score_reasons) == ({}, {})


def test_a_metric_with_no_planned_observation_is_refused() -> None:
    with pytest.raises(ValueError, match="at least one planned observation"):
        report_metric(metric_with(), [])
