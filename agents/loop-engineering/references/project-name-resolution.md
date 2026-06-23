# Project Name Resolution — Session Debug (2026-06-22)

## Problem
`config.yaml` had `project_name: gloryev` hardcoded. User stated: "it's wrong: project_name: gloryev, this should be given by the user during input of define phase"

## Root Causes Found

### 1. `project_name` not in WorkflowState TypedDict
- `graph/state.py` had no `project_name` field
- `build_executor_state()` only passed it in `artifacts["project_name"]`
- `define_node` read `state.get("project_name")` — returned `None`

**Fix:** Added `project_name: str` to `WorkflowState` TypedDict and `build_executor_state()` passes it at top level.

### 2. `define_node` was deriving project name from `spec_path`
- Fallback logic tried to extract project name from the spec_path or interview notes
- This was wrong — project name should ONLY come from the UI form

**Fix:** Changed to read `state.get("project_name")` directly. If empty, use `"loop_project"` as a LAST resort fallback (not a hardcoded project name).

### 3. `config.yaml` is read-only in Docker
- `/loop_engineering` is mounted as `:ro` in the container
- `config.set_project_name()` failed with `OSError: [Errno 30] Read-only file system`

**Fix:** Wrap `_save_yaml()` in try/except OSError and skip silently — in-memory update is sufficient for container runs.

### 4. `project_path` template expansion bug
```python
# WRONG — replaces {{project_name}} inside the project_name string itself
self.project_name.replace("{{project_name}}", self.project_name)

# RIGHT — project_name IS the value, no template in it
os.path.join(_codebase_root, self.project_name)
```

## Changes Made
- `graph/state.py` — Added `project_name: str` to WorkflowState
- `graph/executor.py` — Pass `project_name=project_name` in build_executor_state()
- `graph/nodes/define.py` — Read from state["project_name"], sanitize, call config.set_project_name()
- `config/loader.py` — Fixed project_path property, made set_project_name handle read-only filesystems

## Data Flow (Verified)
```
UI form → POST /api/start {project_name: "...", ...}
  → workflow_bridge._project_name
  → build_executor_state(project_name=...)
  → WorkflowState(project_name=...)
  → define_node reads state["project_name"]
  → config.set_project_name(state["project_name"])
  → config.paths.project_path resolves correctly
```
