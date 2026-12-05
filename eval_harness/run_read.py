"""The one entry point: plan a read, call the system, and report every metric."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from eval_harness.assemble_observations import assemble_observations
from eval_harness.collect_responses import collect_responses
from eval_harness.eval_definition import Eval
from eval_harness.measurement_states import Response, ResponseAddress, SeedStatus
from eval_harness.plan_read import plan_read
from eval_harness.report_metric import MetricReport, report_metric
from eval_harness.swap_points import ReadSettings, StopCheck, SystemUnderTest, never_stop


@dataclass(frozen=True)
class ReadReport:
    """What one read gives: every response, every seed's status and every metric."""

    eval_name: str
    responses: Mapping[ResponseAddress, Response]
    seed_statuses: Mapping[tuple[int, str], SeedStatus]  # by run and seed id
    seed_status_counts: Mapping[SeedStatus, int]
    metric_reports: tuple[MetricReport, ...]


def run_read(
    evaluation: Eval,
    system: SystemUnderTest,
    settings: ReadSettings,
    should_stop: StopCheck = never_stop,
) -> ReadReport:
    """Run one read of the eval on the system, and report each of its metrics.

    An error raised by the eval's own code is not caught here or below: a reader,
    `process_completed`, `plan_observations`, a calculation or a criterion that raises
    ends the read with that error. Only the errors of the system under test become
    states, in `call_with_time_out`.
    """
    plan = plan_read(evaluation, settings)
    collected = collect_responses(plan, system, should_stop)
    metric_reports = tuple(
        report_metric(
            metric,
            assemble_observations(
                plan.planned_observations[metric.name], collected.responses
            ),
        )
        for metric in evaluation.metrics
    )
    counts = Counter(collected.seed_statuses.values())
    return ReadReport(
        eval_name=evaluation.name,
        responses=collected.responses,
        seed_statuses=collected.seed_statuses,
        # All three statuses, those of no seed included. Read-only, as the rest is.
        seed_status_counts=MappingProxyType(
            {status: counts[status] for status in SeedStatus}
        ),
        metric_reports=metric_reports,
    )
