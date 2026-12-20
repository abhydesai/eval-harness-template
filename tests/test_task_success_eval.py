"""Rule 43: the eval of whole tasks gathers two responses into one observation."""

from eval_harness.measurement_states import Outcome, ResponseState
from eval_harness.report_metric import CountAndShare
from eval_harness.run_read import run_read
from eval_harness.swap_points import ReadSettings
from example.recorded_agent import (
    AgentTask,
    load_agent_tasks,
    replay_recorded_outputs,
)
from example.task_success_eval import task_success_eval
from tests.test_example_reads import judged_by_hand

SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)
TASKS = load_agent_tasks()


def test_a_task_counts_only_when_both_of_its_responses_can_be_used() -> None:
    report = run_read(
        task_success_eval(TASKS, judged_by_hand), replay_recorded_outputs(TASKS), SETTINGS
    )

    (metric,) = report.metric_reports
    assert metric.outcome is Outcome.EVALUABLE
    # Two of the eight tasks are Degraded: a tool reported an error in one, and a call
    # of the other cannot be read. That second task's answer is right, and the eval of
    # the answers alone counts it.
    assert (metric.planned_count, metric.complete_count) == (8, 6)
    assert metric.degraded == CountAndShare(count=2, share=0.25)
    assert "date-of-the-dentist-appointment, run 1" not in metric.scores
    # The task where the tool reported an error has both its responses among the
    # failures: the calls Errored, and the answer was Not reached.
    assert metric.response_failures == {
        ResponseState.ERRORED: 1,
        ResponseState.MALFORMED: 1,
        ResponseState.NOT_RETURNED: 0,
        ResponseState.NOT_REACHED: 1,
    }
    assert (metric.number, metric.has_bar) == (4 / 6, False)


def test_a_task_is_right_only_when_its_calls_and_its_answer_both_are() -> None:
    report = run_read(
        task_success_eval(TASKS, judged_by_hand), replay_recorded_outputs(TASKS), SETTINGS
    )

    (metric,) = report.metric_reports
    # One task has a wrong call and a wrong answer, and gives both reasons. The other
    # has a call it did not need and a right answer, so it gives the one reason.
    assert metric.score_reasons == {
        "train-fare-in-dollars, run 1": (
            "a call differs from the expected one; "
            "the answer does not give the expected answer"
        ),
        "two-hundred-euros-in-pounds, run 1": "2 calls made, 1 expected",
    }
    # No answer where none is expected, and no call: Skipped counts as right.
    assert metric.scores["book-a-flight-to-madrid, run 1"] == 1.0


def test_matching_calls_with_a_wrong_answer_score_0_with_the_answers_reason() -> None:
    call = {"tool": "get_weather", "parameters": {"city": "Faro"}}
    # The stand-in judge knows the recorded tasks' pairs only, so this answer is wrong.
    task = AgentTask(
        id="right calls, wrong answer",
        question="What is the weather in Faro?",
        expected_tool_calls=(call,),
        expected_answer="It is sunny in Faro.",
        recorded_output={
            "tool_calls": [call],
            "final_answer": "It is raining in Faro.",
            "finished": True,
        },
    )

    report = run_read(
        task_success_eval((task,), judged_by_hand),
        replay_recorded_outputs((task,)),
        SETTINGS,
    )

    (metric,) = report.metric_reports
    assert metric.scores == {"right calls, wrong answer, run 1": 0.0}
    assert metric.score_reasons == {
        "right calls, wrong answer, run 1": "the answer does not give the expected answer"
    }
