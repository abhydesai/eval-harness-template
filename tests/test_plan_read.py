"""Rules 1 and 2: the check of an eval before any call, and the planned observations."""

from collections.abc import Sequence
from dataclasses import astuple, replace

import pytest

from eval_harness.eval_definition import (
    Bar,
    Case,
    Compared,
    Direction,
    Estimate,
    Eval,
    Here,
    Metric,
    PlannedObservation,
    PlanObservations,
    ResponseSpec,
    at_least_complete_observations,
    one_observation_per_case_per_run,
)
from eval_harness.measurement_states import (
    Observation,
    ObservationState,
    ResponseAddress,
)
from eval_harness.plan_read import EvalDefinitionError, plan_read
from eval_harness.swap_points import ReadSettings

SETTINGS = ReadSettings(time_out_seconds=1.0, retries=0)


LOWER_BAR = Bar(0.5, Compared.LOWER_BOUND, Direction.AT_OR_ABOVE, "met", "not met")
BAR_AT_OR_BELOW = Bar(0.5, Compared.NUMBER, Direction.AT_OR_BELOW, "met", "not met")


def metric_named(name: str, **changes: object) -> Metric:
    metric = Metric(
        name=name,
        plan_observations=one_observation_per_case_per_run(["a", "b"]),
        calculate=lambda complete_observations: Estimate(1.0),
        completeness_floor=0.5,
    )
    return replace(metric, **changes)


def valid_eval(**changes: object) -> Eval:
    evaluation = Eval(
        name="made-up",
        cases=(Case("case-1", 1), Case("case-2", 2)),
        runs=2,
        responses=(ResponseSpec("a", Here), ResponseSpec("b", Here)),
        process_completed=lambda returned: True,
        metrics=(metric_named("first"),),
    )
    return replace(evaluation, **changes)


def plans(*observations: PlannedObservation) -> PlanObservations:
    return lambda cases, runs: list(observations)


def gathering(run: int, case_id: str, name: str) -> frozenset[ResponseAddress]:
    return frozenset({ResponseAddress(run, case_id, name)})


def test_a_valid_eval_is_planned_with_one_observation_per_case_per_run() -> None:
    plan = plan_read(valid_eval(), SETTINGS)

    planned = plan.planned_observations["first"]
    assert len({observation.id for observation in planned}) == 4
    assert sorted(sorted(astuple(a) for a in o.gathers) for o in planned) == [
        [(run, case_id, "a"), (run, case_id, "b")]
        for run in (1, 2)
        for case_id in ("case-1", "case-2")
    ]


@pytest.mark.parametrize(
    "broken",
    [
        {"runs": 0},
        {"cases": ()},
        {"cases": (Case("same", 1), Case("same", 2))},
        {"responses": ()},
        {"responses": (ResponseSpec("a", Here), ResponseSpec("a", Here))},
        {"metrics": (metric_named("same"), metric_named("same"))},
        {"metrics": (metric_named("m", completeness_floor=1.2),)},
        {"metrics": (metric_named("m", completeness_floor=-0.1),)},
        {"metrics": (metric_named("m", plan_observations=plans()),)},
        {"metrics": (metric_named("m", calculate=None),)},
        {"metrics": (metric_named("m", scorer=lambda complete_observation: 1.0),)},
        {
            "metrics": (
                metric_named("m", calculate=None, scorer=float, bar=BAR_AT_OR_BELOW),
            )
        },
    ],
    ids=[
        "no run",
        "no case",
        "two cases with one id",
        "no response",
        "two responses with one name",
        "two metrics with one name",
        "a floor above 1",
        "a floor below 0",
        "a metric that plans no observation",
        "a metric with no scorer and no calculation",
        "a metric with a scorer and a calculation",
        "a metric with a scorer and a bar at or below",
    ],
)
def test_an_eval_that_breaks_a_rule_is_refused(broken: dict[str, object]) -> None:
    with pytest.raises(EvalDefinitionError):
        plan_read(valid_eval(**broken), SETTINGS)


def test_a_scorer_with_a_bar_on_the_lower_bound_is_planned() -> None:
    metric = metric_named("m", calculate=None, scorer=float, bar=LOWER_BAR)

    plan = plan_read(valid_eval(metrics=(metric,)), SETTINGS)

    assert list(plan.planned_observations) == ["m"]


def test_a_calculation_with_a_bar_at_or_below_is_planned() -> None:
    # A calculation gives no scores, so a number such as a false positive rate keeps
    # a bar that it must stay under.
    metric = metric_named("m", bar=BAR_AT_OR_BELOW)

    plan = plan_read(valid_eval(metrics=(metric,)), SETTINGS)

    assert list(plan.planned_observations) == ["m"]


def test_the_refusal_of_a_scorer_with_a_bar_at_or_below_says_what_to_do() -> None:
    metric = metric_named("m", calculate=None, scorer=float, bar=BAR_AT_OR_BELOW)

    with pytest.raises(EvalDefinitionError, match="score the good outcome as 1"):
        plan_read(valid_eval(metrics=(metric,)), SETTINGS)


@pytest.mark.parametrize(
    "observations",
    [
        (
            PlannedObservation("same", gathering(1, "case-1", "a")),
            PlannedObservation("same", gathering(2, "case-1", "a")),
        ),
        (PlannedObservation("empty", frozenset()),),
        (PlannedObservation("run 3 of 2", gathering(3, "case-1", "a")),),
        (PlannedObservation("run 0", gathering(0, "case-1", "a")),),
        (PlannedObservation("unknown case", gathering(1, "case-9", "a")),),
        (PlannedObservation("unknown response", gathering(1, "case-1", "z")),),
    ],
    ids=lambda observations: observations[0].id,
)
def test_planned_observations_that_break_a_rule_are_refused(
    observations: tuple[PlannedObservation, ...],
) -> None:
    metric = metric_named("m", plan_observations=plans(*observations))
    with pytest.raises(EvalDefinitionError):
        plan_read(valid_eval(metrics=(metric,)), SETTINGS)


@pytest.mark.parametrize(
    "settings",
    [
        ReadSettings(time_out_seconds=0.0, retries=0),
        ReadSettings(time_out_seconds=float("nan"), retries=0),
        ReadSettings(time_out_seconds=float("inf"), retries=0),
        ReadSettings(time_out_seconds=1.0, retries=-1),
    ],
    ids=[
        "a time-out of 0",
        "a time-out that is not a number",
        "a time-out with no end",
        "fewer than 0 retries",
    ],
)
def test_settings_that_break_a_rule_are_refused(settings: ReadSettings) -> None:
    with pytest.raises(EvalDefinitionError):
        plan_read(valid_eval(), settings)


def test_a_floor_of_0_or_1_and_no_retries_are_accepted() -> None:
    for floor in (0.0, 1.0):
        metric = metric_named("m", completeness_floor=floor)
        plan_read(valid_eval(metrics=(metric,)), SETTINGS)


def test_a_metric_is_asked_for_its_plan_once_with_the_cases_and_the_runs_only() -> None:
    calls: list[tuple[Sequence[Case], int]] = []

    def plan(cases: Sequence[Case], runs: int) -> Sequence[PlannedObservation]:
        calls.append((cases, runs))
        return [PlannedObservation("one", gathering(1, "case-1", "a"))]

    evaluation = valid_eval(metrics=(metric_named("m", plan_observations=plan),))
    plan_read(evaluation, SETTINGS)

    assert calls == [(evaluation.cases, 2)]


def test_the_minimum_count_criterion_is_met_at_the_count_and_not_below_it() -> None:
    criterion = at_least_complete_observations(2)
    complete = Observation("any", ObservationState.COMPLETE, {}, frozenset(), {})

    assert criterion.is_met([complete, complete])
    assert not criterion.is_met([complete])
