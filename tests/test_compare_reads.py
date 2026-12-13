"""Rule 35: two reads of one eval compared, and McNemar's test on the changed pairs."""

from collections.abc import Sequence
from dataclasses import replace

import pytest

from eval_harness.compare_reads import compare_reads, p_value_of_changes
from eval_harness.eval_definition import (
    Case,
    Estimate,
    Eval,
    Here,
    Metric,
    PlannedObservation,
    PlanObservations,
    ResponseSpec,
    Scorer,
    one_observation_per_case,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import Observation, ResponseAddress
from eval_harness.run_read import ReadReport, run_read
from eval_harness.save_read_report import read_report_from_json, read_report_to_json
from eval_harness.swap_points import ReadSettings

# Long enough for a call that returns at once, on a busy machine.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)


def said_yes(complete_observation: Observation) -> float:
    return all(
        response.value == "yes" for response in complete_observation.responses.values()
    )


def weight_given(complete_observation: Observation) -> float:
    (response,) = complete_observation.responses.values()
    assert isinstance(response.value, float)
    return response.value


PER_CASE_PER_RUN = one_observation_per_case_per_run(["answer"])


def read_of(
    answers: dict[str, object],
    runs: int = 1,
    plan: PlanObservations = PER_CASE_PER_RUN,
    scorer: Scorer = said_yes,
) -> ReadReport:
    """A read of a made-up system that gives each case its answer, or raises it."""

    def system(case: Case) -> object:
        answer = answers[case.id]
        if isinstance(answer, Exception):
            raise answer
        return answer

    evaluation = Eval(
        name="says yes",
        cases=tuple(Case(case_id, input=None) for case_id in answers),
        runs=runs,
        responses=(ResponseSpec("answer", Here),),
        process_completed=lambda returned: True,
        metrics=(
            Metric(
                name="share that say yes",
                plan_observations=plan,
                scorer=scorer,
                completeness_floor=0.0,
            ),
        ),
    )
    return run_read(evaluation, system, SETTINGS)


BASELINE: dict[str, object] = {"a": "no", "b": "no", "c": "no", "d": "yes", "e": "yes"}
CANDIDATE: dict[str, object] = {"a": "yes", "b": "yes", "c": "yes", "d": "no", "e": "yes"}


def test_the_pairs_whose_score_changed_are_listed_each_way_with_the_test() -> None:
    comparison = compare_reads(read_of(BASELINE), read_of(CANDIDATE))

    (metric,) = comparison.metrics
    assert (comparison.eval_name, metric.metric_name) == (
        "says yes",
        "share that say yes",
    )
    assert metric.fail_to_pass == ("a, run 1", "b, run 1", "c, run 1")
    assert metric.pass_to_fail == ("d, run 1",)
    # Three pairs went up by 1 and one went down by 1, over five pairs.
    assert (metric.paired_count, metric.mean_difference) == (5, pytest.approx(0.4))
    # A split of four changes as uneven as three to one, either way: 10 of 16.
    assert metric.p_value == 0.625


@pytest.mark.parametrize(
    ("fail_to_pass", "pass_to_fail", "p_value"),
    [
        (0, 0, 1.0),
        (5, 0, 2 / 32),
        (0, 6, 2 / 64),
        (3, 1, 10 / 16),
        (1, 3, 10 / 16),
        # An even split: the sum of both sides counts the middle twice, and is cut at 1.
        (2, 2, 1.0),
    ],
)
def test_the_p_value_is_that_of_the_exact_two_sided_test(
    fail_to_pass: int, pass_to_fail: int, p_value: float
) -> None:
    assert p_value_of_changes(fail_to_pass, pass_to_fail) == p_value


def test_a_count_of_changed_pairs_below_zero_is_refused() -> None:
    with pytest.raises(ValueError, match="0 or more"):
        p_value_of_changes(-1, 3)


def test_an_observation_scored_in_one_read_only_is_not_a_pair() -> None:
    candidate = {**CANDIDATE, "a": RuntimeError("down"), "new": "yes"}
    del candidate["e"]

    (metric,) = compare_reads(read_of(BASELINE), read_of(candidate)).metrics

    assert metric.only_in_baseline == ("a, run 1", "e, run 1")
    assert metric.only_in_candidate == ("new, run 1",)
    assert (metric.paired_count, metric.fail_to_pass) == (3, ("b, run 1", "c, run 1"))


def test_the_runs_of_one_case_are_pairs_that_get_no_test() -> None:
    baseline, candidate = read_of(BASELINE, runs=2), read_of(CANDIDATE, runs=2)

    (metric,) = compare_reads(baseline, candidate).metrics

    # The two runs of the case "d" are two pairs, and they are not independent.
    assert metric.pass_to_fail == ("d, run 1", "d, run 2")
    assert (metric.paired_count, metric.p_value) == (10, None)


def test_one_observation_per_case_over_the_runs_gets_the_test() -> None:
    plan = one_observation_per_case(["answer"])
    baseline = read_of(BASELINE, runs=2, plan=plan)
    candidate = read_of(CANDIDATE, runs=2, plan=plan)

    (metric,) = compare_reads(baseline, candidate).metrics

    assert (metric.pass_to_fail, metric.p_value) == (("d",), 0.625)


def test_scores_that_are_not_pass_or_fail_get_a_mean_difference_only() -> None:
    baseline = read_of({"a": 0.5, "b": 1.0}, scorer=weight_given)
    candidate = read_of({"a": 0.75, "b": 0.5}, scorer=weight_given)

    (metric,) = compare_reads(baseline, candidate).metrics

    assert metric.mean_difference == pytest.approx(-0.125)
    assert (metric.fail_to_pass, metric.pass_to_fail, metric.p_value) == ((), (), None)


def test_reads_with_no_pair_have_no_mean_difference_and_no_test() -> None:
    (metric,) = compare_reads(read_of({"a": "yes"}), read_of({"b": "yes"})).metrics

    assert (metric.paired_count, metric.mean_difference, metric.p_value) == (
        0,
        None,
        None,
    )


def test_a_read_that_was_saved_compares_as_the_read_itself() -> None:
    baseline, candidate = read_of(BASELINE), read_of(CANDIDATE)
    saved_baseline = read_report_from_json(read_report_to_json(baseline))

    assert compare_reads(saved_baseline, candidate) == compare_reads(baseline, candidate)


def test_reads_of_two_evals_are_refused() -> None:
    other = replace(read_of(CANDIDATE), eval_name="says no")

    with pytest.raises(ValueError, match="two evals"):
        compare_reads(read_of(BASELINE), other)


def test_reads_with_different_metrics_are_refused() -> None:
    candidate = read_of(CANDIDATE)
    renamed = replace(candidate.metric_reports[0], metric_name="another")

    with pytest.raises(ValueError, match="same metrics"):
        compare_reads(read_of(BASELINE), replace(candidate, metric_reports=(renamed,)))


def one_observation_of(case_ids: Sequence[str]) -> PlanObservations:
    """A plan of one observation, "the one", that gathers the answers of the cases."""

    def plan(cases: Sequence[Case], runs: int) -> Sequence[PlannedObservation]:
        gathers = frozenset(ResponseAddress(1, case_id, "answer") for case_id in case_ids)
        return [PlannedObservation(id="the one", gathers=gathers)]

    return plan


def test_an_observation_that_gathers_other_cases_in_the_second_read_is_refused() -> None:
    baseline = read_of(BASELINE, plan=one_observation_of(["a", "b"]))
    candidate = read_of(CANDIDATE, plan=one_observation_of(["a", "c"]))

    with pytest.raises(ValueError, match="'the one'.*same cases"):
        compare_reads(baseline, candidate)


def test_metrics_are_matched_by_name_and_given_in_the_order_of_the_baseline() -> None:
    baseline, candidate = read_of(BASELINE), read_of(CANDIDATE)
    # A second metric with no changed pair, first in the baseline and last in the
    # candidate.
    steady_before = replace(baseline.metric_reports[0], metric_name="steady")
    steady_after = replace(steady_before)
    baseline = replace(baseline, metric_reports=(steady_before, *baseline.metric_reports))
    candidate = replace(
        candidate, metric_reports=(*candidate.metric_reports, steady_after)
    )

    steady, changed = compare_reads(baseline, candidate).metrics

    assert (steady.metric_name, steady.pass_to_fail) == ("steady", ())
    assert (changed.metric_name, changed.pass_to_fail) == (
        "share that say yes",
        ("d, run 1",),
    )


def test_a_saved_read_with_an_observation_of_several_cases_compares_as_itself() -> None:
    plan = one_observation_of(["b", "a", "c"])
    baseline, candidate = read_of(BASELINE, plan=plan), read_of(CANDIDATE, plan=plan)
    saved_baseline = read_report_from_json(read_report_to_json(baseline))

    assert saved_baseline == baseline
    assert compare_reads(saved_baseline, candidate) == compare_reads(baseline, candidate)


def test_a_metric_with_a_calculation_has_no_pair() -> None:
    def calculate(complete_observations: Sequence[Observation]) -> Estimate:
        return Estimate(0.5)

    def read_with_a_calculation() -> ReadReport:
        evaluation = Eval(
            name="a calculation",
            cases=(Case("a", input=None),),
            runs=1,
            responses=(ResponseSpec("answer", Here),),
            process_completed=lambda returned: True,
            metrics=(
                Metric(
                    name="not a mean",
                    plan_observations=PER_CASE_PER_RUN,
                    calculate=calculate,
                    completeness_floor=0.0,
                ),
            ),
        )
        return run_read(evaluation, lambda case: "yes", SETTINGS)

    reads = read_with_a_calculation(), read_with_a_calculation()

    (metric,) = compare_reads(*reads).metrics

    assert (metric.paired_count, metric.mean_difference, metric.p_value) == (
        0,
        None,
        None,
    )
