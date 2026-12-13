"""One read of each of the three example evals, each report printed, and a gate.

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
from example.judge_agreement_eval import (
    judge_agreement_eval,
    judge_as_the_system,
    load_labelled_pairs,
)
from example.recorded_agent import load_agent_tasks, replay_recorded_outputs
from example.tool_call_accuracy_eval import tool_call_accuracy_eval

# A recorded output comes back at once, so the time-out is short and nothing is retried.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)
# In the third read each call runs the entailment model on the CPU, which is slower.
SETTINGS_OF_THE_JUDGE = ReadSettings(time_out_seconds=60.0, retries=0)


def main(answer_matches: AnswerMatches | None = None) -> None:
    """Run the three evals, print their reports, and gate them on their bars.

    Two evals read the agent's recorded outputs, and the third evaluates the check of
    an answer that the second one uses.

    The check of an answer is the entailment model unless another is given, as the
    tests give one that needs no model.
    """
    tasks = load_agent_tasks()
    if answer_matches is None:
        answer_matches = answer_is_entailed(load_entailment_model())
    agent = replay_recorded_outputs(tasks)
    # One read per eval, each with its system under test. With a live agent, each of
    # the first two reads calls the agent once per task.
    judge = judge_as_the_system(answer_matches)
    reads = (
        (tool_call_accuracy_eval(tasks), agent, SETTINGS),
        (end_result_correctness_eval(tasks, answer_matches), agent, SETTINGS),
        (judge_agreement_eval(load_labelled_pairs()), judge, SETTINGS_OF_THE_JUDGE),
    )
    reasons: list[str] = []
    for evaluation, system, settings in reads:
        report = run_read(evaluation, system, settings)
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
