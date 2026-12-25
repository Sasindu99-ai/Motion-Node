---
trigger: always_on
description: 3-repo GitHub Project workflow, issue numbering, branch naming, user shortcuts (CB/CMR/CME), commit messages, plan lifecycle, SRS/master-plan updates, and model-switching sequence.
---

# Workflow & GitHub Project Rules

## 1. Three-Repository Topology

| Repo | Local Path | GitHub Remote | Purpose |
|---|---|---|---|
| `Motion-Node` | `.` (root) | `Sasindu99-ai/Motion-Node` | Orchestration, `docs/`, `plans/`, `device-simulator/`, `firmware/`, `infra/` |
| `Motion-Node-API` | `backend/` | `Sasindu99-ai/Motion-Node-API` | Django + DRF + PostgreSQL API |
| `Motion-Node-Web` | `frontend/` | `Sasindu99-ai/Motion-Node-Web` | Next.js App Router + TypeScript + Tailwind + shadcn/ui |

## 2. User Shortcuts

| User says | Meaning | Agent's next action |
|---|---|---|
| `CB` | Issues and `feature/*` branches are created **and** the model is switched to a reasoning model | Start/continue **planning** (Phase 2) |
| `CMR` | Model switched to a reasoning model (Opus / Neon / Carbon) | Start/continue **planning** |
| `CME` | Model switched to an execution model (Hydrogen / Helium) | Check out the user-created `feature/*` branches and **execute** the finalized plan |
| `IC` | Issues closed on GitHub Project | Mark issues `Done` in `plans/MASTER_PLAN.md` |
| `PRM` | PRs merged into `dev` | Pull `dev` across affected repos, mark issues/plan `Done`, and prepare the next slice |

## 3. Standard Sequence for Every Task / Slice

1. **Issue & branch setup (before planning).** Tell the user:
   - target repo(s);
   - issues to create, using the numbering scheme in §4, with **Priority** (`Critical`, `Major`, `Minor`) and **Size** (`XS`, `S`, `M`, `L`, `XL`);
   - exact `feature/<feature-branch>` names to create from `dev`.
   Then wait for the user to do this manually and confirm (usually with `CB`).
2. **Planning (reasoning model).** If the user has not confirmed a reasoning model, ask them to switch (Opus / Neon / Carbon). Discuss open decisions, then write `plans/NNN-<slug>.md` and update `docs/SRS.md` (FRs/NFRs) and `plans/MASTER_PLAN.md`.
3. **Execution (execution model).** Once the plan is finalized, ask the user to switch to Hydrogen / Helium. After `CME`, check out the user-created `feature/*` branch(es) in the correct repo(s) and execute the plan.
4. **Commit, PR, review & merge.** When the quality gates pass:
   - give a **commit message + description** per repo (see §6);
   - tell the user to open the PR(s) `feature/<feature-branch>` -> `dev` **after committing/pushing** (PRs cannot be opened on an empty branch). Opening the PR moves the issue to `In Progress`;
   - the user then moves the issue to `In Review`, reviews/approves on GitHub, and merges (issue auto-closes -> `Done`). Use `Closes #<n>` lines in the PR description so linked issues close on merge.

## 4. GitHub Issue Numbering & Hierarchy

- Board: GitHub Project with `Backlog` -> `Ready` -> `In Progress` -> `In Review` -> `Done`, 1-week sprints. New issues auto-land in `Backlog`; the user moves sprint work to `Ready`.
- Prefix every issue title with a hierarchical number, **max depth 3**:
  - `1. <title>` — top-level issue
  - `1.1. <title>` — sub-issue of `1.`
  - `1.1.1. <title>` — sub-issue of `1.1.` (deepest level allowed)
- Top-level numbers are **global and sequential across the whole GitHub Project** (all three repos share one sequence). Check the Issue Registry in `plans/MASTER_PLAN.md` for the next free number.
- **Sub-issues must live in the same repo as their parent** (GitHub cannot link sub-issues across repositories). For cross-repo work, create separate top-level issues in each repo and cross-reference them in the issue body (e.g. `Related: Sasindu99-ai/Motion-Node-API#2`).
- **Do not put plan numbers** (`Plan 000`, `000-...`) in issue titles. The mapping issue -> plan is kept only in `plans/MASTER_PLAN.md`.
- Branches: one `feature/<feature-branch>` per top-level issue by default. Sub-issues are delivered on the parent's branch/PR (listed as `Closes #..` lines) unless the plan explicitly gives them their own branch.

## 5. Milestones & Production

- Major completed parts: PR `dev` -> `main`.
- Production CD (`Motion-Node-API` and `Motion-Node-Web` only): PR merge to `prod` triggers automated deployment to the VPS.

## 6. Manual Commit Guidance

Whenever the user needs to commit changes manually, **always** provide, per repo:
- **Commit message (title):** concise imperative Conventional-Commit summary (e.g. `feat(api): add device registry endpoint`).
- **Commit description (body):** brief bullet points explaining what changed and why.

## 7. Plans & Documentation Lifecycle

- Save plans in `plans/` numbered sequentially: `000-<slug>.md`, `001-<slug>.md`, etc.
- Once a plan is executed and verified:
  1. Write a concise completion summary in `plans/summary/NNN-<slug>.md`.
  2. Move `plans/NNN-<slug>.md` to `plans/executed/NNN-<slug>.md`.
- Continuously update `docs/SRS.md` (FRs and NFRs) and `plans/MASTER_PLAN.md` (roadmap + Issue Registry) as requirements and scope evolve issue-by-issue.

## 8. Model Usage Protocol

The agent cannot switch its own active chat model. Always ask the user to switch manually:
- **Before planning / architecture / SRS updates:** a high-reasoning model (Opus, Neon, or Carbon).
- **Before executing a finalized `plans/NNN-*.md`:** a fast, token-efficient execution model (Hydrogen or Helium).
