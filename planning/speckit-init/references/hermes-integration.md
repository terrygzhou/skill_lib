# Spec-Kit Hermes Integration

## Installation

```bash
# Install specify CLI (one-time)
uv tool install specify-cli

# Initialize in project (Hermes detected automatically)
echo "y" | specify init . --integration hermes
```

## What Gets Created

- `.specify/` — templates, scripts, workflows, extensions
- `.hermes/skills/` — Hermes-specific skills (empty initially)
- `.specify/integration.json` — records Hermes as default integration
- `.specify/integrations/hermes.manifest.json` — integration metadata

## Hermes-Specific Commands

After `specify init . --integration hermes`, these slash commands are registered:

| Command | Purpose |
|---------|---------|
| `/speckit.specify` | Create baseline specification |
| `/speckit.plan` | Create implementation plan |
| `/speckit.tasks` | Generate actionable tasks |
| `/speckit.implement` | Execute implementation |
| `/speckit.clarify` | Ask structured questions |
| `/speckit.analyze` | Cross-artifact consistency report |
| `/speckit.checklist` | Generate quality checklists |
| `/speckit.constitution` | Establish project principles |
| `/speckit.agent-context.update` | Refresh agent context (from agent-context extension) |

## Upgrading

```bash
# Check for updates
specify self check

# Upgrade to latest
specify self upgrade

# Pin specific version
specify self upgrade --tag v0.10.2
```

## Pitfalls

1. **Non-empty directory**: `specify init .` on existing projects prompts about merging files. Pipe `echo "y"` to auto-confirm.
2. **Existing .specify/**: If shared infrastructure already exists, it won't be overwritten. Use `specify init --here --force` to refresh.
3. **Hermes detection**: `specify check` must show "Hermes Agent (available)" — ensure `hermes` is in PATH.
