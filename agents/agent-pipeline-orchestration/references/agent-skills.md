# Agent-Skills (addyosmani/agent-skills) — Research Notes

**URL:** https://github.com/addyosmani/agent-skills
**Stars:** ~61.5k | **Forks:** ~6.7k | **License:** MIT

## What It Is

Production-grade engineering skills for AI coding agents. Encodes the workflows, quality gates, and best practices that senior engineers use. Packaged so AI agents follow them consistently across every phase of development.

## Pipeline (7 Commands)

```
 DEFINE          PLAN           BUILD          VERIFY         REVIEW          SHIP
 ┌──────┐      ┌──────┐      ┌──────┐      ┌──────┐      ┌──────┐      ┌──────┐
 │ Idea │ ───▶ │ Spec │ ───▶ │ Code │ ───▶ │ Test │ ───▶ │  QA  │ ───▶ │  Go  │
 │Refine│      │  PRD │      │ Impl │      │Debug │      │ Gate │      │ Live │
 └──────┘      └──────┘      └──────┘      └──────┘      └──────┘      └──────┘
  /spec          /plan          /build        /test         /review       /ship
```

| Command | Key Principle |
|---------|---------------|
| `/spec` | Spec before code |
| `/plan` | Small, atomic tasks |
| `/build` | One slice at a time |
| `/test` | Tests are proof |
| `/review` | Improve code health |
| `/code-simplify` | Clarity over cleverness |
| `/ship` | Faster is safer |

`/build auto` — generates plan and implements every task in single approved pass. Removes human stepping between tasks, not verification.

## All 24 Skills

### Meta
- **using-agent-skills** — Maps incoming work to right skill workflow + shared operating rules

### Define
- **interview-me** — One-question-at-a-time interview (~95% confidence extraction)
- **idea-refine** — Structured divergent/convergent thinking for vague ideas
- **spec-driven-development** — Write PRD (objectives, commands, structure, code style, testing, boundaries) before code

### Plan
- **planning-and-task-breakdown** — Decompose specs into small, verifiable tasks with acceptance criteria + dependency ordering

### Build
- **incremental-implementation** — Thin vertical slices, implement/test/verify/commit, feature flags, safe defaults
- **test-driven-development** — Red-Green-Refactor, test pyramid (80/15/5), DAMP over DRY, Beyonce Rule
- **context-engineering** — Feed agents right info at right time — rules files, context packing, MCP
- **source-driven-development** — Ground framework decisions in official documentation, verify/cite/flag
- **doubt-driven-development** — Adversarial review of non-trivial decisions: CLAIM→EXTRACT→DOUBT→RECONCILE→STOP
- **frontend-ui-engineering** — Component architecture, design systems, state management, WCAG 2.1 AA
- **api-and-interface-design** — Contract-first, Hyrum's Law, One-Version Rule, error semantics, boundary validation

### Verify
- **browser-testing-with-devtools** — Chrome DevTools MCP for live runtime data
- **debugging-and-error-recovery** — Five-step triage: reproduce, localize, reduce, fix, guard. Stop-the-line rule

### Review
- **code-review-and-quality** — Five-axis review, ~100 line change size, severity labels, splitting strategies
- **code-simplification** — Chesterton's Fence, Rule of 500, reduce complexity preserving behavior

## Directory Structure

```
skills/              # 23 skill subdirs + using-agent-skills meta
commands/            # Slash command definitions
agents/              # Agent persona definitions
docs/                # Setup guides per agent
hooks/               # Pre/post hooks
references/          # Reference materials
scripts/             # Validation scripts
.claude-plugin/      # Claude Code plugin config
.claude/commands/    # Claude-specific commands
.gemini/commands/    # Gemini-specific commands
.opencode/           # OpenCode integration
AGENTS.md            # Runtime guidance
CLAUDE.md            # Claude integration
plugin.json          # Plugin manifest
```

## Agent Support

Claude Code (marketplace + local), Cursor, Antigravity CLI, Gemini CLI, Windsurf, OpenCode, GitHub Copilot, Kiro, Codex + any agent accepting system prompts.

## Key Takeaways

1. **24 production-grade skills** — each with step-by-step workflows, verification gates, anti-rationalization tables
2. **Auto-activation** — skills activate based on what you're doing (designing API → api-and-interface-design)
3. **Plain Markdown** — skills are `.md` files, work with any agent
4. **Plugin system** — installs as Claude plugin, Gemini skills, or just copy skills/ into project
5. **`/build auto`** is the autonomous loop — approve plan once, agent runs all tasks with per-task verification
