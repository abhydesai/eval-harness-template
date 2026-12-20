# Evaluation harness template

A template for an evaluation harness. It sends a fixed set of inputs to a system
under test, reads what came back, and computes metrics from it.

Every evaluation raises the same questions: how to count, what does not count, when
there is too little data to give a number, what happens when a call fails partway, and
how the runs within one read are counted. The harness answers them once, as one set of
measurement rules, so they are not decided again for each evaluation.

Under these rules a metric gets a number only when enough of the data it planned came
back. Before any call, each metric fixes the observations it will count. After the read,
every response has one of six states, so a call whose last attempt raised an error,
timed out or returned the wrong shape counts against the metric's completeness and is
not left out. A metric whose completeness is below its floor is reported with its counts
and no number. A metric with enough data is reported with its number and how the number
stands against its target.

An evaluation supplies only what is particular to it: its inputs, the responses to read
and its metrics.

As a template, it builds the least that makes a harness work, puts each part that
differs between uses behind a swap point, and lists what it leaves out and where each
would attach.

The system under test can be a model, a retrieval step, a pipeline of several steps or
any other program. Nothing in the project belongs to one kind of system or one domain.

## What it does

- **Evaluations as Python data.** An evaluation names its inputs, the number of runs, the
  responses to read from each call and the metrics.
- **A check before any call.** The evaluation is checked, and the observations each
  metric needs are fixed, before the system under test is called.
- **A state for every response.** Each response the evaluation names ends in one of six
  states, so a response that failed or was never reached is counted, not left out.
- **A number only when the data allows it.** Each metric has a completeness floor. The
  report says whether the metric gets a number and how the number stands against its
  target.
- **Calls with a time-out and retries.** One call per input per run, and a read can be
  stopped early.
- **A scorer per metric.** A scorer grades one observation, and the metric's number is
  the mean of the scores. The report keeps each score and the reason the scorer gave,
  so it shows which cases failed and why.
- **An interval around the number.** The report gives the lower bound of a 95% interval
  around a scorer's mean, by the normal approximation. The runs of one case count as
  one unit in it.
- **A saved read.** A read's report is given as JSON text and read back from it, with
  every response, score and count.
- **A comparison of two reads.** For each metric, the observations that went from fail
  to pass and from pass to fail between two reads, and McNemar's test on them.
- **A gate for a CI job.** A read, or a comparison with a baseline read, is turned into
  pass or fail with the reasons, and the example ends with exit code 1 on a fail.
- **An example**: two evaluations of an agent's recorded outputs, one of its tool calls
  and one of its answers, and a third of the judge of the answers against labels given
  by hand. A fourth evaluates the citations of an application that answers from
  retrieved passages, and a fifth its judge. A sixth gathers an agent's tool calls and
  its answer into one observation for each task. The tests run them with no network and no
  key, with a stand-in for the judge. The command itself downloads the judge's model on
  its first run.

The system under test is a function the evaluation's author writes; no real system is
called. It does not run calls in parallel or save what each call returned. The
full list of what is left out is in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## How it works

The system under test runs its own process. The harness sends each input in, looks for
each response the evaluation names in what came back, and gives every response one of
six states. It then gathers the responses into the observations each metric planned
before the read, and reports each metric.

![One read: the steps of run_read, the system under test and the swap points](docs/images/architecture.svg)

Each step is described in `docs/SPEC.md`, and the rules in
`docs/spec/measurement-rules.md`.

## Make it your own

1. Create a new repo from this one, under your project's own name.
2. Open a coding agent in the repo and say what you want to evaluate.

The agent then follows `docs/agents/START.md`. It takes these steps, which you can also
take by hand:

1. It asks about the use: the system you evaluate, what a call to it returns, what each
   evaluation measures and against which target.
2. It runs the example as it is.
3. It compares your answers with what is built, and lists which parts your use needs
   replaced or added. You agree the list before any code changes.
4. It makes the repo yours: the name, the README, the spec's overview and the
   changelog.
5. It plans the first piece of work, if there is one.

## Install it in another project

A project that keeps its code in its own repo can install the package `eval_harness` in
place of starting a repo from the template. A version is installed by its git tag:

```
uv add git+https://github.com/abhydesai/eval-harness-template --tag 2026-12-19
```

The tag is a version in `CHANGELOG.md`, 2026-12-19 or later. The package needs Python
3.12 or later, so the project that installs it must require that too. The install holds
`eval_harness` alone: the example and the tests stay in this repo. The project then
imports from the package as the example does:

```python
from eval_harness.run_read import run_read
```

An installed harness takes the swap points that are passed to it, such as the system
under test. To replace a module of the harness, start a repo from the template.

## Run the example

The example evaluates an agent that answers a question by calling tools. It does not
run an agent. `example/recorded_agent_outputs.json` holds eight tasks and the output an
agent returned for each: its tool calls, its final answer and whether it finished. The
tasks and the outputs are made up and written by hand, so that the reports show
several states. The system under test is a function that returns the output recorded
for a task.

Two evaluations run on those outputs. One measures whether the agent's tool calls are
the expected ones, over all the tasks and for each tool. The other measures whether its
final answer is right, which an entailment model judges: an answer is right when it
entails the expected answer.

A third evaluation checks that judge. `example/labelled_answer_pairs.json` holds twelve
pairs of an expected answer and a given answer, each labelled right or wrong by hand.
The system under test is the judge, and the metrics are its true positive rate, its
true negative rate and Cohen's kappa, its agreement with the labels beyond chance.

A fourth evaluation is for an application that answers from retrieved passages and
cites them, as a RAG application does. `example/recorded_rag_outputs.json` holds eleven
questions and the output an application returned for each: its answer, with a marker
such as `[1]` after a statement, and the numbered passages it was shown. It measures
whether the cited passages support each cited sentence, which the same entailment model
judges: a sentence is supported when its passages entail it. A fifth evaluation checks
that judge on twelve pairs of a passage and a sentence in
`example/labelled_passage_pairs.json`, each labelled supported or not by hand.

A sixth evaluation reads the agent's recorded outputs again and gathers both responses
of a task, its tool calls and its final answer, into one observation. A task counts
only when both can be used.

The example needs Python 3.12 or later and [uv](https://docs.astral.sh/uv/). The
harness uses the standard library only. The entailment model needs `torch` and
`transformers`, which this command installs on its first run, and it then downloads
the model's weights. That first run is a far larger install than the harness. It needs
no key.

```sh
uv run --group entailment python -m example
```

```text
Eval: tool call accuracy
Cases, over all runs: 7 completed, 1 started and not completed, 0 not started

Metric: tool calls that match
  Outcome: Evaluable
  Number: 0.667
  Lower bound of its interval: 0.253
  Against its target: below the target of 0.8
  Completeness: 0.750, with 6 of 8 planned observations Complete, against a floor of 0.700
  Complete with no response Succeeded: 0
  Degraded: 2, a share of 0.250 of the planned observations
  Absent: 0, a share of 0.000 of the planned observations
  Response failures: Errored 1, Malformed 1, Not returned 0, Not reached 0
    Errored, a tool reported an error: 1
    Malformed, a call is not a tool name with parameters: 1
  Score of each Complete observation:
    weather-in-lisbon, run 1: 1.000
    weather-on-the-day-of-the-team-lunch, run 1: 1.000
    train-fare-in-dollars, run 1: 0.000, a call differs from the expected one
    two-hundred-euros-in-pounds, run 1: 0.000, 2 calls made, 1 expected
    days-in-two-weeks, run 1: 1.000
    book-a-flight-to-madrid, run 1: 1.000

Metric: calls to get_weather that match
  Outcome: Evaluable
  Number: 1.000
  Lower bound of its interval: 1.000
  Completeness: 0.667, with 2 of 3 planned observations Complete, against a floor of 0.500
  Complete with no response Succeeded: 0
  Degraded: 1, a share of 0.333 of the planned observations
  Absent: 0, a share of 0.000 of the planned observations
  Response failures: Errored 1, Malformed 0, Not returned 0, Not reached 0
    Errored, a tool reported an error: 1
  Score of each Complete observation:
    weather-in-lisbon, run 1: 1.000
    weather-on-the-day-of-the-team-lunch, run 1: 1.000
```

The first report goes on with a metric for each of the other three tools,
`find_calendar_event`, `find_train_fare` and `convert_currency`. A tool's metric plans
only the tasks that expect the tool. The second report follows:

```text
Eval: end result correctness
Cases, over all runs: 7 completed, 1 started and not completed, 0 not started

Metric: final answers that are right
  Outcome: Evaluable
  Number: 0.857
  Lower bound of its interval: 0.577
  Against its target: at or above the target of 0.8
  Completeness: 0.875, with 7 of 8 planned observations Complete, against a floor of 0.800
  Complete with no response Succeeded: 1
  Degraded: 0, a share of 0.000 of the planned observations
  Absent: 1, a share of 0.125 of the planned observations
  Response failures: Errored 0, Malformed 0, Not returned 0, Not reached 1
  Score of each Complete observation:
    weather-in-lisbon, run 1: 1.000
    weather-on-the-day-of-the-team-lunch, run 1: 1.000
    train-fare-in-dollars, run 1: 0.000, the answer does not give the expected answer
    two-hundred-euros-in-pounds, run 1: 1.000
    days-in-two-weeks, run 1: 1.000
    book-a-flight-to-madrid, run 1: 1.000
    date-of-the-dentist-appointment, run 1: 1.000
```

The scores show which tasks failed, and the reasons say why. The agent made a call it
did not need in `two-hundred-euros-in-pounds` and its answer is right, and
`train-fare-in-dollars` fails in both.

Six and seven tasks give wide intervals. The share of tool calls that match is 0.667,
and the lower bound of its 95% interval is 0.253. The interval is a normal
approximation, and it misleads with few cases or when every score is the same: the two
weather tasks both pass, so the lower bound of their metric equals its number, 1.000.

The two evaluations count the same recorded outputs differently. In one task a tool
reported an error and the agent stopped: its tool calls are Errored, and its answer is
Not reached. In another the agent finished and gave no answer, as that task expects:
the answer is Skipped, the observation is Complete, and it counts as right. The table
in "The example" of `docs/spec/harness.md` gives every task.

The third report gives the judge's two rates, each with the score of its six pairs,
and ends with the kappa:

```text
Metric: Cohen's kappa
  Outcome: Evaluable
  Number: 1.000
  Against its target: at or above the target of 0.6
  Completeness: 1.000, with 12 of 12 planned observations Complete, against a floor of 0.800
  Complete with no response Succeeded: 0
  Degraded: 0, a share of 0.000 of the planned observations
  Absent: 0, a share of 0.000 of the planned observations
  Response failures: Errored 0, Malformed 0, Not returned 0, Not reached 0
```

The entailment model gives every one of the twelve pairs the label a person gave it,
so the kappa is 1.000. Twelve pairs written for the example say little about a judge.
A check of a real judge needs a sample of its own outputs, labelled by people.

The fourth report has three metrics, each with one score per answer. This is the first:

```text
Eval: citation support
Cases, over all runs: 10 completed, 1 started and not completed, 0 not started

Metric: cited sentences that are supported
  Outcome: Evaluable
  Number: 0.685
  Lower bound of its interval: 0.405
  Against its target: below the target of 0.8
  Completeness: 0.818, with 9 of 11 planned observations Complete, against a floor of 0.800
  Complete with no response Succeeded: 0
  Degraded: 1, a share of 0.091 of the planned observations
  Absent: 1, a share of 0.091 of the planned observations
  Response failures: Errored 0, Malformed 1, Not returned 0, Not reached 1
    Malformed, a marker cites a passage that was not shown: 1
  Score of each Complete observation:
    every-sentence-supported, run 1: 1.000
    one-sentence-supported, run 1: 1.000
    one-of-three-not-supported, run 1: 0.667, not supported: "A print job is kept for 48 hours."
    marker-on-the-wrong-passage, run 1: 0.500, not supported: "People who live outside the city pay 30 dollars a year."
    two-passages-for-one-sentence, run 1: 1.000
    sentence-with-no-marker, run 1: 1.000
    no-sentence-cited, run 1: 0.000, no sentence carries a citation
    marker-after-the-full-stop, run 1: 1.000
    cited-sentence-not-supported, run 1: 0.000, not supported: "A book can be left in the drop box when the library is closed."
```

An answer's score is the share of its cited sentences that their passages support, so
an answer with one unsupported sentence of three scores 0.667, and the reason names the
sentence. The second metric, "answers with every cited sentence supported", gives 1
only to an answer whose score here is 1.000. Its scores are all 0 or 1, so a comparison
of two reads can test its change. The third, "sentences that carry a citation", is the
share of an answer's sentences that have a marker. A sentence with no marker is left
out of the first two metrics and counted in the third.

The fifth report gives the rates and the kappa of the judge of a cited sentence:

```text
Metric: true negative rate
  Outcome: Evaluable
  Number: 0.833
  Lower bound of its interval: 0.507
  Against its target: at or above the target of 0.8
  Completeness: 1.000, with 6 of 6 planned observations Complete, against a floor of 0.800
  Complete with no response Succeeded: 0
  Degraded: 0, a share of 0.000 of the planned observations
  Absent: 0, a share of 0.000 of the planned observations
  Response failures: Errored 0, Malformed 0, Not returned 0, Not reached 0
  Score of each Complete observation:
    loan-period-with-a-wrong-figure, run 1: 0.000, judged supported, labelled not supported
    card-claim-not-in-the-passage, run 1: 1.000
    opening-hours-denied, run 1: 1.000
    renewal-without-its-condition, run 1: 1.000
    fee-of-the-other-kind-of-page, run 1: 1.000
    late-fee-claim-that-goes-further, run 1: 1.000
```

The model gives eleven of the twelve pairs the label a person gave. It calls one
sentence with a wrong figure supported: "A book is due back after 14 days." against a
passage that says books are lent for 21 days.

The sixth report reads the agent's outputs again. Its metric gathers two responses of
a task into one observation, the tool calls and the final answer, and a task is right
when its calls match and its answer is right:

```text
Eval: task success
Cases, over all runs: 7 completed, 1 started and not completed, 0 not started

Metric: tasks with the expected calls and a right answer
  Outcome: Evaluable
  Number: 0.667
  Lower bound of its interval: 0.253
  Completeness: 0.750, with 6 of 8 planned observations Complete, against a floor of 0.700
  Complete with no response Succeeded: 0
  Degraded: 2, a share of 0.250 of the planned observations
  Absent: 0, a share of 0.000 of the planned observations
  Response failures: Errored 1, Malformed 1, Not returned 0, Not reached 1
    Errored, a tool reported an error: 1
    Malformed, a call is not a tool name with parameters: 1
  Score of each Complete observation:
    weather-in-lisbon, run 1: 1.000
    weather-on-the-day-of-the-team-lunch, run 1: 1.000
    train-fare-in-dollars, run 1: 0.000, a call differs from the expected one; the answer does not give the expected answer
    two-hundred-euros-in-pounds, run 1: 0.000, 2 calls made, 1 expected
    days-in-two-weeks, run 1: 1.000
    book-a-flight-to-madrid, run 1: 1.000
```

An observation is Complete only when every response it gathers Succeeded or was
Skipped, so 6 of the 8 planned observations are Complete here. The second report scores
`date-of-the-dentist-appointment` as right, on its answer alone. Here that task has no
score: its call cannot be read, so its observation is Degraded. The gate follows:

```text
Gate: fail
  tool call accuracy, tool calls that match: below the target of 0.8
  citation support, cited sentences that are supported: below the target of 0.8
```

The last lines are the gate. The share of tool calls that match and the share of cited
sentences that are supported are below their targets, so the command ends with exit
code 1, and a CI job that runs it fails.

`npm test` runs the same six reads with a stand-in for the entailment model, so the
tests need neither its packages nor its weights.

## Write an evaluation

An evaluation is an `Eval`: Python data and functions, with no settings file. Its
author supplies the parts below, and the harness decides every state, completeness and
outcome. `example/tool_call_accuracy_eval.py` is a whole one in one short file.

| Part | What it is |
|---|---|
| The cases | The test cases, each a `Case` with an id, an input and, when the evaluation has one, what is expected back |
| The runs | How many passes a read makes over the cases |
| The system under test | A function that takes a case and returns anything the readers can read. The harness takes what is expected off the case first. It is passed to `run_read` and is not part of the `Eval` |
| The responses | A name for each output the evaluation uses, each with a reader. A reader is given what a call returned and reports one of six things about its response: here, the wrong shape, an error the system reported, left out by the system, started and did not come back, or not here |
| The check that the process completed | A function that is given what a call returned and says whether the system's process ran to its end. It tells Skipped from Not reached for a response that is not here |
| The metrics | Each has a name, its planned observations, a scorer, a completeness floor and, if it has a target, a bar |

A scorer is given one Complete observation, with what its case expects, and returns its
score, such as true for a pass and false for a fail. The higher score is always the
better outcome, so a metric with a scorer cannot have a bar that its number must stay
at or below: a share of answers with a wrong citation is written as the share with
every citation right. The metric's number is the mean of the scores. The harness
calls the scorer only when the metric's outcome is Evaluable, and the report keeps the
score of each observation. A scorer can return a `Score` in place of the number alone,
with the reason for the score, and the report keeps the reason too.

A metric's plan says what one observation is. `one_observation_per_case_per_run` gives
the scorer one case in one run. `one_observation_per_case` gives it one case with its
responses from every run, for a metric such as the share of cases that pass in every
run. The example's evaluations have one run and use the first. An observation can
gather more than one response: `example/task_success_eval.py` names two, a task's tool
calls and its answer.

For a metric with a scorer the report also gives the lower bound of a 95% interval
around the number, when the Complete observations are of two or more units. The
observations that gather responses of the same cases are one unit, so the runs of one
case are one unit. A bar can compare that lower bound with the target in place of the
number. `cases_needed_for_margin`, in `eval_harness/interval_of_scores.py`, gives the
number of cases an interval of a wanted width needs: 97 for 0.1 to each side of a pass
rate.

A metric whose number is not a mean of scores has a
calculation in place of the scorer: `calculate`, a function that is given all the
Complete observations and returns an `Estimate`.

### Add a metric to an example evaluation

These steps add a metric to the tool call evaluation: the share of tasks in which the
agent made as many calls as the task expects.

1. In `example/tool_call_accuracy_eval.py`, add a scorer below `_calls_match`:

   ```python
   def _has_the_expected_number_of_calls(complete_observation: Observation) -> float:
       (response,) = complete_observation.responses.values()
       (expected_calls,) = complete_observation.expected.values()
       calls = response.value
       return (
           isinstance(calls, list)
           and isinstance(expected_calls, list)
           and len(calls) == len(expected_calls)
       )
   ```

2. In `tool_call_accuracy_eval`, add a metric to the `metrics` tuple of the `Eval`, after the
   first one, before the line that adds the tools' metrics, and with a comma after
   it. It has no bar, so its report has no line against a target:

   ```python
   Metric(
       name="tasks with the expected number of calls",
       plan_observations=one_observation_per_case_per_run([TOOL_CALLS]),
       scorer=_has_the_expected_number_of_calls,
       completeness_floor=0.7,
   )
   ```

3. Run `uv run --group entailment python -m example`. The first report now holds a
   second metric, which begins:

   ```text
   Metric: tasks with the expected number of calls
     Outcome: Evaluable
     Number: 0.833
   ```

To write an evaluation of your own, copy one of the example files, name its
responses, write a reader for each, and pass your system to `run_read` in place of
`replay_recorded_outputs`, as `example/__main__.py` does.

### Save a read

`read_report_to_json`, in `eval_harness/save_read_report.py`, gives a read's report as
JSON text, and `read_report_from_json` gives back the same report from the text:

```python
from pathlib import Path

from eval_harness.save_read_report import read_report_from_json, read_report_to_json

Path("read.json").write_text(read_report_to_json(report), encoding="utf-8")
saved = read_report_from_json(Path("read.json").read_text(encoding="utf-8"))
```

The text holds every response with its state and its value, every case's status, and
every field of each metric's report. A response's value must be a JSON value, as the
example's are, and a reader can turn one into that. A value that is not one is refused
with an error that names the response. A metric's number and scores must be finite.

### Compare two reads

`compare_reads`, in `eval_harness/compare_reads.py`, takes two reads of the same
evaluation: a baseline, such as a read saved before the system changed, and a
candidate, a new read of the changed system. The evaluation itself must be the same in
both: its cases, what they expect, its scorers and its number of runs.

```python
from pathlib import Path

from eval_harness.compare_reads import compare_reads
from eval_harness.run_read import run_read
from eval_harness.save_read_report import read_report_from_json

baseline = read_report_from_json(Path("baseline.json").read_text(encoding="utf-8"))
candidate = run_read(evaluation, changed_system, settings)
for metric in compare_reads(baseline, candidate).metrics:
    print(metric.metric_name, metric.paired_count, metric.p_value)
    print("  fail to pass:", metric.fail_to_pass)
    print("  pass to fail:", metric.pass_to_fail)
    print("  scored in the baseline only:", metric.only_in_baseline)
    print("  scored in the candidate only:", metric.only_in_candidate)
```

For each metric it pairs the observations that have a score in both reads, by their
ids. It gives the pairs that went from fail to pass and from pass to fail, the mean
difference of the scores, and the p-value of McNemar's exact test on the two counts of
changed pairs. There is no p-value when a score is not 0 or 1, or when two pairs share
a case, as the runs of one case do.

A baseline saved before `MetricReport` gained a field lacks that field, and is refused
with an error that names it. Run the read of the unchanged system again and save it.

The test covers the pairs only. A case that passed in the baseline and has no score in
the candidate, because its call failed, is not a change from pass to fail. It is listed
as scored in the baseline only, and it lowers the candidate's completeness.

### Gate a read

`eval_harness/gate_read.py` turns a read, or a comparison, into pass or fail for a CI
job. Each gives a `GateResult` with `passed` and the `reasons` it did not pass.

```python
from eval_harness.gate_read import gate_comparison, gate_read

result = gate_read(candidate)
against_the_baseline = gate_comparison(compare_reads(baseline, candidate))
if not (result.passed and against_the_baseline.passed):
    print(*result.reasons, *against_the_baseline.reasons, sep="\n")
    raise SystemExit(1)
```

`gate_read` fails when a metric with a bar misses it, or has no number to compare
because its outcome is not Evaluable. A metric with no bar cannot fail it.

`gate_comparison` fails when more pairs of a metric went from pass to fail than from
fail to pass and the p-value is below the level, 0.05 unless given. A metric with no
p-value cannot fail it. With McNemar's exact test, five pairs that all went from pass
to fail give a p-value of 0.0625, so at 0.05 the gate needs six or more changed pairs
to fail. Use `gate_read` with a bar to hold a small evaluation to a target.

## Swap points

A swap point is a part with one built implementation that someone starting from the
template is likely to replace.

| Swap point | What is built |
|---|---|
| The system under test | A function that returns the output recorded for a task |
| The stop check | One that never stops the read |
| The output | A read report as text |
| The cases | One per task in the example's file |
| The check of an answer, in the example | An entailment model |

`docs/spec/harness.md` says what a replacement of each must hold. What the template
leaves out, such as a spend cap and calls in parallel, is listed
with where each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## At scale

A read sends its cases, the inputs, to the system under test one call after another, so
once a live system takes the place of the example's recorded outputs, the first break
comes as the cases grow: a read takes as long as all its calls added together. The
breaks that follow, as cases, evals, runs and the time and cost of each call grow, are
listed in order with their fix and where it attaches in
["At scale" in `docs/SPEC.md`](docs/SPEC.md#at-scale-what-breaks-first-and-where-the-fix-attaches).

## Files

| File | What it holds |
|---|---|
| `AGENTS.md` | How to work in this repo |
| `docs/SPEC.md` | How the harness works, what is built and what is not |
| `docs/spec/measurement-rules.md` | The terms, the states, completeness, the outcomes and what a read reports |
| `docs/spec/harness.md` | The modules, the types, the functions, the example and the rules the tests check |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `docs/agents/START.md` | The steps an agent follows in a repo started from this template |
| `eval_harness/` | The package. `docs/spec/harness.md` lists its modules |
| `example/` | The six example evaluations, the recorded outputs and the labelled pairs they read, and the entailment checks |
| `tests/` | The tests |
| `package.json`, `pyproject.toml`, `lefthook.yml`, `.gitleaks.toml` | The checks and the pre-commit hook. `pyproject.toml` also holds the build section that makes `eval_harness` installable |
| `.github/workflows/ci.yaml` | The `check` job, which runs `npm run check` on every push, then builds the package and checks that it holds `eval_harness` alone |
| `.ai-code-review.toml` | The settings of the review run by hand, as `docs/agents/REVIEW.md` describes: the lock file is left out of what it reads |
| `.claude/settings.json` | The hooks for Claude Code: the checks at the end of a turn, and no edits to `.env` |
| `CHANGELOG.md` | What changed in each version |
| `LICENSE` | The MIT license |

## Change the template

`uv sync` installs the tools, and `uv run lefthook install` sets up the pre-commit
hook. `npm run check` runs the formatter check, the linter, the type checker, the
secrets scan and the tests. It needs Node.js and
[gitleaks](https://github.com/gitleaks/gitleaks) as well as uv. `AGENTS.md` says how to
work in the repo.
