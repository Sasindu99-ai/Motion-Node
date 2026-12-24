---
name: motionnode-plan-and-issue
description: Prepare GitHub issues and feature branches across the 3 repos, then write a numbered plan in plans/ and update SRS/Master Plan.
---

# MotionNode — Issue Setup & Planning

Use this skill when starting a new feature, sprint slice, or architectural step.

## Phase A — Issue & Branch Instructions (Before Planning)

1. Identify which repo(s) are affected: `Motion-Node`, `Motion-Node-API`, and/or `Motion-Node-Web`.
2. Give the user clear instructions to set up in GitHub / GitHub Project:
   - Target repo(s)
   - Issue titles and brief scopes (use parent/sub-issues **only within the same repo**; for multi-repo slices, create a standalone issue in each affected repo and cross-link them in the descriptions/GitHub Project)
   - Exact `feature/<feature-branch>` name(s) to create from `dev`
   - Opening draft/linked PR(s) to `dev` (moves issue to `In Progress`)
3. Wait for the user to complete those steps manually and confirm.

## Phase B — Planning (High-Reasoning Model)

1. **Model check:** Ask the user to switch to a high-reasoning model (e.g., Opus / Neon / Carbon) before drafting the plan.
2. **Load context:** Read `docs/SRS.md`, `docs/architecture/system-architecture.md`, `docs/device/telemetry-contract.md`, and `plans/MASTER_PLAN.md`.
3. **Determine next plan number:** Check `plans/` and `plans/executed/` for the highest `NNN-` number and increment by 1 (starting at `000`).
4. **Write `plans/NNN-<slug>.md`:** Include Objective, Scope (In/Out), Repo(s), Issue(s) & Branch name(s), SRS Traceability, Preconditions, Implementation steps per repo, and Quality Gate acceptance checks.
5. **Update living docs:**
   - Add/refine FRs and NFRs in `docs/SRS.md` as needed.
   - Update `plans/MASTER_PLAN.md` with the new plan entry.
6. **Hand off for execution:** Ask the user to switch to a fast execution model (e.g., Hydrogen / Helium) before executing `plans/NNN-<slug>.md`.
