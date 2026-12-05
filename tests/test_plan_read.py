"""Rules 1 and 2: the check of an eval before any call, and the planned observations."""

from collections.abc import Sequence
from dataclasses import astuple, replace

import pytest

from eval_harness.eval_definition import (
    Estimate,
    Eval,
    Here,
    Metric,
    PlannedObservation,
    PlanObservations,
    ResponseSpec,
    Seed,
    at_least_complete_observations,
    one_observation_per_seed_per_run,
)
from eval_harness.measurement_states import (
    Observation,
    ObservationState,
    ResponseAddress,
)
from eval_harness.plan_read import EvalDefinitionError, plan_read
from eval_harness.swap_points import ReadSettings

SETTINGS = ReadSettings(time_out_seconds=1.0, retries=0)


def metric_named(name: str, **changes: object) -> Metric:
    metric = Metric(
        name=name,
        plan_observations=one_observation_per_seed_per_run(["a", "b"]),
        calculate=lambda complete_observations: Estimate(1.0),
        completeness_floor=0.5,
    )
    return replace(metric, **changes)


def valid_eval(**changes: object) -> Eval:
    evaluation = Eval(
        name="made-up",
        seeds=(Seed("seed-1", 1), Seed("seed-2", 2)),
        runs=2,
        responses=(ResponseSpec("a", Here), ResponseSpec("b", Here)),
        process_completed=lambda returned: True,
        metrics=(metric_named("first"),),
    )
    return replace(evaluation, **changes)


def plans(*observations: PlannedObservation) -> PlanObservations:
    return lambda seeds, runs: list(observations)


def gathering(run: int, seed_id: str, name: str) -> frozenset[ResponseAddress]:
    return frozenset({ResponseAddress(run, seed_id, name)})


def test_a_valid_eval_is_planned_with_one_observation_per_seed_per_run() -> None:
    plan = plan_read(valid_eval(), SETTINGS)

    planned = plan.planned_observations["first"]
    assert len({observation.id for observation in planned}) == 4
    assert sorted(sorted(astuple(a) for a in o.gathers) for o in planned) == [
        [(run, seed_id, "a"), (run, seed_id, "b")]
        for run in (1, 2)
        for seed_id in ("seed-1", "seed-2")
    ]


@pytest.mark.parametrize(
    "broken",
    [
        {"runs": 0},
        {"seeds": ()},
        {"seeds": (Seed("same", 1), Seed("same", 2))},
        {"responses": ()},
        {"responses": (ResponseSpec("a", Here), ResponseSpec("a", Here))},
        {"metrics": (metric_named("same"), metric_named("same"))},
        {"metrics": (metric_named("m", completeness_floor=1.2),)},
        {"metrics": (metric_named("m", completeness_floor=-0.1),)},
        {"metrics": (metric_named("m", plan_observations=plans()),)},
    ],
    ids=[
        "no run",
        "no seed",
        "two seeds with one id",
        "no response",
        "two responses with one name",
        "two metrics with one name",
        "a floor above 1",
        "a floor below 0",
        "a metric that plans no observation",
    ],
)
def test_an_eval_that_breaks_a_rule_is_refused(broken: dict[str, object]) -> None:
    with pytest.raises(EvalDefinitionError):
        plan_read(valid_eval(**broken), SETTINGS)


@pytest.mark.parametrize(
    "observations",
    [
        (
            PlannedObservation("same", gathering(1, "seed-1", "a")),
            PlannedObservation("same", gathering(2, "seed-1", "a")),
        ),
        (PlannedObservation("empty", frozenset()),),
        (PlannedObservation("run 3 of 2", gathering(3, "seed-1", "a")),),
        (PlannedObservation("run 0", gathering(0, "seed-1", "a")),),
        (PlannedObservation("unknown seed", gathering(1, "seed-9", "a")),),
        (PlannedObservation("unknown response", gathering(1, "seed-1", "z")),),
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


def test_a_metric_is_asked_for_its_plan_once_with_the_seeds_and_the_runs_only() -> None:
    calls: list[tuple[Sequence[Seed], int]] = []

    def plan(seeds: Sequence[Seed], runs: int) -> Sequence[PlannedObservation]:
        calls.append((seeds, runs))
        return [PlannedObservation("one", gathering(1, "seed-1", "a"))]

    evaluation = valid_eval(metrics=(metric_named("m", plan_observations=plan),))
    plan_read(evaluation, SETTINGS)

    assert calls == [(evaluation.seeds, 2)]


def test_the_minimum_count_criterion_is_met_at_the_count_and_not_below_it() -> None:
    criterion = at_least_complete_observations(2)
    complete = Observation("any", ObservationState.COMPLETE, {}, frozenset())

    assert criterion.is_met([complete, complete])
    assert not criterion.is_met([complete])
