"""The loop over runs and seeds that calls the system, with the retries and the stop."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from eval_harness.call_with_time_out import CallResult, NotSent, call_with_time_out
from eval_harness.eval_definition import Seed
from eval_harness.measurement_states import (
    FAILURE_STATES,
    Response,
    ResponseAddress,
    SeedStatus,
)
from eval_harness.plan_read import ReadPlan
from eval_harness.read_responses import read_responses, seed_status
from eval_harness.swap_points import StopCheck, SystemUnderTest


@dataclass(frozen=True)
class Collected:
    """Every response of a read, and every seed's status in every run."""

    responses: Mapping[ResponseAddress, Response]
    seed_statuses: Mapping[tuple[int, str], SeedStatus]  # by run and seed id


@dataclass(frozen=True)
class _SeedInOneRun:
    status: SeedStatus
    responses: tuple[Response, ...]


class _FinalStop:
    """Asks the stop check until it first says stop, and holds that answer after."""

    def __init__(self, should_stop: StopCheck) -> None:
        self._should_stop = should_stop
        self._stopped = False

    def __call__(self) -> bool:
        self._stopped = self._stopped or self._should_stop()
        return self._stopped


def collect_responses(
    plan: ReadPlan, system: SystemUnderTest, should_stop: StopCheck
) -> Collected:
    """Send every seed in every run until a stop, and read what each call gave back."""
    # A stop is final, so a stop check that goes back to false cannot restart the read.
    stopped = _FinalStop(should_stop)
    responses: dict[ResponseAddress, Response] = {}
    seed_statuses: dict[tuple[int, str], SeedStatus] = {}
    for run in range(1, plan.evaluation.runs + 1):
        for seed in plan.evaluation.seeds:
            collected = _collect_seed(plan, system, run, seed, stopped)
            seed_statuses[run, seed.id] = collected.status
            for response in collected.responses:
                responses[response.address] = response
    # Read-only, so that assembly and the report work from what the calls gave.
    return Collected(MappingProxyType(responses), MappingProxyType(seed_statuses))


def _collect_seed(
    plan: ReadPlan, system: SystemUnderTest, run: int, seed: Seed, stopped: _FinalStop
) -> _SeedInOneRun:
    """Call the system for one seed, again while an attempt fails, and keep the last."""
    if stopped():
        return _read(plan, run, seed, NotSent())
    retries_left = plan.settings.retries
    while True:
        result = call_with_time_out(system, seed, plan.settings.time_out_seconds)
        attempt = _read(plan, run, seed, result)
        failed = any(response.state in FAILURE_STATES for response in attempt.responses)
        if not failed or retries_left == 0 or stopped():
            return attempt
        retries_left -= 1


def _read(plan: ReadPlan, run: int, seed: Seed, call_result: CallResult) -> _SeedInOneRun:
    evaluation = plan.evaluation
    status = seed_status(call_result, evaluation.process_completed)
    return _SeedInOneRun(
        status, read_responses(evaluation.responses, run, seed, call_result, status)
    )
