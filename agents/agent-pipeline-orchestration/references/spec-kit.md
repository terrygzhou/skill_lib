# SpecKit (github/spec-kit) — Research Notes

**URL:** https://github.com/github/spec-kit
**Stars:** ~113k | **Version:** 0.11.0 | **License:** MIT

## What It Is

Open-source toolkit for Spec-Driven Development (SDD). Makes specifications executable, generating working implementations. Flips traditional dev: focus on product scenarios and predictable outcomes instead of "vibe coding."

## CLI: `specify`

Installed via `uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@vX.Y.Z`

| Command | Purpose |
|---------|---------|
| `specify init <project> --integration <agent>` | Initialize project with AI agent integration |
| `specify self check / upgrade` | Self-management |
| `specify integration list` | List available agent integrations |
| `specify extension search / add` | Browse/install community extensions |
| `specify preset search / add` | Browse/install customization presets |

## Workflow Phases (8)

| # | Phase | Command | Description |
|---|-------|---------|-------------|
| 1 | Constitution | `/speckit.constitution` | Project governing principles (code quality, testing, UX, performance) |
| 2 | Specify | `/speckit.specify` | Define what to build — requirements and user stories (what/why, not tech stack) |
| 3 | Clarify | `/speckit.clarify` | Clarify underspecified areas before planning |
| 4 | Plan | `/speckit.plan` | Technical implementation plan — tech stack, architecture |
| 5 | Analyze | `/speckit.analyze` | Cross-artifact consistency & coverage analysis |
| 6 | Tasks | `/speckit.tasks` | Break plan into actionable, sequential task lists |
| 7 | Tasks to Issues | `/speckit.taskstoissues` | Convert task lists into GitHub Issues |
| 8 | Implement | `/speckit.implement` | Execute all tasks to build the feature |

Optional: `/speckit.checklist` — generates custom quality checklists.

## Agent Integration

- **30+ AI coding agents** supported
- Selected at project init via `--integration <name>`
- Two modes:
  1. **Slash-command prompt files** — written into agent's command directory (e.g. `.claude/commands/`)
  2. **Skills mode** — via `--integration-options="--skills"`, installs agent skills instead

## Customization: 4-Layer Resolution Stack

| Priority | Layer | Location | Purpose |
|----------|-------|----------|---------|
| 1 | Project-Local Overrides | `.specify/templates/overrides/` | One-off adjustments per project |
| 2 | Presets | `.specify/presets/templates/` | Customize core + extension templates |
| 3 | Extensions | `.specify/extensions/templates/` | Add new commands, hooks, capabilities |
| 4 | Spec Kit Core | `.specify/templates/` | Built-in SDD commands & templates |

- **Extensions** = add new capabilities
- **Presets** = customize existing workflows
- Templates resolve **runtime** (top-down, first match wins); Commands resolve at **install time**

## Key Takeaways

1. SpecKit acts as a structured orchestration layer — doesn't write code itself, provides prompts/templates/workflow structure that AI coding agents execute against
2. Phase-gated workflow ensures quality; each phase produces artifacts consumed by the next
3. Agent-agnostic — same spec/plan/task artifacts work across 30+ agents
4. Git-native — everything lives in repo directories (`.specify/`, `.claude/commands/`)
