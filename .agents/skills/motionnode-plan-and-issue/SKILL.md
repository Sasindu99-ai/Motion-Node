---
name: motionnode-plan-and-issue
description: Prepare numbered GitHub issues and feature branches across the 3 repos, then (after CB/CMR) write a numbered plan in plans/ and update SRS and the Master Plan.
---

# MotionNode — Issue Setup & Planning

Follow `.agents/rules/10-workflow-and-github-project.md` (numbering, shortcuts, sequence).

## Phase A — Issue & branch instructions (before planning)

1. Identify affected repo(s): `Motion-Node`, `Motion-Node-API`, `Motion-Node-Web`.
2. Read the Issue Registry in `plans/MASTER_PLAN.md` to find the next free top-level number.
3. Give the user a table with, per issue: number + title (`1.`, `1.1.`, `1.1.1.` — max depth 3, no plan numbers), repo, parent (same repo only), **Priority** (`Critical`, `Major`, `Minor`), **Size** (`XS`, `S`, `M`, `L`, `XL`), short scope, and exact `feature/<feature-branch>` name (from `dev`).
4. Remind the user that PRs are opened only after the work is committed and pushed.
5. Wait for `CB` (branches created + reasoning model) or confirmation followed by `CMR`.

## Phase B — Planning (reasoning model)

1. If not already confirmed, ask the user to switch to Opus / Neon / Carbon.
2. Read `docs/SRS.md`, `docs/architecture/system-architecture.md`, `docs/device/telemetry-contract.md`, `plans/MASTER_PLAN.md`.
3. Next plan number = highest `NNN` across `plans/` and `plans/executed/` + 1.
4. Draft `plans/NNN-<slug>.md`: Objective, Scope (in/out), Issues & branches, SRS traceability, Decisions (confirmed / open), Preconditions, Implementation steps per repo, Tests & quality gate, Post-merge manual steps.
5. Discuss open decisions with the user and finalize the plan; mark it `Status: Final`.
6. Update `docs/SRS.md` (FR/NFR changes) and `plans/MASTER_PLAN.md` (roadmap row + Issue Registry).
7. Ask the user to switch to Hydrogen / Helium and reply `CME` to start execution.
