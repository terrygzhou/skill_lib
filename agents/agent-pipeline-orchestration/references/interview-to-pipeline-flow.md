# Interview-to-Pipeline Execution Flow

## End-to-End Pattern (Discovered 2026-06-17)

### 1. Interview CLI Produces Structured YAML

```python
# orchestrator/interview.py → project-brief.yaml
# Must use the NESTED structure, NOT flat keys
project:
  name: ev-dealership-management
intent:
  objective: "Help GloryEV dealership staff..."
requirements:
  functional:
    - "Car order input"
    - "Take deposit payment to finance"
constraints:
  technology:
    required:
      - "FastAPI"
      - "Next.js"
preferences:
  framework: fastapi
  database: postgres
```

### 2. Pipeline Reads YAML and Converts to Initial Inputs

```python
# pipeline.py --inputs project-brief.yaml
brief = yaml.safe_load(open(args.inputs))
initial = brief_to_initial_inputs(brief)  # Maps nested YAML → flat dict
```

**`brief_to_initial_inputs()` mapping**:
- `project.name` → `project_name`
- `intent.objective` → `objective`
- `preferences.framework` → `framework`
- `requirements.functional` → `functional_requirements`
- `constraints.technology.required` → `required_tech`
- `constraints.timeline` → `timeline`

### 3. Pipeline Runs All Stages Sequentially

```
initialize → plan → scaffold → implement → quality_gate → deploy → uat → operate
```

**Stage-to-Handler mapping** (from `pipeline-config.yaml`):
| Stage | Handler | Notes |
|-------|---------|-------|
| initialize | `orchestrator.init_project:init_project` | Creates project dir, Docker, README |
| plan | `orchestrator.agent_delegation:run_planner` | LLM: spec generation + review loop |
| scaffold | `orchestrator.init_project:render_scaffold` | Adds CI/CD, pyproject.toml |
| implement | `orchestrator.agent_delegation:run_implementation` | LLM: code gen + test loop |
| quality_gate | `orchestrator.quality_gate:run_gates` | pytest, coverage, lint |
| deploy | `orchestrator.agent_delegation:run_deployer` | docker compose build+up |
| uat | `orchestrator.uat_runner:run_uat` | Browser smoke tests |
| operate | `orchestrator.operate:run_operations` | monitor, triage, hotfix, upgrade, docs |

### 4. Project Root Isolation

Projects generate at `../generated/{project_name}/` (relative to strategic_pipeline/).
Override via `GENERATED_ROOT` env var.

### 5. State Persistence for Resume

- State file: `pipeline-status.json` (in strategic_pipeline/)
- Context persists `initial_inputs` across sessions
- Completed stages are tracked and skipped on resume
- Use `rm pipeline-status.json` for clean run

### Common Failure Modes (from session)

1. **Cyclic stage not calling handler** → `_run_cyclic_stage` was calling `_builtin_stage` stub
2. **`NameError: name 'name' is not defined`** → `init_project` used stale alias after refactor
3. **LLM 404 (model not found)** → Pipeline continues with template fallback
4. **`venv setup failed: No such file or directory: pip`** → Relative path resolution fails when run from different working directory

### Fix: Cyclic Stage Handler Dispatch

```python
# In pipeline.py _run_cyclic_stage:
try:
    module_name, func_name = handler.rsplit(":", 1)
    module = __import__(module_name, fromlist=[func_name])
    func = getattr(module, func_name)
except (ImportError, AttributeError) as exc:
    logger.warning(f"Handler '{handler}' unavailable: {exc}")
    func = None  # fallback to builtin

for i in range(max_iter):
    if func:
        result = func(stage_cfg, self.sm)
    else:
        result = self._builtin_stage(stage_name, stage_cfg, iteration=i)
    if result.get("passed"):
        break
```

### Fix: init_project Variable Resolution

```python
def init_project(config, state_machine, project_name="", objective=""):
    # Resolution chain: explicit param > config > initial_inputs > fallback
    if not project_name:
        project_name = config.get("project_name", "")
    if not project_name:
        inputs = getattr(state_machine, "context", None)
        if inputs and hasattr(inputs, "initial_inputs") and inputs.initial_inputs:
            project_name = inputs.initial_inputs.get("project_name", "")
    if not project_name:
        project_name = "my-project"
    # Use project_name everywhere downstream — NEVER 'name'
```
