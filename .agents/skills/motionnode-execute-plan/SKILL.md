---
name: motionnode-execute-plan
description: After CME, execute a finalized MotionNode plan (plans/NNN-*.md) on the user-created feature branches, verify quality gates, write the summary, archive the plan, and hand over commit messages and PR steps.
---

# MotionNode — Execute a Plan

Use when the user replies `CME` (execution model active) for a plan marked `Status: Final`.

## Steps

1. **Read** `plans/NNN-<slug>.md` fully plus the relevant `docs/` sections and `.agents/rules/`.
2. **Check out branches:** in each target repo (`.`, `backend/`, `frontend/`) run `git fetch` and check out the user-created `feature/<feature-branch>`. If a branch is missing, stop and ask.
3. **Verify preconditions**; if unmet, stop and report.
4. **Implement** strictly within scope; add tests in the same change.
5. **Run the quality gate** from `.agents/rules/50-quality-gate.md` and record the observed results. Never claim a check passed without running it.
6. **Archive:**
   - write `plans/summary/NNN-<slug>.md` (files changed per repo, checks run + results, doc updates, follow-ups);
   - move the plan to `plans/executed/NNN-<slug>.md`;
   - mark the plan `Executed` and its issues `In Review (pending PR)` in `plans/MASTER_PLAN.md`.
7. **Hand over**, per repo:
   - commit message (title) + commit description (body);
   - PR to open after pushing: `feature/<feature-branch>` -> `dev`, with suggested PR title and `Closes #<n>` lines;
   - any post-merge manual steps (branch protection, secrets, settings).
