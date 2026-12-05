# Improve

Run this after the review fixes and before the merge.

1. Look at what went wrong on this change: the review's findings, what the person
   corrected and what the checks caught.
2. Compare each mistake with the log at the end of this file.
   - If it is not in the log, add it as one line.
   - If it is in the log, it has happened twice. Add the correction to `AGENTS.md`, or
     suggest a change to `docs/agents/STANDARDS.md` for the person to make. The review
     reads `STANDARDS.md` and does not read `AGENTS.md`. If a tool can catch it, add it to
     the checks instead. Then remove its line from the log.
3. Remove any instruction that is out of date. Don't remove or weaken a check; ask first,
   as `docs/agents/CHECKS.md` says.
4. Improve this file, so that the next round makes a better change. Keep this as the last
   step.

## Mistakes seen once

Add one line per mistake at the end: the date and what went wrong.

- 2026-12-05: tests carried `ty: ignore` where they broke the types on purpose. The
  review blocks every added suppression, so write the test within the types.
- 2026-12-05: the work file said the example would be replaced, with no entry in
  `docs/DECISIONS.md` for the decision it reversed.
- 2026-12-05: stage 5 went up as one pull request of over 2,000 changed lines, more
  than half of them in `uv.lock`, and its review reached the spending cap without
  completing. Keep a pull request to about 700 changed lines, and split a larger stage
  before the push.
