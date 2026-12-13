"""Rules 23, 31 and 32: the interval the harness works out from a scorer's scores."""

from math import sqrt

import pytest

from eval_harness.eval_definition import (
    Bar,
    Compared,
    Direction,
    Metric,
    one_observation_per_case_per_run,
)
from eval_harness.interval_of_scores import (
    STANDARD_ERRORS_AT_95_PERCENT,
    cases_needed_for_margin,
    standard_error_of_the_mean,
)
from eval_harness.measurement_states import (
    Observation,
    ObservationState,
    Outcome,
    Response,
    ResponseAddress,
    ResponseState,
)
from eval_harness.report_metric import report_metric


def test_with_one_score_per_case_it_is_the_usual_standard_error_of_a_mean() -> None:
    # The standard deviation of 1, 0 and 0.5 is 0.5.
    assert standard_error_of_the_mean([[1.0], [0.0], [0.5]]) == pytest.approx(
        0.5 / sqrt(3)
    )


def test_the_runs_of_one_case_count_as_one_unit_and_not_as_separate_scores() -> None:
    always_passes, always_fails = [1.0, 1.0, 1.0], [0.0, 0.0, 0.0]

    standard_error = standard_error_of_the_mean([always_passes, always_fails])

    # The two cases' means are 1 and 0: a deviation of 0.707 over the root of 2. Six
    # separate scores would give 0.224, less than half of it.
    assert standard_error == pytest.approx(0.5)


def test_cases_with_different_numbers_of_scores_are_weighed_by_their_scores() -> None:
    # The mean of all three scores is 2/3. The first case's sum is 2/3 above what the
    # mean gives it and the second's 2/3 below: the root of 2 * 8/9, over 3 scores.
    assert standard_error_of_the_mean([[1.0, 1.0], [0.0]]) == pytest.approx(4 / 9)


@pytest.mark.parametrize("scores_of_each_case", [[[1.0, 0.0, 1.0]], [[1.0, 0.0], []]])
def test_the_scores_of_fewer_than_two_cases_give_no_standard_error(
    scores_of_each_case: list[list[float]],
) -> None:
    # A case with no score is not a case with scores, so the second has one.
    with pytest.raises(ValueError, match="two or more cases"):
        standard_error_of_the_mean(scores_of_each_case)


@pytest.mark.parametrize(
    ("margin", "standard_deviation", "cases"),
    # The last two would be 1 and 0 by the formula, and one case gives no interval.
    [(0.1, 0.5, 97), (0.05, 0.5, 385), (0.1, 0.3, 35), (0.5, 0.2, 2), (0.1, 0.0, 2)],
)
def test_the_cases_needed_for_a_margin_are_rounded_up(
    margin: float, standard_deviation: float, cases: int
) -> None:
    assert cases_needed_for_margin(margin, standard_deviation) == cases


def test_a_margin_of_zero_is_refused() -> None:
    with pytest.raises(ValueError, match="margin"):
        cases_needed_for_margin(0.0)


def complete_observation(case_id: str, run: int = 1) -> Observation:
    return observation_of([case_id], run, ResponseState.SUCCEEDED)


def observation_of(case_ids: list[str], run: int, state: ResponseState) -> Observation:
    """One observation that gathers one response of each case, all in one state."""
    addresses = [ResponseAddress(run, case_id, "response") for case_id in case_ids]
    complete = state is ResponseState.SUCCEEDED
    return Observation(
        f"{' and '.join(case_ids)}, run {run}",
        ObservationState.COMPLETE if complete else ObservationState.ABSENT,
        {address: Response(address, state) for address in addresses},
        frozenset(),
        dict.fromkeys(case_ids),
    )


def metric_scoring(scores: dict[str, float], bar: Bar | None = None) -> Metric:
    """A metric whose scorer gives each observation the score written for its id."""
    return Metric(
        name="made-up",
        # The report is given observations, so the plan is not used in these tests.
        plan_observations=one_observation_per_case_per_run(["response"]),
        scorer=lambda complete_observation: scores[complete_observation.id],
        completeness_floor=0.0,
        bar=bar,
    )


def bar_on_the_lower_bound(target: float) -> Bar:
    return Bar(
        target, Compared.LOWER_BOUND, Direction.AT_OR_ABOVE, "meets it", "misses it"
    )


def test_a_scorer_metric_reports_the_lower_bound_of_its_95_percent_interval() -> None:
    observations = [complete_observation(case) for case in ("a", "b", "c")]
    scores = {"a, run 1": 1.0, "b, run 1": 0.0, "c, run 1": 0.5}

    report = report_metric(metric_scoring(scores), observations)

    assert report.number == 0.5
    assert report.lower_bound == pytest.approx(
        0.5 - STANDARD_ERRORS_AT_95_PERCENT * 0.5 / sqrt(3)
    )


def test_the_report_takes_the_runs_of_one_case_as_one_unit() -> None:
    observations = [
        complete_observation(case, run) for case in ("a", "b") for run in (1, 2, 3)
    ]
    scores = {
        observation.id: float(observation.id[0] == "a") for observation in observations
    }

    report = report_metric(metric_scoring(scores), observations)

    # A standard error of 0.5, as for the two cases' means above.
    assert report.lower_bound == pytest.approx(0.5 - STANDARD_ERRORS_AT_95_PERCENT * 0.5)


def test_a_bar_on_the_lower_bound_compares_the_lower_bound_of_the_scores() -> None:
    observations = [complete_observation(case) for case in ("a", "b", "c", "d")]
    scores = {"a, run 1": 1.0, "b, run 1": 1.0, "c, run 1": 1.0, "d, run 1": 0.0}

    report = report_metric(
        metric_scoring(scores, bar_on_the_lower_bound(0.5)), observations
    )

    # The number, 0.75, is above the target, and its lower bound, 0.26, is below it.
    assert (report.outcome, report.number) == (Outcome.EVALUABLE, 0.75)
    assert report.against_target == "misses it"


def test_the_scores_of_one_case_have_no_lower_bound() -> None:
    observations = [complete_observation("a", run) for run in (1, 2)]
    scores = {"a, run 1": 1.0, "a, run 2": 0.0}

    report = report_metric(metric_scoring(scores), observations)

    assert (report.outcome, report.number, report.lower_bound) == (
        Outcome.EVALUABLE,
        0.5,
        None,
    )


def test_a_bar_on_the_lower_bound_is_not_qualified_with_the_scores_of_one_case() -> None:
    observations = [complete_observation("a", run) for run in (1, 2)]
    # No score is written, so a call of the scorer would raise.
    metric = metric_scoring({}, bar_on_the_lower_bound(0.5))

    report = report_metric(metric, observations)

    assert (report.outcome, report.number) == (Outcome.NOT_QUALIFIED, None)


def test_the_cases_that_count_for_such_a_bar_are_those_with_a_complete_observation() -> (
    None
):
    # Two cases are planned, and only the first has Complete observations.
    observations = [
        complete_observation("a", 1),
        complete_observation("a", 2),
        observation_of(["b"], 1, ResponseState.NOT_REACHED),
        observation_of(["b"], 2, ResponseState.NOT_REACHED),
    ]

    report = report_metric(metric_scoring({}, bar_on_the_lower_bound(0.5)), observations)

    assert (report.outcome, report.complete_count) == (Outcome.NOT_QUALIFIED, 2)


def test_observations_that_share_a_case_across_units_give_no_interval() -> None:
    # The case "a" is in both units, so their scores are not independent.
    observations = [observation_of(["a", "b"], 1, ResponseState.SUCCEEDED)]
    observations.append(observation_of(["a", "c"], 1, ResponseState.SUCCEEDED))
    scores = {"a and b, run 1": 1.0, "a and c, run 1": 0.0}

    plain = report_metric(metric_scoring(scores), observations)
    # No score is written for the metric with a bar, so a call of its scorer would raise.
    with_a_bar = report_metric(
        metric_scoring({}, bar_on_the_lower_bound(0.5)), observations
    )

    assert (plain.number, plain.lower_bound) == (0.5, None)
    assert with_a_bar.outcome is Outcome.NOT_QUALIFIED
