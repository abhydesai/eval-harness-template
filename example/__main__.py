"""One read of each example eval, with its report printed.

`uv run --group entailment python -m example` runs it. The group holds the packages of
the entailment model, which `uv run` alone does not install.
"""

from eval_harness.render_read_report import render_read_report
from eval_harness.run_read import run_read
from eval_harness.swap_points import ReadSettings
from example.answer_is_entailed import answer_is_entailed, load_entailment_model
from example.end_result_correctness_eval import end_result_correctness_eval
from example.recorded_agent import load_agent_tasks, replay_recorded_outputs
from example.tool_call_accuracy_eval import tool_call_accuracy_eval

# A recorded output comes back at once, so the time-out is short and nothing is retried.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)


def main() -> None:
    """Run the two evals on the recorded outputs and print both reports."""
    tasks = load_agent_tasks()
    answer_matches = answer_is_entailed(load_entailment_model())
    evals = (
        tool_call_accuracy_eval(tasks),
        end_result_correctness_eval(tasks, answer_matches),
    )
    # One read per eval. With a live agent, each read calls the agent once per task.
    for evaluation in evals:
        report = run_read(evaluation, replay_recorded_outputs(tasks), SETTINGS)
        print(render_read_report(report))
        print()


if __name__ == "__main__":
    main()
