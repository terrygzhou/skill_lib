---
name: "speckit-init"
description: "Bootstrap SpecKit scaffolding in an existing project — create .specify/ structure, templates, scripts, and constitution."
compatibility: "Any git-tracked project. Creates .specify/ and specs/ directories."
metadata:
  author: "terryzhou"
  source: "session: GloryEV SpecKit setup, 2026-06-13"
---

## Trigger

- User wants to add spec-driven development workflow to an existing project
- Project has no `.specify/` directory yet
- Need spec → plan → tasks → implement pipeline

## Prerequisites

- Git repo at project root
- `specify` CLI installed: `uv tool install specify-cli` (v0.10.2+)
- Hermes CLI available (`hermes` in PATH) for `--integration hermes`

## Steps

### Option A: CLI-Driven Init (Recommended)

Use the `specify` CLI to bootstrap everything automatically:

```bash
# Initialize in current directory with Hermes integration
echo "y" | specify init . --integration hermes
```

This creates:
- `.specify/` — templates, scripts, workflow, extensions
- `.hermes/skills/` — Hermes-specific skills directory
- `integration.json` — records Hermes as the integration
- All templates: spec, plan, tasks, checklist, constitution
- All scripts: check-prerequisites.sh, setup-plan.sh, setup-tasks.sh

For non-empty directories, pipe `echo "y"` to confirm the warning about merging with existing files.

**Verify:**
```bash
specify check  # Shows available integrations and tools
ls .specify/workflows/speckit/workflow.yml  # Should exist
```

### Option B: Manual Init (Legacy)

When the `specify` CLI is unavailable or you need full control:

### B1. Create directory structure

```bash
mkdir -p .specify/{memory,scripts/bash,templates}
mkdir -p specs
```

### B2. Create AGENTS.md (agent context file)

Create `AGENTS.md` at the project root with SPECKIT markers. This is required by `speckit-plan` to track the active feature:

```markdown
<!-- SPECKIT START -->
<!-- SPECKIT END -->
```

### B3. Write init-options.json

```json
{ "feature_numbering": "sequential" }
```

Options: `"sequential"` (001, 002...) or `"timestamp"` (20260613-143022).

### B4. Write constitution

Create `.specify/memory/constitution.md` with project principles. Minimum 3-5 principles covering:
- User-first design
- Testable requirements (Given/When/Then)
- Technology-agnostic specs
- Incremental delivery
- Legacy safety (migration strategy for DB changes)

See `references/constitution-patterns.md` for GloryEV-specific principles.

### B5. Write templates

Create these files under `.specify/templates/`:
- `spec-template.md` — feature spec with user stories, requirements, success criteria
- `plan-template.md` — technical plan with constitution check table
- `tasks-template.md` — dependency-ordered task checklist format
- `checklist-template.md` — requirements quality validation
- `constitution-template.md` — generic constitution template for copy/reference

### B6. Write scripts

Three bash scripts under `.specify/scripts/bash/`:

**`check-prerequisites.sh`**: Returns JSON context (FEATURE_DIR, FEATURE_SPEC, IMPL_PLAN, TASKS, AVAILABLE_DOCS). Handles empty specs/ directory gracefully — returns empty JSON with exit 0, NOT error.

**`setup-plan.sh`**: Copies plan-template to feature dir, outputs JSON. Returns exit 1 with message if no feature exists.

**`setup-tasks.sh`**: Copies tasks-template to feature dir, outputs JSON. Returns exit 1 with message if no feature exists.

### B7. Make scripts executable

```bash
chmod +x .specify/scripts/bash/*.sh
```

### B8. Verify

```bash
.specify/scripts/bash/check-prerequisites.sh --json
# Should return: {"FEATURE_DIR":"","FEATURE_SPEC":"","IMPL_PLAN":"","TASKS":null,"SPECS_DIR":"...","AVAILABLE_DOCS":[]}
```

### B9. Commit

```bash
git add .specify specs AGENTS.md
git commit -m "feat: add SpecKit scaffolding for feature-driven development"
```

## Pitfalls

### Script bugs to avoid

1. **Empty glob handling**: `ls -1d specs/*/` fails with `set -e` when `specs/` is empty. Wrap with `|| true` and check for empty result before proceeding.

2. **`return` vs `exit`**: Scripts run directly (not sourced), so use `exit` not `return` to exit gracefully.

3. **JSON escaping**: Heredoc `cat <<EOF` with shell variables containing paths works, but complex paths with spaces break. Quote all variable expansions.

4. **AVAILABLE_DOCS array**: Bash arrays with no elements (`${!AVAILABLE_DOCS[@]}`) cause "unbound variable" error with `set -u`. Initialize as empty array `AVAILABLE_DOCS=()` and check before iterating.

### Design decisions

- **No branch hook**: Skip `before_specify` git branch creation for solo dev. Specs/NNN-... dirs commit directly to master.
- **Sequential numbering**: `"feature_numbering": "sequential"` keeps specs ordered chronologically without date clutter.
- **Constitution on master**: `.specify/memory/constitution.md` lives on master permanently, not per-feature.

## After Setup

### First Feature (New Development)

```
1. speckit-specify "Feature description" → creates specs/001-feature/
2. speckit-clarify → resolves ambiguities
3. speckit-plan → generates plan.md, research.md, data-model.md
4. speckit-tasks → generates tasks.md
5. speckit-analyze → cross-artifact audit
6. speckit-checklist → quality gates
7. speckit-implement → execute tasks, mark [X]
```

### Retroactive Specing (Existing Code → Specs)

When the codebase already has features but no specs:

1. Scan design docs: `ls design/*.md`
2. Scan code: `find mvp_output/app/{routers,services,templates,models} -name "*.py" -o -name "*.html" | sort`
3. Cross-reference: design PRD audit (`design/prd_audit.md`)
4. Build feature inventory table
5. **Create specs directly** — do NOT delegate to subagents (they hit iteration limits)
6. For each feature: `write_file` → `specs/NNN-feature/spec.md`
7. For each feature: `write_file` → `specs/NNN-feature/checklists/requirements.md`
8. Commit all specs together

See `speckit-specify` skill → `references/batch-spec-creation.md` for the proven batch workflow.

## Reference Files

- `references/constitution-patterns.md` — principle examples for different project types
- `references/hermes-integration.md` — spec-kit Hermes integration setup and commands
- `templates/init-script.sh` — one-shot bootstrap script (copy and run, or use manually)
