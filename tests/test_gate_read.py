"""Rule 37: a read, and a comparison of two reads, as pass or fail for a CI job."""

import pytest

from eval_harness.compare_reads import (
    MetricComparison,
    ReadComparison,
    compare_reads,
    p_value_of_changes,
)
from eval_harness.eval_definition import (
    Bar,
    Case,
    Compared,
    Direction,
    Eval,
    Here,
    Metric,
    ResponseSpec,
    at_least_complete_observations,
    one_observation_per_case_per_run,
)
from eval_harness.gate_read import gate_comparison, gate_read
from eval_harness.measurement_states import Observation
from eval_harness.run_read import ReadReport, run_read
from eval_harness.swap_points import ReadSettings

# Long enough for a call that returns at once, on a busy machine.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)


def said_yes(complete_observation: Observation) -> float:
    (response,) = complete_observation.responses.values()
    return response.value == "yes"


def at_or_above(target: float) -> Bar:
    return Bar(
        target, Compared.NUMBER, Direction.AT_OR_ABOVE, "meets it", f"below {target}"
    )


def read_of(
    answers: dict[str, object],
    target: float | None = 0.5,
    floor: float = 0.0,
    bar: Bar | None = None,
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
        runs=1,
        responses=(ResponseSpec("answer", Here),),
        process_completed=lambda returned: True,
        metrics=(
            Metric(
                name="share that say yes",
                plan_observations=one_observation_per_case_per_run(["answer"]),
                scorer=said_yes,
                completeness_floor=floor,
                bar=bar or (None if target is None else at_or_above(target)),
            ),
        ),
    )
    return run_read(evaluation, system, SETTINGS)


def test_a_read_whose_metric_meets_its_bar_passes() -> None:
    result = gate_read(read_of({"a": "yes", "b": "no"}))

    assert (result.passed, result.reasons) == (True, ())


def test_a_read_whose_metric_misses_its_bar_fails_with_the_words_of_the_bar() -> None:
    result = gate_read(read_of({"a": "yes", "b": "no"}, target=0.8))

    assert (result.passed, result.reasons) == (False, ("share that say yes: below 0.8",))


def test_a_metric_with_a_bar_and_no_number_fails_the_gate() -> None:
    down = RuntimeError("down")

    result = gate_read(read_of({"a": "yes", "b": down, "c": down}, floor=0.5))

    assert result.reasons == (
        "share that say yes: Ineligible, so it has no number to compare with its target",
    )


def test_a_metric_whose_bar_has_a_criterion_that_is_not_met_fails_the_gate() -> None:
    bar = Bar(
        0.5,
        Compared.NUMBER,
        Direction.AT_OR_ABOVE,
        "meets it",
        "misses it",
        criteria=(at_least_complete_observations(5),),
    )

    result = gate_read(read_of({"a": "yes", "b": "yes"}, bar=bar))

    (reason,) = result.reasons
    assert reason == (
        "share that say yes: Not qualified, "
        "so it has no number to compare with its target"
    )


@pytest.mark.parametrize(
    ("pass_to_fail", "level", "p_value_and_level"),
    [
        # Rounded to three places, the first p-value would print as equal to its level.
        (10, 0.002, "a p-value of 0.001953125, below the level of 0.002"),
        # Rounded to three digits, the second would print as above its level.
        (9, 0.003907, "a p-value of 0.00390625, below the level of 0.003907"),
    ],
)
def test_a_reason_gives_the_p_value_and_the_level_in_full(
    pass_to_fail: int, level: float, p_value_and_level: str
) -> None:
    p_value = p_value_of_changes(0, pass_to_fail)

    result = gate_comparison(comparison_with(pass_to_fail, 0, p_value), level)

    (reason,) = result.reasons
    assert reason.endswith(p_value_and_level)


def test_a_metric_with_no_bar_cannot_fail_the_gate() -> None:
    down = RuntimeError("down")
    no_number = read_of({"a": "yes", "b": down, "c": down}, target=None, floor=0.5)

    assert gate_read(read_of({"a": "no"}, target=None)).passed
    assert gate_read(no_number).passed


def comparison_with(
    pass_to_fail: int, fail_to_pass: int, p_value: float | None
) -> ReadComparison:
    metric = MetricComparison(
        metric_name="made-up",
        paired_count=20,
        mean_difference=(fail_to_pass - pass_to_fail) / 20,
        fail_to_pass=tuple(f"up {number}" for number in range(fail_to_pass)),
        pass_to_fail=tuple(f"down {number}" for number in range(pass_to_fail)),
        p_value=p_value,
        only_in_baseline=(),
        only_in_candidate=(),
    )
    return ReadComparison(eval_name="made-up", metrics=(metric,))


@pytest.mark.parametrize(
    ("pass_to_fail", "fail_to_pass", "p_value", "passed"),
    [
        (6, 0, 0.03125, False),
        # Better than the baseline, however unlikely by chance.
        (0, 6, 0.03125, True),
        # Worse, and within chance at the usual level.
        (5, 0, 0.0625, True),
        # A p-value equal to the level is not below it.
        (6, 0, 0.05, True),
        # No test applies, so nothing says the difference is not chance.
        (6, 0, None, True),
    ],
)
def test_a_comparison_fails_only_when_worse_with_a_p_value_below_the_level(
    pass_to_fail: int, fail_to_pass: int, p_value: float | None, passed: bool
) -> None:
    result = gate_comparison(comparison_with(pass_to_fail, fail_to_pass, p_value))

    assert result.passed is passed


def test_a_failed_comparison_gives_the_counts_and_the_p_value_as_its_reason() -> None:
    result = gate_comparison(comparison_with(7, 1, 0.0703), level=0.1)

    (reason,) = result.reasons
    assert reason == (
        "made-up: 7 went from pass to fail and 1 from fail to pass, "
        "with a p-value of 0.0703, below the level of 0.1"
    )


@pytest.mark.parametrize("level", [0.0, 1.0, -0.05])
def test_a_level_that_is_not_between_0_and_1_is_refused(level: float) -> None:
    with pytest.raises(ValueError, match="level"):
        gate_comparison(comparison_with(6, 0, 0.03125), level)


def test_a_candidate_read_that_fails_six_cases_the_baseline_passed_fails() -> None:
    cases = [f"case {number}" for number in range(8)]
    baseline = read_of(dict.fromkeys(cases, "yes"))
    candidate = read_of({case: "no" if case < "case 6" else "yes" for case in cases})

    result = gate_comparison(compare_reads(baseline, candidate))

    (reason,) = result.reasons
    assert reason == (
        "share that say yes: 6 went from pass to fail and 0 from fail to pass, "
        "with a p-value of 0.03125, below the level of 0.05"
    )
