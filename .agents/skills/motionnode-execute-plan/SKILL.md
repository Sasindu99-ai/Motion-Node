---
name: motionnode-execute-plan
description: Execute a numbered MotionNode plan (plans/NNN-*.md) on the user-created feature branches, verify quality gates, write a completion summary in plans/summary/, and move the plan to plans/executed/.
---

# MotionNode — Execute a Plan

Use this skill when the user asks to execute a finalized plan `plans/NNN-*.md` (after switching to an execution model like Hydrogen / Helium).

## Steps

1. **Read the plan & context:** Read `plans/NNN-<slug>.md` completely, along with relevant sections of `docs/SRS.md`, `docs/device/telemetry-contract.md`, and `.agents/rules/`.
2. **Checkout feature branches & verify preconditions:**
   - Check out the `feature/<feature-branch>` branch(es) the user created in the target repo(s) (`Motion-Node`, `backend/`, `frontend/`).
   - Verify all preconditions in the plan are met; if unmet, stop and report.
3. **Implement & test:**
   - Follow the plan's scope strictly; do not add unrequested features.
   - Add/update tests in the same change.
   - Run the applicable checks from `.agents/rules/50-quality-gate.md`. Do not declare completion if any check fails.
4. **Archive the plan:**
   - Create `plans/summary/NNN-<slug>.md` summarizing: files changed per repo, tests/checks run with observed results, any SRS/Master Plan updates, and PR instructions.
   - Move `plans/NNN-<slug>.md` to `plans/executed/NNN-<slug>.md`.
   - Update `plans/MASTER_PLAN.md` status for `NNN` to `Executed`.
5. **Report commit & PR next steps:**
   - If the user is committing manually, provide a clear **commit message** and **commit description** per repo.
   - Confirm the `feature/<feature-branch>` -> `dev` PR(s) ready for the user to move to `In Review`, approve, and merge (`Done`).
