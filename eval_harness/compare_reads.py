"""Two reads of one eval compared: for each metric, the scores that changed."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import comb
from statistics import mean

from eval_harness.report_metric import MetricReport
from eval_harness.run_read import ReadReport

PASS, FAIL = 1.0, 0.0


@dataclass(frozen=True)
class MetricComparison:
    """What changed in one metric's scores from the baseline read to the candidate read.

    A pair is an observation that has a score in both reads, found by its id.
    """

    metric_name: str
    paired_count: int
    # The mean over the pairs of the candidate's score less the baseline's
    mean_difference: float | None  # none with no pair
    # The ids of the pairs whose score went from 0 to 1, and from 1 to 0. Both are
    # empty unless every paired score is 0 or 1.
    fail_to_pass: tuple[str, ...]
    pass_to_fail: tuple[str, ...]
    # The probability of a split of the changed pairs at least this uneven, if a change
    # were as likely one way as the other. None when the test does not apply.
    p_value: float | None
    # The ids of the observations with a score in one read only
    only_in_baseline: tuple[str, ...]
    only_in_candidate: tuple[str, ...]


@dataclass(frozen=True)
class ReadComparison:
    """A candidate read against a baseline read of the same eval, metric by metric."""

    eval_name: str
    metrics: tuple[MetricComparison, ...]


def compare_reads(baseline: ReadReport, candidate: ReadReport) -> ReadComparison:
    """Compare two reads of the same eval on the same cases, one metric at a time.

    The two reads must have the same eval name and the same metrics, by name.
    """
    names_of_baseline = [report.metric_name for report in baseline.metric_reports]
    names_of_candidate = [report.metric_name for report in candidate.metric_reports]
    if baseline.eval_name != candidate.eval_name:
        raise ValueError(
            f"the reads are of two evals: {baseline.eval_name!r} "
            f"and {candidate.eval_name!r}"
        )
    if sorted(names_of_baseline) != sorted(names_of_candidate):
        raise ValueError("the two reads do not have the same metrics")
    of_candidate = {report.metric_name: report for report in candidate.metric_reports}
    return ReadComparison(
        eval_name=baseline.eval_name,
        metrics=tuple(
            _compare_metric(report, of_candidate[report.metric_name])
            for report in baseline.metric_reports
        ),
    )


def _compare_metric(baseline: MetricReport, candidate: MetricReport) -> MetricComparison:
    paired = [id for id in baseline.scores if id in candidate.scores]
    for id in paired:
        if baseline.cases_of_scores[id] != candidate.cases_of_scores[id]:
            raise ValueError(
                f"the observation {id!r} of {baseline.metric_name!r} "
                "does not gather the same cases in the two reads"
            )
    differences = [candidate.scores[id] - baseline.scores[id] for id in paired]
    pass_or_fail = all(
        scores[id] in (PASS, FAIL)
        for scores in (baseline.scores, candidate.scores)
        for id in paired
    )
    fail_to_pass = tuple(
        id for id, difference in zip(paired, differences, strict=True) if difference > 0
    )
    pass_to_fail = tuple(
        id for id, difference in zip(paired, differences, strict=True) if difference < 0
    )
    tested = pass_or_fail and _no_two_share_a_case(paired, baseline.cases_of_scores)
    return MetricComparison(
        metric_name=baseline.metric_name,
        paired_count=len(paired),
        mean_difference=mean(differences) if paired else None,
        fail_to_pass=fail_to_pass if pass_or_fail else (),
        pass_to_fail=pass_to_fail if pass_or_fail else (),
        p_value=(
            p_value_of_changes(len(fail_to_pass), len(pass_to_fail)) if tested else None
        ),
        only_in_baseline=tuple(
            id for id in baseline.scores if id not in candidate.scores
        ),
        only_in_candidate=tuple(
            id for id in candidate.scores if id not in baseline.scores
        ),
    )


def _no_two_share_a_case(
    paired: list[str], cases_of_scores: Mapping[str, tuple[str, ...]]
) -> bool:
    """Whether the pairs are independent: there is one, and no case is in two of them.

    With one observation per case per run and several runs, the runs of one case are
    several pairs that share the case, and the test does not apply.
    """
    cases = [case for id in paired for case in cases_of_scores[id]]
    return bool(paired) and len(cases) == len(set(cases))


def p_value_of_changes(fail_to_pass: int, pass_to_fail: int) -> float:
    """Give the two-sided p-value of McNemar's exact test on the changed pairs.

    Under no real difference, a pair that changed went each way with a probability of
    one half. The p-value is the probability of a split at least as uneven as this one.
    It is 1 when no pair changed. A count below 0 is refused.
    """
    if fail_to_pass < 0 or pass_to_fail < 0:
        raise ValueError("a count of changed pairs is 0 or more")
    changed = fail_to_pass + pass_to_fail
    fewer = min(fail_to_pass, pass_to_fail)
    one_side = sum(comb(changed, k) for k in range(fewer + 1)) / 2**changed
    return min(1.0, 2 * one_side)
