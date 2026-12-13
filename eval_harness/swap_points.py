"""The types of the swap points, the read's settings, and the built stop check."""

from collections.abc import Callable
from dataclasses import dataclass

from eval_harness.eval_definition import Case

# It takes one case, without its `expected`, and returns whatever the eval's readers can
# read. It may raise, and it may take longer than the time-out.
SystemUnderTest = Callable[[Case], object]

# It returns true once the read is to stop. The harness does not ask it again after that.
StopCheck = Callable[[], bool]


@dataclass(frozen=True)
class ReadSettings:
    """What a read sets for its calls: the time-out of each attempt, and the retries."""

    time_out_seconds: float
    retries: int


def never_stop() -> bool:
    """The built stop check, which lets every read run to its end."""
    return False
