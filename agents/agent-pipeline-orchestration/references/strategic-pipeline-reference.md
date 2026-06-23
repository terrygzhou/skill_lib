# Strategic Pipeline Reference Implementation

Full 9-stage YAML-driven pipeline with session resume, operate phase, and data seeding.

## Architecture

```
pipeline-config.yaml
  → initialize → plan → scaffold → implementation → quality_gate → deploy → uat → operate → complete
```

## Key Design Decisions

**Sequential orchestrator** (NOT LangGraph) for the main pipeline:
- Linear flow is deterministic — each stage produces artifacts consumed by the next
- JSON persistence is simpler than SQLite checkpointer for the top-level FSM
- `record_stage_result()` auto-persists, so state is always current

**LangGraph subgraphs** for cyclic patterns only:
- Planner↔reviewer loop (spec refinement)
- Coder↔tester loop (code iteration)

**Session resume** verified:
- New `PipelineStateMachine` instance loads saved JSON
- Recovers: current state, completed stages with artifacts, transition history, pipeline context

## File Structure

```
strategic_pipeline/
├── pipeline-config.yaml          # YAML input
├── orchestrator/
│   ├── pipeline.py               # 9-stage main orchestrator
│   ├── state_manager.py          # FSM + artifact tracking + session resume
│   ├── init_project.py           # Scaffold + seed/migrate scripts
│   ├── agent_delegation.py       # Multi-agent with Speckit
│   ├── quality_gate.py           # Automated quality checks
│   ├── uat_runner.py             # Browser UAT smoke tests
│   └── operate.py                # Post-deploy operations
├── config/
│   ├── defaults.yaml
│   └── tech-stacks.yaml
└── tests/
```

## Critical Implementation Notes

1. `record_stage_result()` MUST call `_save()` — otherwise stage results are lost on process exit
2. `load()` must restore `completed_stages` from BOTH `context` and top-level `data["completed_stages"]`
3. Parent directories must be created before file writes: `path.parent.mkdir(parents=True, exist_ok=True)`
4. Quality gate dispatcher: use if/elif, NOT dict lookup with strings
5. Use `python3` not `python` in subprocess calls on Linux systems
6. Browser UAT should NOT be a CI gate — it's slow/flaky; use as post-deploy smoke test instead

## Operate Phase Sub-Modes

| Mode | Purpose |
|------|---------|
| monitor | Health checks, log aggregation, performance metrics |
| triage | Bug classification → assign to correct agent |
| hotfix | Emergency patch with fast-track quality gate |
| upgrade | Version upgrade with full quality gates |
| docs | Documentation updates (API, runbook) from code diffs |

## Session Resume Pattern

```python
# Session 1: Run until interruption
sm = PipelineStateMachine(pipeline_name="app", state_file="status.json")
run_pipeline(config, sm)

# Session 2: Resume from latest state
sm2 = PipelineStateMachine(pipeline_name="app", state_file="status.json")
sm2.load()  # Restores state, artifacts, completed stages
run_pipeline(config, sm2)  # Continues from where it left off
```

## Quality Gate Types

| Type | Description |
|------|-------------|
| test_pass | Run pytest, check exit code |
| coverage | Run pytest with coverage, check threshold |
| min_tests | Count test functions, check minimum |
| lint | Run flake8/linter |
| type_check | Run mypy type checking |
| custom | Run arbitrary shell command |

## Data Seeding Pattern

```python
# seed.py — raw SQL after TRUNCATE (avoids ORM staleness)
await db.execute(text("TRUNCATE TABLE vehicles RESTART IDENTITY CASCADE"))
await db.execute(text("INSERT INTO vehicles VALUES (...)"), params)
await db.commit()
```

## UAT Runner Pattern

```python
# uat_runner.py — browser-based smoke tests
class UatRunner:
    def run_all(self):
        # page_load: Check key pages load with HTTP 200
        # no_js_errors: Check browser console for uncaught errors
        # accessibility: Optional WCAG check
```
