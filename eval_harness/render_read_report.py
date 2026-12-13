"""A read report as text, with every line the measurement rules list for a metric."""

from eval_harness.measurement_states import CaseStatus
from eval_harness.report_metric import CountAndShare, MetricReport
from eval_harness.run_read import ReadReport


def render_read_report(report: ReadReport) -> str:
    """Give the report as text: the cases of the read, and then each metric."""
    counts = report.case_status_counts
    cases = (
        f"{counts[CaseStatus.COMPLETED]} completed, "
        f"{counts[CaseStatus.STARTED_NOT_COMPLETED]} started and not completed, "
        f"{counts[CaseStatus.NOT_STARTED]} not started"
    )
    lines = [f"Eval: {report.eval_name}", f"Cases, over all runs: {cases}"]
    for metric_report in report.metric_reports:
        lines.append("")
        lines.extend(_metric_lines(metric_report))
    return "\n".join(lines)


def _metric_lines(report: MetricReport) -> list[str]:
    lines = [f"Metric: {report.metric_name}", f"  Outcome: {report.outcome.value}"]
    if report.number is not None:
        lines.append(f"  Number: {report.number:.3f}")
    if report.lower_bound is not None:
        lines.append(f"  Lower bound of its interval: {report.lower_bound:.3f}")
    if report.against_target is not None:
        lines.append(f"  Against its target: {report.against_target}")
    completeness = (
        f"{report.completeness:.3f}, with {report.complete_count} of "
        f"{report.planned_count} planned observations Complete, "
        f"against a floor of {report.completeness_floor:.3f}"
    )
    failures = ", ".join(
        f"{state.value} {count}" for state, count in report.response_failures.items()
    )
    none_succeeded = report.complete_with_none_succeeded_count
    lines += [
        f"  Completeness: {completeness}",
        f"  Complete with no response Succeeded: {none_succeeded}",
        f"  Degraded: {_count_and_share(report.degraded)}",
        f"  Absent: {_count_and_share(report.absent)}",
        f"  Response failures: {failures}",
    ]
    for (state, kind), count in report.response_failure_kinds.items():
        lines.append(f"    {state.value}, {kind}: {count}")
    if report.scores:
        lines.append("  Score of each Complete observation:")
        for observation_id, score in report.scores.items():
            reason = report.score_reasons.get(observation_id)
            line = f"    {observation_id}: {score:.3f}"
            lines.append(line if reason is None else f"{line}, {reason}")
    return lines


def _count_and_share(count_and_share: CountAndShare) -> str:
    share = f"{count_and_share.share:.3f}"
    return f"{count_and_share.count}, a share of {share} of the planned observations"
