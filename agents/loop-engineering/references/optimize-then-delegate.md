# Optimize-Then-Delegate Workflow

## When to Use

When a task requires distributed execution across many files or complex logic — documentation generation for 20+ source files, codebase-wide analysis, or any task where parallel subagent execution makes sense.

## Workflow

### Step 1: Optimize the Prompt

```bash
echo "Your draft task description here" | fabric -p prompt_optimizer -m anthropic/claude-sonnet-4-5
```

### Step 2: Delegate to Orchestrator

```
delegate_task(
  goal="Concise task goal",
  context="<optimized prompt from step 1> + project paths + doc template",
  role="orchestrator",
  toolsets=["file", "terminal"]
)
```

### Step 3: Verify

- Cross-check generated files against source file inventory
- Spot-check 2-3 outputs for quality and format compliance

## Key Rules

1. **Specify the doc template inline** — don't trust the subagent to guess format
2. **List source files explicitly** — subagents can't discover files without a path
3. **Use `role='orchestrator'`** for 10+ files — enables parallel subagent delegation
4. **Verify coverage post-execution** — subagents may miss non-standard directories
5. **Parent should spot-check quality** — read 2-3 output files before declaring success
