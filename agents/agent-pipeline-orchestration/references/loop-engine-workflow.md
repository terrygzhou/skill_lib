# Loop Engine Workflow

LangGraph-based self-improving loop engine: DISCOVER → DEFINE → PLAN → BUILD → SEED_DATA → VERIFY → SHIP → REFLECT.
Each phase loads Hermes skills, invokes the LLM, produces artifacts, and passes state forward.
Quality gates route back to earlier phases on failure.

## Architecture

```
DISCOVER → DEFINE → PLAN → BUILD → SEED_DATA → VERIFY → SHIP → REFLECT → END
             ↕        ↕       ↕        ↕             ↕
            loop     loop    loop     loop (→BUILD)  loop (→BUILD)
```

- **DISCOVER**: Scan project type, routes, models, templates, git, Docker. No LLM calls. Produces `project_context` artifact. Always first.
- **DEFINE**: Interview → spec → API design. Loops if `spec_confidence < 0.9`.
- **PLAN**: Plan → tasks → analysis → doubt → checklist. Loops if `arch_uncertainty > 0.8`.
- **BUILD**: 3-phase pipeline — Generate (LLM via 5 skills) → Execute (write to `docker_proj`, Docker build, health check, pytest, bandit) → Validate (security findings, review revisions). Clears stale `.build_status` on retry. Loops if `security_findings > 0` or `review_revisions > 2`.
- **SEED_DATA**: 3-phase pipeline — Generate (LLM) → Persist (write to `docker_proj/app/seed.py`) → Execute (`docker compose exec api python -m app.seed`). Writes to `docker_proj` not `project_path`. All failure paths set `state["error"]` for BUILD retry detection. Loops back to BUILD on seed_errors.
- **VERIFY**: UAT workflow. Loops back to BUILD if `uat_pass_rate < 0.95`.
- **SHIP**: Observability → launch → deploy → git. Skips Docker rebuild when `build_status == "pass"` (falls back to `curl` health check). Always proceeds to REFLECT.
- **REFLECT**: Record cycle → historical patterns → config diffs → human approval.

## Node-to-Skill & Tool Mapping

Each phase node invokes specific skills and tools. This mapping drives the artifact pipeline.

| Phase | Node File | Skills Loaded (from `skills/`) | LLM Calls | Key Artifacts Produced | Non-LLM Tools |
|-------|-----------|-------------------------------|-----------|------------------------|---------------|
| DISCOVER | `graph/nodes/discover.py` | *(none — pure filesystem scan)* | 0 | `project_context`, `project_type`, `route_count`, `model_count`, `template_count`, `git_status`, `docker_status` | `subprocess` (git, docker), `pathlib` scanning, `re` for route/model detection |
| DEFINE | `graph/nodes/define.py` | `interview-me` (guided Q&A), `prd-audit` (spec review), `speckit-specify` (spec authoring) | 3–6 | `spec_refined`, `api_contract`, `interview_notes`, `spec_confidence` | `invoke_skill()` with LLM, JSON parsing for spec confidence score |
| PLAN | `graph/nodes/plan.py` | `speckit-plan` (implementation planning), `speckit-tasks` (task generation), `speckit-analyze` (analysis), `doubt-driven-development` (doubt resolution), `speckit-checklist` (checklist gen) | 5 | `plan`, `tasks`, `analysis`, `doubt_resolution`, `checklist`, `arch_uncertainty` | `invoke_skill()` with LLM, YAML/Markdown parsing |
| BUILD | `graph/nodes/build.py` | `fastapi-jinja2-feature-build` (app skeleton), `incremental-implementation` (slice-by-slice), `code-simplification` (refactoring), `test-driven-development` (test gen), `requesting-code-review` (pre-commit gates) | 8–15 | `code_generated`, `tests`, `build_status`, `security_report`, `review_report`, `seed_script`, `uat_results` | `subprocess` (docker compose, pip, pytest, bandit), `write_file()` to `/tmp/loop_projects/` |
| SEED_DATA | `graph/nodes/seed_data.py` | `ai-workflow-data-seeding` (seed script gen + execution) | 1 | `seed_script`, `seed_errors`, `seed_status` | `subprocess` (docker exec, python), SQLAlchemy async patterns |
| VERIFY | `graph/nodes/verify.py` | `uat-workflow` (UAT test generation & execution), `websocket-workflow-ui` (if WebSocket UI) | 2 | `uat_results`, `uat_pass_rate` | `subprocess` (playwright, pytest), `curl` for endpoint verification |
| SHIP | `graph/nodes/ship.py` | `docker-compose-deployment` (deploy & verify), `shipping-and-launch` (launch checklist), `observability-and-instrumentation` (monitoring setup), `pre-commit-security-scanning` (security gates) | 4 | `observability`, `launch_checklist`, `deploy_logs`, `git_log` | `subprocess` (docker compose, git, curl health checks) |
| REFLECT | `graph/nodes/reflect.py` | `speckit-conformance` (spec↔code conformance), `design-doc-maintenance` (doc refresh), `skill-creator` (skill updates) | 1 | `proposed_diffs`, `loop_counts`, `skill_registry`, `project_name`, `project_context` | File I/O for pattern recording, JSON serialization |

**Key:**
- **LLM Calls**: Approximate per single cycle (before loops). BUILD is the largest due to file-by-file generation.
- **Non-LLM Tools**: Runtime tools used outside of `invoke_skill()`.
- Artifacts are accumulated in `state["artifacts"]` dict and streamed to the UI via WebSocket.

## Edge Routing

Edges are defined in `graph/edges.py` via `route_phase(state)`. The function inspects `state["phase"]` and `state["metrics"]` to decide the next node.

| Current Phase | Condition | Routes To | Loop Count |
|--------------|-----------|-----------|------------|
| DISCOVER | always | DEFINE | N/A (never loops) |
| DEFINE | `spec_confidence < 0.9` | DEFINE | max 2 retries, then force to PLAN |
| DEFINE | `spec_confidence >= 0.9` | PLAN | — |
| PLAN | `arch_uncertainty > 0.8` | PLAN | max 2 retries, then force to BUILD |
| PLAN | `arch_uncertainty <= 0.8` | BUILD | — |
| BUILD | `security_findings > 0` or `review_revisions > 2` | BUILD | max 2 retries, then force to SEED_DATA |
| BUILD | passes | SEED_DATA | — |
| SEED_DATA | `seed_errors` present | BUILD | loops back to rebuild with fix |
| SEED_DATA | passes | VERIFY | — |
| VERIFY | `uat_pass_rate < 0.95` | BUILD | max 2 retries, then force to SHIP |
| VERIFY | passes | SHIP | — |
| SHIP | always | REFLECT | N/A (never loops) |
| REFLECT | `workflow_complete` | END | — |

**Loop Protection**: `_loop_counter` dict tracks `cycle_id:phase` → count. After 2 retries on any phase, `route_phase` forces forward to prevent infinite loops.

## Singleton Executor Architecture

**`graph/executor.py`** — Shared workflow core imported by both CLI and Web entrypoints.

- **`WorkflowRunner` class**: Encapsulates graph construction, state initialization, and phase execution. Both `main.py` (CLI with `input()` for HIL) and `workflow_bridge.py` (Web with WebSocket `/api/input` for HIL) use the same instance.
- **`build_executor_state()`**: Initializes the LangGraph state dict with all phase artifacts, metrics, and loop counters.
- **`get_graph()`**: Returns the compiled LangGraph `StateGraph`.

This pattern ensures the workflow is **100% identical** across CLI and Web modes. The only difference is the HIL mechanism and streaming mode (`invoke()` vs `astream()`).

## Skip-Discover (Greenfield Mode)

When no existing codebase or context folder is provided:

- `state["skip_discover"]` is set to `True`
- `discover_node()` detects `skip_discover` and immediately sets `state["phase"] = "DEFINE"`
- A greenfield `project_context` artifact is generated: `{"mode": "greenfield", "note": "No existing codebase provided. Starting from scratch."}`
- This prevents empty scans of `/tmp/loop_projects` and immediately moves to DEFINE

**Trigger**: `context_folder` is empty or not provided in the start request. Both CLI (`--project` absent) and Web (empty `context_folder` in `/api/start` payload) handle this.

## LLM Client Configuration (vLLM OpenAI-Compatible)

The loop engine uses `langchain-openai` with `ChatOpenAI` pointing to vLLM's OpenAI-compatible endpoint.

```python
# tools/llm.py
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

def get_llm(model=None, base_url=None):
    if not model:
        model = os.getenv("LLM_MODEL", "Qwen3.6-27B")
    if not base_url:
        base_url = os.getenv("LLM_BASE_URL", "http://localhost:8080/v1")
    return ChatOpenAI(
        model=model,
        base_url=base_url,
        api_key=os.getenv("OPENAI_API_KEY", "not-needed"),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.1")),
        max_tokens=32768,  # CRITICAL: reasoning models need high limit
    )
```

**Key differences from Ollama-based setup:**
- `langchain-openai` instead of `langchain-ollama`
- `ChatOpenAI` instead of `ChatOllama`
- `base_url=http://localhost:8080/v1` instead of `http://localhost:11434`
- `api_key="not-needed"` (vLLM accepts any key, requires one param)
- `max_tokens=32768` instead of `num_ctx=32768` (vLLM uses OpenAI param names)

**Env vars:** `LLM_MODEL`, `LLM_BASE_URL`, `LLM_TEMPERATURE`, `OPENAI_API_KEY`

## Guardrails Config (config/guardrails.yaml)

```yaml
llm:
  model: Qwen3.6-27B
  base_url: http://localhost:8080/v1
  temperature: 0.1
  max_retries: 3
```

`main.py` loads guardrails and sets env vars: `LLM_MODEL`, `LLM_BASE_URL`, `LLM_TEMPERATURE`.

## Node Pattern: `llm=None` Fallback

All nodes pass `llm=None` to `invoke_skill()`. This triggers the internal `get_llm()` call:

```python
# graph/nodes/define.py
result = invoke_skill(skill["content"], task, context, llm=None)
```

```python
# tools/llm.py
def invoke_skill(skill_content, task, context="", llm=None):
    if llm is None:
        llm = get_llm()  # ← creates new ChatOpenAI from env vars
    if llm is None:
        return f"[DRY-RUN] ..."  # graceful degradation
    response = llm.invoke([...])
    return response.content
```

## Running the Loop Engine

```bash
cd /path/to/loop_engineering
SKILLS_DIR=~/.hermes/skills \
LLM_MODEL=Qwen3.6-27B \
LLM_BASE_URL=http://localhost:8080/v1 \
HIL_MODE=auto \
python3 main.py run --spec specs/my_spec.md --project /path/to/project
```

**`HIL_MODE` options:**
- `cli` — prompts for human approval at REFLECT phase (`input()`)
- `auto` — skips human approval, logs as `hil_pending`

## Debugging: Stdout Buffering

**CRITICAL: Python buffers stdout in background processes.** Without `PYTHONUNBUFFERED=1`, the process appears silent even while running.

```bash
# BAD — no output until process exits
python3 main.py run ... > /tmp/loop.log 2>&1

# GOOD — real-time output in log
PYTHONUNBUFFERED=1 python3 -u main.py run ... > /tmp/loop.log 2>&1
```

For monitoring: `tail -f /tmp/loop.log` and `cat /tmp/loop.log | tail -50`.

## Container Timezone Synchronization

**Problem**: Docker containers run UTC by default, causing log timestamps to drift from host time (e.g., 10-hour offset for AEST).

**Anti-pattern** (DO NOT USE): `ENV TZ=Australia/Melbourne` in Dockerfile — `python:3.12-slim` has no `tzdata` installed, so `ENV TZ` is silently ignored.

**Solution**: Mount host's `/etc/localtime` as read-only volume in `docker-compose.yml`:

```yaml
volumes:
  - /etc/localtime:/etc/localtime:ro
```

Dockerfile should remain timezone-agnostic for portability. The volume mount overrides container time automatically regardless of host timezone.

## vLLM Reasoning Model Gotcha

Reasoning models (Qwen3.6) output a "Thinking Process:" block before the actual response. With low `max_tokens`, the response gets cut off during reasoning and returns no usable content.

```
# max_tokens=50 → returns ONLY reasoning, no actual answer
"reasoning": "Thinking Process:\n1. Analyze User Input..."

# max_tokens=32768 → reasoning + full response
"content": "Here's the solution..."
```

**Rule: Set `max_tokens` ≥ 32768 for reasoning models on vLLM.**

## Docker Compose for Loop Engine

```yaml
services:
  frontend-ui:
    build: ./frontend
    ports: ["8011:8011"]
    volumes:
      - /etc/localtime:/etc/localtime:ro          # timezone sync
      - /loop_engineering:/loop_engineering:ro      # parent project (read-only)
    environment:
      - LLM_BASE_URL=http://172.17.0.1:8080/v1     # Docker bridge gateway on Linux

  orchestrator:
    build: .
    environment:
      - LLM_BASE_URL=http://172.17.0.1:8080/v1
      - SKILLS_DIR=/loop_engineering/skills
      - HIL_MODE=cli
```

**On Linux**, use `172.17.0.1` (Docker bridge gateway) to reach host vLLM — `host.docker.internal` is a Docker Desktop (Mac/Windows) feature and doesn't resolve on native Linux.

**Parent project** is mounted read-only at `/loop_engineering:ro` so the orchestrator can read skills and config. Generated artifacts go to `/tmp/loop_projects` (writable).

## Typical Run Timing (Qwen3.6-27B on vLLM)

| Phase | Calls | Duration |
|-------|-------|----------|
| DISCOVER | 0 | <5s |
| DEFINE (×2) | 6 | ~4 min |
| PLAN | 5 | ~4 min |
| BUILD (×3) | 15 | ~15 min |
| SEED_DATA | 1 | ~1 min |
| VERIFY | 2 | ~3 min |
| SHIP | 4 | ~4 min |
| REFLECT | 1 | ~1 min |
| **Total** | ~34 | ~30 min |

Each LLM call takes 30-90 seconds with reasoning model. BUILD loops are the biggest time sink.

## ChromaDB Graceful Degradation

ChromaDB is optional — if unreachable, pattern storage falls back to file-based storage:

```python
def get_chroma_client(url=None):
    try:
        return chromadb.HttpClient(...)
    except Exception as e:
        print(f"WARNING: Could not connect to ChromaDB: {e}")
        return None  # ← all downstream calls handle None gracefully
```

## Common Errors

- **`typer.Prompt()`**: Does not exist. Use `typer.Typer()`.
- **`OLLAMA_BASE_URL` env var**: Stale from Ollama setup. Use `LLM_BASE_URL` for vLLM.
- **`llm=None` returns dry-run**: Means `get_llm()` returned None — check `langchain-openai` is installed and vLLM is up.
- **Phase loop exceeds max retries**: Loop counter hits 2, forces forward. The gate metric is persistently failing — check the threshold in `config/guardrails.yaml`.
- **Container timezone drift**: Logs show UTC instead of host time. Fix: add `/etc/localtime:/etc/localtime:ro` volume mount. `ENV TZ` does not work on `python:3.12-slim`.
- **`[Errno 98] Address already in use` during BUILD**: Generated code tries to bind a port that's already in use (e.g., uvicorn on 8000). The workflow retries and may succeed on retry if the port frees up.
- **`seed_errors: SyntaxError: invalid character '→'`**: LLM-generated Python code containing Unicode arrows (→) instead of ASCII `->` or `:`. The LLM outputs prose formatting that Python can't parse. Fix: sanitize LLM output before writing to `.py` files, or add a post-processing step to replace Unicode characters.
