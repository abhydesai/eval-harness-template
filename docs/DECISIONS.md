# Decisions

A dated log of decisions about this repo: what was chosen, and what was turned down or not
built.

## Keeping this log

- Add an entry when the user decides for or against something that someone might later
  question or redo, for example a feature that was considered and not built. Leave out
  routine implementation detail.
- Add new entries at the end. Don't edit old entries. To reverse a decision, add a new
  entry that names the one it replaces.
- Before proposing a new approach or feature, search this file for an earlier decision on
  it.
- When this file gets long, move the older entries to `docs/decisions/` and link to them
  from here.

## Entry format

```markdown
### YYYY-MM-DD: the decision in one sentence

- Why: the reason, in a sentence or two.
- Rejected or not built: what was turned down, and why.
```

## Log

### 2026-12-05: every evaluation follows one set of measurement rules, which the harness holds

- Why: without common rules each evaluation handles failures and missing data in its
  own way, and the same rules get written again for every evaluation.
- Rejected or not built: an evaluation that supplies its own rule for a state, for
  completeness or for an outcome.

### 2026-12-05: the project belongs to no one kind of system and no one domain

- Why: the same harness is meant to evaluate a model, a retrieval step, a pipeline or
  any other program.
- Rejected or not built: names, types, rules or example data taken from one use.

### 2026-12-05: the harness does not run the system's workflow

- Why: a system under test already has its own process and runs it itself. The
  evaluation's data comes from what that process emits or returns, so it follows the
  process without the harness knowing it.
- Rejected or not built: an eval that declares the system's calls and their dependencies,
  with a harness that runs them one by one. The draft specs built this, because the
  requirements they were written from described the harness as the caller of each step.

### 2026-12-05: the harness finds each response by name, through a reader the eval's author writes

- Why: a system may return one object that holds every response. The harness then only
  needs to ask, for each response an observation expects, whether it is there and what
  happened to it.
- Rejected or not built: a system under test that gives its own responses their states.

### 2026-12-05: an observation has no order

- Why: the order of steps matters while the responses are collected. Once they are
  collected, an observation's state comes from the states of its responses alone, and
  the calculation does not depend on which came first.
- Rejected or not built: an observation that holds its responses in sequence.

### 2026-12-05: an observation whose responses are all Skipped is Complete, and the Absent row no longer holds for Skipped alone

- Why: as first written, an observation with every response Skipped was both Complete
  and Absent. Absent is now: no response is present, and at least one is Not returned or
  Not reached.
- Rejected or not built: all Skipped as Absent; a state that depends on why each
  response was Skipped.

### 2026-12-05: a step the system does not run is Skipped and blocks nothing

- Why: Skipped is not a failure, and a step can be left out for a legitimate reason. In
  a process that runs A, then B or C, then D, an input that takes C has B Skipped and D
  in the state it earned.
- Rejected or not built: every Skipped response making the responses after it Skipped.

### 2026-12-05: each response declares which responses it comes after, and the harness uses that only to label missing responses

- Why: when a process stops and two responses are missing, one carries the failure and
  the other is Skipped, so that the failure is counted once. What came back does not say
  which is which.
- Rejected or not built: timestamps, since a step that never ran has no time; no order
  at all, which counts one stop once per missing response; leaving it to each reader,
  which repeats the same logic in every evaluation. A rule that an observation must
  gather a response together with every response it depends on was agreed and then
  withdrawn, when the harness stopped running the workflow.

### 2026-12-05: a read can stop while a call is running

- Why: the system runs its own process and can be stopped partway. The response that
  was next is Not reached and the ones after it are Skipped.
- Rejected or not built: a read that stops only between seeds.

### 2026-12-05: what the measurement rules did not say, as settled for this template

- Why: these gaps were found while the spec was drafted, and each answer adds the least
  new behaviour. A call with a failed response is sent again whole, and the last attempt
  replaces every response of the call. Each attempt gets the full time-out, with no wait
  between attempts. A response missing from what a call returned is Not returned. The
  reader decides whether an empty list is valid, and one it rejects is Malformed. A stop
  is final. A metric's response failures cover the responses that metric gathers, each
  counted once. A metric with no planned observations is rejected before the read. A
  calculation that raises ends the read.
- Rejected or not built: a spend cap, because the rules do not say how spend is
  measured; a comparison on an upper bound, because the rules name only the lower bound.

### 2026-12-05: the spec is written from the draft specs and the decisions above, with no second round of drafts

- Why: the part of the draft specs that no longer holds, the declared calls, is the part
  these decisions replace. The states, assembly, the outcomes, the bar and the report are
  taken from the draft specs.
- Rejected or not built: a second round of drafts from corrected requirements.

### 2026-12-05: Not reached means the process was stopped before the step, and Not returned means the step was started and did not come back

- Why: whether the seed was never sent, or something failed between two steps, is the
  same from the point of view of the response: the process was stopped before it. This replaces the
  entry above, "a read can stop while a call is running", in how the two states are
  told apart. The harness knows by itself whether a seed was sent. Whether a step inside
  a call was started is reported by that response's reader.
- Rejected or not built: Not reached only for a seed that was never sent, which would
  give Not returned to a step that nothing ever started.

### 2026-12-05: what each response comes after is called the process map

- Why: "declared sequence" and "plan rule" were unclear names. The process map is what
  the eval's author declares. It is not run by the harness.
- Rejected or not built: timestamps as the source of the order.

### 2026-12-05: a step the process was stopped before is always Not reached, and Skipped means only that the system chose to leave the step out

- Why: a step that was not reached because an earlier step failed is no different from
  a step whose seed was never sent. In both Skipped and Not reached the step never ran,
  and what separates them is why: the system chose to leave it out, or something stopped
  the process first. So such a step is Not reached and not Skipped. An observation that gathers only a later step is then Absent when an earlier
  step failed, with no further rule. This replaces two entries above: "each response
  declares which responses it comes after", and "what each response comes after is
  called the process map". The harness holds no process map.
- Rejected or not built: a response after a failure as Skipped, so that a failure is
  counted once. One problem can now give several response failures, each a true
  statement about its response. Counting a problem once, at the step where it began, is
  a later reading of the report against the system's own process, and is not built.
  Also turned down: a check that an observation gathers the responses before the ones
  it gathers; a Skipped that remembers whether a failure caused it.

### 2026-12-05: the measurement rules were checked for consistency by four models

- Why: the rules are meant to hold for every evaluation, so they were given to four
  models to find contradictions, ambiguities and gaps. The wording fixes they found are
  applied. Their findings that need a decision are in
  `docs/work/build-the-harness.md`.
- Rejected or not built: a meaning of "present" that covers only Succeeded.

### 2026-12-05: every seed has two events, started and completed, and they tell Skipped from Not reached

- Why: when a response is not there, the reason is what separates the two states, and a
  reader often cannot see the reason, least of all for the last step. If the seed
  completed, the process finished without the step, so the system left it out and it is
  Skipped. If the seed did not start, or started and did not complete, something stopped
  the process and it is Not reached.
- Rejected or not built: leaving every reader to work out the reason. A reader that can
  see more, such as the other branch being taken on a process that did not complete,
  still says so and that stands.

### 2026-12-05: a call that raises an error gives Errored to every response of the call

- Why: this is the framework's rule. A call that threw is Errored, and Errored is
  present, so an observation that gathers such a response is Degraded. Not returned is
  kept apart because it is sometimes not known whether that response errored or was
  lost.
- Rejected or not built: Not returned with the kind "call error", which would make the
  observation Absent, the same as for a time-out.

### 2026-12-05: a metric is Evaluable only when at least one observation is Complete

- Why: a metric with a floor of 0 and no Complete observation was Evaluable with
  nothing to compute its number from. It is now Ineligible, whatever the floor. The
  read finishes and its other metrics keep their results.
- Rejected or not built: leaving it to the calculation, which raises and ends the whole
  read.

### 2026-12-05: a response that is not in what a call returned is Skipped or Not reached, from the seed's two events

- Why: this names what the entry "every seed has two events" already changed. It
  replaces one sentence of the entry "what the measurement rules did not say": "A
  response missing from what a call returned is Not returned". The rest of that entry
  stands.
- Rejected or not built: Not returned for a response with no sign that it started.

### 2026-12-05: the remaining findings of the consistency check and the spec's design choices are settled

- Why: The owner left these to the agent. A reader reports "started and did not come back"
  only when what came back shows the response started, and "not here" otherwise. The
  report gives the number of Complete observations in which no response Succeeded. The
  retries rule says that a response that Succeeded on one attempt can end as a failure.
  The design choices stand as the spec has them: one time-out and one number of retries
  per read; a daemon thread for the time-out; a call that is running when the read stops
  is left to finish; the calculation returns the number and an optional lower bound; the
  harness compares the number with the target, in one of two directions; a finer kind is a
  string on the response, counted in the report; the report is text; the example is over
  whole numbers; a seed's started event is recorded when the harness sends the seed.
- Rejected or not built: a time-out and retries per kind of call, as the framework has
  them, which `docs/SPEC.md` lists under what is not built; a retry that counts a call
  as failed only for the responses some observation gathers.

### 2026-12-05: the repo is public, under the MIT license

- Why: it is a template for anyone to start from, as the other templates are.
- Rejected or not built: a private repo.

### 2026-12-05: the template gets its own start instructions, written with the final documentation

- Why: someone who starts a project from this harness needs the steps for it. The
  `docs/agents/START.md` that came from `agent-repo-template` was for starting this
  repo and is deleted. Its replacement is written in the last build step, when the
  harness it describes exists.
- Rejected or not built: no start instructions; writing them before the harness is
  built.

### 2026-12-05: the example will be a different one, not the pipeline over whole numbers

- Why: The owner asked for a different example for the eval. Which one is not decided yet,
  and it is decided before the example is built. This replaces one phrase of the entry
  "the remaining findings of the consistency check and the spec's design choices are
  settled": "the example is over whole numbers". Until then `docs/spec/harness.md` still
  describes the pipeline over whole numbers.
- Rejected or not built: the pipeline over whole numbers as the example.

### 2026-12-05: the example is two evals of an agent's recorded outputs, tool call accuracy and end result correctness

- Why: The owner chose it. The example takes a file of outputs an agent returned for a set
  of tasks and does not run an agent, so it needs no key. The system under test is a
  function that returns the output recorded for a seed. The eval-specific logic stays
  real: the readers, the check that the agent finished and the calculations. There are two
  separate evals on the same tasks, to show that the harness is general and only what is
  particular to an eval differs. The tasks and the outputs are made up and written by
  hand, from a table of cases, so that the reads show several states and the counts can be
  worked out by hand. This settles the entry "the example will be a different one, not the
  pipeline over whole numbers".
- Rejected or not built: a real agent with model calls, which needs a key and gives
  numbers that vary between runs; tasks copied from the public ToolTalk dataset, whose
  final answers are free text with no expected answer to compare; one eval with two
  metrics; a review of the dataset by several models.

### 2026-12-05: the example judges a final answer with a public entailment model, and rules 27 and 28 are reworded for it

- Why: The owner asked for an entailment model for the correctness of a free-text answer,
  and chose the model: `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`, which is public
  under the MIT license. An answer is right when it entails the expected answer, in that
  one direction, so that an answer which says more is still right. On the example's six
  scored answers the model agreed with a person's judgement. Its packages are in an
  optional dependency group, so rule 27 now speaks of the packages the harness needs, and
  rule 28 of the example's reads with a stand-in for the model. The check sits behind a
  function of the example, `AnswerMatches`, and is one of its swap points.
- Rejected or not built: an exact match after normalising the text; entailment in both
  directions, which would refuse a right answer that says more than the expected one;
  loading the model in the tests, which would need its packages and weights in CI.

### 2026-12-05: the example's tool call eval has one metric per tool

- Why: The owner asked whether the read gives a result by tool, and chose one metric per
  tool, beside the metric over all the tasks. Each tool then has its own number,
  completeness and outcome in the report, and the harness needs no change. A tool's metric
  plans only the tasks that expect the tool, so its planned observations are fixed before
  the read. Left to the agent: the floor of 0.5 and no bar, because one to three of the
  eight tasks expect each tool.
- Rejected or not built: one metric whose unit is a call and not a task, which gives
  accuracy over calls and still one number; counting a call to a tool in a task that
  does not expect it in that tool's metric, which the planned observations cannot hold
  because they are fixed before the read.

### 2026-12-05: the review runs by hand, not from a workflow on each pull request

- Why: a repo made from the template inherits the workflow, and without the two model
  keys in its Actions secrets the review fails on the first pull request. The review
  by hand in `docs/agents/REVIEW.md` is the one path.
- Rejected or not built: keeping the workflow; a guard that skips the review when the
  keys are missing.

### 2026-12-06: Add the community files from agent-repo-template 2026-12-06.1

- Why: the repo is public, and GitHub's Community standards checklist looks for a code of
  conduct, a contributing guide, a security policy, issue templates and a pull request
  template. All five were added; security reports go through GitHub's private
  vulnerability reporting.
- Rejected or not built: an email or forwarding address for reports, since the maintainer
  is one person; the Contributor Covenant, whose promise to investigate every report one
  person cannot keep.

### 2026-12-13: a seed is renamed a case, short for test case

- Why: the unit that goes into a read is what most evaluation tools call a test case or
  a sample, and "case" can later hold the targets beside the input. `Seed` is `Case`,
  its `payload` is `input`, and every name built on "seed" follows, such as
  `Eval.cases`, `case_id` and `CaseStatus`. The earlier entries of this log say "seed"
  and name things as they were then, such as `seeds_of`. Read "case" for "seed" in
  them.
- Rejected or not built: a second term, "case", for a seed with its targets, since
  every case would hold one seed and the two would share an id; the class name
  `TestCase`, which pytest takes for a group of tests in a test file.

### 2026-12-13: a metric has a scorer, and the report keeps the score of each observation

- Why: an eval is commonly described in four parts, a case, a scorer, an aggregate and
  a decision, and the harness had no scorer. A metric's calculation both graded each
  observation and averaged the grades, so a report could not say which cases failed,
  and each calculation of the example repeated the same loop. A scorer grades one
  Complete observation, the harness takes the mean of the scores as the number, and
  `MetricReport.scores` holds each score by observation id. The other three parts were
  there under other names: the case with its responses, the metric's number, and the
  bar.
- Rejected or not built: removing `calculate`, which stays for a number that is not a
  mean of scores, such as one with an interval; a metric with both, since the number
  would have two sources; an aggregate other than the mean for a scorer, which
  `calculate` already covers; scores for a metric that is not Evaluable, since the
  rules give such a metric no number.

### 2026-12-13: a case holds what is expected of it, and the system under test never gets it

- Why: a case is like a row of a dataset, with an input and a target. The system is
  given the input only, as a model is at inference, and the scorer is given the output
  and the target, as a loss is. `Case.expected` holds the target. The harness sets it
  to none on the case it sends, so no system can read it however it is written, and
  puts it on each observation for the scorer, by case id. An eval no longer keeps its
  own table of targets by case id.
- Rejected or not built: giving the system the input alone, since the example's replay
  finds a task's recorded output by the case's id and a live system uses the id in
  its logs; leaving it to the author's function not to read `expected`.

### 2026-12-13: a scorer can give the reason for its score, and the report keeps it

- Why: a score says that a case failed and not why. Reading the reasons of the failed
  cases is how the failures of a system are sorted into kinds. A scorer returns the
  score alone or a `Score` with a reason, `MetricReport.score_reasons` holds the
  reasons by observation id, and the text report prints each after its score.
- Rejected or not built: a pass or fail beside the score, set by its own threshold,
  since a scorer that returns true or false already gives the pass rate; a reason on
  every score, since a pass often needs none.

### 2026-12-13: the harness works out an interval from a scorer's scores, with the case as the unit

- Why: a mean of a few scores moves from read to read, and a number with no interval
  invites reading a small difference as a change. The report gives the lower bound of
  a 95% interval around a scorer metric's number. The runs of one case are one unit
  of the standard error, since a case that fails in one run tends to fail in the
  next, and counting each run as a separate score would make the interval too
  narrow. A scorer can then have a bar on the lower bound. The entry of the same day
  on `Case.expected` came with a refusal of that pairing, which this takes out.
- A bar on the lower bound with Complete observations of one case is Not qualified,
  as a criterion not met is: the data cannot carry the comparison. An error would end
  the read on what the system returned.
- Rejected or not built: every score as its own unit; an interval for few cases, such
  as one from the t distribution or from resampling, since the standard library has
  neither and the normal approximation is said to be narrow there; the upper bound in
  the report, since the rules compare the lower bound only.

### 2026-12-13: a correction to the entry on the interval, and no interval when units share a case

- Why: the entry above, on the interval from a scorer's scores, says the refusal of a
  scorer with a bar on the lower bound came with the entry on `Case.expected`. It came
  with the entry "a metric has a scorer, and the report keeps the score of each
  observation". Its second bullet, on a bar with the scores of one case, belongs to its
  "Why". The entry stays as written, since this log is only added to. Beyond that, a
  plan can gather the cases A and B in one observation and A and C in another. Both
  scores then depend on A, and an interval that takes the two as independent is too
  narrow, so the harness gives no lower bound there.
- Rejected or not built: a standard error that allows for units that share a case,
  since a calculation can do it for the eval that needs it; a number from
  `cases_needed_for_margin` below two, since one case gives no interval.

### 2026-12-13: a plan of one observation per case over all its runs

- Why: a system that passes a case in two runs of three is not reliable on it, and a
  mean over every case and run hides that. With `one_observation_per_case` a scorer is
  given a case's responses from every run and grades the case: passed in every run,
  passed in one, or how far the runs agree. A run that failed makes the case's
  observation Degraded, as the assembly rules already say, so no partial case is
  scored. The example replays the same output in every run, so the helper is shown in
  the tests and not in the example.
- Rejected or not built: giving `SystemUnderTest` the run number, since a system at
  inference is given the input only; ready-made scorers for "every run" and "any run",
  since each is one line over the responses and what counts as a pass is the eval's.

### 2026-12-13: a correction to the entry on a plan of one observation per case

- Why: the entry above, "a plan of one observation per case over all its runs", says
  a run that failed makes the case's observation Degraded. By the assembly rules it is
  Degraded only when one of the gathered responses is present. A case that no run
  reached, or that timed out in every run, has an Absent observation. In both the
  observation is not Complete and the case has no score, which is what the helper is
  for. The entry stays as written, since this log is only added to.
- Rejected or not built: nothing. The code already followed the assembly rules, and
  the text of rule 33 and the helper's docstring were corrected.

### 2026-12-13: a read is saved as JSON text, with each response's value

- Why: an earlier number can only be looked at again, or compared with a new one, if
  the read that gave it was kept. `read_report_to_json` gives the whole `ReadReport`
  as text and `read_report_from_json` gives it back equal. The values are saved
  because a person who looks at a failed case needs the output that was scored. They
  must be JSON values, so that the report read back equals the one saved, and a
  reader can turn a value into one. The text carries a format number, so a later
  layout can be told from this one.
- Rejected or not built: leaving the values out, which allows any value and loses the
  outputs; a function given by the caller that turns a value into JSON, since the
  reader is already that place; `pickle`, since the text should be readable by a
  person and by another program; writing the file, since where a read is kept is the
  caller's.

### 2026-12-13: two reads are compared pair by pair, with McNemar's exact test

- Why: two pass rates on the same cases are not independent samples, and most cases
  give the same score in both reads. The pairs that changed carry the difference, so
  `compare_reads` lists them each way and tests their split. The exact form of the
  test is used because the changed pairs are often few. The test is given only when
  no two pairs share a case, for the reason the interval takes the runs of one case
  as one unit, and `MetricReport.cases_of_scores` holds the cases for it. The saved
  read gained that field and kept the format number 1, since no version of the
  template holds the earlier layout.
- Rejected or not built: a test on two means, which ignores the pairing; the
  chi-square form of the test, which needs many changed pairs; a test for scores that
  are not 0 or 1, since the mean difference is given and an eval's own code can test
  it; a text form of the comparison, since no example prints one.

### 2026-12-13: a gate turns a read, or a comparison, into pass or fail

- Why: a number that misses its target, or gets worse, changes nothing until a job
  fails on it. `gate_read` fails on a metric that misses its bar and on one with a
  bar and no number, since a read with too little data has not shown the target is
  met. `gate_comparison` fails only when a metric got worse and McNemar's test puts
  the change below the level, so that a difference within chance does not fail a
  build. `MetricReport` gained `has_bar` and `bar_met`, since the bar's words alone
  do not say whether it was met. The example's entry module ends with exit code 1,
  because its tool calls miss their target, which shows the gate failing.
- Rejected or not built: a gate on a drop in the number alone, which fails on
  chance; a gate on the mean difference of scores that are not 0 or 1, which has no
  test here; a metric with no bar failing the gate when it has no number, since it
  has no target to miss; command-line options for the level or a baseline file,
  since the template has no general command line.

### 2026-12-13: the example evaluates its own judge against labels given by hand

- Why: the correctness eval's number is only as good as the check that says an answer
  is right, and a judge that is a model has to be checked against a person. The third
  eval does it with the harness itself: the judge is the system under test, a case is
  a pair of answers with a person's label as what it expects, and the judge never
  gets the label. The two rates are kept apart because a judge that passes wrong
  answers and one that fails right answers move the correctness number in opposite
  directions. Cohen's kappa is the example's one calculation, since it is not a mean
  of scores. Its bar needs pairs of both labels, so the agreement by chance cannot be
  the whole and the calculation cannot divide by zero.
- Rejected or not built: pairs taken from the tasks' recorded answers, which are
  nearly all right and give no pairs labelled wrong; pairs chosen to make the judge
  fail, since the pairs are made up and the report says what the model gives on
  them; more than one person's labels and their agreement with each other; an
  interval for kappa, which `docs/SPEC.md` leaves to a calculation that needs it.

### 2026-12-17: the example scores citation support by the share of an answer's cited sentences

- Why: an application that answers from retrieved passages can cite a passage that
  does not say what the sentence says, and a check that the marker points at a shown
  passage does not find that. The fourth eval asks the example's entailment model
  whether the cited passages entail each cited sentence. The score of an answer is the
  share of its cited sentences that are supported, since an answer with ten cited
  sentences and one not supported is not as wrong as one with none supported. A second
  metric gives 1 only to an answer with every cited sentence supported: its scores
  are 0 or 1, so a comparison of two reads lists the answers that changed and tests
  the change, which it cannot do for a share. A sentence with no marker has no passage
  to be judged against, so it is left out of both and counted in a third metric, the
  share of sentences that carry a citation. An answer that cites one sentence of five
  then does not look right on support alone. The model is called in the scorer, as in
  the eval of the agent's answers, so that the system under test is the application
  alone. It keeps its score for each pair of texts, because two metrics ask about the
  same sentences. The eval of the judge takes either kind of pair, so the judge of a
  cited sentence is checked against labels given by hand with the same code.
- Rejected or not built: one score for the whole read over all cited sentences, which
  lets a long answer outweigh a short one; counting a sentence with no marker as not
  supported, which cannot tell a wrong citation from a missing one; the judge inside
  the system under test, which makes the judge part of what the read calls the
  system; a sentence splitter from a language library, which the example does not
  need for its records and which a use can put in at the swap point; scoring an
  application that declines to answer.

### 2026-12-19: the package can be installed in another project

- Why: a project that measures with the harness and keeps its own code in its own repo
  had to start from the template or copy the modules it needed, and copied modules go
  out of step with later versions. `pyproject.toml` now has a build section, so such a
  project installs `eval_harness` from a version's git tag and moves to a later
  version by changing the tag. The install holds `eval_harness` alone, since the
  example is a demonstration and not part of the harness. The repo is still a
  template: starting a repo from it works as before, and is the way to replace a
  module of the harness.
- Rejected or not built: publishing the package to a package index, which a git tag
  makes unnecessary; a `src` folder, which would move every module for no gain; the
  example in the install.

### 2026-12-19: the higher score is the better outcome, and a scorer's bar is never "at or below"

- Why: a metric could have a scorer that gives 1 for the bad outcome, such as an answer
  with a wrong citation, and a bar "at or below". The comparison of two reads takes a
  score that went from 1 to 0 as pass to fail, so the comparison gate failed such a
  metric when it improved. A score now means one thing wherever it is read: 1 is the
  good outcome. `plan_read` refuses a scorer with a bar "at or below" before any call,
  and its message says to score the good outcome as 1 and set the bar "at or above".
  A calculation gives no scores, so a number such as a false positive rate keeps a
  bar it must stay under.
- Rejected or not built: a direction carried in each metric's report and read by the
  comparison, which changes the format of a saved read, leaves `fail_to_pass` and
  `pass_to_fail` with the wrong meaning for such a metric, and gives a metric with no
  bar no direction at all.

### 2026-12-19: the example shows an observation that gathers two responses

- Why: an observation that gathers several responses, and is Complete only when all of
  them can be used, is what the harness is built around, and each of the example's
  evals named one response. The sixth eval gathers a task's tool calls and its final
  answer on the agent's recorded outputs, which already hold a task whose answer is
  right and whose call cannot be read: the eval of the answers scores it, and the eval
  of whole tasks does not. It reuses the readers and the scorers of the first two
  evals and adds no data. It has no bar, since the first two evals hold the targets
  and a third reason from the same tasks would say nothing new at the gate.
- Rejected or not built: a second response added to one of the first two evals, which
  would change their numbers; new recorded outputs for it.
