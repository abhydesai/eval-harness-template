# Build the harness

Status: in progress

## What and why

Build the harness that `docs/SPEC.md`, `docs/spec/measurement-rules.md` and
`docs/spec/harness.md` describe. Nothing exists yet beyond the documents.

## Spec

`docs/SPEC.md` and the two files in `docs/spec/`. The rule numbers below are the ones in
`docs/spec/harness.md`.

## Plan

Each step ends with `npm run check` passing. Each stage is one pull request, with a
review before its merge.

Stage 1

- [x] 1. Checks, hooks and CI as `docs/agents/CHECKS.md` describes, for the Python half
      only, with the agent hooks for Claude Code. Proof: `npm run check` passes on a
      placeholder module and test, and the `check` job passes on GitHub. Then delete
      `docs/agents/START.md` and "Starting a new project" from `AGENTS.md`.

Stage 2

- [x] 2. `measurement_states.py` and `assemble_observations.py`. Proof: rules 13 to 15.
- [x] 3. `eval_definition.py`, `swap_points.py` and `plan_read.py`, with the two
      helpers for authors. Proof: rules 1 and 2.

Stage 3

- [x] 4. `read_responses.py`, with call results written in the tests. Proof: rules 4 to
      6, 8 and 12.
- [x] 5. `call_with_time_out.py`. Proof: rule 7, with a system in the test that waits
      on an event.
- [x] 6. `collect_responses.py`. Proof: rules 3 and 9 to 11.

Stage 4

- [x] 7. `report_metric.py`. Proof: rules 16 to 25, with observations built in the
      test.
- [x] 8. `run_read.py`. Proof: rules 26 and 29, and one read through a system in the test that
      gives a Complete, a Degraded and an Absent observation, with the whole report
      checked.

Stage 5

- [x] 9. `example/` and `render_read_report.py`. Proof: rules 27 and 28. By hand,
      `uv run --group entailment python -m example` prints two reports, their numbers
      are the counts worked by hand, and the entailment model's judgement of each
      scored answer is the one a person gives.
- [ ] 10. The README: how to run the example, how to write an eval, the swap points and
      the files. The architecture diagram is checked against the code. Proof: on a
      fresh clone, the README's steps alone add a third metric to the example eval.
      Also `docs/agents/START.md`, written for someone who starts a project from this
      template, with a "Starting a new project" section in `AGENTS.md` that points to
      it.

## Open questions

None.

## Notes for the next session

The findings of the consistency panel and the spec's design choices are settled, and
are in `docs/DECISIONS.md`. Stages 1 to 3 are merged. Stage 4 is built on the branch
`build-the-report`. Stage 5 is built in three pull requests, each under about 700
changed lines: the example's two evals, then the check of an answer with the report as
text and the command, then the README and the start instructions. The first is merged, and
the second is on the branch `build-the-answer-check-and-text-report`. Next is step 10.
