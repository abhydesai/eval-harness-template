"""The check of an eval before any call, and each metric's planned observations."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from threading import TIMEOUT_MAX
from types import MappingProxyType

from eval_harness.eval_definition import Direction, Eval, Metric, PlannedObservation
from eval_harness.measurement_states import ResponseAddress
from eval_harness.swap_points import ReadSettings


class EvalDefinitionError(ValueError):
    """An eval or a read's settings break a rule that is checked before the read."""


@dataclass(frozen=True)
class ReadPlan:
    """A checked eval with its settings and every metric's planned observations."""

    evaluation: Eval
    settings: ReadSettings
    planned_observations: Mapping[str, tuple[PlannedObservation, ...]]  # by metric name


def plan_read(evaluation: Eval, settings: ReadSettings) -> ReadPlan:
    """Check the eval and the settings, and fix every metric's planned observations."""
    _check_settings(settings)
    _check_cases_runs_and_responses(evaluation)
    _require_distinct((metric.name for metric in evaluation.metrics), "metric name")
    case_ids = {case.id for case in evaluation.cases}
    names = {spec.name for spec in evaluation.responses}
    planned = {
        metric.name: _plan_metric(metric, evaluation, case_ids, names)
        for metric in evaluation.metrics
    }
    # Read-only, so that the planned observations stay fixed after the check.
    return ReadPlan(evaluation, settings, MappingProxyType(planned))


def _check_settings(settings: ReadSettings) -> None:
    # Written as "not within" so that a time-out that is not a number is refused too.
    # The upper end is the longest wait a thread can make: a longer one, infinity
    # included, would raise in `call_with_time_out` after the case was sent.
    if not 0 < settings.time_out_seconds <= TIMEOUT_MAX:
        raise EvalDefinitionError(
            f"the time-out must be above 0 and at most {TIMEOUT_MAX} seconds"
        )
    if settings.retries < 0:
        raise EvalDefinitionError("the retries must be 0 or more")


def _check_cases_runs_and_responses(evaluation: Eval) -> None:
    if evaluation.runs < 1:
        raise EvalDefinitionError("an eval has 1 or more runs")
    if not evaluation.cases:
        raise EvalDefinitionError("an eval has at least one case")
    if not evaluation.responses:
        raise EvalDefinitionError("an eval names at least one response")
    _require_distinct((case.id for case in evaluation.cases), "case id")
    _require_distinct((spec.name for spec in evaluation.responses), "response name")


def _require_distinct(values: Iterable[str], what: str) -> None:
    seen: set[str] = set()
    for value in values:
        if value in seen:
            raise EvalDefinitionError(f"the {what} {value!r} is used more than once")
        seen.add(value)


def _plan_metric(
    metric: Metric, evaluation: Eval, case_ids: set[str], names: set[str]
) -> tuple[PlannedObservation, ...]:
    """Call the metric's plan once, with the cases and the runs only, and check it."""
    if not 0.0 <= metric.completeness_floor <= 1.0:
        raise EvalDefinitionError(f"the floor of {metric.name!r} must be from 0 to 1")
    if (metric.scorer is None) == (metric.calculate is None):
        raise EvalDefinitionError(
            f"{metric.name!r} must have a scorer or a calculation, and not both"
        )
    # A score of 1 is the good outcome wherever scores are read: the comparison of two
    # reads takes a score that went from 1 to 0 as worse. A calculation has no scores,
    # so its bar can point either way.
    bar_wants_low = metric.bar is not None and (
        metric.bar.direction is Direction.AT_OR_BELOW
    )
    if metric.scorer is not None and bar_wants_low:
        raise EvalDefinitionError(
            f"{metric.name!r} has a scorer and a bar 'at or below': "
            "score the good outcome as 1 and set the bar 'at or above'"
        )
    planned = tuple(metric.plan_observations(evaluation.cases, evaluation.runs))
    if not planned:
        raise EvalDefinitionError(f"{metric.name!r} plans no observation")
    _require_distinct(
        (observation.id for observation in planned),
        f"observation id of {metric.name!r}",
    )
    for observation in planned:
        where = f"observation {observation.id!r} of {metric.name!r}"
        if not observation.gathers:
            raise EvalDefinitionError(f"{where} gathers no response")
        for address in observation.gathers:
            if not _is_in_the_eval(address, evaluation.runs, case_ids, names):
                raise EvalDefinitionError(f"{where} gathers {address}, not in the eval")
    return planned


def _is_in_the_eval(
    address: ResponseAddress, runs: int, case_ids: set[str], names: set[str]
) -> bool:
    return (
        1 <= address.run <= runs and address.case_id in case_ids and address.name in names
    )
