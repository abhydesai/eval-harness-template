# Starting your own evaluation harness from this template

Follow these steps once, in order, in a repo that was started from
`eval-harness-template`. The last step deletes this file. In the template's own repo,
skip this file.

Change no code until step 3 is agreed. Ask the questions a few at a time and wait for
the answers.

## 1. Ask about the use

- What system is evaluated, and how one call to it is made: a Python function, an HTTP
  service, a model API, a subprocess, or outputs that were recorded earlier.
- What one call returns, and which named outputs in it an evaluation needs. Whether the
  system sometimes leaves a step out on purpose, and how its output shows that it ran
  to its end.
- The project's name, as it is written in a title, and whether the repo is public or
  private.
- What each evaluation measures, and for each of its metrics: what one unit of the
  number is, how one unit is scored, the target, and how much of the planned data must
  be usable before the number counts.
- Where the inputs come from, about how many there are, and how many runs a read makes
  over them.
- How long one call may take, whether a failed call is sent again, and whether calls
  cost money.
- Whether an output is judged by an exact comparison, by a model, or by a person.
- Whether the system needs keys, and where the reads run.
- How a change reaches `main` and whether `ai-code-review` reviews each change, as
  `docs/agents/REVIEW.md` describes.

## 2. Run the example as it is

Follow "Run the example" in `README.md`. Then read `docs/spec/measurement-rules.md`
with the person's system in mind, and show the person the five printed reports and the
table of tasks in "The example" of `docs/spec/harness.md`. This shows the person what
they start from: the states, completeness, the outcomes and the lines of a report.

Go on when the command has printed its five reports. If the entailment model's packages
cannot be installed or its weights cannot be downloaded, run `npm test`, which runs
the same five reads with a stand-in for the model. When it passes, show the person the
reports printed in "Run the example" of `README.md`, go on, and take the reason to
step 3 as one of the answers.

## 3. Agree what changes

Compare the answers with what is built. `docs/SPEC.md` lists what is built and, under
"Not built, and where each attaches", what is left out. The table below covers the
common differences.

| The answer | What it needs |
|---|---|
| The system is a Python function, or its outputs are already recorded in a file | A function of the type `SystemUnderTest`, or the example's `replay_recorded_outputs` on tasks built from the person's file |
| The system is an HTTP service, a model API or a subprocess | A new function of the type `SystemUnderTest` that makes the call. Its errors and time-outs need no handling: the harness turns them into states |
| The evaluation measures something else than tool calls or final answers | A new file beside the example evaluations, with a reader for each response it names and a scorer for each metric |
| A metric's number is not a mean of scores, for example a rate of agreement between two judges | A calculation in place of the metric's scorer, a function of the type `Calculate`, as `cohens_kappa` is in the example |
| A metric's unit is one input across all its runs, for example whether it passed in every run | `one_observation_per_case` as the metric's plan |
| A metric's unit is something else, for example two inputs compared | A new function of the type `PlanObservations` |
| An output is free text with an expected answer | The example's `answer_is_entailed`, as it is |
| An output is an answer that cites retrieved passages | The example's `citation_support_eval`, with a function that returns the application's answer and passages in the shape of `example/recorded_rag_outputs.json` |
| An output is judged by a model API | A function of the type `AnswerMatches`, or the scorer's own code |
| The judge must be checked against labels given by people | The example's `judge_agreement_eval`, as it is, on the person's own labelled pairs in place of `example/labelled_answer_pairs.json`. The pairs need one or more of each label, or the eval is refused before any call |
| Outputs are compared exactly | A scorer that compares them. The entailment model, its module and its dependency group are deleted with the example that uses them |
| The inputs are in a dataset or another file format | Code that builds the cases, each with its input and what is expected for it, as `load_agent_tasks` and `cases_of` do in the example |
| Calls cost money and a read must stop at a limit | A new function of the type `StopCheck` |
| Several evaluations read the same call to a live system | A function that saves what each call returned and replays it, so the system is called once per input |
| The reports are saved or written as JSON | `read_report_to_json` and `read_report_from_json`, as they are. A response's value must be a JSON value, which a reader can make it |
| A read is compared with an earlier read | `compare_reads`, as it is, with the earlier read saved by `read_report_to_json` |
| A build must fail when a metric misses its target, or when a read is worse than an earlier one | `gate_read` and `gate_comparison`, as they are, called from the CI job as the example's entry module calls `gate_read` |
| Calls must run in parallel, or wait between retries | A change to the loop in `collect_responses` |

The measurement rules stay as they are. If an answer seems to need a different rule,
for example another state or another meaning of completeness, say so to the person and
ask before changing `docs/spec/measurement-rules.md`.

Show the person the list of what their answers need, in the order you would build it,
and say what stays as it is. Wait for the person to agree to the list. "Swap points" in
`docs/spec/harness.md` says what each replacement must hold.

## 4. Make the repo the person's own

- `README.md`: replace the title and the opening with the project's own name and use.
  Remove "Make it your own" and the row for `docs/agents/START.md` in "Files". Rename
  "Change the template" to "Change the code". Keep "Write an evaluation" and "Swap
  points", and rewrite "Run the example" once the person's own evaluation runs.
- `AGENTS.md`: replace the "Started from" line with "Started from
  [eval-harness-template](https://github.com/abhydesai/eval-harness-template),
  version" followed by the version in the template's `CHANGELOG.md`. Write the answers
  on the way of working under "Before the merge" and "Commits and pushes".
- `docs/SPEC.md`: rewrite "What the app does" for this project. Keep the rest, and
  update it in each change that alters how the harness works.
- `docs/DECISIONS.md`: keep it. Its entries say why the harness works as it does. Add
  an entry for each choice made in step 3, with what was turned down.
- `docs/agents/IMPROVE.md`: remove the dated lines under "Mistakes seen once". They
  are from the template's own build.
- `CHANGELOG.md`: replace its entries with one line that names the template version the
  project started from.
- `pyproject.toml`: set `name`, `description` and `version`, then run `uv lock`. Set
  `name` in `package.json` too. The package folder `eval_harness` keeps its name unless
  the person asks for another.
- `example/`: keep it while the README's command uses it. When the person's own
  evaluation replaces it, update "The example" and rule 28 in `docs/spec/harness.md`
  in the same change.
- `.env.example`: if the person's system needs keys, add it with the name of each key
  and no values.
- `LICENSE`: it is the template's MIT license. Ask the person which license their
  project has. The MIT license asks that the template's copyright and permission notice
  stay with the code taken from it, so keep that notice in the repo under any choice.

Run `npm run check`.

## 5. Plan the first change and delete this file

If step 3 named anything to build, create the file for the first piece of work in
`docs/work/`, as `docs/work/README.md` describes. Then delete this file and the
"Starting your own evaluation harness" section of `AGENTS.md`.

Ask the person to commit and push. Wait until the `check` job has passed on GitHub.
