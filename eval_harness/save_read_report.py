"""A read report as JSON text, and the read report that such text holds."""

import json
from collections.abc import Mapping
from math import isfinite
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

# The number of this layout of the text. A change to the layout takes the next number,
# once a version of the template holds the layout. No version holds this one yet.
FORMAT = 1


def read_report_to_json(report: ReadReport) -> str:
    """Give the read report as JSON text, which `read_report_from_json` reads back.

    A response's value is saved as it is, so it must be a JSON value: none, true or
    false, a finite number, text, a list of JSON values, or a dict of them with text
    keys. A metric's number, lower bound and scores must be finite too.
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
    # A number that is not finite, in a metric's report, is refused: JSON has none.
    return json.dumps(saved, indent=2, allow_nan=False)


def read_report_from_json(text: str) -> ReadReport:
    """Give the read report held in text that `read_report_to_json` wrote.

    Text of another format number is refused, and so is text that lacks a field: the
    layout of format 1 gained fields before the first version that holds it. Beyond
    that the text is trusted to be what this module wrote: an unknown state or a
    value of the wrong type raises as Python does.
    """
    saved = json.loads(text)
    # True equals 1 in Python, so the type is checked as well as the number.
    is_this_format = isinstance(saved, dict) and type(saved.get("format")) is int
    if not is_this_format or saved["format"] != FORMAT:
        raise ValueError(f"the text is not a saved read of format {FORMAT}")
    try:
        return _read_report_from_saved(saved)
    except KeyError as missing:
        raise ValueError(
            f"the saved read lacks the field {missing}: it was written by an earlier "
            "layout, so save the read again"
        ) from missing


def _read_report_from_saved(saved: Mapping[str, Any]) -> ReadReport:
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
    try:
        is_json_value = _is_json_value(response.value)
    except RecursionError:
        # A list or a dict that holds itself, or one nested deeper than Python follows.
        is_json_value = False
    if not is_json_value:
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


def _is_json_value(value: object) -> bool:
    """Whether the value reads back from JSON text as it is, with the same types."""
    # The types are compared exactly. A tuple would read back as a list, and a
    # member of an enum of text as plain text.
    if value is None or type(value) in (bool, int, str):
        return True
    if type(value) is float:
        return isfinite(value)
    if type(value) is list:
        return all(_is_json_value(item) for item in value)
    if type(value) is dict:
        return all(
            type(key) is str and _is_json_value(item) for key, item in value.items()
        )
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
        "has_bar": report.has_bar,
        "bar_met": report.bar_met,
        "scores": dict(report.scores),
        "score_reasons": dict(report.score_reasons),
        "cases_of_scores": {
            observation_id: list(cases)
            for observation_id, cases in report.cases_of_scores.items()
        },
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
        has_bar=saved["has_bar"],
        bar_met=saved["bar_met"],
        scores=MappingProxyType(saved["scores"]),
        score_reasons=MappingProxyType(saved["score_reasons"]),
        cases_of_scores=MappingProxyType(
            {
                observation_id: tuple(cases)
                for observation_id, cases in saved["cases_of_scores"].items()
            }
        ),
        completeness=saved["completeness"],
        completeness_floor=saved["completeness_floor"],
        planned_count=saved["planned_count"],
        complete_count=saved["complete_count"],
        complete_with_none_succeeded_count=saved["complete_with_none_succeeded_count"],
        degraded=_count_and_share_from_json(saved["degraded"]),
        absent=_count_and_share_from_json(saved["absent"]),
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


def _count_and_share_from_json(saved: Mapping[str, Any]) -> CountAndShare:
    return CountAndShare(count=saved["count"], share=saved["share"])
