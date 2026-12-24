# Antigravity setup and project context

## 1. Keep project context in the repository

Antigravity supports repository-level rules and skills. Rule files under `.agents/rules/` require a valid YAML `trigger` field; the included project rule is configured as `always_on`. This repository includes:

- `AGENTS.md` — project-wide constraints and conventions.
- `.agents/rules/motionnode-project.md` — always-on MotionNode invariants.
- `.agents/skills/motionnode-project-context/SKILL.md` — on-demand context loading workflow.
- `docs/` — SRS, architecture, telemetry contract and roadmap.

Antigravity's documented default workspace skill location is `.agents/skills/<skill-name>/SKILL.md`; the required SKILL.md frontmatter includes a name and a task-oriented description. Repo skills can be committed so the context follows the repo rather than living only on one developer's machine. See the official [Antigravity skills documentation](https://antigravity.google/docs/skills/) and [rules documentation](https://antigravity.google/docs/rules/).

## 2. Recommended approach for skills

Do not install a large collection of overlapping third-party skills. Keep the permanent architecture rules in the repo, and add narrow skills only when a repeated workflow genuinely benefits from one.

Recommended skill areas if they become necessary:
- Django REST API and permission testing.
- Next.js App Router + shadcn/ui implementation.
- ESP-IDF ESP32-C3 firmware and sensor integration.
- Docker Compose and GitHub Actions release workflow.
- Hardware-in-the-loop test recording and validation.

For every third-party skill, inspect `SKILL.md`, scripts, hooks and network behavior before installing. Prefer official framework documentation and project-owned instructions as the authority when a skill conflicts with them.

## 3. Ponytail

Ponytail is a third-party agent rules/plugin project that emphasizes YAGNI, native platform features, and avoiding over-engineering. Its repository documents an Antigravity CLI installation path:

```bash
agy plugin install https://github.com/DietrichGebert/ponytail
```

Treat it as optional, not a required dependency. Review the plugin source and any hooks before trusting it. Its benchmark claims are project-authored and should not be treated as a guarantee of improved results on MotionNode. The essential principles are already included in `AGENTS.md`: prefer the smallest correct implementation, but never remove validation, security, accessibility, error handling or data-loss protection.

## 4. Karpathy-style engineering principles

“Karpathy guidelines” is not treated here as a required installable package or an authoritative framework skill. Apply the practical principles through the repository rules:
- Understand the existing code and requested outcome before editing.
- Make the smallest complete change.
- Avoid unnecessary abstractions and speculative features.
- Validate assumptions and inspect the result of tools rather than trusting generated output.
- Test edge cases and report exactly what was and was not verified.

If the team has a specific Karpathy prompt, repository or guideline document in mind, add that exact source after reviewing it; do not install an unknown clone by name alone.

## 5. Suggested Antigravity task workflow

At the start of a feature:
1. Ask the agent to read `AGENTS.md`, the project rule, and the relevant SRS/architecture/contract sections.
2. Ask for a short plan and files expected to change.
3. Ensure API, simulator, firmware and frontend changes use the same telemetry/schema contract.
4. Require tests and acceptance checks in the same task.
5. Review the diff, migrations, dependency additions and secrets handling before accepting changes.
6. Update the SRS, architecture, contract or ADR only when an actual decision changes.

Suggested first Antigravity prompt:

> Read `AGENTS.md`, `.agents/rules/motionnode-project.md`, `docs/SRS.md`, `docs/architecture/system-architecture.md`, `docs/device/telemetry-contract.md`, and `docs/implementation/roadmap.md`. Do not implement anything yet. Summarize the current confirmed decisions, provisional targets, unresolved decisions, and proposed first implementation slice. Point out contradictions or missing requirements before proposing code changes.
