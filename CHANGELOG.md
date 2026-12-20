# Changelog

What changed in each version of the template, for someone who started from an earlier
one. Add an entry when a change is one a user of the template would notice.

A version is named by its date and is a git tag of the same name. A second version on
the same day adds a number, as in `2026-12-04.1`.

## Unreleased

- The example has a sixth eval, of whole tasks: `example/task_success_eval.py` gathers
  a task's tool calls and its final answer into one observation, and a task is right
  when its calls match and its answer is right. `python -m example` prints its report
  after the other five. It has no bar, so the gate is as before. `score_of_calls` and
  `calls_made` in `example/tool_call_accuracy_eval.py` and `score_of_answer` in
  `example/end_result_correctness_eval.py` lost the underscore that began their names.

- A metric with a scorer and a bar whose direction is `AT_OR_BELOW` is refused before
  the read. The higher score is the better outcome: the comparison of two reads
  already took a score that went from 1 to 0 as worse, so such a metric failed the
  comparison gate when it improved. Score the good outcome as 1 and set the bar
  `AT_OR_ABOVE`. A metric with a calculation keeps either direction. The target of a
  rate turns with its scorer: "at or below 0.05" becomes "at or above 0.95". A read
  saved with the earlier scorer holds scores of the earlier meaning, so make the
  baseline read again before comparing reads.

## 2026-12-19

- The package can be installed in another project.
  `uv add git+https://github.com/abhydesai/eval-harness-template --tag 2026-12-19`
  installs `eval_harness` at this version, with nothing else from the repo. It needs
  Python 3.12 or later.
  `pyproject.toml` has a build section for it, and `eval_harness/py.typed` marks the
  package as typed. A repo started from the template works as before.

## 2026-12-17

- The example has a fourth eval, of citation support: `example/citation_support_eval.py`
  reads eleven recorded answers of an application that answers from retrieved passages
  and cites them, and gives the share of each answer's cited sentences that the cited
  passages support, the share of answers with every cited sentence supported, and the
  share of sentences that carry a citation. `python -m example` prints its report and
  the report of its judge on the labelled passage pairs after the other three, and the
  gate now has a second reason. `main` of the example takes the check of a cited
  sentence as a second argument.
- The eval of the example's judge takes either kind of pair. `judge_agreement_eval`
  and `load_labelled_pairs` take a `KindOfPair`: `ANSWER_PAIRS`, as before, or
  `PASSAGE_PAIRS`, twelve pairs of a passage and a sentence in
  `example/labelled_passage_pairs.json`, each labelled supported or not by hand.
  `AnswerPair` is now `TextPair`, and the fields of `LabelledPair` are `first`, `second`
  and `label`. `LABELS_FILE` is removed. To read answer pairs from a file of your own,
  give `load_labelled_pairs` the result of
  `dataclasses.replace(ANSWER_PAIRS, labels_file=path)`.
- `example/sentence_is_supported.py` judges a sentence against the passages it cites
  with the example's entailment model, and `keeping_its_results` keeps the model's
  score for each pair of texts.

## 2026-12-13

- The example has a third eval, of its judge: `example/judge_agreement_eval.py` runs
  the check of an answer on twelve pairs labelled by hand and gives its true positive
  rate, its true negative rate and Cohen's kappa. `python -m example` prints its
  report after the other two. `main` of the example takes the check of an answer.
- A read can be gated for a CI job: `gate_read` fails when a metric with a bar misses
  it or has no number, and `gate_comparison` fails when a metric got worse than a
  baseline read with a p-value below the level. `MetricReport` has two new fields,
  `has_bar` and `bar_met`, which a saved read holds too. `python -m example` now
  prints a gate line and ends with exit code 1, because the example's tool calls miss
  their target. A read saved before a field was added to `MetricReport` is refused
  with an error that names the field, and has to be saved again.
- Two reads of one eval can be compared: `compare_reads` gives, for each metric, the
  observations whose score went from fail to pass and from pass to fail, the mean
  difference, and the p-value of McNemar's exact test. `MetricReport` has a new field,
  `cases_of_scores`, which a saved read holds too.
- A read can be saved: `read_report_to_json` gives a `ReadReport` as JSON text, and
  `read_report_from_json` gives back the report that was saved. Each response's value
  is saved, so it must be a JSON value. `run_read.py` has a new function,
  `count_case_statuses`.
- `one_observation_per_case` plans one observation for each case over all its runs, so
  a scorer can grade whether a case passed in every run or in one of them.
- For a metric with a scorer, `MetricReport.lower_bound` is the lower end of a 95%
  interval around the number, worked out from the scores with the runs of one case as
  one unit. It is none when the Complete observations are of one case. A scorer can
  have a bar on the lower bound, which was refused before, and such a metric is Not
  qualified with the scores of one case. `cases_needed_for_margin` gives the number of
  cases a wanted margin needs, and never fewer than two. The text report of a scorer
  metric has a new line, "Lower bound of its interval". There is no lower bound when
  two groups of observations share a case.
- In the example's tool call eval, an agent that finished and reported no tool calls
  made none: a match when the task expects none, where it scored 0 before.
- A scorer can return a `Score`, which holds the number and the reason for it.
  `MetricReport.score_reasons` keeps the reasons by observation id, and the text
  report prints a reason after its score. The example's scorers say why a task failed.
- A case holds what is expected of it: `Case.expected`. The harness takes it off the
  case it gives the system under test, and puts it on each observation as
  `Observation.expected`, by case id, for the scorer. `assemble_observations` takes
  the expected values as a third argument. In the example, `cases_of` takes a function
  that says what an eval expects of a task.
- A metric takes a scorer: `Metric.scorer`, a function that grades one Complete
  observation. The number is the mean of the scores, and `MetricReport.scores` and the
  text report give the score of each observation. `calculate` stays for a number that
  is not a mean of scores, and a metric has one of the two. `Metric` takes its fields
  by keyword only.
  All the metrics of the example's two evals of the agent use scorers.
- A seed is renamed a case, short for test case. `Seed` is `Case` and its `payload` is
  `input`. Every name built on "seed" follows: `Eval.cases`, `case_id`, `CaseStatus`,
  `case_statuses`, `case_status_counts`, `one_observation_per_case_per_run`, and
  `cases_of` in the example. A read report's line of counts begins "Cases, over all
  runs".
  The entries below keep the names their versions had.
- An "At scale" section in `docs/SPEC.md`, with a short one in the README: what
  breaks first as the harness grows, the sign of it, and where each fix attaches.
- A code of conduct, a contributing guide, a security policy, issue forms and a pull
  request template, from agent-repo-template 2026-12-06.1.

## 2026-12-05.2

- The review workflow, `.github/workflows/review-pull-requests.yaml`, is removed. A
  pull request is reviewed by hand before the merge, as `docs/agents/REVIEW.md`
  describes.

## 2026-12-05.1

- The example's tool call evaluation has a metric for each tool, beside the one over
  all the tasks. A tool's metric plans only the tasks that expect the tool.
- `docs/agents/START.md` step 2 says what to show the person when the entailment model
  cannot run, and step 4 clears the template's own lines from the mistakes log in
  `docs/agents/IMPROVE.md`.

## 2026-12-05

The first version. It holds everything `docs/SPEC.md` describes:

- Added `run_read`, the one entry point. It takes an eval, a system under test and the
  read's settings, and returns a report for each metric.
- Added `Eval` and its parts, which an evaluation's author supplies: the seeds, the
  runs, the responses with a reader each, the check that the process completed, and
  the metrics.
- The harness gives every response one of six states and every observation one of
  three, works out completeness against each metric's floor, and gives a number only
  when the outcome is Evaluable. `docs/spec/measurement-rules.md` holds the rules.
- Added the swap points: the system under test, the stop check, the output, the seeds
  and, in the example, the check of an answer.
- Added `render_read_report`, which writes a read's report as text.
- Added the example, in `example/`: two evals of an agent's recorded outputs, tool call
  accuracy and end result correctness, with a public entailment model that judges the
  final answers. `uv run --group entailment python -m example` runs both.
- Added `docs/agents/START.md`, the steps an agent follows once to make the harness
  someone's own, and the README sections on running the example, writing an
  evaluation and the swap points.
