"""One read of each of the example's evals, each report printed, and a gate.

`uv run --group entailment python -m example` runs it. The group holds the packages of
the entailment model, which `uv run` alone does not install. It ends with exit code 1
when a metric misses its bar, so a CI job that runs it fails.
"""

from eval_harness.gate_read import gate_read
from eval_harness.render_read_report import render_read_report
from eval_harness.run_read import run_read
from eval_harness.swap_points import ReadSettings
from example.answer_is_entailed import answer_is_entailed, load_entailment_model
from example.citation_support_eval import citation_support_eval
from example.end_result_correctness_eval import (
    AnswerMatches,
    end_result_correctness_eval,
)
from example.judge_agreement_eval import (
    PASSAGE_PAIRS,
    judge_agreement_eval,
    judge_as_the_system,
    load_labelled_pairs,
)
from example.recorded_agent import load_agent_tasks, replay_recorded_outputs
from example.recorded_rag_application import (
    load_rag_records,
    replay_recorded_rag_outputs,
)
from example.sentence_is_supported import (
    SentenceIsSupported,
    keeping_its_results,
    sentence_is_supported,
)
from example.task_success_eval import task_success_eval
from example.tool_call_accuracy_eval import tool_call_accuracy_eval

# A recorded output comes back at once, so the time-out is short and nothing is retried.
SETTINGS = ReadSettings(time_out_seconds=5.0, retries=0)
# In a read of a judge each call runs the entailment model on the CPU, which is slower.
SETTINGS_OF_THE_JUDGE = ReadSettings(time_out_seconds=60.0, retries=0)


def main(
    answer_matches: AnswerMatches | None = None,
    is_supported: SentenceIsSupported | None = None,
) -> None:
    """Run the six evals, print their reports, and gate them on their bars.

    Two evals read an agent's recorded outputs, and the third evaluates the check of
    an answer that the second one uses. The fourth reads a RAG application's recorded
    answers, and the fifth evaluates the check of a cited sentence that it uses. The
    sixth reads the agent's outputs again, with both responses of a task in one
    observation.

    Each check is the entailment model unless another is given, as the tests give
    ones that need no model.
    """
    if answer_matches is None or is_supported is None:
        # Loaded once for both checks. It keeps its scores, because two metrics of
        # the fourth eval ask about the same sentences.
        entailment_score = keeping_its_results(load_entailment_model())
        answer_matches = answer_matches or answer_is_entailed(entailment_score)
        is_supported = is_supported or sentence_is_supported(entailment_score)
    tasks = load_agent_tasks()
    agent = replay_recorded_outputs(tasks)
    records = load_rag_records()
    application = replay_recorded_rag_outputs(records)
    passage_pairs = load_labelled_pairs(PASSAGE_PAIRS)
    # One read per eval, each with its system under test. With a live agent, each of
    # the three reads of the agent's tasks, the first two and the last, calls the agent
    # once per task.
    reads = (
        (tool_call_accuracy_eval(tasks), agent, SETTINGS),
        (end_result_correctness_eval(tasks, answer_matches), agent, SETTINGS),
        (
            judge_agreement_eval(load_labelled_pairs()),
            judge_as_the_system(answer_matches),
            SETTINGS_OF_THE_JUDGE,
        ),
        # The model is called in the scorer, after the calls, so the short time-out
        # of a replayed output holds here too.
        (citation_support_eval(records, is_supported), application, SETTINGS),
        (
            judge_agreement_eval(passage_pairs, PASSAGE_PAIRS),
            judge_as_the_system(is_supported),
            SETTINGS_OF_THE_JUDGE,
        ),
        (task_success_eval(tasks, answer_matches), agent, SETTINGS),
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
