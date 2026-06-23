# OpenSpec (Fission-AI/OpenSpec) — Research Notes

**URL:** https://github.com/Fission-AI/OpenSpec
**npm:** `@fission-ai/openspec`
**Stars:** ~55.2k | **Forks:** ~3.9k

## What It Is

AI-agent-first specification framework. Structured, lightweight way to define what to build before how. Sits between idea and implementation.

## Core Philosophy

- **Fluid, not rigid** — no phase gates
- **Iterative, not waterfall** — learn as you build
- **Brownfield-first** — designed for modifying existing systems
- **Agent-native** — built for AI coding assistants from the ground up

## Directory Structure

```
openspec/
├── config.yaml          # Project config (schema, context, rules)
├── specs/               # Source of truth — current system behavior
│   └── <capability>/    # e.g. change-creation/, cli-archive/
│       └── spec.md
├── changes/             # Proposed modifications (one folder per change)
│   └── <change-name>/   # kebab-case name
│       ├── .openspec.yaml   # Optional metadata
│       ├── proposal.md      # Intent, scope, approach
│       ├── design.md        # Technical decisions
│       ├── tasks.md         # Implementation checklist (- [ ] format)
│       └── specs/           # Delta specs
│           └── <capability>/
│               └── spec.md  # ADDED/MODIFIED/REMOVED sections
├── explorations/        # Research/spike work
└── initiatives/         # Multi-change tracking
```

## Spec Format (Markdown)

Each `spec.md`:
```markdown
# <capability> Specification

## Purpose
High-level description of the capability.

## Requirements
### Requirement: <name>
The system SHALL <behavior description>.

#### Scenario: <name>
- **WHEN** <condition>
- **THEN** <expected outcome>
```

- Uses **RFC 2119 keywords**: SHALL/MUST (normative), SHOULD/MAY (advisory)
- Every requirement MUST have at least one scenario
- Scenarios use exactly `####` (4 hashtags) — critical parsing requirement

## Delta Specs (Key Innovation)

Changes express deltas, not full rewrites:

| Section | Meaning | On Archive |
|---------|---------|------------|
| `## ADDED Requirements` | New behavior | Appended to main spec |
| `## MODIFIED Requirements` | Changed behavior (full block) | Replaces existing |
| `## REMOVED Requirements` | Deprecated (with Reason + Migration) | Deleted from main |
| `## RENAMED Requirements` | Name changes (FROM:/TO:) | Renamed in main |

## Workflow

**Core 3-step:**
1. `/opsx:propose <idea>` → Creates `proposal.md` + delta `specs/` + `design.md` + `tasks.md`
2. `/opsx:apply` → Agent implements tasks, checks them off
3. `/opsx:archive` → Merges deltas into main specs, moves change to `archive/`

**Expanded:** `/opsx:new`, `/opsx:continue`, `/opsx:ff`, `/opsx:verify`, `/opsx:bulk-archive`, `/opsx:onboard`

## Schema System

Schemas define artifact types and their dependency graphs as YAML:
```yaml
name: spec-driven
artifacts:
  - id: proposal    → proposal.md
  - id: specs       → specs/**/*.md  (requires: [proposal])
  - id: design      → design.md      (requires: [proposal])
  - id: tasks       → tasks.md       (requires: [specs, design])
apply:
  requires: [tasks]
  tracks: tasks.md
```

Teams can create custom schemas (e.g. `research-first` skips specs/design).

## Agent Integration

- **25+ supported tools**: Claude, Codex, GitHub Copilot, Cursor, Windsurf, Cline, Roo Code, etc.
- Uses **slash commands** delivered as agent skills (Markdown-based instructions)
- Generates `AGENTS.md` with runtime guidance for AI agents
- Agents produce structured artifacts (proposal → specs → design → tasks) that humans review
- **Workspace support** (beta) for multi-repo coordination with `workspace.yaml`

## Config (`openspec/config.yaml`)

```yaml
schema: spec-driven
context: |
  # Tech stack, conventions, product language rules
rules:
  specs:   # Rules for spec generation
  tasks:   # Rules for task generation
  design:  # Rules for design docs
```

## Key Takeaways

1. **Markdown-native** — no custom serialization, tools parse standard `.md`
2. **Delta-first** — changes express what's different, not full rewrites (critical for brownfield)
3. **Schema-driven** — workflow artifacts and their dependencies are configurable
4. **Multi-agent** — unified slash commands work across 25+ AI coding tools
5. **CLI + slash commands** — `openspec init` sets up a project; `/opsx:*` commands drive agent workflows
