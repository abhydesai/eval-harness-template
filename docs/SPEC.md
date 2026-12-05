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
- What an eval's author supplies, in `eval_definition.py`, with the two helpers.
- The types of the swap points and the read's settings, in `swap_points.py`.
- The check of an eval and the planned observations, in `plan_read.py`.
- One call to the system under the time-out, in `call_with_time_out.py`.
- A seed's status and the state of each response, from what a call gave back, in
  `read_responses.py`.
- The loop over runs and seeds, with the retries and the stop, in
  `collect_responses.py`.
- One metric's report, in `report_metric.py`: completeness, the outcome, the number,
  the comparison with the target and the counts.
- The one entry point, in `run_read.py`, which returns a read's report.
- A read report as text, in `render_read_report.py`.
- The example, in `example/`: two evals of an agent's recorded outputs, one of its tool
  calls and one of its final answers, with an entailment model that judges the answers.
  The eval of the tool calls has a metric over all the tasks and one for each tool.

Update this section in the change that builds or removes a part.

## How it works

Seven terms are used below, and `docs/spec/measurement-rules.md` defines all of them. An
eval is a set of metrics with the seeds and the runs they use. A seed is one input. A
run is one pass over the seeds. A read is one execution of an eval: all its runs. A
response is one named output of the system for one seed in one run. An observation is
the set of responses a metric gathers into one unit of its calculation. A metric is one
number computed from observations.

The system under test runs its own process. The harness does not run the system's steps
and does not know their workflow. It sends a seed in, and reads what came back.

`run_read` takes an eval, a system under test and the read's settings, and follows this
path:

1. Plan. The eval is checked, and every metric's planned observations are fixed from
   the seeds and the number of runs. Nothing the system returns can change them.
2. Collect. For each run, each seed is sent to the system once, under the read's
   time-out. The harness then looks for each response the eval names, by name, in what
   came back. A reader, which the eval's author writes for each response, reports what
   happened to that response, and the harness gives it one of six states. A call with a
   failed response is sent again, up to the read's number of retries.
3. Assemble. For each planned observation, the harness gathers its responses and gives
   the observation one of three states from their states.
4. Report. For each metric, the harness works out completeness, decides the outcome,
   asks the author's calculation for a number only when the outcome allows one, and
   compares the number with the target.

An observation has no order. Its state comes from the states of its responses alone, and
a calculation reads the responses by name.

![One read: the steps of run_read, the system under test and the swap points](images/architecture.svg)

The measurement rules are in `docs/spec/measurement-rules.md`. The modules, the types,
the functions and the rules the tests check are in `docs/spec/harness.md`.

## Features

| Feature | Kind |
|---|---|
| An eval as frozen Python data: seeds, runs, responses and metrics | Core |
| A check of the eval before any call, with the planned observations fixed | Core |
| One call per seed per run, with the read's time-out and retries | Core |
| A reader per response, and the six response states given by the harness | Core |
| The two events of a seed, started and completed, which tell Skipped from Not reached for a response that is not there | Core |
| A stop check, so a read can end early and the rest is Not reached | Core |
| Assembly of observations into Complete, Degraded and Absent | Core |
| Completeness against each metric's floor, and the three outcomes | Core |
| A bar: a target, what is compared with it, the direction, the data criteria and its words | Core |
| A report per metric with every line the measurement rules list | Core |
| An example with two evals on one set of recorded outputs of an agent, which the tests run with no network and no key | Core |
| A check of a free-text answer with an entailment model, in the example | Extra |
| Finer kinds under a response state, counted in the report | Extra |
| A read report as text | Extra |
| A criterion for a minimum number of Complete observations | Extra |

## Not built, and where each attaches

| Feature | Where it attaches |
|---|---|
| A real system under test: an HTTP service, a model API, a subprocess | A new function of the type `SystemUnderTest` |
| Seeds read from a dataset or another file format | Code that builds `Eval.seeds` before `run_read`, as `load_agent_tasks` and `seeds_of` do in the example |
| More than one kind of call, such as a second call built from a response | `collect_responses`, and a time-out and retries per kind in `ReadSettings` |
| A spend cap | A new `StopCheck`. The rules do not say how spend is measured |
| A comparison on the upper bound of an interval | `Estimate` and `Bar`. The rules name only the lower bound |
| Counting a problem once, at the step where it began | A function that takes a `ReadReport` and a map of the system's own process |
| A method for the interval, such as resampling | Inside an eval's calculation, which returns the lower bound |
| A judge that calls a model API, or any scoring that calls a service | Inside an eval's calculation, as the example's entailment check is, or a further kind of call |
| Calls in parallel | The loop in `collect_responses` |
| A wait between retries | The retry loop in `collect_responses` |
| Stopping a call that has passed its time-out | `call_with_time_out`. The built one stops waiting and the call runs on |
| A saved read, JSON output, and a comparison of two reads | A function that takes a `ReadReport`, beside `render_read_report` |
| A stored baseline and a check that fails on a regression | The same place, with two `ReadReport` values |
| Continuing a stopped read | `collect_responses` |
| One call to the system shared by several evals | The example runs one read per eval, so a live system is called once per seed in each. A function that saves what each call returned, in place of the system |
| Command-line options and settings files | The example's entry module |

## Areas

- Measurement rules: the terms, the states, completeness, the outcomes and what a read
  reports. `docs/spec/measurement-rules.md`.
- Harness: the modules, the types, the functions, the example and the rules the tests
  check. `docs/spec/harness.md`.
