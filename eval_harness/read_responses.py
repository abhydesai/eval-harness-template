"""From what one call gave back to a case's status and the state of each response."""

from collections.abc import Sequence

from eval_harness.call_with_time_out import (
    CallResult,
    NotSent,
    Raised,
    Returned,
    TimedOut,
)
from eval_harness.eval_definition import (
    Case,
    DidNotComeBack,
    Finding,
    Here,
    LeftOutByTheSystem,
    NotHere,
    ProcessCompleted,
    ReportedError,
    ResponseSpec,
    WrongShape,
)
from eval_harness.measurement_states import (
    CaseStatus,
    Response,
    ResponseAddress,
    ResponseState,
)

TIME_OUT_KIND = "time-out"


def case_status(
    call_result: CallResult, process_completed: ProcessCompleted
) -> CaseStatus:
    """Give a case its status for one run from what its call gave back."""
    match call_result:
        case NotSent():
            return CaseStatus.NOT_STARTED
        case Returned(value) if process_completed(value):
            return CaseStatus.COMPLETED
        case _:
            return CaseStatus.STARTED_NOT_COMPLETED


def read_responses(
    specs: Sequence[ResponseSpec],
    run: int,
    case: Case,
    call_result: CallResult,
    case_status: CaseStatus,
) -> tuple[Response, ...]:
    """Give one response per spec, each in the state its own reader's report gives."""
    return tuple(
        _read_one(
            spec, ResponseAddress(run, case.id, spec.name), call_result, case_status
        )
        for spec in specs
    )


def _read_one(
    spec: ResponseSpec,
    address: ResponseAddress,
    call_result: CallResult,
    case_status: CaseStatus,
) -> Response:
    # Only a call that returned has something to read. For the other three, every
    # response of the call gets the same state, from what is known about the call.
    match call_result:
        case Returned(value):
            return _response_from_finding(address, spec.read(value), case_status)
        case Raised():
            return Response(address, ResponseState.ERRORED)
        case TimedOut():
            return Response(address, ResponseState.NOT_RETURNED, kind=TIME_OUT_KIND)
        case NotSent():
            return Response(address, ResponseState.NOT_REACHED)


def _response_from_finding(
    address: ResponseAddress, finding: Finding, case_status: CaseStatus
) -> Response:
    match finding:
        case Here(value):
            return Response(address, ResponseState.SUCCEEDED, value=value)
        case WrongShape(kind):
            return Response(address, ResponseState.MALFORMED, kind=kind)
        case ReportedError(kind):
            return Response(address, ResponseState.ERRORED, kind=kind)
        case LeftOutByTheSystem():
            return Response(address, ResponseState.SKIPPED)
        case DidNotComeBack(kind):
            return Response(address, ResponseState.NOT_RETURNED, kind=kind)
        case NotHere():
            # The reader saw no reason, so the case's two events give it: the process
            # ran to its end without the step, or something stopped it first.
            completed = case_status is CaseStatus.COMPLETED
            state = ResponseState.SKIPPED if completed else ResponseState.NOT_REACHED
            return Response(address, state)
        case _:
            # An error in the eval's own code, which ends the read. No state is made up.
            raise TypeError(
                f"the reader of {address.name!r} reported {finding!r}, not a finding"
            )
