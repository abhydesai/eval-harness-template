"""One read of each example eval, with its report printed and a gate on its bars.

`uv run --group entailment python -m example` runs it. The group holds the packages of
the entailment model, which `uv run` alone does not install. It ends with exit code 1
when a metric misses its bar, so a CI job that runs it fails.
"""

from eval_harness.gate_read import gate_read
from eval_harness.render_read_report import render_read_report
from eval_harness.run_read import run_read
from eval_harness.swap_points import ReadSettings
from example.answer_is_entailed import answer_is_entailed, load_entailment_model
from example.end_result_correctness_eval import (
    AnswerMatches,
    end_result_correctness_eval,
)
from example.recorded_agent import load_agent_tasks, replay_recorded_outputs
from example.tool_call_accuracy_eval import tool_call_accuracy_eval

# A recorded output comes back at once, so the time-out is short and nothing is retried.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)


def main(answer_matches: AnswerMatches | None = None) -> None:
    """Run the two evals on the recorded outputs, print both reports, and gate them.

    The check of an answer is the entailment model unless another is given, as the
    tests give one that needs no model.
    """
    tasks = load_agent_tasks()
    if answer_matches is None:
        answer_matches = answer_is_entailed(load_entailment_model())
    evals = (
        tool_call_accuracy_eval(tasks),
        end_result_correctness_eval(tasks, answer_matches),
    )
    # One read per eval. With a live agent, each read calls the agent once per task.
    reasons: list[str] = []
    for evaluation in evals:
        report = run_read(evaluation, replay_recorded_outputs(tasks), SETTINGS)
        print(render_read_report(report))
        print()
        reasons += [
            f"{report.eval_name}, {reason}" for reason in gate_read(report).reasons
        ]
    print("Gate: fail" if reasons else "Gate: pass")
    for reason in reasons:
        print(f"  {reason}")
    if reasons:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
