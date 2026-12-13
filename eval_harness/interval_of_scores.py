"""The standard error and the 95% interval of a mean of scores, with cases as the unit."""

from collections.abc import Sequence
from math import ceil, fsum, sqrt
from statistics import NormalDist, mean

# The interval is the normal approximation at 95%: the mean, and this many standard
# errors to each side of it. With few cases it is narrower than it should be.
STANDARD_ERRORS_AT_95_PERCENT = NormalDist().inv_cdf(0.975)

# The largest standard deviation scores of 1 for a pass and 0 for a fail can have.
LARGEST_DEVIATION_OF_PASS_OR_FAIL = 0.5


def standard_error_of_the_mean(scores_of_each_case: Sequence[Sequence[float]]) -> float:
    """Give the standard error of the mean of all the scores, from two or more cases.

    The scores of one case, one for each run, are not independent of each other: a case
    that fails in one run tends to fail in the next. So the unit is the case and not
    the score. Each case gives the sum of its scores less what the mean of all the
    scores would give it, and the standard error comes from those differences.

    When every case has the same number of scores, this is the standard deviation of
    the cases' own means, divided by the square root of the number of cases. With one
    score per case it is the usual standard error of a mean.
    """
    cases = len(scores_of_each_case)
    if cases < 2 or not all(scores_of_each_case):
        raise ValueError(
            "a standard error needs the scores of two or more cases, "
            "and one score or more of each"
        )
    every_score = [score for scores in scores_of_each_case for score in scores]
    mean_of_all = mean(every_score)
    squared_differences = fsum(
        (fsum(scores) - len(scores) * mean_of_all) ** 2 for scores in scores_of_each_case
    )
    # Divided by one less than the number of cases, as a sample's variance is.
    return sqrt(cases / (cases - 1) * squared_differences) / len(every_score)


def lower_bound_at_95_percent(number: float, standard_error: float) -> float:
    """Give the lower end of the 95% interval around a mean."""
    return number - STANDARD_ERRORS_AT_95_PERCENT * standard_error


def cases_needed_for_margin(
    margin: float, standard_deviation: float = LARGEST_DEVIATION_OF_PASS_OR_FAIL
) -> int:
    """Give the number of cases whose 95% interval reaches the margin to each side.

    It is for planning an eval with one run. The default deviation is the largest
    that pass or fail scores can have, so the number is enough whatever the pass rate.
    It is never below two, the fewest cases that give an interval.
    """
    if margin <= 0 or standard_deviation < 0:
        raise ValueError("the margin must be above 0, and the deviation 0 or more")
    cases = ceil((STANDARD_ERRORS_AT_95_PERCENT * standard_deviation / margin) ** 2)
    return max(cases, 2)
