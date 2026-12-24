---
trigger: always_on
description: 3-repo GitHub Project workflow, issue/branch naming, commit messages, plan lifecycle, SRS/master-plan updates, and model-switching sequence.
---

# Workflow & GitHub Project Rules

## 1. Three-Repository Topology

| Repo | Local Path | GitHub Remote | Purpose |
|---|---|---|---|
| `Motion-Node` | `.` (root) | `Sasindu99-ai/Motion-Node` | Orchestration, `docs/`, `plans/`, `device-simulator/`, `firmware/`, `infra/` |
| `Motion-Node-API` | `backend/` | `Sasindu99-ai/Motion-Node-API` | Django + DRF + PostgreSQL API |
| `Motion-Node-Web` | `frontend/` | `Sasindu99-ai/Motion-Node-Web` | Next.js App Router + TypeScript + Tailwind + shadcn/ui |

## 2. GitHub Project & Branching Lifecycle

- **Sprint cadence:** 1-week sprints on the GitHub Project board (`Backlog` -> `Ready` -> `In Progress` -> `In Review` -> `Done`).
- **Default branch:** `dev` on all three repositories.
- **Standard step-by-step sequence for each new task/slice:**
  1. **Issue & Branch Setup (before planning):** Tell the user which repo(s) to use, what issues to create on the GitHub Project (use parent/sub-issues **only within the same repo**; cross-link issues across different repos by reference), exact `feature/<feature-branch>` name(s) to create from `dev`, and PR(s) to open to `dev` (so the board moves to `In Progress`). Wait for the user to complete this and confirm.
  2. **Planning:** Ask the user to switch to a high-reasoning model (e.g., Opus, Neon, or Carbon), then design and write `plans/NNN-<slug>.md` and update `docs/SRS.md` (FRs/NFRs) and `plans/MASTER_PLAN.md`.
  3. **Execution:** Once the plan is finalized, ask the user to switch to a fast execution model (e.g., Hydrogen or Helium), then check out the `feature/<feature-branch>` branch(es) the user created and execute the plan.
  4. **Review & Merge:** When execution & quality gates pass, provide commit message + description (if the user is committing manually) and PR/review next steps so the user can move the issue to `In Review`, approve, and merge to `dev` (`Done`).
- **Milestones & Production:**
  - Major completed parts: PR `dev` -> `main`.
  - Production CD (`Motion-Node-API` and `Motion-Node-Web` only): PR merge to `prod` triggers automated deployment to the VPS.

## 3. Manual Commit Guidance

Whenever the user needs to commit changes manually, **always** provide:
- **Commit message (title):** concise imperative summary (e.g. `feat(api): add device registry endpoint`).
- **Commit description (body):** brief bullet points or explanation of what changed and why.

## 4. Plans & Documentation Lifecycle

- Save plans in `plans/` numbered sequentially: `000-<slug>.md`, `001-<slug>.md`, etc.
- Once a plan is executed and verified:
  1. Write a concise completion summary in `plans/summary/NNN-<slug>.md`.
  2. Move `plans/NNN-<slug>.md` to `plans/executed/NNN-<slug>.md`.
- Continuously update `docs/SRS.md` (FRs and NFRs) and `plans/MASTER_PLAN.md` as requirements and scope evolve issue-by-issue.

## 5. Model Usage Protocol

The agent cannot switch its own active chat model. Always ask the user to switch manually:
- **Before planning / architecture / SRS updates:** ask to switch to a high-reasoning model (e.g., Opus, Neon, or Carbon).
- **Before executing a finalized `plans/NNN-*.md`:** ask to switch to a fast, token-efficient execution model (e.g., Hydrogen or Helium).
