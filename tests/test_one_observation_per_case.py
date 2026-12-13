"""Rule 33: one observation per case over all its runs, and a scorer that reads them."""

from collections import Counter
from collections.abc import Callable
from itertools import count

import pytest

from eval_harness.eval_definition import (
    Bar,
    Case,
    Compared,
    Direction,
    Eval,
    Here,
    Metric,
    ResponseSpec,
    one_observation_per_case,
)
from eval_harness.interval_of_scores import STANDARD_ERRORS_AT_95_PERCENT
from eval_harness.measurement_states import (
    Observation,
    Outcome,
    ResponseAddress,
    ResponseState,
)
from eval_harness.report_metric import MetricReport
from eval_harness.run_read import run_read
from eval_harness.swap_points import (
    ReadSettings,
    StopCheck,
    SystemUnderTest,
    never_stop,
)

# Long enough for a call that returns at once, on a busy machine.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)


def test_the_plan_gathers_the_named_responses_of_every_run_of_a_case() -> None:
    plan = one_observation_per_case(["a", "b"])

    planned = plan([Case("first", 1), Case("second", 2)], 2)

    assert [observation.id for observation in planned] == ["first", "second"]
    assert planned[0].gathers == {
        ResponseAddress(run, "first", name) for run in (1, 2) for name in ("a", "b")
    }


def answering_by_run(answers_of_each_case: dict[str, list[object]]) -> SystemUnderTest:
    """A made-up system whose answer to a case changes from one run to the next.

    A system is given the case and not the run, so it counts its calls for each case.
    An answer that is an error is raised.
    """
    calls: Counter[str] = Counter()

    def system(case: Case) -> object:
        calls[case.id] += 1
        answer = answers_of_each_case[case.id][calls[case.id] - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    return system


def read_over_three_runs(
    answers_of_each_case: dict[str, list[object]],
    scorer: Callable[[Observation], float],
    bar: Bar | None = None,
    should_stop: StopCheck = never_stop,
) -> MetricReport:
    evaluation = Eval(
        name="yes over three runs",
        cases=tuple(Case(case_id, input=None) for case_id in answers_of_each_case),
        runs=3,
        responses=(ResponseSpec("answer", Here),),
        process_completed=lambda returned: True,
        metrics=(
            Metric(
                name="made-up",
                plan_observations=one_observation_per_case(["answer"]),
                scorer=scorer,
                completeness_floor=0.0,
                bar=bar,
            ),
        ),
    )
    system = answering_by_run(answers_of_each_case)
    report = run_read(evaluation, system, SETTINGS, should_stop)
    return report.metric_reports[0]


def said_yes_in_every_run(complete_observation: Observation) -> float:
    return all(
        response.value == "yes" for response in complete_observation.responses.values()
    )


def said_yes_in_a_run(complete_observation: Observation) -> float:
    return any(
        response.value == "yes" for response in complete_observation.responses.values()
    )


ANSWERS: dict[str, list[object]] = {
    "steady": ["yes", "yes", "yes"],
    "changes": ["yes", "no", "yes"],
    "never": ["no", "no", "no"],
}


@pytest.mark.parametrize(
    ("scorer", "scores"),
    [
        (said_yes_in_every_run, {"steady": 1.0, "changes": 0.0, "never": 0.0}),
        (said_yes_in_a_run, {"steady": 1.0, "changes": 1.0, "never": 0.0}),
    ],
)
def test_a_scorer_grades_a_case_over_all_its_runs(
    scorer: Callable[[Observation], float], scores: dict[str, float]
) -> None:
    report = read_over_three_runs(ANSWERS, scorer)

    assert report.scores == scores
    assert report.planned_count == 3


def test_each_case_is_one_unit_of_the_interval() -> None:
    report = read_over_three_runs(ANSWERS, said_yes_in_every_run)

    # Three scores, 1, 0 and 0: a standard error of 1/3.
    assert report.lower_bound == pytest.approx(1 / 3 - STANDARD_ERRORS_AT_95_PERCENT / 3)


def test_a_run_that_failed_makes_the_observation_of_its_case_degraded() -> None:
    fails_once: list[object] = ["yes", RuntimeError("down"), "yes"]
    answers = {**ANSWERS, "fails once": fails_once}

    report = read_over_three_runs(answers, said_yes_in_every_run)

    # The case has no score, whatever its two other runs returned.
    assert set(report.scores) == {"steady", "changes", "never"}
    assert (report.planned_count, report.degraded.count) == (4, 1)
    assert report.response_failures[ResponseState.ERRORED] == 1


def test_a_case_the_read_never_reached_has_an_absent_observation() -> None:
    asked = count()

    # The read stops before the third case of the first run.
    report = read_over_three_runs(
        ANSWERS, said_yes_in_every_run, should_stop=lambda: next(asked) >= 2
    )

    # The first two cases answered in one run of three. The third has no response.
    assert (report.degraded.count, report.absent.count) == (2, 1)
    assert report.scores == {}


LOWER_BOUND_AT_OR_ABOVE_HALF = Bar(
    0.5, Compared.LOWER_BOUND, Direction.AT_OR_ABOVE, "meets it", "misses it"
)


def test_a_bar_on_the_lower_bound_is_compared_when_two_cases_are_complete() -> None:
    report = read_over_three_runs(
        ANSWERS, said_yes_in_every_run, LOWER_BOUND_AT_OR_ABOVE_HALF
    )

    assert (report.outcome, report.against_target) == (Outcome.EVALUABLE, "misses it")


def test_such_a_bar_is_not_qualified_when_one_case_is_complete() -> None:
    fails_once: list[object] = ["yes", RuntimeError("down"), "yes"]
    answers = {"steady": ANSWERS["steady"], "fails once": fails_once}

    report = read_over_three_runs(
        answers, said_yes_in_every_run, LOWER_BOUND_AT_OR_ABOVE_HALF
    )

    assert (report.outcome, report.complete_count) == (Outcome.NOT_QUALIFIED, 1)
