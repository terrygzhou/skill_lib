---
name: spec-audit
description: "Audit codebases against design specifications — systematic spec-to-code gap analysis with severity categorization."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [audit, specification, compliance, gap-analysis, code-review, langgraph]
    related_skills: [requesting-code-review, systematic-debugging, writing-plans]
---

# Spec-to-Code Audit

Audit an implementation against its design specification document. Systematically
compare every spec section to the corresponding code, categorize gaps by severity,
and produce a prioritized fix list.

## When to Use

- User asks to "review code against spec/design document"
- User asks to "check alignment" or "verify compliance" with a design doc
- Before major handoff or release, validate implementation matches architecture
- When code drift is suspected (features added/removed without spec update)
- Multi-agent pipeline code (LangGraph, CrewAI, LangChain) where node wiring matters
- User asks to "align with [external repo/framework]" — audit code against external best practices (see External Standards Audit below)
- User asks to "improve this codebase" based on a reference project

**This skill vs requesting-code-review:** Code review checks quality, security, and
correctness of *your changes*. Spec audit checks whether the *entire codebase*
matches an external design document. Run spec audit first, then code review on fixes.
correctness of *your changes*. Spec audit checks whether the *entire codebase*
matches an external design document. Run spec audit first, then code review on fixes.

**External standards audit (vs spec audit):** When the reference is an external repo
(agent-skills, OpenTelemetry, etc.) rather than a project spec, follow the extended
process below. Clone the reference, load its key documents, map principles to code,
and produce a phased improvement plan instead of a gap report.

## Audit Process

### Phase 1: Read the Spec Completely

Read the specification end-to-end — not just the summary or outline. Extract:

1. **Architecture decisions** — stack choices, model assignments, data flow
2. **Node/Component definitions** — each component's purpose, inputs, outputs
3. **Wiring/topology** — how components connect, conditional routes, loops
4. **File structure** — expected file names, paths, naming conventions
5. **Entity naming** — consistent terminology (contact vs customer, etc.)
6. **Configuration** — env vars, credentials, external services

**Pitfall:** Skimming the spec misses critical details buried in code examples
and tips. Read every code block in the spec — that's where the exact requirements
live (exact API endpoints, exact model names, exact function signatures).

### Phase 2: Enumerate the Codebase

```bash
# Full file inventory
find /path/to/project -type f -name '*.py' | sort

# Key files to read
find /path/to/project -name 'graph.py' -o -name 'state.py' -o -name 'config.py'
```

Read ALL source files — not just the ones you expect to find issues in. Missing
files are themselves findings.

### Phase 3: Section-by-Section Comparison

For each spec section, check:

| Check | What to Look For |
|-------|-----------------|
| **Naming** | Node names, file names, entity names match spec exactly |
| **Model/Tool** | Correct LLM, API endpoint, temperature per node |
| **Inputs** | Node reads all expected state keys |
| **Outputs** | Node returns all expected state keys |
| **Wiring** | Edges match spec topology (linear vs conditional) |
| **Gates** | Human checkpoints are truly interactive, not auto-approve |
| **Persistence** | Artifacts written to correct paths/formats |
| **Missing files** | Spec says file should exist, it doesn't |
| **Dead code** | Config vars, functions defined but never referenced |

### Phase 4: Categorize Findings

**CRITICAL** — Blocks correctness. Wrong model, wrong data flow, broken routing,
missing core logic. Fix before anything else.

**MEDIUM** — Affects workflow. Missing feedback loops, incomplete prompts,
auto-approve gates, missing rework paths.

**LOW** — Cleanup. Unused config, cosmetic naming, dead code, missing files
that are nice-to-have.

### Phase 5: Report

Present findings in this format:

```
CRITICAL (blocks correctness)
1. [Title] — [What's wrong] → [What spec says] → [Impact]

MEDIUM (affects workflow)
...

LOW (cleanup)
...

Summary: X critical, Y medium, Z low.
```

## Common Gap Patterns

### Wrong Model per Node

Spec assigns different models to different nodes (e.g., commercial LLM for code,
self-hosted for creative). Code uses one model for everything.

### Auto-Approve Gates

Spec mandates human-in-the-loop with `input()` or API wait. Code returns
`approved=True` unconditionally.

### Linear Wiring Instead of Conditional

Spec shows conditional edges (approve→next, reject→rework). Code uses
`add_edge()` which is unconditional.

### Naming Drift

Spec uses one term throughout (e.g., "contact"). Code uses a different term
("customer") or mixes both.

### Missing State Keys

Spec node expects state key `ux_design_spec`. Code reads `ux_design.md` or
doesn't pass the key at all.

### Dead Tests After Refactoring

Code refactored (renamed package, changed module path) but test imports not
updated. Tests pass trivially or fail with `ModuleNotFoundError` — but the
failure is import-level, not logic-level.

**Fix:** After refactoring, grep test files for old package names:
```bash
grep -rn "from agents\." tests/
grep -rn "import agents\." tests/
```

### Mocking Strategy Drift

Tests mock `llm_reply()` but refactoring replaced it with `Runtime[Context]`
+ `llm.ainvoke()`. Old mocks silently do nothing — tests pass but don't verify
anything meaningful.

**Fix:** After changing LLM access patterns, audit every `patch()` target in
tests. Verify mock targets match current function signatures (sync vs async).

### pyproject.toml Entry Point Mismatch

Entry point points to async function (`run_pipeline`) instead of sync CLI
wrapper (`main`). `pipx run` or console script crashes with coroutine error.

**Fix:** Entry point must be a sync function that calls `asyncio.run()`.

---

## External Standards Audit (aligning code against an external reference repo)

When the user asks to "align with [external repo/framework]" or "improve this
codebase based on [reference project]," use this extended workflow instead of
the standard spec-audit process.

### Step 1: Clone and Study the Reference

```bash
git clone <reference-repo> /tmp/<reference-name>
```

Read key files:
- `README.md` — what the reference is about
- Core skill/workflow definitions (e.g., `skills/*/SKILL.md`)
- Reference docs (e.g., `references/*.md`)
- Example implementations or templates

**Goal:** Extract the principles, patterns, and anti-patterns the reference encodes.

### Step 2: Read the Target Codebase

Read ALL relevant source files. Don't skim. Map:
- Execution flow (what runs first, what's dead code)
- Duplicated code (shared utilities defined in multiple places)
- Hardcoded values (paths, credentials, stack choices)
- Missing capabilities (what the reference has that the code doesn't)

### Step 3: Map Reference Principles to Code Gaps

Build a comparison table:
- For each reference principle: what the reference does vs what the code does
- Score gaps by severity (Critical, High, Medium, Low)
- Identify which reference workflows map to which agents/files

### Step 4: Produce Phased Improvement Plan

Write a plan document (e.g., `learn/design/<project>_plan.md`) with:

```markdown
# [Project] Improvement Plan

## 1. Executive Summary
What the current code does vs what the reference does. Target state.

## 2. Gap Analysis
| Principle | Reference | Current Code |
|---|---|---|

## 3. Identified Issues
Numbered list: file, issue, severity.

## 4. Phases (P0-PN)
Each phase: goal, specific tasks, exit criteria.
- P0 = blocking bugs (must fix first)
- P1+ = incremental improvements

## 5. Architecture Decision
If multiple approaches exist, pick one with rationale.

## 6. Target File Structure
Show what the project looks like after all phases.

## 7. Priority Summary
| Priority | Phase | Effort | Impact |

## 8. Risks & Mitigations
What could go wrong, how to handle it.

## 9. Next Steps
Immediate action items.
```

**Key difference from spec-audit report:** This is a STRATEGIC PLAN, not just a
gap report. It must include phased execution, effort estimates, and a target
architecture — not just "here's what's wrong."

**Save to:** `learn/design/<plan_name>.md` within the project, or present inline
if the user didn't ask for a file.

## References

## Executing Fixes After Audit

After producing the gap report, execute fixes in this order:

1. **CRITICAL first** — fix broken routing, wrong models, missing core logic
2. **MEDIUM next** — add feedback loops, complete prompts, fix gates
3. **LOW last** — cleanup unused config, rename files, remove dead code

**Batch fixes in parallel when files are independent.** Use multiple `write_file`
or `patch` calls simultaneously rather than sequential. This is faster and avoids
cascading context from one fix affecting the next.

**Prefer direct `write_file`/`patch` over `delegate_task` for spec-fix sessions.**
Subagents struggle with nested string content (Python prompts with embedded f-strings,
multi-line strings) causing JSON parsing failures. Direct edits are more reliable
for this class of work. Only delegate when a fix requires research or external lookups.

**Verify after all fixes:** Run `py_compile` on every modified file before reporting
completion. Catch syntax errors before the user does.

## References

- `references/langgraph-antipatterns.md` — LangGraph-specific pitfalls discovered during audits (8 patterns including eager imports and vLLM model name mismatch)
- `references/langgraph-template-standard.md` — LangGraph standard template structure, file layout, and alignment checklist
- `references/refactoring-traps.md` — Post-migration audit checklist: stale imports, mock drift, entry point mismatch, routing state traps
- `references/external-standards-audit.md` — How to audit a codebase against an external best-practice reference (agent-skills, OWASP, etc.)
