"""A read, or a comparison of two reads, turned into pass or fail for a CI job."""

from dataclasses import dataclass

from eval_harness.compare_reads import ReadComparison
from eval_harness.measurement_states import Outcome
from eval_harness.run_read import ReadReport

# A p-value below this level is taken as a difference that is not chance.
USUAL_LEVEL = 0.05


@dataclass(frozen=True)
class GateResult:
    """Whether the gate passed, and each reason it did not."""

    passed: bool
    reasons: tuple[str, ...]  # empty when passed


def gate_read(report: ReadReport) -> GateResult:
    """Fail when a metric with a bar misses it, or has no number to compare.

    A metric with no bar has no target, so it cannot fail the gate.
    """
    reasons = []
    for metric in report.metric_reports:
        if not metric.has_bar:
            continue
        if metric.outcome is not Outcome.EVALUABLE:
            reasons.append(
                f"{metric.metric_name}: {metric.outcome.value}, "
                "so it has no number to compare with its target"
            )
        elif not metric.bar_met:
            reasons.append(f"{metric.metric_name}: {metric.against_target}")
    return GateResult(passed=not reasons, reasons=tuple(reasons))


def gate_comparison(comparison: ReadComparison, level: float = USUAL_LEVEL) -> GateResult:
    """Fail when a metric got worse than the baseline by more than chance.

    A metric fails when more of its pairs went from pass to fail than from fail to
    pass and the p-value of the comparison is below the level. A metric whose
    comparison has no p-value cannot fail: its scores are not 0 or 1, or two of its
    pairs share a case. At the usual level, fewer than six changed pairs cannot fail.
    """
    if not 0 < level < 1:
        raise ValueError("the level is above 0 and below 1")
    reasons = []
    for metric in comparison.metrics:
        worse, better = len(metric.pass_to_fail), len(metric.fail_to_pass)
        if metric.p_value is not None and worse > better and metric.p_value < level:
            # Both numbers in full: a rounded p-value can print as equal to the level,
            # or above it.
            reasons.append(
                f"{metric.metric_name}: {worse} went from pass to fail and {better} "
                f"from fail to pass, with a p-value of {metric.p_value!r}, "
                f"below the level of {level!r}"
            )
    return GateResult(passed=not reasons, reasons=tuple(reasons))
