"""The loop over runs and cases that calls the system, with the retries and the stop."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from eval_harness.call_with_time_out import CallResult, NotSent, call_with_time_out
from eval_harness.eval_definition import Case
from eval_harness.measurement_states import (
    FAILURE_STATES,
    CaseStatus,
    Response,
    ResponseAddress,
)
from eval_harness.plan_read import ReadPlan
from eval_harness.read_responses import case_status, read_responses
from eval_harness.swap_points import StopCheck, SystemUnderTest


@dataclass(frozen=True)
class Collected:
    """Every response of a read, and every case's status in every run."""

    responses: Mapping[ResponseAddress, Response]
    case_statuses: Mapping[tuple[int, str], CaseStatus]  # by run and case id


@dataclass(frozen=True)
class _CaseInOneRun:
    status: CaseStatus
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
    """Send every case in every run until a stop, and read what each call gave back."""
    # A stop is final, so a stop check that goes back to false cannot restart the read.
    stopped = _FinalStop(should_stop)
    responses: dict[ResponseAddress, Response] = {}
    case_statuses: dict[tuple[int, str], CaseStatus] = {}
    for run in range(1, plan.evaluation.runs + 1):
        for case in plan.evaluation.cases:
            collected = _collect_case(plan, system, run, case, stopped)
            case_statuses[run, case.id] = collected.status
            for response in collected.responses:
                responses[response.address] = response
    # Read-only, so that assembly and the report work from what the calls gave.
    return Collected(MappingProxyType(responses), MappingProxyType(case_statuses))


def _collect_case(
    plan: ReadPlan, system: SystemUnderTest, run: int, case: Case, stopped: _FinalStop
) -> _CaseInOneRun:
    """Call the system for one case, again while an attempt fails, and keep the last."""
    if stopped():
        return _read(plan, run, case, NotSent())
    retries_left = plan.settings.retries
    while True:
        result = call_with_time_out(system, case, plan.settings.time_out_seconds)
        attempt = _read(plan, run, case, result)
        failed = any(response.state in FAILURE_STATES for response in attempt.responses)
        if not failed or retries_left == 0 or stopped():
            return attempt
        retries_left -= 1


def _read(plan: ReadPlan, run: int, case: Case, call_result: CallResult) -> _CaseInOneRun:
    evaluation = plan.evaluation
    status = case_status(call_result, evaluation.process_completed)
    return _CaseInOneRun(
        status, read_responses(evaluation.responses, run, case, call_result, status)
    )
