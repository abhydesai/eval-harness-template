"""A read report as JSON text, and the read report that such text holds."""

import json
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from eval_harness.measurement_states import (
    CaseStatus,
    Outcome,
    Response,
    ResponseAddress,
    ResponseState,
)
from eval_harness.report_metric import CountAndShare, MetricReport
from eval_harness.run_read import ReadReport, count_case_statuses

# The number of this layout of the text. A change to the layout takes the next number.
FORMAT = 1


def read_report_to_json(report: ReadReport) -> str:
    """Give the read report as JSON text, which `read_report_from_json` reads back.

    A response's value is saved as it is, so it must be a JSON value: none, true or
    false, a number, text, a list of JSON values, or a dict of them with text keys.
    """
    saved = {
        "format": FORMAT,
        "eval_name": report.eval_name,
        "responses": [_response_to_json(r) for r in report.responses.values()],
        # The counts of the statuses are not saved. They are counted again on reading.
        "case_statuses": [
            {"run": run, "case_id": case_id, "status": status.value}
            for (run, case_id), status in report.case_statuses.items()
        ],
        "metric_reports": [_metric_report_to_json(m) for m in report.metric_reports],
    }
    # A number that is not finite, in a score or a value, is refused: JSON has none.
    return json.dumps(saved, indent=2, allow_nan=False)


def read_report_from_json(text: str) -> ReadReport:
    """Give the read report held in text that `read_report_to_json` wrote.

    Text of another format number is refused. Beyond that the text is trusted to be
    what this module wrote: a missing key or an unknown state raises as Python does.
    """
    saved = json.loads(text)
    if not isinstance(saved, dict) or saved.get("format") != FORMAT:
        raise ValueError(f"the text is not a saved read of format {FORMAT}")
    responses = [_response_from_json(response) for response in saved["responses"]]
    case_statuses = {
        (status["run"], status["case_id"]): CaseStatus(status["status"])
        for status in saved["case_statuses"]
    }
    # Read-only, as the report of `run_read` is.
    return ReadReport(
        eval_name=saved["eval_name"],
        responses=MappingProxyType({r.address: r for r in responses}),
        case_statuses=MappingProxyType(case_statuses),
        case_status_counts=count_case_statuses(case_statuses),
        metric_reports=tuple(
            _metric_report_from_json(metric) for metric in saved["metric_reports"]
        ),
    )


def _response_to_json(response: Response) -> dict[str, Any]:
    address = response.address
    if not _reads_back_equal(response.value):
        raise ValueError(
            f"the value of the response {address.name!r} of the case "
            f"{address.case_id!r} in run {address.run} is not a JSON value"
        )
    return {
        "run": address.run,
        "case_id": address.case_id,
        "name": address.name,
        "state": response.state.value,
        "value": response.value,
        "kind": response.kind,
    }


def _reads_back_equal(value: object) -> bool:
    # A tuple reads back as a list and a number key as text, so neither is equal.
    try:
        return bool(json.loads(json.dumps(value, allow_nan=False)) == value)
    except (TypeError, ValueError):
        return False


def _response_from_json(saved: Mapping[str, Any]) -> Response:
    return Response(
        ResponseAddress(saved["run"], saved["case_id"], saved["name"]),
        ResponseState(saved["state"]),
        saved["value"],
        saved["kind"],
    )


def _metric_report_to_json(report: MetricReport) -> dict[str, Any]:
    return {
        "metric_name": report.metric_name,
        "outcome": report.outcome.value,
        "number": report.number,
        "lower_bound": report.lower_bound,
        "against_target": report.against_target,
        "scores": dict(report.scores),
        "score_reasons": dict(report.score_reasons),
        "completeness": report.completeness,
        "completeness_floor": report.completeness_floor,
        "planned_count": report.planned_count,
        "complete_count": report.complete_count,
        "complete_with_none_succeeded_count": report.complete_with_none_succeeded_count,
        "degraded": _count_and_share_to_json(report.degraded),
        "absent": _count_and_share_to_json(report.absent),
        "response_failures": {
            state.value: count for state, count in report.response_failures.items()
        },
        # A JSON key is text, so each state and kind is an entry of a list.
        "response_failure_kinds": [
            {"state": state.value, "kind": kind, "count": count}
            for (state, kind), count in report.response_failure_kinds.items()
        ],
    }


def _metric_report_from_json(saved: Mapping[str, Any]) -> MetricReport:
    return MetricReport(
        metric_name=saved["metric_name"],
        outcome=Outcome(saved["outcome"]),
        number=saved["number"],
        lower_bound=saved["lower_bound"],
        against_target=saved["against_target"],
        scores=MappingProxyType(saved["scores"]),
        score_reasons=MappingProxyType(saved["score_reasons"]),
        completeness=saved["completeness"],
        completeness_floor=saved["completeness_floor"],
        planned_count=saved["planned_count"],
        complete_count=saved["complete_count"],
        complete_with_none_succeeded_count=saved["complete_with_none_succeeded_count"],
        degraded=CountAndShare(**saved["degraded"]),
        absent=CountAndShare(**saved["absent"]),
        response_failures=MappingProxyType(
            {
                ResponseState(state): count
                for state, count in saved["response_failures"].items()
            }
        ),
        response_failure_kinds=MappingProxyType(
            {
                (ResponseState(entry["state"]), entry["kind"]): entry["count"]
                for entry in saved["response_failure_kinds"]
            }
        ),
    )


def _count_and_share_to_json(count_and_share: CountAndShare) -> dict[str, Any]:
    return {"count": count_and_share.count, "share": count_and_share.share}
