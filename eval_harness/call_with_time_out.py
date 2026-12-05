"""One call to the system under test, under the time-out, and what it can give back."""

from dataclasses import dataclass
from queue import Empty, SimpleQueue
from threading import Thread

from eval_harness.eval_definition import Seed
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
    """The seed was never sent, because the read had stopped."""


CallResult = Returned | Raised | TimedOut | NotSent


def call_with_time_out(
    system: SystemUnderTest, seed: Seed, time_out_seconds: float
) -> CallResult:
    """Send one seed to the system, and wait for it no longer than the time-out."""
    results: SimpleQueue[CallResult] = SimpleQueue()

    def send() -> None:
        try:
            results.put(Returned(system(seed)))
        # Any error of the system is a result of the call, so every one is caught,
        # `SystemExit` included: nothing else handles an error on this thread, and an
        # uncaught one would be read below as a time-out.
        except BaseException as error:  # noqa: BLE001
            results.put(Raised(f"{type(error).__name__}: {error}"))

    # A daemon thread, so a call that never returns does not keep the program alive.
    Thread(target=send, daemon=True).start()
    try:
        return results.get(timeout=time_out_seconds)
    except Empty:
        # The call runs on. Its late answer goes into a queue that is not read again.
        return TimedOut()
