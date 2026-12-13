"""One call to the system under test, under the time-out, and what it can give back."""

from dataclasses import dataclass
from queue import Empty, SimpleQueue
from threading import Thread

from eval_harness.eval_definition import Case
from eval_harness.swap_points import SystemUnderTest


# What one call gave back.
@dataclass(frozen=True)
class Returned:
    """The call returned, with this value."""

    value: object


@dataclass(frozen=True)
class Raised:
    """The call raised an error. The message holds the error's type and its text."""

    message: str


@dataclass(frozen=True)
class TimedOut:
    """The call was still running when its time-out passed."""


@dataclass(frozen=True)
class NotSent:
    """The case was never sent, because the read had stopped."""


CallResult = Returned | Raised | TimedOut | NotSent


def call_with_time_out(
    system: SystemUnderTest, case: Case, time_out_seconds: float
) -> CallResult:
    """Send one case to the system, and wait for it no longer than the time-out.

    The system is given a new plain `Case` that holds the case's id and input only, so
    `expected` is not in what the harness passes, whatever subclass the case is.

    Nothing the system does makes this raise. An error of the system is a result of the
    call, `Raised`, and so is a call that takes too long, `TimedOut`.

    The harness does not try to list the ways a call can fail, or to tell them apart.
    Every error is the one result `Raised`, with its type and text kept in the message.
    """
    results: SimpleQueue[CallResult] = SimpleQueue()
    # Built new and not with `dataclasses.replace`, which would keep a subclass of
    # `Case` and run its `__post_init__`, and that could put `expected` back.
    case_as_sent = Case(id=case.id, input=case.input)

    def send() -> None:
        try:
            results.put(Returned(system(case_as_sent)))
        # Deliberately broad, and the only place where the harness catches every error.
        # An error of the system, of any type, is a result of the call and not an error
        # of the read: rule 6 of docs/spec/harness.md gives Errored to every response.
        # `BaseException` and not `Exception` because this is a worker thread: nothing
        # above it handles what gets past here, and the wait below would then report a
        # time-out that did not happen.
        except BaseException as error:  # noqa: BLE001 - deliberately broad, see above
            results.put(Raised(f"{type(error).__name__}: {error}"))

    # A daemon thread, so a call that never returns does not keep the program alive.
    Thread(target=send, daemon=True).start()
    try:
        # The time-out is counted from this wait, which begins as the thread does.
        return results.get(timeout=time_out_seconds)
    except Empty:
        # The call runs on. Its late answer goes into a queue that is not read again.
        return TimedOut()
