# The measurement rules

The rules every evaluation on this harness follows. The harness applies them. An
evaluation supplies only what these rules leave to each evaluation, and cannot skip or
restate them.

One example is used throughout. A system takes a question, finds passages, and then
writes an answer from them. It gives two responses for each question: the passages and
the answer.

## Terms

| Term | Meaning |
|---|---|
| Eval | A set of metrics that measure one property of the system under test, with the cases, the runs and the targets they use |
| Read | One execution of an eval: all its runs and the metrics computed from them |
| Run | One pass over the cases inside a read |
| Case | One test case: one input sent into a read and, when the eval has one, what is expected back for it. The system under test is given the input and never what is expected. A scorer or a calculation is given both |
| Call | One invocation of the system under test. It takes a case with what is expected taken off, so the case's id and input, and returns responses |
| Response | One named output a call returns, in one state. A response can hold a list, and the list can be empty |
| Observation | The set of responses a metric gathers into one unit of its number. The metric names which responses it gathers |
| Assembly | The step at the end of a read that gathers, for each observation, the responses the metric requires, and sets the observation's state from their states. It does not change any response's state |
| Scorer | A function that grades one Complete observation and returns its score, such as 1 for a pass and 0 for a fail. It can give the reason for the score with it |
| Metric | One number an eval computes from what a read's runs return, with its own target and completeness floor. It is the mean of a scorer's scores, or what a calculation over all the Complete observations returns |
| Target | The value a metric's number is compared with |
| Outcome | Whether a read gives one metric a number |

## Response states

Every response ends in one of six states. Its state is the one it has after the last
retry of its call. Succeeded and Skipped are not failures. Every other state is a
response failure.

| State | When |
|---|---|
| Succeeded | The response came back in the expected shape. A response that is an empty list, for a valid reason, has Succeeded |
| Skipped | The step did not run because the system chose not to run it for this input. Nothing went wrong |
| Errored | The system reported an error for the response, or its call raised an error other than the read's time-out |
| Malformed | The response came back, but not in the expected shape |
| Not returned | The response was started and did not come back, for a reason other than Errored or Malformed. Every response of a call that passed the read's time-out is Not returned |
| Not reached | The step did not run because something stopped the process before it got there: the read stopped before the case was sent, or an earlier step failed, or the process was stopped partway |

In both Skipped and Not reached the step never ran. What separates them is why. Skipped:
the process went as the system intended, and the system chose to leave the step out.
Not reached: the process would have run the step, and something stopped it first.

A response is present when it Succeeded, Errored or is Malformed.

| Response state | Present | Failure |
|---|---|---|
| Succeeded | yes | no |
| Skipped | no | no |
| Errored | yes | yes |
| Malformed | yes | yes |
| Not returned | no | yes |
| Not reached | no | yes |

Not returned is kept apart from Errored because it is sometimes not known whether that
response errored or was lost.

A response can carry a finer kind under its state, such as a time-out under Not
returned. The kind never replaces the state.

## How a response gets its state

The system under test runs its own process. The harness does not run the system's steps.
After a call, it looks for each response the eval names, by name, in what came back. The
eval gives a reader for each response. The reader looks at what came back and reports
one of six things, and the harness gives the state.

| The reader reports | State |
|---|---|
| The response is here, in the expected shape | Succeeded |
| The response is here, but not in the expected shape | Malformed |
| The system reported an error for it | Errored |
| The response is not here, because the system chose not to run that step for this input | Skipped |
| The response is not here. It was started and did not come back | Not returned |
| The response is not here | Skipped or Not reached, from the case's two events below |

A reader reports that a response was started and did not come back only when what came
back shows that it started. Otherwise it reports that the response is not here.

The reader decides whether an empty list has a valid reason. An empty list it accepts
has Succeeded, and one it rejects is Malformed.

## The two events of a case

For every case in every run, the harness records two events.

| Event | When it is recorded |
|---|---|
| Started | The case was sent to the system |
| Completed | The system's process ran to its end for that case. The eval gives one check that reads this from what came back. A call that raised an error or passed its time-out did not complete |

The two events tell Skipped from Not reached for a response that is not there. A reader
does not have to work out the reason.

| The case | A response that is not there |
|---|---|
| Was not started | Not reached |
| Started and did not complete | Not reached |
| Started and completed | Skipped |

A reader that can see more in what came back says so, and that stands. For example, on
a process that did not complete, a reader that can see the system took the other of two
branches reports that the system chose not to run its step, and the response is Skipped.

## Steps the process did not get to

Whether the case was never sent, or something failed between two steps, is the same for
the response: the process was stopped before it, and it is Not reached. In a process of three steps
A, B and C, when the system reports an error for A and stops, A is Errored, and B and C
are Not reached.

So one problem can give more than one response failure. Each state says what happened to
that response. Counting a problem once, at the step where it began, is a later reading
of the report against the system's own process, and the harness does not do it.

A step the system chose not to run is Skipped, and it says nothing about the steps
after it. They get the states they earned.

A response that came back as an empty list, for a valid reason, has Succeeded. What the
next response gets depends on what the system then did: Skipped when the system does
not run the next step on an empty list, and Not reached when it was meant to run it and
failed first.

When a call gives nothing back, no reader can run, and the harness sets the state of
every response of that call from what it knows about the call.

| What the harness knows about the call | State of every response of the call |
|---|---|
| The case was never sent, because the read had stopped | Not reached |
| The call raised an error | Errored |
| The call passed its time-out | Not returned |

| What happened, in the example | Passages | Answer |
|---|---|---|
| The read stopped before the question was sent | Not reached | Not reached |
| The call raised an error | Errored | Errored |
| The call passed its time-out | Not returned | Not returned |
| The system reported an error for the passages, and stopped | Errored | Not reached |
| The passages came back empty, and the system writes no answer from no passages | Succeeded | Skipped |
| The passages came back empty, and something failed before the answer step | Succeeded | Not reached |
| The passages came back, and the system reported an error for the answer | Succeeded | Errored |
| The passages came back, and something failed before the answer step | Succeeded | Not reached |
| The passages came back, and the answer was started and did not come back | Succeeded | Not returned |
| The system answered without finding passages, as it does for some questions | Skipped | Succeeded |
| Everything came back | Succeeded | Succeeded |

## Observation states

An observation is a set of responses with no order. Its state follows from the states of
the responses it gathers, and from nothing else.

| State | When |
|---|---|
| Complete | Every response it gathers Succeeded or was Skipped |
| Degraded | At least one response it gathers is present, and at least one is a failure. A Degraded observation is marked with its failure states |
| Absent | No response it gathers is present, and at least one is Not returned or Not reached |

An observation gathers at least one response. Every set of response states then gives
exactly one observation state: no failure is
Complete, a failure with something present is Degraded, and a failure with nothing
present is Absent.

| Responses gathered | State |
|---|---|
| Succeeded, Skipped | Complete |
| Skipped, Skipped | Complete |
| Succeeded, Not reached | Degraded |
| Errored | Degraded |
| Not reached, Not reached | Absent |
| Skipped four times, Not reached | Absent |

An observation that gathers only the answer follows the same rows. When the passages
failed and the process stopped before the answer, the answer is Not reached and the observation
is Absent. When the system chose to write no answer, the answer is Skipped and the
observation is Complete.

## What each read sets

Before it starts, a read sets two things for its calls:

- Time-out: how long a call may take. Each attempt gets the full time-out.
- Retries: how many times a failed call is sent again. A call is failed when any of its
  responses is a failure. The whole call is sent again with no wait, and the last
  attempt gives the final state of every response of that call. So a response that
  Succeeded on one attempt can end as a failure, when another response of the same call
  failed and the call was sent again.

Together they make every response reach a final state, so every planned observation ends
Complete, Degraded or Absent, unless the read ends with an error in the eval's own code.

A read can be stopped. A stop is final: no case is sent after it and no call is retried.
A call that is running when the read is stopped runs until it returns or passes its
time-out.

## What each metric sets

Before the read starts, every metric sets five things:

- Planned observations: the list of observations the metric expects, fixed from the
  cases and the number of runs and never from what the system returns. A metric has at
  least one. Which responses each one gathers is fixed with the list, and is at least
  one. Only their states and their contents depend on the read.
- Which observations count: only Complete ones.
- How the number is worked out: by a scorer or by a calculation, and never both. A
  scorer grades one Complete observation, and the number is the mean of the scores. A
  calculation is given all the Complete observations and returns the number. It is for
  a number that is not a mean of scores, such as a rate of agreement.
- Completeness floor: each metric sets its own. Completeness is the share of the planned
  observations that are Complete. An observation whose case the read never reached
  counts against it.
- Bar, if the metric has one: its target, and how the number is compared with it. That
  is the number or the lower bound of its interval, in which direction, and the criteria
  the data must meet for the comparison, such as a minimum count.

## Outcome states

Each read that does not end with an error in the eval's own code gives each metric one
outcome.

| State | When |
|---|---|
| Ineligible | Completeness is below the metric's floor, or no observation is Complete |
| Not qualified | The metric has a bar. Completeness is at or above the floor and at least one observation is Complete, but the data does not meet the bar's criteria. A bar on the lower bound of a scorer's interval has one criterion of the harness's own: the Complete observations give an interval |
| Evaluable | Completeness is at or above the floor, at least one observation is Complete, and the data meets the bar's criteria, if the metric has a bar. The read gives the metric a number. With a bar, the bar says how the number compares with the target |

A metric with a floor of 0 and no Complete observation is Ineligible, because there is
nothing to compute its number from.

A number that misses its target is still Evaluable.

## What each read reports

For each metric:

- The metric's number, when the outcome is Evaluable, computed from the Complete
  observations.
- The score of each Complete observation, when the outcome is Evaluable and the metric
  has a scorer, with the reason for the score when the scorer gave one.
- The lower bound of the number's interval, when the outcome is Evaluable. For a metric
  with a scorer the harness works it out from the scores, as the lower end of a 95%
  interval around their mean, when the Complete observations are of two or more
  units. The observations that gather responses of the same cases are one unit. So
  the runs of one case count as one unit, because a case that fails in one run
  tends to fail in the next. There is no interval when two units share a case. For
  a metric with a calculation it is the one the calculation returned, if any.
- The outcome.
- The number against its target, when the outcome is Evaluable and the metric has a
  bar, in the words the bar sets.
- Completeness, against the metric's completeness floor.
- Degraded and Absent observations: the number and the share of the planned
  observations, for each.
- Complete observations in which no response Succeeded: the number. Every response of
  such an observation was Skipped, so it counts toward completeness and holds nothing to
  measure.
- Response failures: how many of the responses the metric gathers ended in each failure
  state. A response gathered by two of the metric's observations is counted once for
  that metric.

For the read as a whole: how many cases, over all runs, were not started, were started
and did not complete, and completed.

## Errors in an eval's own code

A reader, a scorer, a calculation or a criterion that raises an error ends the read with that
error. No state is made up for it, because the states describe the system under test and
not the eval.
