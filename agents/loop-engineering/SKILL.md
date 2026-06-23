---
name: loop-engineering
description: >
  Run, debug, and extend the Loop Engineering AI-driven development workflow —
  LangGraph pipeline (DISCOVER → DEFINE → PLAN → BUILD → SEED_DATA → VERIFY →
  SHIP → REFLECT), Docker containerization, config resolution, and state management.
  Use when working with the loop_engineering project — running workflows, debugging
  state/config issues, Docker builds, or generated project setup.
---
# Loop Engineering — AI-Driven Development Workflow

## Architecture

```
loop_engineering/
├── graph/                    # LangGraph workflow core (shared by CLI & Web)
│   ├── executor.py           # WorkflowRunner + build_executor_state() — singleton core
│   ├── state.py              # WorkflowState (TypedDict) — all top-level fields
│   ├── nodes/                # Phase implementations
│   └── edges.py              # Phase routing & quality gates
├── config/                   # Configuration resolution
│   ├── config.yaml           # Central config — paths, workflow settings
│   └── loader.py             # Config resolution: env → yaml → default
├── frontend/                 # Web UI (FastAPI + WebSocket + Nginx)
│   ├── backend/app.py        # API endpoints + WebSocket bridge
│   └── backend/workflow_bridge.py  # LangGraph ↔ UI bridge
├── docs/                     # Generated module documentation (see references/docs-structure.md)
├── skills/                   # Self-contained workflow skills (22+)
└── tools/                    # Loader, LLM client
```

**Key principle:** `graph/executor.py` is the SINGLE workflow core. Both CLI (`main.py`) and Web (`frontend/backend/app.py`) import `WorkflowRunner` and `build_executor_state` from there — identical graph, state, and skill routing.

## Running the Workflow

```bash
# Build & start frontend UI (port 8011)
cd frontend && docker compose up -d --build

# Start workflow through UI → http://localhost:8011
# Fill in: Project Name, Initial Idea, Context Folder (optional)
```

## Configuration Resolution Chain

Order: **Environment variable → config/config.yaml → Built-in default**

```python
from config.loader import config
config.paths.project_name     # e.g. "my_app"
config.paths.workspace_dir    # "~/workspace/projects" (env: WORKSPACE_DIR)
config.paths.project_path     # Resolves to <workspace_dir>/<project_name>
config.paths.skills_dir       # "skills"
```

Setting project name at runtime (called by DEFINE node):
```python
config.set_project_name("my_app")  # Updates in-memory + persists to YAML
```

**Default project path:** `~/workspace/projects/{project_name}`. Override with `WORKSPACE_DIR` env var:
```bash
WORKSPACE_DIR=/data/projects python main.py --project my_app
```
The `{{project_name}}` template in config.yaml expands against `WORKSPACE_DIR` (defaulting to `~/workspace/projects`), NOT against the Loop Engineering codebase root.

## Critical Pitfalls

### 1. `project_name` MUST come from user input — NEVER hardcoded
- Captured in the UI form (Project Name field) and sent via `POST /api/start`
- The DEFINE node reads it from `state["project_name"]` (top-level WorkflowState field)
- **Never** derive `project_name` from `spec_path`, file paths, or use hardcoded defaults like `"gloryev"`
- The UI field `#req-project-name` sends `project_name` in the POST body — validate it's required

### 2. `project_name` must be a top-level WorkflowState field
- Must be declared in `graph/state.py` as `project_name: str` in the `WorkflowState` TypedDict
- `build_executor_state()` in `graph/executor.py` must pass it: `project_name=project_name`
- Also kept in `artifacts["project_name"]` for backward compatibility, but top-level is the authoritative source

### 3. config.yaml is READ-ONLY inside Docker container
- The parent project is mounted as `/loop_engineering:ro` in the container
- `config.set_project_name()` writes to `config/config.yaml` — fails with `OSError: [Errno 30] Read-only file system`
- **Fix:** Catch `OSError` in `set_project_name()` and fall back to in-memory update only:
```python
try:
    _save_yaml(str(_config_path), _config)
except OSError:
    pass  # read-only filesystem — in-memory update is sufficient
```

### 4. `project_path` template expansion
- Default `project_path` in config.yaml: `"{{project_name}}"`
- The `project_path` property expands this to: `os.path.join(_workspace_base, self.project_name)`
- `_workspace_base` comes from `WORKSPACE_DIR` env (default `~/workspace/projects`)
- Bug pattern: `self.project_name.replace("{{project_name}}", self.project_name)` — WRONG. The template is in `project_path_template`, not in `project_name`.

### 8. `project_path` must resolve to workspace, not codebase root
- **Symptom:** Generated project lands inside the Loop Engineering source tree (e.g., `loop_engineering/my_app/`) instead of the user's workspace.
- **Root cause:** `config/loader.py` `_codebase_root` was used as the base for `{{project_name}}` expansion. Fixed by introducing `_workspace_base` from `WORKSPACE_DIR` env (default `~/workspace/projects`).
- **Rule:** `config.paths.project_path` must always expand against `_workspace_base`, never `_codebase_root`.
- **Sanitization:** `config.set_project_name()` rejects names containing `../`, `/`, or non-alphanumeric chars (only `a-z0-9_-` allowed).

### 9. `set_project_name()` must preserve `workspace_dir` on write
- **Symptom:** After `set_project_name()` writes to `config.yaml`, the `workspace_dir` key disappears, causing subsequent runs to lose the workspace override.
- **Root cause:** `set_project_name()` rebuilds the `paths` dict from scratch without reading back `workspace_dir`.
- **Fix:** Read existing `workspace_dir` before rebuilding: `workspace = _config.get("paths", {}).get("workspace_dir", "~/workspace/projects")`.

### 10. Self-improvement loop was broken — NOW FIXED (A→B→C)
- **Was:** REFLECT wrote thresholds to `guardrails.yaml` but `edges.py` and `verify.py` used hardcoded Python literals.
- **Fixed:** `config/guardrails.py` with `get_threshold(key)` reads from YAML at runtime. All hardcoded thresholds in `edges.py` and `verify.py` replaced with `get_threshold()` calls. See `references/self-improvement-loop-fixes.md` for full implementation.

### 11. Docker address pool exhaustion
- Error: `all predefined address pools have been fully subnetted`
- Cause: Orphaned Docker networks from stale/removed compose projects
- Fix: `docker network prune -f && docker system prune -f --volumes`

### 6. BUILD node: LLM-generated shell commands run on the HOST
- **Symptom:** `× This environment is externally managed` (PEP 668), `⚠ Command timed out after 180s`, or server processes blocking the BUILD node forever.
- **Root cause:** The LLM outputs bash blocks like `pip install -r requirements.txt`, `python3 -m uvicorn app.main:app ...`, or `npm start`. The BUILD node's pre-build phase executes these on the **host shell**. On Ubuntu 24.04+, `pip install` fails (PEP 668). `uvicorn` blocks forever → 180s timeout.
- **Fix in `graph/nodes/build.py`:** Add a skip filter before the pre-build loop:
```python
SKIP_PATTERNS = ('pip install', 'uvicorn', 'gunicorn', 'sudo ', 'npm start', 'python3 -m uvicorn', 'python3 -m gunicorn', 'node server')
```
Then skip any command whose `desc.lower()` or `cmd.lower()` contains any pattern. Docker build/start handles deps and server startup in the validation phase.

### 7. `docker cp` changes are wiped by `docker compose build`
- **Symptom:** Endpoint fixes applied via `docker cp` disappear after `docker compose up -d --build`.
- **Root cause:** `Dockerfile` has `COPY . .` which bakes the host directory into the image. Build replaces the entire container filesystem.
- **Rule:** Never use `docker cp` for Python source code changes that must persist. Always write files to the host filesystem first, then rebuild. Use `docker cp` ONLY for emergency template hotfixes on containers that won't be rebuilt.

## Data Flow

```
UI form (project_name, spec, context_folder)
  → POST /api/start → workflow_bridge.run(project_name=...)
  → build_executor_state(project_name=project_name, ...)
  → WorkflowState(project_name=project_name, ...)  ← top-level field
  → DISCOVER → DEFINE
  → define_node reads state["project_name"]
  → config.set_project_name(state["project_name"])
  → config.paths.project_path resolves to <workspace_dir>/<project_name>
  → BUILD writes code to project_path
```

## Docker Services

| Service | Port | Purpose |
|---------|------|---------|
| `frontend-ui` | 8011 | Web UI + FastAPI backend |
| `orchestrator` | (CLI only) | CLI execution mode — needs stdin |

Use the UI (`localhost:8011`) for all interactive workflows. CLI mode is headless/auto-approve.

## Generated Artifacts

- BUILD phase writes to `config.paths.project_path` (e.g., `/tmp/loop_projects/` by default)
- Spec/plan/analysis live in LangGraph state — streamed to UI via WebSocket
- Only BUILD output persists to disk

## Self-Improvement Loop

**Status:** FIXED — A→B→C remediation completed.

REFLECT (`graph/nodes/reflect.py`) collects cycle metrics, queries ChromaDB for historical patterns, and proposes config changes via a meta-agent LLM call.

**Fix A:** `config/guardrails.py` with `get_threshold(key)` reads thresholds from `config/guardrails.yaml` at runtime. Falls back to built-in defaults if key missing. `edges.py` and `verify.py` now use `get_threshold()` — no more hardcoded thresholds.

**Fix B:** `define.py` and `plan.py` call `_load_feedback_context()` to query ChromaDB for top-3 similar past cycles before LLM invocation. Injects "Historical Lessons" block into task prompts. Graceful degradation if ChromaDB unavailable.

**Fix C:** Prompt templates extracted to `config/prompt_templates.py` (3 templates). `diff_engine.py` has `apply_prompt_diff()` so REFLECT can evolve templates between cycles.

**See:** `references/self-improvement-loop-fixes.md` for full implementation details.

### 12. Workflow bridge HIL gate deadlock (dry-run / headless mode)
- **Symptom:** Server starts on port 8011, `/api/start` launches workflow, DISCOVER completes, but DEFINE blocks forever. No error — just hangs.
- **Root cause:** `workflow_bridge.run_real()` called `runner.graph.astream(state)` directly, which bypassed the executor's `_astream_with_hil()` HIL handling. When DEFINE sets `human_approval_required=True`, the bridge's `_wait_for_user_input()` blocks indefinitely with no WebSocket clients.
- **Fix (2 parts):**
  1. Bridge must use `runner._astream_with_hil(state, effective_auto_approve, on_hil_bridge)` instead of `runner.graph.astream()` — this routes HIL gates through the executor which auto-injects `user_input` and clears `human_approval_required` when `auto_approve=True`.
  2. `app.py` must set `bridge._auto_approve = True` before calling `bridge.run_real()` for dry-run/headless mode.
- **Auto-approve logic:** `effective_auto_approve = auto_approve or (self._auto_approve or not self.websocket_clients)` — if no WS clients, always auto-approve.
- **See:** `references/bridge-hil-deadlock.md` for full fix details.

### 13. Workflow bridge path resolution — project root must be `parent.parent.parent`
- **Symptom:** `[Bridge] Real workflow unavailable — falling back to simulated` even when graph/ directory exists.
- **Root cause:** Bridge resolved project root as `parent.parent.parent / "loop_engineering"` (treating it as a subdirectory) instead of `parent.parent.parent` (the actual project root).
- **Fix:** `project_root = Path(__file__).resolve().parent.parent.parent` — the bridge lives at `frontend/backend/`, so three `parent` calls reach the project root.
- **Rule:** NEVER append the project directory name when resolving from within the project. Use `Path(__file__).resolve()` and walk up.

### 14. Local skills directory must use `---` YAML frontmatter, not ` ```yaml` code blocks
- **Symptom:** Skills load but `name`, `description`, `triggers` are all `N/A` — metadata is lost.
- **Root cause:** `tools/loader.py` parses YAML frontmatter delimited by `---`. Skills using ` ```yaml` code blocks lose all structured metadata.
- **Fix:** Convert 7 affected skills (`interview-me`, `api-and-interface-design`, `incremental-implementation`, `doubt-driven-development`, `observability-and-instrumentation`, `performance-optimization`, `shipping-and-launch`) to standard `---` frontmatter.
- **Verification:** Run `python3 -c "from tools.loader import build_skill_registry; reg = build_skill_registry('skills'); assert all(s.get('name') != 'N/A' for s in reg.values())"` to confirm all skills have metadata.

### 15. Artifact deduplication — `_seen_artifacts` lifecycle across bridge instances
- **Symptom:** Progress log shows the same artifact multiple times per phase (e.g., `skill_registry` logged 6× across DISCOVER/DEFINE/PLAN) — floods UI and makes it unreadable.
- **Root cause:** `workflow_bridge.py` artifact streaming loop broadcasts every artifact on every chunk without tracking whether it was already emitted. Each chunk carries the full state snapshot, so stable artifacts (project_name, skill_registry) are logged on every phase tick.
- **Fix (server-side dedup):** Add `_seen_artifacts: Dict[str, Any] = {}` to `__init__`. In the artifact loop, key on `f"{phase}:{artifact_name}"` and only broadcast if value differs from stored. Reset `_seen_artifacts` in `/api/start` (new workflow) and `abort()` (state reset).
- **Frontend dedup:** JS tracks `seenArtifacts` Set keyed on `phase:artifactName`, skips rendering duplicates.
- **See:** `references/ui-bridge-patterns.md` for complete implementation.

### 16. Abort endpoint — graceful workflow cancellation with state reset
- **Symptom:** No way to stop a running workflow; user must kill the server, losing all state.
- **Endpoint:** `POST /api/abort` — returns `{"status":"not_running"}` if idle, `{"status":"aborted"}` on success, `{"status":"already_aborted"}` on double-click.
- **Implementation:** `bridge._aborted = True` sets a checked flag in the async streaming loop (`if self._aborted: break`). `abort()` cancels the `_run_task` asyncio.Task, resets `status` to `"idle"`, clears `current_phase`, `waiting_for`, `_aborted`, and `_seen_artifacts`.
- **UI:** Abort button (`#btn-abort`) hidden in idle state, shown when `status` is `running` or `waiting`. Click handler shows `confirm()` dialog before POSTing.

### 17. Frontend UI components — phase duration, quality gates, tabbed detail panel
- **Phase duration:** Each pipeline node has `<span class="phase-duration" id="duration-PHASE">`. JS tracks `performance.now()` on phase start, computes elapsed on phase complete. CSS: `.phase-duration` styled as small badge.
- **Quality gates card:** `/api/metrics` returns `{current, thresholds}` from `config/guardrails._DEFAULTS`. UI: `.metrics-grid` of 6 `.metric-card`s (spec_confidence, arch_uncertainty, security_findings, review_revisions, uat_pass_rate, task_count). Status indicators: `.pass` (green), `.fail` (red), `.pending` (gray).
- **Tabbed detail panel:** `.phase-tabs` container generates `<button class="phase-tab">` per phase with artifacts. `selectPhaseTab()` switches `.detail-content` to show that phase's artifacts. Only phases with ≥1 artifact get a tab.
- **See:** `references/ui-bridge-patterns.md` for full pattern reference.

## See Also
- `dual-mode-workflow` — CLI vs Web execution patterns
- `websocket-workflow-ui` — WebSocket bridge architecture
- `project-documentation` — Generate comprehensive docs for all source files
- `Fabric Prompt Engineering` — Optimize-then-delegate pattern for large tasks
- `references/self-improvement-loop-analysis.md` — Self-improvement loop audit (pre-fix)
- `references/self-improvement-loop-fixes.md` — A→B→C remediation implementation details
- `references/optimize-then-delegate.md` — Fabric optimize → delegate_task orchestrator workflow
- `references/bridge-hil-deadlock.md` — Workflow bridge HIL gate deadlock in headless/dry-run mode
