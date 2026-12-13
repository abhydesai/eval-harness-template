"""The one entry point: plan a read, call the system, and report every metric."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from eval_harness.assemble_observations import assemble_observations
from eval_harness.collect_responses import collect_responses
from eval_harness.eval_definition import Eval
from eval_harness.measurement_states import CaseStatus, Response, ResponseAddress
from eval_harness.plan_read import plan_read
from eval_harness.report_metric import MetricReport, report_metric
from eval_harness.swap_points import ReadSettings, StopCheck, SystemUnderTest, never_stop


@dataclass(frozen=True)
class ReadReport:
    """What one read gives: every response, every case's status and every metric."""

    eval_name: str
    responses: Mapping[ResponseAddress, Response]
    case_statuses: Mapping[tuple[int, str], CaseStatus]  # by run and case id
    case_status_counts: Mapping[CaseStatus, int]
    metric_reports: tuple[MetricReport, ...]


def run_read(
    evaluation: Eval,
    system: SystemUnderTest,
    settings: ReadSettings,
    should_stop: StopCheck = never_stop,
) -> ReadReport:
    """Run one read of the eval on the system, and report each of its metrics.

    An error raised by the eval's own code is not caught here or below: a reader,
    `process_completed`, `plan_observations`, a scorer, a calculation or a criterion
    that raises
    ends the read with that error. Only the errors of the system under test become
    states, in `call_with_time_out`.
    """
    plan = plan_read(evaluation, settings)
    collected = collect_responses(plan, system, should_stop)
    expected = {case.id: case.expected for case in evaluation.cases}
    metric_reports = tuple(
        report_metric(
            metric,
            assemble_observations(
                plan.planned_observations[metric.name], collected.responses, expected
            ),
        )
        for metric in evaluation.metrics
    )
    return ReadReport(
        eval_name=evaluation.name,
        responses=collected.responses,
        case_statuses=collected.case_statuses,
        case_status_counts=count_case_statuses(collected.case_statuses),
        metric_reports=metric_reports,
    )


def count_case_statuses(
    case_statuses: Mapping[tuple[int, str], CaseStatus],
) -> Mapping[CaseStatus, int]:
    """Count the cases in each status, over all runs."""
    counts = Counter(case_statuses.values())
    # All three statuses, those of no case included. Read-only, as the rest is.
    return MappingProxyType({status: counts[status] for status in CaseStatus})
