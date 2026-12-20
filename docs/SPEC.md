# Spec

How the whole app works. Update it in the same change that alters how the app works.

## Keeping this file short

This file stays an overview that can be read in one sitting. When a section grows past
about a page, move its detail to `docs/spec/<area>.md` and leave here a short summary with
a link to that file. A reader starts here and opens only the area files the task needs.

## What each section holds

- "What the app does": what the app is, who it is for and what it does for them.
- "How it works": the main parts of the app and how they connect, with an architecture
  diagram of the app whose file is in `docs/images/`.
- "Areas": one entry per area, with a short summary and a link to its file in
  `docs/spec/` if it has one.

## What the app does

`eval-harness-template` is a small Python library for writing evaluations of a system.
It sends a fixed set of inputs to the system under test, reads what came back, and
computes metrics from it. For each metric it says whether the data is good enough to
give a number, and how the number stands against its target.

Every evaluation written on it follows the same measurement rules: what state a response
ends in, when an observation counts, how completeness is worked out, and when a metric
gets a number. The harness holds these rules. The person who writes an evaluation
supplies only what is particular to it, so the rules are not written again for each
evaluation.

The system under test can be a model, a retrieval step, a pipeline of several steps or
any other program. Nothing in the code, the names or the example belongs to one kind of
system or one domain.

The project is a template. Someone starts from it and changes it for their own use, so
it builds little, puts each part that differs between uses behind a swap point, and
lists what it leaves out and where each would attach. A swap point is a part with one
built implementation that someone starting from the template is likely to replace.

## What is built

Built, with the checks and the CI workflow:

- The states, a response and an observation, in `measurement_states.py`.
- Assembly, in `assemble_observations.py`.
- What an eval's author supplies, in `eval_definition.py`, with the three helpers.
- The types of the swap points and the read's settings, in `swap_points.py`.
- The check of an eval and the planned observations, in `plan_read.py`.
- One call to the system under the time-out, in `call_with_time_out.py`.
- A case's status and the state of each response, from what a call gave back, in
  `read_responses.py`.
- The loop over runs and cases, with the retries and the stop, in
  `collect_responses.py`.
- One metric's report, in `report_metric.py`: completeness, the outcome, the score of
  each Complete observation, the number, the lower bound of its interval, the
  comparison with the target and the counts.
- The standard error and the 95% interval of a mean of scores, with cases as the unit,
  and the number of cases a wanted margin needs, in `interval_of_scores.py`.
- The one entry point, in `run_read.py`, which returns a read's report.
- A read report as text, in `render_read_report.py`.
- A read report as JSON text, and read back from it, in `save_read_report.py`.
- A read, or a comparison of two reads, turned into pass or fail for a CI job, in
  `gate_read.py`. The example's entry module ends with exit code 1 on a fail.
- The build section of `pyproject.toml`, so that another project can install
  `eval_harness` from a version's git tag. The install holds that package alone.
- A comparison of two reads of one eval, in `compare_reads.py`: for each metric, the
  observations whose score changed each way, and McNemar's test on them.
- The example, in `example/`: two evals of an agent's recorded outputs, one of its tool
  calls and one of its final answers, with an entailment model that judges the answers.
  The eval of the tool calls has a metric over all the tasks and one for each tool. A
  third eval checks the judge against twelve pairs labelled by hand, with its true
  positive rate, its true negative rate and Cohen's kappa, which is a calculation.
  A fourth eval reads the recorded answers of an application that answers from
  retrieved passages and cites them, and measures whether the cited passages support
  each cited sentence, with the same entailment model as the judge. A fifth checks
  that judge against twelve pairs of a passage and a sentence labelled by hand. A
  sixth reads the agent's outputs again, with a task's tool calls and its final
  answer gathered into one observation.

Update this section in the change that builds or removes a part.

## How it works

Seven terms are used below, and `docs/spec/measurement-rules.md` defines all of them. An
eval is a set of metrics with the cases and the runs they use. A case is one test case:
one input, with what is expected back for it when the eval has that. A run is one pass
over the cases. A read is one execution of an eval: all its runs. A response is one
named output of the system for one case in one run. An observation is the set of
responses a metric gathers into one unit of its number. A metric is one number computed
from observations.

The system under test runs its own process. The harness does not run the system's steps
and does not know their workflow. It sends a case in, and reads what came back. What a
case expects is taken off before the case is sent, and is given to the scorer.

`run_read` takes an eval, a system under test and the read's settings, and follows this
path:

1. Plan. The eval is checked, and every metric's planned observations are fixed from
   the cases and the number of runs. Nothing the system returns can change them.
2. Collect. For each run, each case is sent to the system once, under the read's
   time-out. The harness then looks for each response the eval names, by name, in what
   came back. A reader, which the eval's author writes for each response, reports what
   happened to that response, and the harness gives it one of six states. A call with a
   failed response is sent again, up to the read's number of retries.
3. Assemble. For each planned observation, the harness gathers its responses and gives
   the observation one of three states from their states.
4. Report. For each metric, the harness works out completeness and decides the outcome.
   Only when the outcome allows a number, it asks the author's scorer for the score of
   each Complete observation and takes their mean, or asks the author's calculation
   for the number. It then compares the number with the target.

An observation has no order. Its state comes from the states of its responses alone, and
a scorer or a calculation reads the responses by name.

![One read: the steps of run_read, the system under test and the swap points](images/architecture.svg)

The measurement rules are in `docs/spec/measurement-rules.md`. The modules, the types,
the functions and the rules the tests check are in `docs/spec/harness.md`.

## Features

| Feature | Kind |
|---|---|
| An eval as frozen Python data: cases, runs, responses and metrics | Core |
| What a case expects, held on the case, kept from the system under test and given to the scorer on each observation | Core |
| A check of the eval before any call, with the planned observations fixed | Core |
| One call per case per run, with the read's time-out and retries | Core |
| A reader per response, and the six response states given by the harness | Core |
| The two events of a case, started and completed, which tell Skipped from Not reached for a response that is not there | Core |
| A stop check, so a read can end early and the rest is Not reached | Core |
| Assembly of observations into Complete, Degraded and Absent | Core |
| Completeness against each metric's floor, and the three outcomes | Core |
| A scorer per metric, which grades one Complete observation, with the number as the mean of the scores, and each score with its reason in the report. A calculation over all the Complete observations in its place, for a number that is not a mean | Core |
| The lower bound of a 95% interval around a scorer metric's number, with the runs of one case as one unit, and the number of cases needed for a wanted margin | Core |
| A bar: a target, what is compared with it, the direction, the data criteria and its words | Core |
| A report per metric with every line the measurement rules list | Core |
| An example with two evals on one set of recorded outputs of an agent, which the tests run with no network and no key | Core |
| An eval of the example's judge against labels given by hand: the true positive rate, the true negative rate and Cohen's kappa | Extra |
| A check of a free-text answer with an entailment model, in the example | Extra |
| An eval of citation support in the example: for each answer, the share of its cited sentences that the cited passages support, whether every one is supported, and the share of its sentences that carry a citation | Extra |
| Finer kinds under a response state, counted in the report | Extra |
| A read report as text | Extra |
| A read report saved as JSON text and read back, with each response's value | Extra |
| A comparison of two reads of one eval: the observations that went from fail to pass and from pass to fail, and McNemar's exact test on them | Extra |
| A gate that turns a read, or a comparison with a baseline read, into pass or fail with the reasons | Extra |
| A criterion for a minimum number of Complete observations | Extra |
| A plan of one observation per case over all its runs, for a scorer that grades whether a case passed in every run | Extra |

## Not built, and where each attaches

| Feature | Where it attaches |
|---|---|
| A real system under test: an HTTP service, a model API, a subprocess | A new function of the type `SystemUnderTest` |
| Cases read from a dataset or another file format | Code that builds `Eval.cases` before `run_read`, as `load_agent_tasks` and `cases_of` do in the example |
| More than one kind of call, such as a second call built from a response | `collect_responses`, and a time-out and retries per kind in `ReadSettings` |
| A spend cap | A new `StopCheck`. The rules do not say how spend is measured |
| A comparison on the upper bound of an interval | `Estimate` and `Bar`. The rules name only the lower bound |
| Counting a problem once, at the step where it began | A function that takes a `ReadReport` and a map of the system's own process |
| Another method for the interval, such as resampling, or one that holds with few cases | `eval_harness/interval_of_scores.py` for a scorer's scores, or inside an eval's calculation, which returns the lower bound. The built one is the normal approximation |
| Scoring an application that declines to answer, in the example's citation support eval | `application_answered` and the eval's reader, which take an output with no answer as not completed. A further metric would count the declined answers |
| A check of a sentence that carries no citation against the passages | A further scorer in `example/citation_support_eval.py`. The built eval counts such a sentence and does not judge it |
| A judge that calls a model API, or any scoring that calls a service | Inside an eval's scorer, as the example's entailment check is, or a further kind of call |
| Calls in parallel | The loop in `collect_responses` |
| A wait between retries | The retry loop in `collect_responses` |
| Stopping a call that has passed its time-out | `call_with_time_out`. The built one stops waiting and the call runs on |
| A comparison of two reads as text | A function that takes a `ReadComparison`, as `render_read_report` takes a `ReadReport` |
| A test of the difference for scores that are not 0 or 1, or for several runs of one case | `eval_harness/compare_reads.py`, which gives the mean difference and no p-value for them |
| A response value that is not a JSON value in a saved read | `eval_harness/save_read_report.py`, which refuses one. An eval's reader can turn the value into a JSON value |
| A baseline read kept from one CI run to the next | The CI job. It saves the baseline's text with `read_report_to_json`, reads it back, and gives `gate_comparison` the result of `compare_reads` |
| Continuing a stopped read | `collect_responses` |
| One call to the system shared by several evals | The example runs one read per eval, so a live system is called once per case in each. A function that saves what each call returned, in place of the system |
| Command-line options and settings files | The example's entry module |

## At scale: what breaks first, and where the fix attaches

A read is one execution of an eval. In each run, one pass over the cases, it sends each
case, one input, to the system under test. The calls go one after another, and each waits
up to the read's time-out, `ReadSettings.time_out_seconds`. A call with a failed response
is sent again at once, up to `ReadSettings.retries` times. Every response is held in
memory until `run_read` returns the read's report. The example runs one read per eval,
and its system under test, `replay_recorded_outputs`, returns recorded outputs at once.
The rows assume a live system in its place, except where a row says otherwise. Each row
below is a break that comes with growth, in the order it comes, and the fix in this
design.

| What breaks | What grows | The sign | The fix | Where it attaches |
|---|---|---|---|---|
| A read takes as long as all its calls added together | Cases, runs, and the time of each call | `run_read` returns later with each case added, with no failure in the report. At worst a read takes cases × runs × (1 + `retries`) × the time-out | Calls in parallel, as many as the system under test accepts, each response kept at its run and case, and no call sent after a stop | The loop over runs and cases in `collect_responses`, a change to the code |
| Each eval calls the system again for the same cases | Evals on the same cases. The example runs one read per eval | The calls to the system, and their cost, rise with each eval added, though the evals read the same outputs | A function that saves what each call returned and gives it back to the other evals, in place of the system | A new implementation of `SystemUnderTest`. It is given the case and not the run, so with more than one run it cannot tell which run's output a call is for. Passing the run changes the type and `collect_responses` |
| A call that passes its time-out keeps running | Slow calls, and calls that hang | More responses are Not returned with the kind `time-out` in the report, while the system is still working on calls the harness has stopped waiting for and the next case or a retry starts beside them | Stopping a call that has passed its time-out. A longer time-out lets slow calls return, and makes the first row's longest read longer | `call_with_time_out`, a change to the code: the built one runs the call on a daemon thread and stops waiting. `SystemUnderTest` gives no way to stop a call, so the system's function needs one too. The time-out is a setting, `ReadSettings.time_out_seconds` |
| Retries multiply the calls to a failing system | The share of calls that fail, and the time and cost of each call. A failed call is sent again whole, at once, with the full time-out | The system's own logs show up to 1 + `retries` calls for one case in one run. The report keeps only the last attempt, so its failure counts do not show the calls made | A wait between retries, and `retries` set to what the failures allow | The retry loop in `collect_responses`, a change to the code. `ReadSettings.retries` is a setting |
| Nothing ends a read before its last case | Calls, and the time and cost of each | The read runs on until its last case, and nothing is reported until then | A stop check that says stop at a deadline or on an operator's signal. Cases not sent are Not reached and count against completeness, the share of planned observations that are Complete, so a stopped read can leave a metric with no number (Ineligible) | A new implementation of `StopCheck`, in place of `never_stop`. It takes no arguments, so it holds its own clock or signal. It is asked before each case and each retry, so a call already sent runs to its end or its time-out |
| A long read is lost whole | The time and cost of a read. An error in the eval's own code, such as a reader or a scorer, ends the read, and a scorer runs after every call is made | A traceback and no report. A stopped read cannot be continued, and a new read sends every case again | Saving each call's responses as they come, and a read that continues a stopped one from them. The saving function of the second row lets a new read skip the calls it has saved | `collect_responses`, a change to the code |
| The example's check of answers holds up the report | Answers to judge in the correctness eval, which grow with cases and runs. With the replay as built, whose calls return at once, this is the first break | After the calls are done, the second report waits while the entailment model judges each answer on the CPU, one model pass per answer | A faster check of an answer, such as the model on a GPU, or a judge that calls a service | A new implementation of `AnswerMatches`, the example's swap point. It takes one pair of answers, so judging answers in batches needs a calculation in place of the eval's scorer, `answer_is_right`, which is given one observation |
| A regression is found only when someone compares the reads | Evals, metrics per eval, and reads over time. The example's tool call eval has one metric per tool | The example's entry module gates each read on its bars, and no job compares a read with an earlier one | A CI job, run on every change, that keeps a baseline read and fails when `gate_comparison` does | The project's CI workflow, with `read_report_to_json`, `compare_reads` and `gate_comparison` as they are |
| A read's responses outgrow memory | Cases, runs, responses per call, and the size of each response's value. `Collected` and `ReadReport` hold every response with its value | The process's memory grows through the read, and can run out before any report | Readers keep in `Here`, what a reader reports for a response that is there, only what the calculation needs, and cases hold references in place of large inputs. Past that, responses kept outside memory | The eval's readers and the code that builds `Eval.cases`, with no change to the harness. Keeping responses outside memory changes `collect_responses`, `assemble_observations` and `ReadReport` |

The first break comes as soon as a live system takes the replay's place and the cases
grow. With the replay as built, the check of answers comes first. The fixes that change
the harness's own code are calls in parallel, the wait between retries and continuing a
read, in `collect_responses`, stopping a timed-out call, in `call_with_time_out`, and
keeping responses outside memory. The others are a new implementation of a swap point, a
setting, or a change to the eval's own code.

## Areas

- Measurement rules: the terms, the states, completeness, the outcomes and what a read
  reports. `docs/spec/measurement-rules.md`.
- Harness: the modules, the types, the functions, the example and the rules the tests
  check. `docs/spec/harness.md`.
