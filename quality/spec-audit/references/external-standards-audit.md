# External Standards Audit Pattern

## What This Is

Audit a codebase against an external best-practice reference (not a project-specific
design doc). Common references: agent-skills, OWASP, CNCF, language-specific style
guides, or any repo that codifies engineering workflows.

## Workflow

### 1. Clone Reference (Offline Study)

```bash
git clone <reference-repo> /tmp/<ref-name>
```

Read in this order:
1. `README.md` — scope and intent
2. Core skill/workflow definitions (e.g., `skills/*/SKILL.md`)
3. Reference docs (e.g., `references/*.md`, `CONTRIBUTING.md`)
4. Templates/examples if present

### 2. Extract Principles (Not Content)

For each skill/workflow in the reference, extract:
- **What it does** — one-sentence description
- **Key principles** — the non-negotiable rules
- **Process/workflow** — ordered steps it enforces
- **Anti-patterns** — what it explicitly forbids

**Don't mirror the reference.** Extract principles into a comparison table.

### 3. Read Target Codebase

Read ALL source files. Map:
- Execution flow (what runs, what's dead)
- Duplication (shared logic in multiple places)
- Hardcoded values (paths, credentials, stack choices)
- Missing capabilities (what reference has, code doesn't)

### 4. Map Reference to Code

Build a comparison:

| Reference Skill | What It Enforces | Where in Code | Gap? |
|---|---|---|---|
| spec-driven-development | Gated spec before code | PM agent (free-form) | YES — no spec |
| incremental-implementation | One thing at a time | Coder (batch gen) | YES — all at once |

### 5. Produce Phased Plan

```
P0: Fix blocking bugs (code must run before you can improve it)
P1: Add the highest-leverage workflow (usually spec or planning)
P2-PN: Incremental improvements, each with exit criteria
```

**Always P0 first.** A plan that assumes the code runs is useless if it crashes.

### 6. Architecture Decision Document

If the audit reveals multiple valid paths (e.g., LangGraph vs sequential),
pick ONE and document:
- What was chosen and why
- What was rejected and why
- Trade-offs (cost, complexity, risk)

## Example: agent-skills → Pipeline Audit

**Reference:** https://github.com/addyosmani/agent-skills

**Key skills loaded:**
- `spec-driven-development` — spec before code, success criteria
- `planning-and-task-breakdown` — vertical slicing, dependency ordering
- `incremental-implementation` — one thing at a time, keep compilable
- `test-driven-development` — RED→GREEN→REFACTOR, Prove-It for bugs
- `code-review-and-quality` — 5-axis review (correctness, readability, architecture, security, performance)
- `ci-cd-and-automation` — shift-left, quality gates, stop-the-line
- `security-and-hardening` — STRIDE, 3-tier boundaries, OWASP
- `debugging-and-error-recovery` — stop-preserve-diagnose-fix-guard-resume
- `orchestration-patterns` (reference doc) — user is orchestrator, not agents

**Outcome:** 10 identified issues, 7-phase improvement plan with P0-P6 priorities.
