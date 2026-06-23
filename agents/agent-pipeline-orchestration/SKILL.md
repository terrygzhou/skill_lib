---
name: agent-pipeline-orchestration
description: Build and run autonomous multi-agent pipelines — LangGraph StateGraph, sequential execution, HIL gates, timeout tuning, CLI tool detection, and full lifecycle patterns.
tags: [pipeline, multi-agent, local-llm, code-generation, vLLM, orchestration, LangGraph]
related_skills: [local-llm-ops, subagent-driven-development, crewai-custom-tools]
---

# Agent Pipeline Orchestration

Build and run multi-agent pipelines (PM → Architect → UI/UX → Coder → QA → DevOps) that generate complete software projects from requirements to deployed code.

## When to Use

- Running an autonomous pipeline that chains LLM calls to generate full projects
- Pipeline uses a local LLM (vLLM, llama.cpp) as the inference backend
- Pipeline includes coding agents that generate source code
- Pipeline includes CLI tool calls (Claude Code, Codex, etc.)
- Debugging pipeline timeouts, empty outputs, or failed stages
- Building a DISCOVER phase to scan existing projects before spec generation

## Architecture

Typical pipeline stages:

```
Stage 1: DISCOVER (scan project, git, docker) → feeds context into DEFINE
Stage 2: PM ↔ Reviewer (requirements iteration)
Stage 3: UI/UX Design (mockups + design tokens)
Stage 4: Technical Architecture (tech approach doc)
Stage 5: Code Generation (full codebase)
Stage 6: QA Testing (run tests, auto-fix)
Stage 7: DevOps (build, lint, deploy)
```

Each stage reads outputs from prior stages as context and produces artifacts (markdown docs, code files, HTML mockups).

## DISCOVER Phase (Pre-DEFINE Project Scanning)

**Always add a DISCOVER phase before DEFINE for projects with existing code.** Without it, DEFINE generates specs that ignore existing routes, models, templates, and git state — producing specs that duplicate or break existing work.

**DISCOVER produces `project_context` artifact containing:**

| Category | What it scans | GloryEV example |
|----------|---------------|-----------------|
| Project type | `pyproject.toml`, `requirements.txt`, `package.json`, etc. | `python-requirements` |
| Routes | `@router.get/post/put/delete` in all router files | 197 endpoints from `app/routers/*.py` |
| Models | `class X(Base/Model)` in model files | 32 SQLAlchemy models |
| Templates | `*.html`, `*.ejs`, `*.pug` in template dirs | 43 Jinja2 templates |
| Dependencies | `requirements.txt`, `package.json` deps | fastapi, sqlalchemy, jinja2 |
| Git | Branch, modified/untracked counts, ahead/behind, last commit | master, 63 modified, 103 untracked |
| Docker | `docker compose ps` for service health | 0 services running |
| Specs | Existing spec dirs and their files | 14 specs with varying completeness |

**Wiring into DEFINE:** The DEFINE node reads `state["artifacts"]["project_context"]` and feeds it into interview, spec, and API design prompts. This means the LLM knows what routes already exist when designing new ones, what models already exist when defining new ones, and what the git state is.

**Implementation:** `graph/nodes/discover.py` — pure filesystem/git/docker scanning, no LLM calls. Fast (<5s).

See `references/discover-node-pattern.md` for the full implementation pattern.

## Critical Patterns

### 1. Timeout Tuning for Local LLMs

Local models (Qwen3.6-27B, Llama 3 70B, etc.) are MUCH slower than cloud APIs. Default timeouts from cloud-based examples will fail.

**Rule: Set LLM call timeouts ≥ 900s for local 27B+ models, AND configure httpx read timeout.**

```python
# BAD — cloud-default timeout (also missing httpx fix)
llm.invoke(..., timeout=120)  # Times out on local model

# GOOD — local model timeout WITH httpx fix
import httpx
httpx_timeout = httpx.Timeout(connect=30.0, read=600.0, write=60.0, pool=30.0)
llm = ChatOpenAI(..., timeout=900, http_client=httpx.Client(timeout=httpx_timeout))
```

Per-stage timeout guidance for Qwen3.6-27B via vLLM:
- Small outputs (<1K tokens): 120s (PM quick responses)
- Medium outputs (1-3K tokens, PRDs, specs): 300s
- Large outputs (3K+ tokens, mockups, code): 900s
- **ALWAYS pair with httpx read timeout** — see section 4
- Never use the cloud default of 60-120s for local models

### 2. Chunked Code Generation

Generating a full codebase in a single LLM call as one JSON blob ALWAYS times out on local models. The output is too large and the reasoning step takes too long.

**Rule: Generate code file-by-file, not all-at-once.**

```python
# BAD — single call, generates entire codebase as JSON
response = llm.invoke("Generate all files as JSON...")  # TIMEOUT

# GOOD — chunked approach
# Step 1: Generate file manifest
manifest = llm.invoke("List all file paths as JSON array...")
files = json.loads(manifest)

# Step 2: Generate each file independently
for filepath in files:
    content = llm.invoke(f"Generate content for {filepath}...")
    write_file(filepath, content)
```

This breaks one impossible call into N manageable calls. Each file generation is a small output that completes within the timeout.

### 3. CLI Tool Detection and Auth Check

When a pipeline optionally uses coding CLIs (Claude Code, Codex), ALWAYS check both existence AND authentication before attempting to use them. A CLI that exists but is unauthenticated wastes minutes before failing.

```python
import shutil
import subprocess

def find_coder():
    """Find available coding CLI tool."""
    for cmd in ["claude", "codex"]:
        if not shutil.which(cmd):
            continue
        # Check authentication before returning
        if cmd == "claude":
            try:
                r = subprocess.run(
                    [cmd, "feedback", "--no-interaction"],
                    capture_output=True, text=True, timeout=10,
                )
                if "Not logged in" in r.stdout or "Please run /login" in r.stdout:
                    continue  # Skip unauthenticated CLI
            except Exception:
                pass
        return cmd
    return None  # Fall back to LLM-only
```

### 4. httpx Read Timeout Override (Critical!)

The OpenAI Python client uses httpx under the hood. httpx has a **default 5-second READ timeout** that kills long LLM generations even when you set `timeout=900` on the `ChatOpenAI` constructor. The `timeout` parameter only sets the CONNECT timeout.

**Rule: Always pass `http_client` with explicit `Timeout` to ChatOpenAI for local models.**

```python
import httpx

def _get_llm(model, base_url, api_key, temp=0.7):
    httpx_timeout = httpx.Timeout(connect=30.0, read=600.0, write=60.0, pool=30.0)
    return ChatOpenAI(
        model=model,
        openai_api_base=base_url,
        openai_api_key=api_key,
        temperature=temp,
        timeout=900,
        max_retries=1,
        http_client=httpx.Client(timeout=httpx_timeout)  # THIS IS THE KEY FIX
    )
```

**Symptom:** LLM call hangs for minutes, then fails with `openai.APITimeoutError: Request timed out` — even though vLLM is streaming tokens (just slowly). The `timeout=900` on ChatOpenAI does NOT override httpx's 5s read timeout.

**Diagnostic:** `grep "timeout" agents/*.py` — if you see `timeout=900` but NO `http_client=httpx.Client`, you have this bug.

### 5. Explicit max_tokens in LLM Calls

Local models can generate unbounded output if `max_tokens` is not set, leading to runaway generation that consumes context and times out.

**Rule: Always set `max_tokens` on `llm.invoke()` calls.**

```python
# BAD — no max_tokens, model can generate forever
resp = llm.invoke([SystemMessage(...), HumanMessage(...)])

# GOOD — capped output
resp = llm.invoke([SystemMessage(...), HumanMessage(...)], max_tokens=4096)
```

**Per-stage max_tokens guidance:**
- PM / Reviewer: 2048
- UI/UX spec: 4096
- Technical approach: 4096
- Code generation (per file): 4096
- QA test plan: 4096

### 7. Sequential Execution for Local LLMs

Local LLMs cannot handle concurrent requests well — VRAM is shared, and parallel decoding degrades throughput.

**Rule: Run pipeline stages sequentially, not in parallel.**

```python
# BAD — LangGraph with parallel nodes
from langgraph.graph import StateGraph
# Nodes run concurrently → VRAM contention → timeouts

# GOOD — pure sequential
result = stage_pm(state)
result = stage_uiux(result)
result = stage_architect(result)
result = stage_coder(result)
```

If using LangGraph, force sequential execution by removing concurrent nodes and using explicit sequential chains.

### 5. Context Truncation for Prompt Building

When passing prior stage outputs as context to later stages, truncate to avoid context overflow:

```python
# Keep full context for the current task, truncate for reference
prompt = f"""
--- PRIMARY CONTEXT (full) ---
{requirements_doc}
--- END PRIMARY ---

--- REFERENCE CONTEXT (truncated) ---
{tech_approach[:3000]}
{ui_spec[:2000]}
--- END REFERENCE ---
"""
```

### Cyclic Stage Handler Dispatch

**CRITICAL: `_run_cyclic_stage` MUST dynamically import the configured handler, NOT fall through to `_builtin_stage`.**

The original implementation had `_run_cyclic_stage` always calling `self._builtin_stage()` (a logging stub) regardless of the handler config. This meant `plan` and `implement` stages never actually called their LLM-integrated handlers.

```python
# BAD — always calls stub, ignores handler config
def _run_cyclic_stage(self, stage_name, handler, stage_cfg):
    for i in range(max_iter):
        result = self._builtin_stage(stage_name, stage_cfg, iteration=i)  # ← stub!
    return result

# GOOD — imports actual handler from config
def _run_cyclic_stage(self, stage_name, handler, stage_cfg):
    max_iter = stage_cfg.get("max_iterations", 3)
    try:
        module_name, func_name = handler.rsplit(":", 1)
        module = __import__(module_name, fromlist=[func_name])
        func = getattr(module, func_name)
    except (ImportError, AttributeError) as exc:
        logger.warning(f"Handler '{handler}' unavailable: {exc}")
        func = None  # fallback to builtin

    for i in range(max_iter):
        if func:
            result = func(stage_cfg, self.sm)  # ← real LLM handler
        else:
            result = self._builtin_stage(stage_name, stage_cfg, iteration=i)
        if result.get("passed"):
            break
    return result
```

**Diagnostic**: If `plan` and `implement` stages complete in seconds with no LLM traffic, your `_run_cyclic_stage` is hitting the stub path. Check that:
1. Handler string in YAML matches actual function path (e.g., `orchestrator.agent_delegation:run_planner`)
2. `_run_cyclic_stage` imports and calls that function, not `_builtin_stage`
3. The handler receives `state_machine` so it can access `_llm_client` and `context.initial_inputs`

### Subagent Delegation Pitfalls (delegate_task for Code Gen)

**CRITICAL: When using `delegate_task` for code generation stages, subagents spend all their iterations reading existing files to "understand patterns" instead of actually writing new files.** This happened in production — two subagent attempts consumed all 8 iterations on `read_file` calls and produced zero output.

**Rule: When delegating code generation, DO NOT tell the subagent to "read existing files first." Instead, provide the necessary context directly in the prompt.**

```
# BAD — tells subagent to read files → wastes all iterations
context = "Read existing files first to understand patterns:\n- /path/to/app/config.py\n..."

# GOOD — provides patterns directly in prompt, skips file reads
context = """Working directory: /path/to/mvp_output/
Already created (DO NOT overwrite): app/config.py, app/database.py, app/utils/redis_client.py
Pattern: Config uses snake_case (jwt_secret_key, jwt_access_token_expire_minutes).
Models use DeclarativeBase, Mapped/mapped_column, UUID with uuid_generate_v1a().
Generate these 8 files: ..."""
```

**When to use direct `execute_code` instead of `delegate_task`:**
- **Bulk file creation (10+ files)**: Use `execute_code` with Python `write_file()` calls. This is faster, doesn't consume subagent iterations on reading, and gives you deterministic output.
- **Small batches (≤10 files) with complex reasoning**: `delegate_task` can work IF you provide all context inline and explicitly list files to create.

**Batching guidance for subagents:**
- Max 8-10 files per subagent call
- Each subagent should be a focused slice (e.g., "auth utils + models" not "everything")
- Never ask a single subagent to "generate the rest of the codebase" — it will timeout or hit max_iterations

**max_iterations follow-up pattern:** When a subagent hits `max_iterations` with `exit_reason` and returns partial work, do NOT ask it to "continue" — the session is dead. Instead, dispatch a NEW `delegate_task` telling it exactly what remains: "The prior run completed X files. Still needed: Y, Z, W. Do NOT re-create already-done files."

## Debugging Checklist

When a pipeline stage fails:

1. **Check timeout**: Is the timeout ≥ 300s for local models?
2. **Check model endpoint**: `curl http://localhost:8080/v1/models` — is vLLM responding?
3. **Check VRAM**: `nvidia-smi` — is VRAM available? Competing processes?
4. **Check CLI auth**: Is Claude Code / Codex authenticated?
5. **Check output size**: Is the stage trying to generate too much in one call? → Chunk it.
6. **Check syntax**: Run `python3 -c "import agents.coder"` — any syntax errors?
7. **Check DB seeded**: `curl /api/v1/vehicles/` — does the API return data, or is the DB empty?
8. **Check schema match**: Does the API response include all fields the frontend JS template accesses?
9. **Check browser console**: `browser_console()` — any uncaught JS exceptions from undefined property access?
10. **Check stdout buffering**: If background process appears silent, use `PYTHONUNBUFFERED=1 python3 -u` and redirect to file (`> /tmp/log 2>&1`) — monitor with `tail -f`.

## Debugging Checklist

- **Double commas from regex fixes**: When using regex to fix formatting in Python files, `re.sub(r",\\s*,", ",", text)` can accidentally create `,,` if not careful. Always verify with `python3 -c "import module"`.
- **Claude CLI via subprocess needs PATH**: If Claude Code is in `~/.local/bin`, ensure PATH includes it in the subprocess environment.
- **LLM fallback after CLI failure**: If Claude Code fails, fall back to chunked LLM generation — never fall back to a single massive JSON generation call.
- **File counting after Claude CLI**: Claude Code writes files directly to disk. Count files via filesystem scan, not stdout parsing: `list(Path(mvp_dir).rglob("*"))`.
- **vLLM reasoning models need `max_tokens=32768`**: Reasoning models (Qwen3.6) output a "Thinking Process:" block before the actual response. Low `max_tokens` (4096) cuts off during reasoning — no usable content returned. Set `max_tokens=32768` on `ChatOpenAI()` constructor.
- **Migrating from Ollama to vLLM**: Replace `langchain-ollama` → `langchain-openai` in requirements; `ChatOllama` → `ChatOpenAI`; `base_url=http://localhost:11434` → `http://localhost:8080/v1`; env var `OLLAMA_BASE_URL` → `LLM_BASE_URL`; `num_ctx` → `max_tokens`; add `api_key="not-needed"` (required param, any value works for local).
- **`docker compose` NOT `docker-compose`**: Docker deprecated the standalone `docker-compose` binary (v1.x). Modern Docker uses the `docker compose` plugin (v2.x). Always use `["docker", "compose", "..."]` in subprocess calls, NOT `["docker-compose", "..."]`. Diagnostic: `docker-compose --version` fails but `docker compose version` works.
- **`sorted(Path.rglob("*"))` type error**: `Path.rglob("*")` returns `Path` objects, not tuples. Cannot unpack with `for root, dirs, files in sorted(path.rglob("*"))`. Use `os.walk(path)` or iterate the rglob results directly.
- **YAML validation for generated docker-compose**: AI-generated YAML can have truncated lines or malformed keys. Always validate with `docker compose config` before attempting to deploy. Fix by truncating malformed trailing lines.
- **httpx default 5s read timeout kills local LLM calls**: See section 4 above — this is the #1 cause of pipeline timeout failures with local models.
- **AI-generated seed scripts use `flush()` instead of `commit()`**: Generated code commonly ends with `await session.flush()` which buffers changes but rolls back on context exit. Always verify seed scripts end with `await session.commit()`.
- **`typer.Prompt()` does not exist**: The correct class is `typer.Typer()`. `typer.Prompt()` was a typo that crashes at import. Fix: `app = typer.Typer()`.
- **Docker volume mounts only expose `./app/`**: Scripts at project root are invisible inside containers. Place scripts in `./app/` or use `docker cp` / inline `python -c`.
- **`Path.read_text(error_handler="replace")` fails on Python 3.12**: The kwarg is `errors="replace"`, not `error_handler="replace"`. This bit the DISCOVER node's file scanning — use `read_text(errors="replace")` everywhere for robustness.

## Stage 7: Post-Generation Validation & Seeding

After code generation completes, the MVP needs validation before it's usable:

### 7a. Docker Script Execution

When the app runs in Docker containers, scripts must execute INSIDE the container with proper module resolution:

```bash
# Copy script into container
docker cp ./scripts/seed.py <container-name>:/app/scripts/seed.py

# Run with PYTHONPATH so project modules resolve
docker exec <container-name> sh -c "PYTHONPATH=/app python scripts/seed.py"
```

**Pitfall — ModuleNotFoundError**: Running `python scripts/seed.py` inside a container without `PYTHONPATH=/app` fails because Python adds the script's directory to sys.path, not the project root. Always set PYTHONPATH to the project root.

**Pitfall — /proc/<pid>/environ unreadable**: Cannot read environment variables of root-owned Docker processes from the host. Use `docker exec <container> env` instead.

### 7b. Database Seeding with SQLAlchemy Async

**Pitfall — ORM staleness after TRUNCATE**: After `TRUNCATE TABLE`, ORM session objects are stale — their IDs become None. Creating Vehicle objects, then TRUNCATE, then flushing fails with NOT NULL violations.

**Solution — Use raw SQL after TRUNCATE:**

```python
# Clear data with CASCADE to handle foreign keys atomically
await db.execute(text(
    "TRUNCATE TABLE order_items, orders, configurations, vehicles RESTART IDENTITY CASCADE"
))
await db.commit()

# Insert via raw SQL — NOT ORM objects created before TRUNCATE
from uuid import uuid4
vid = str(uuid4())
await db.execute(text("""
    INSERT INTO vehicles (id, brand, model, price, is_active, created_at)
    VALUES (:id, :brand, :model, :price, true, NOW())
""""), {"id": vid, "brand": "Glory", "model": "Aura", "price": Decimal("45990.00")})
await db.commit()
```

**Pitfall — Foreign key cascade order**: `Table.__table__.delete()` on child tables one-by-one is fragile with circular deps (order_items → configurations → vehicles). `TRUNCATE ... CASCADE` handles it atomically.

### 7c. Frontend-Backend Schema Verification

Always verify API response schemas match frontend template expectations. Missing fields cause silent JS errors (e.g., `.toUpperCase()` on `undefined`).

```bash
# Check what the API actually returns
curl -s http://localhost:8000/api/v1/vehicles/ | python3 -m json.tool | head -20

# Compare with frontend JS template
grep -n 'v\.' app/templates/browse.html  # Check which fields JS accesses
```

**Fix**: Extend the response schema (e.g., `VehicleList`) to include all fields the frontend needs. Check browser console with `browser_console()` for uncaught JS exceptions.

**Example**: `VehicleList` schema was missing `battery_kwh` and `drivetrain` — frontend JS accessed `v.battery_kwh` and `v.drivetrain.toUpperCase()` causing errors. Adding these fields to the Pydantic schema fixed it.

## Integration with Other Skills

- **local-llm-ops**: For model deployment, benchmarking, and performance tuning of the LLM server that the pipeline uses.
- **subagent-driven-development**: For using delegate_task to run pipeline stages as subagents (alternative to in-process pipeline).
- **crewai-custom-tools**: For building custom CrewAI tools that can be integrated into pipeline stages.

## Support Files

- `references/interview-to-pipeline-flow.md` — Full interview → brief → pipeline execution flow, handler mapping, common failure modes
- `references/strategic-pipeline-reference.md` — Full 9-stage pipeline reference implementation with YAML config, session resume, operate phase
- `references/vllm-tool-calling-config.md` — vLLM startup flags for tool calling, Hermes custom provider routing gap
- `references/local-llm-timeout-guide.md` — Timeout recommendations per model size and output type
- `references/docker-script-execution.md` — Docker container script execution patterns and pitfalls
- `references/sqlalchemy-seeding.md` — Database seeding patterns with SQLAlchemy async and TRUNCATE
- `references/speckit-agent-skills-integration.md` — Dual-layer architecture: Spec-Kit (WHAT/WHEN) + Agent-Skills (HOW), 5-phase pipeline, industrial deployment checklist
- `references/loop-engine-workflow.md` — LangGraph loop engine (DISCOVER→DEFINE→PLAN→BUILD→SEED_DATA→VERIFY→SHIP→REFLECT) with vLLM OpenAI-compatible API, quality gates, loop guards, stdout buffering, and docker-compose patterns
- `references/loop-engine-self-optimizing-patterns.md` — Self-optimizing loop patterns: state-based loop counters, dynamic quality gates from artifacts, git rollback on build failure, AST validation before writes, dynamic route discovery for UAT, real `apply_yaml_diff`, pre-built skill registry caching, graceful dependency skipping
- `references/discover-node-pattern.md` — DISCOVER phase implementation: project scanning, route/model/template discovery, git/docker status, for feeding context into DEFINE
- `references/langgraph-workflow-audit.md` — 8-point checklist for auditing LangGraph workflows: dead code paths, stale cache markers, file/Docker path mismatches, loop guard force-forward, metrics population, and LLM output parsing validation

---

# LangGraph Multi-Agent Patterns *(absorbed from `langgraph-multi-agent`)*

Build autonomous multi-agent pipelines where each agent is a node in a `StateGraph`, reading/writing shared state, with conditional routing and rework loops.

## When to Use

- Multiple "roles" collaborating (PM, Developer, Reviewer, QA, etc.)
- Workflows with decision points, rework loops, or approval gates
- Anywhere LangChain LCEL's linear chains are insufficient
- Generating artifacts (code, docs, configs) across multiple stages

## Core Architecture

### State Schema with Reducers (LangGraph 1.x)

All agents share one `TypedDict`. Use explicit reducers to control merge semantics — don't rely on default shallow merge.

```python
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage

def _last_value(a, b):
    return b

def _append_feedback(existing: str, new: str) -> str:
    if not existing:
        return new
    if not new:
        return existing
    return existing + "\n---\n" + new

class PipelineState(TypedDict):
    requirements_doc: Annotated[str, _last_value]
    technical_approach: Annotated[str, _last_value]
    code_files: Annotated[str, _last_value]
    human_requirement_feedback: Annotated[str, _append_feedback]
    human_code_feedback: Annotated[str, _append_feedback]
    req_approved: Annotated[bool, _last_value]
    code_approved: Annotated[bool, _last_value]
    code_rework_count: Annotated[int, _last_value]
    messages: Annotated[list[BaseMessage], add_messages]
```

**Why explicit reducers matter**: Without them, LangGraph defaults to shallow merge which overwrites. `_append_feedback` preserves all human feedback across rework cycles.

### Agent Nodes

Each agent is a function: `state → dict`. Returns only keys it produces.

```python
def agent_pm(state: dict) -> dict:
    doc = llm_reply(PM_PROMPT, f"Product: {state['product_name']}")
    return {"requirements_doc": doc}

def agent_reviewer(state: dict) -> dict:
    review = llm_reply(REVIEW_PROMPT, state["code_files"])
    passed = "APPROVED" in review
    return {"code_review": review, "code_review_passed": passed}
```

### Graph Wiring

```python
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

def build_graph():
    workflow = StateGraph(PipelineState)
    workflow.add_node("PM", agent_pm)
    workflow.add_node("Developer", agent_developer)
    workflow.add_node("Reviewer", agent_reviewer)

    workflow.add_edge(START, "PM")
    workflow.add_edge("PM", "Developer")
    workflow.add_edge("Developer", "Reviewer")

    workflow.add_conditional_edges(
        "Reviewer", route_review,
        {"Developer": "Developer", "QA": "QA", END: END},
    )

    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)
```

### Routing Functions — Command(goto=...) (LangGraph 1.x)

**CRITICAL: use `Command(goto=...)` instead of returning string literals.**

```python
from langgraph.types import Command
from langgraph.graph import END

MAX_REWORK = 2

def route_after_code_gate(state: PipelineState) -> Command:
    if state.get("code_approved"):
        return Command(goto="agent_qa")
    rework_count = state.get("code_rework_count", 0)
    if rework_count < MAX_REWORK:
        return Command(goto="agent_coder", update={"code_rework_count": rework_count + 1})
    return Command(goto="gate_code_approval")

def route_after_qa(state: PipelineState) -> Command:
    if state.get("qa_passed"):
        return Command(goto="agent_devops")
    return Command(goto=END)
```

**What changed from older patterns:**
- `Literal[str]` return type → `Command` return type
- No `{...}` mapping dict in `add_conditional_edges()` — Command carries the target
- `Command(update={...})` replaces mutating `state[...]` inside routers
- `Command(goto=END)` replaces `Command(goto="__end__")` or `"__end__"` string

**Pure routers** — never mutate `state` dict directly. Use `Command(update={...})` instead.

### Fixed-Iteration Refinement Loop (PM↔Reviewer)

```python
MAX_REVIEW_ITERATIONS = 2
def route_after_reviewer(state: dict):
    if state.get("req_review_iteration", 0) < MAX_REVIEW_ITERATIONS:
        return "agent_pm"
    return "gate_req_approval"
```

2 iterations is the sweet spot — enough to improve, not enough to waste tokens.

### Human-in-the-Loop Gates

**Recommended: Sequential execution (reliable, no checkpoint issues)**

Don't use LangGraph `interrupt()` for HIL gates — every pattern hangs or fails. Use sequential execution instead:

```python
state = {"requirements_doc": "", ...}
result = agent_pm(state);   state.update(result)
result = agent_reviewer(state); state.update(result)
approved, feedback = _prompt_gate("requirements", project_dir, auto_approve)
if approved:
    state["req_approved"] = True
else:
    state["reviewer_feedback"] = feedback
    result = agent_pm(state); state.update(result)
result = agent_ui_ux(state); state.update(result)
```

**Why sequential wins for HIL pipelines:**
- No checkpoint/resume complexity — state is just a Python dict
- `state.update(result)` merges agent output trivially
- `input()` gates work natively — no `GraphInterrupt` exceptions
- Auto-approve is a simple `--auto-approve` flag
- Debugging is straightforward — inspect `state` at any point

### ReAct Coding Agent Node (Claude Code / Codex)

For code generation, use a ReAct coding agent that reads files, writes code, runs commands, and iterates autonomously.

```python
import subprocess
from pathlib import Path

async def agent_developer(state: PipelineState, runtime: Runtime[Context]) -> dict:
    output_dir = Path("mvp_output") / state["product_name"]
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "CLAUDE.md").write_text(f"""# Project: {state['product_name']}
## Task: Build the MVP based on requirements and design specs
## Stack: FastAPI, SQLAlchemy 2.0, Jinja2, Tailwind CSS
## Output: Write all code to {output_dir}/
## Requirements: Run pytest to verify before finishing
""")
    result = subprocess.run(
        ["claude", "-p", prompt, "--max-turns", "30",
         "--allowedTools", "Read,Write,Bash,Edit", "--dangerously-skip-permissions"],
        capture_output=True, text=True, timeout=600, cwd=str(output_dir),
    )
    # Generate manifest from actual files on disk
    manifest = generate_manifest(str(output_dir))
    return {"code_manifest": manifest, "dev_agent_output": result.stdout[-2000:]}
```

**Claude Code vs Codex**: Claude Code is better for complex multi-file tasks. Cost: ~$0.50–$2.00 per MVP session.

### LangGraph Runtime API (v0.6.0+)

```python
workflow = StateGraph(PipelineState, context_schema=Context)

async def agent_pm(state: PipelineState, runtime: Runtime[Context]) -> dict:
    llm = runtime.context.get_llm(0.5)
    resp = await llm.ainvoke([
        SystemMessage(content=PM_SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ])
    return {"requirements_doc": resp.content}
```

**⚠️ Common mistakes that make `runtime.context` stay `None`:**
1. Forgetting `context_schema=Context` on StateGraph
2. Using bare `Runtime` instead of `Runtime[Context]`
3. Passing context inside `configurable` dict → must be separate `context=` kwarg
4. Creating `Context()` with empty defaults instead of loading from env
5. Passing `config=None` when using a checkpointer → requires `thread_id` in configurable

## Pattern: YAML-Driven Pipeline Configuration

Use YAML as the exclusive pipeline input format. Single `pipeline-config.yaml` drives the entire pipeline lifecycle — more expressive than JSON for nested configs, supports comments for documentation, and is deterministic for version control.

```yaml
pipeline:
  name: my-app
  objective: "Build a REST API"
  framework: fastapi
  python_version: "3.12"

state_management:
  file: pipeline-status.json
  persist_artifacts: true

gates:
  - type: test_pass
  - type: coverage
    threshold: 80

operations:
  sub_modes:
    - name: monitor
    - name: triage
```

**Why YAML over other formats**: CLI tools can pipe YAML directly; it's the de facto config format for Docker Compose, Kubernetes, CI/CD — users already know it. Avoid NL prompt input for pipeline config — it's ambiguous and non-deterministic.

## Pattern: Post-Deploy Operate Phase

After deployment, add an `operate` phase with 5 sub-modes:

| Mode | Purpose |
|------|---------|
| **monitor** | Health checks, log aggregation, performance metrics |
| **triage** | Bug classification → assign to correct agent (severity → agent routing) |
| **hotfix** | Emergency patch with fast-track quality gate (skip coverage/lint) |
| **upgrade** | Version upgrade with full quality gates |
| **docs** | Documentation updates (API docs, runbooks) from code diffs |

**Implementation pattern**: The operate phase is an independent state machine that can loop back to `implementation` or `quality_gate` for hotfixes. Use `fast_track` flag to bypass non-critical gates.

```python
# Operate phase entry point
def run_operations(config, state_machine):
    modes = config.get("sub_modes", [{"name": "monitor"}])
    for mode_cfg in modes:
        mode = mode_cfg["name"]
        if mode == "hotfix":
            # Fast-track: tests only, skip coverage/lint
            apply_patch(config)
            run_tests_only()
            redeploy()
        elif mode == "triage":
            # Route bug to correct agent
            bug = config.get("bug", {})
            agent = BUG_ROUTING.get(bug.get("type"), "developer")
        # ...
```

**Session resume in operate phase**: The operate log (incidents, hotfixes, deployments) must persist to JSON so a new session can pick up from the latest incident.

## Pattern: Configurable LLM Client (No SDK Dependency)

For pipeline stages that need LLM calls but shouldn't require the OpenAI Python SDK, use `urllib.request` directly. This is lighter, easier to mock in tests, and works with any OpenAI-compatible endpoint.

```python
import json, urllib.request, urllib.error, time

class LLMClient:
    def __init__(self, base_url, model, api_key="", max_tokens=4096,
                 temperature=0.7, timeout=180, max_retries=3, retry_delay=2.0):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        # ... other params

    def chat(self, messages, system="", response_format="text"):
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
        }
        if response_format == "json":
            payload["response_format"] = {"type": "json_object"}

        url = f"{self.base_url}/v1/chat/completions"
        for attempt in range(1 + self.max_retries):
            try:
                req = urllib.request.Request(
                    url, data=json.dumps(payload).encode(),
                    headers={"Content-Type": "application/json",
                             "Authorization": f"Bearer {self.api_key}"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    result = json.loads(resp.read().decode())
                return result["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as e:
                # Handle rate limits, etc.
                pass
            except (urllib.error.URLError, ConnectionError):
                pass
            time.sleep(self.retry_delay * (2 ** attempt))
        return ""  # Graceful degradation
```

**Configuration via YAML** — Add `llm:` section to `pipeline-config.yaml`:
```yaml
llm:
  base_url: "http://pop-os:8080/v1"
  api_key: ""
  model: "qwen3.6:27b"
  max_tokens: 8192
  temperature: 0.7
  timeout: 180
  max_retries: 3
  retry_delay: 2.0
```

**`from_config()` factory** — Read from config dict, env vars (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`), or YAML file path. Falls through: config → env → defaults.

**Convenience methods:**
- `chat_text(prompt, system="")` → `str` (or `""` on error)
- `chat_json(prompt, system="")` → `dict` (or `{}` on error)
- Errors log but return empty — never crash the pipeline stage

**Wiring into agent orchestrator** — Accept optional `llm_client` parameter. When present, use it for LLM calls. When absent, fall back to stub/placeholder.

```python
class AgentOrchestrator:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client  # None → stub mode

    def _generate_spec(self, input_text, ...):
        if self.llm_client:
            result = self.llm_client.chat_text(prompt, system=SPEC_SYSTEM_PROMPT)
        else:
            result = f"Generated spec for: {input_text}"  # stub
```

**Testing with urllib mock** — The `with urlopen() as resp:` pattern requires context manager support on the mock:

```python
from unittest.mock import MagicMock, patch
import json

def _mock_response(body_dict):
    mock = MagicMock()
    mock.read.return_value = json.dumps(body_dict).encode()
    mock.getcode.return_value = 200
    mock.__enter__ = MagicMock(return_value=mock)  # ← CRITICAL for `with`
    mock.__exit__ = MagicMock(return_value=False)
    return mock

with patch("urllib.request.urlopen", return_value=_mock_response({...})):
    result = client.chat_text("prompt")
```

## Pattern: State Persistence for Session Resume

The FSM must support a new agent session resuming from the latest state without re-doing completed work.

**Critical implementation details:**

1. **`record_stage_result()` MUST call `_save()`** — Stage results recorded after `transition_to()` will be lost if only `transition_to()` saves. Call `_save()` inside `record_stage_result()`.

2. **`load()` must restore `completed_stages` from BOTH sources** — from `context.completed_stages` AND from top-level `data["completed_stages"]`. Stage results may be saved separately from context.

3. **`set_initial_inputs()` must store in `context.initial_inputs`** — User inputs (project_name, objective, tech_stack, constraints) MUST be stored in `PipelineContext.initial_inputs` so they survive `save()`/`load()`. NEVER store them as instance attributes on the orchestrator — those are lost on reload.

```python
# In PipelineStateMachine
def set_initial_inputs(self, inputs: dict):
    self.context.initial_inputs = dict(inputs)

# In handler modules — read from context, NOT instance attributes
def run_planner(config, state_machine):
    inputs = state_machine.context.initial_inputs  # ← survives resume
    objective = inputs.get("objective", "")
```

4. **Parent directories must be created before file writes** — `path.parent.mkdir(parents=True, exist_ok=True)` before `path.write_text()`.

**Test fixture pattern for FakeSM** — Use anonymous class with `context` attribute:

```python
class FakeSM:
    pipeline_name = "test"
    context = type('C', (), {'initial_inputs': {'project_root': '/tmp'}})()
```

**Verification test** — Always include a round-trip test:

```python
def test_initial_inputs_roundtrip(self):
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        state_file = f.name
    try:
        sm = PipelineStateMachine(state_file=state_file, pipeline_name="test")
        sm.set_initial_inputs({"project_name": "test", "objective": "Test resume"})
        sm.transition_to("planning")

        sm2 = PipelineStateMachine(state_file=state_file, pipeline_name="test")
        sm2.load()
        assert sm2.context.initial_inputs["project_name"] == "test"
    finally:
        Path(state_file).unlink(missing_ok=True)
```

```python
# In record_stage_result — persist immediately
def record_stage_result(self, stage, status, **kwargs):
    result = StageResult(stage, status, ...)
    self.context.completed_stages[stage] = result
    self._save()  # ← CRITICAL: must persist stage results

# In load — restore from both context and top-level
def load(self):
    data = json.loads(path.read_text())
    ctx_data = data.get("context", {})
    if ctx_data:
        self.context = PipelineContext.from_dict(ctx_data)
    # Also restore from top-level (in case saved separately)
    for stage_name, stage_data in data.get("completed_stages", {}).items():
        self.context.completed_stages[stage_name] = StageResult.from_dict(stage_data)
```

## Pattern: Quality Gate Dispatcher

Use explicit if/elif dispatch for gate types. Do NOT use a dict mapping gate type → method, because string-keyed dicts can accidentally map to the method name string instead of the method reference.

```python
# BAD — maps "custom" to the STRING "custom" (TypeError: 'str' not callable)
_GATE_IMPLS = {"custom": "custom"}  # This is the bug
impl = self._GATE_IMPLS.get(gate_type, self._gate_custom)
return impl(gate_cfg)  # TypeError!

# GOOD — explicit if/elif dispatch
def run_gate(self, gate_cfg):
    gate_type = gate_cfg.get("type", "custom")
    if gate_type == "test_pass":
        return self._gate_test_pass(gate_cfg)
    elif gate_type == "coverage":
        return self._gate_coverage(gate_cfg)
    else:
        return self._gate_custom(gate_cfg)
```

## Pattern: Interview-Driven Input Formulation (agent-skills)

The [agent-skills](https://github.com/addyosmani/agent-skills) pattern structures AI agent workflows as: **personas** (WHO), **skills** (HOW), **commands** (WHEN). For input formulation, use this to replace raw dict/CLI config with guided interviews that produce structured `project-brief.yaml`.

### Architecture

```
agents/interviewer.md       # Persona: Senior requirements interviewer
skills/project-interview/   # Workflow: 5-category interview (identity, scope, tech, NFR, delivery)
commands/interview.md       # Entry point: /interview command
orchestrator/interview.py   # Python engine: interactive CLI → project-brief.yaml
```

### 5-Category Question Structure

```python
CATEGORIES = [
    {"name": "identity", "questions": [
        {"key": "project_name", "required": True, ...},
        {"key": "objective", "required": True, ...},
        {"key": "problem_statement", ...},
    ]},
    {"name": "scope", "questions": [
        {"key": "functional_requirements", "parse": lambda s: [x.strip() for x in s.split(",")]},
        {"key": "out_of_scope", "parse": ...},
        {"key": "user_roles", "parse": ...},
    ]},
    {"name": "tech", "questions": [
        {"key": "framework", "default": "fastapi", ...},
        {"key": "python_version", "default": "3.12", ...},
        {"key": "database", "default": "postgres", ...},
    ]},
    {"name": "nfr", "questions": [
        {"key": "scale_users", ...},
        {"key": "performance", ...},
        {"key": "security", ...},
        {"key": "availability", ...},
    ]},
    {"name": "delivery", "questions": [
        {"key": "timeline", ...},
        {"key": "deliverables", "parse": ...},
    ]},
]
```

### Brief Rendering (answers → YAML)

```python
def render_brief(answers: dict) -> dict:
    return {
        "project": {"name": answers.get("project_name", "unnamed-project")},
        "intent": {"objective": answers.get("objective", ""),
                   "problem_statement": answers.get("problem_statement", ""),
                   "success_criteria": answers.get("deliverables", [])},
        "requirements": {"functional": answers.get("functional_requirements", []),
                         "non_functional": _build_nfrs(answers),
                         "out_of_scope": answers.get("out_of_scope", [])},
        "users": _build_users(answers),
        "constraints": {"technology": {"required": answers.get("required_tech", []),
                                       "prohibited": answers.get("prohibited_tech", [])},
                        "environment": "self-hosted",
                        "timeline": answers.get("timeline", "")},
        "preferences": {"framework": answers.get("framework", "fastapi"),
                        "python_version": answers.get("python_version", "3.12"),
                        "database": answers.get("database", "postgres"),
                        "frontend": answers.get("frontend", "none")},
        "deliverables": answers.get("deliverables", []),
    }
```

### Brief → Pipeline Initial Inputs Conversion

**CRITICAL**: `brief_to_initial_inputs()` expects a specific nested structure. If the YAML is flat, it returns defaults.

```python
def brief_to_initial_inputs(brief: dict) -> dict:
    """Convert project-brief.yaml to PipelineContext.initial_inputs format."""
    constraints = brief.get("constraints", {})
    tech = constraints.get("technology", {})
    return {
        "project_name": brief.get("project", {}).get("name", "unnamed-project"),
        "objective": brief.get("intent", {}).get("objective", ""),
        "framework": brief.get("preferences", {}).get("framework", "fastapi"),
        "python_version": brief.get("preferences", {}).get("python_version", "3.12"),
        "database": brief.get("preferences", {}).get("database", "postgres"),
        "functional_requirements": brief.get("requirements", {}).get("functional", []),
        "out_of_scope": brief.get("requirements", {}).get("out_of_scope", []),
        "required_tech": tech.get("required", []),
        "prohibited_tech": tech.get("prohibited", []),
        "deliverables": brief.get("deliverables", []),
    }
```

**Required YAML structure** (NOT flat keys):

```yaml
project:
  name: my-project
intent:
  objective: "Build X"
  problem_statement: "Problem description"
requirements:
  functional:
    - "Feature 1"
    - "Feature 2"
  non_functional:
    - type: performance
      detail: "P95 < 200ms"
  out_of_scope:
    - "Not building Y"
users:
  - role: admin
    needs: "Manage everything"
constraints:
  technology:
    required:
      - "FastAPI"
    prohibited: []
  timeline: "4 weeks"
preferences:
  framework: fastapi
  python_version: "3.12"
  database: postgres
  frontend: next.js
deliverables:
  - "Working API"
```

**WRONG (flat keys at top level — produces empty defaults):**
```yaml
project_name: my-project        # ← brief_to_initial_inputs() ignores this
objective: Build X              # ← produces empty objective
framework: fastapi              # ← produces default "fastapi" (lucky)
```

**Pitfall**: If you hand-write `project-brief.yaml` (bypassing the interview CLI), use the `render_brief()` output format above. Validate with: `python -c "from orchestrator.interview import brief_to_initial_inputs; import yaml; b=yaml.safe_load(open('project-brief.yaml')); print(brief_to_initial_inputs(b))"` — if `project_name` is "unnamed-project", your YAML structure is wrong.

### Interview State Persistence (Resume)

```python
@dataclass
class InterviewState:
    answers: dict = field(default_factory=dict)
    completed_categories: list = field(default_factory=list)
    skipped_categories: list = field(default_factory=list)

    def to_dict(self) -> dict: ...
    @classmethod
    def from_dict(cls, d: dict) -> 'InterviewState': ...

# Persist to .interview-state.json for cross-session resume
def save_state(state: InterviewState): ...
def load_state() -> InterviewState | None: ...
```

### Wiring Into Pipeline

```python
# In pipeline.py main():
parser.add_argument("--inputs", help="Input file: project-brief.yaml or JSON (from /interview)")
if args.inputs:
    brief = yaml.safe_load(open(args.inputs))  # or json.load()
    initial = brief_to_initial_inputs(brief)
    result = PipelineOrchestrator(args.config).run(initial_inputs=initial)
```

**Usage**: `python -m orchestrator.interview` → answers questions → produces `project-brief.yaml` → `python -m orchestrator.pipeline --inputs project-brief.yaml`

**CLI flags**: `--resume` (load .interview-state.json), `--skip tech,nfr` (skip categories), `--config` (override path)

### Why This Pattern

- **Structured over free-form**: 16 guided questions produce deterministic YAML, unlike raw NL prompts
- **Resume-safe**: `.interview-state.json` survives interruptions
- **Agent-friendly**: The brief format is what LLM agents need as context, not what humans naturally produce
- **Separation of concerns**: Interview (gathering) is separate from pipeline (execution)

**Pitfall**: Do NOT use NL prompt input for pipeline config — it's ambiguous and non-deterministic. The interview produces a YAML file the pipeline deterministically parses.

## Pattern: Requirement-Driven Project Initialization

```python
def extract_project_name(requirement_path: str) -> str:
    stem = Path(requirement_path).stem
    for suffix in ["_requirement", "_requirements", "_prd", "_spec"]:
        if stem.lower().endswith(suffix.lower()):
            return stem[:len(stem) - len(suffix)]
    return stem

project_name = extract_project_name(args.requirement)
initial_state = {
    "project_name": project_name,
    "project_dir": f"projects/{project_name}",
    "raw_requirement": Path(args.requirement).read_text(),
}
```

## Pattern: Multi-Artifact Design Agent

Agents that produce multiple coordinated outputs:
1. Prompt for JSON with all artifacts as keys
2. Persist each file independently — one failure doesn't block others
3. Return partial state — each artifact maps to its own state key
4. Write to subdirectories

```python
def agent_ux_designer(state: dict) -> dict:
    design_dict = _extract_json(llm_reply(UX_PROMPT, user_prompt, temp=0.4))
    try:
        if "ux_design.md" in design_dict:
            write_obsidian_note(product_name, "ux_design.md", design_dict["ux_design.md"])
    except Exception as e:
        print(f"[UX] WARNING: ux_design.md write failed: {e}")
    return {
        "ux_design_spec": design_dict.get("ux_design.md", ""),
        "ux_design_tokens": design_dict.get("design_tokens.json", ""),
        "ux_wireframe": design_dict.get("wireframe_index.html", ""),
    }
```

## Pattern: File-Generating Agent

1. Prompt the LLM to output JSON: `{"file_path": "file_content", ...}`
2. Extract with fallback: try direct parse → strip code fences → bracket matching
3. Write to disk: iterate JSON, `os.makedirs`, `open(path).write(content)`

## Pitfalls

### `interrupt_before` + `interrupt()` — HIL gates via interrupts are unreliable

Don't use `interrupt()`-based HIL gates. Use sequential execution instead.

### Sub-Graph Pattern: `main.py` sequential orchestrator + LangGraph sub-graphs for cyclic loops

**Recommended architecture**: `main.py` drives the pipeline sequentially. LangGraph sub-graphs handle ONLY cyclic sub-processes (code↔test, PM↔reviewer). This avoids checkpoint/resume complexity while keeping loop logic clean.

```python
# graph.py — export pre-compiled sub-graphs
def _build_coder_loop():
    graph = StateGraph(PipelineState)
    graph.add_node("coder_generate", agent_coder)
    graph.add_node("coder_test", _run_pytest)
    graph.add_conditional_edges("coder_test", _coder_test_router,
        {"coder_generate": "coder_generate", "human_gate": "human_gate"})
    graph.add_edge("human_gate", END)
    return graph.compile()  # ← MUST return the compiled graph, NOT the StateGraph


# main.py — sequential orchestrator
state = review_loop_graph.invoke(state)      # PM↔reviewer loop runs here
approved, fb = _prompt_gate("requirements", ...)  # Human gate AFTER graph returns
state = coder_loop_graph.invoke(state)       # Code↔test loop runs here
approved, fb = _prompt_gate("code", ...)     # Human gate AFTER graph returns
```

**Pitfalls (discovered in production):**

- **`compile()` return value discarded**: Calling `graph.compile()` without capturing the return, then `return graph`, gives you an **uncompiled StateGraph** that fails on `.invoke()`. Always `return graph.compile()`.
- **`interrupt_before=["node"]` with `.invoke()` HANGS**: The interrupt raises `GraphInterrupt` and waits for `.invoke(None)` resume. Since `main.py` handles HIL gates externally, sub-graphs must use `graph.compile()` WITHOUT `interrupt_before`. Use a `human_gate` no-op node that just routes to `END`.
- **`startswith("APPROVED")` routing fails**: LLM reviewers prepend disclaimers ("Here is my review: ..."). Use `"APPROVED" in feedback.upper()` for approval detection in routers.
- **File handle leak**: `json.dump(state, open(file, "w"))` leaks the file handle. Use `with open(file, "w") as f: json.dump(state, f, default=str)`.

### `__init__.py` eager imports cause circular dependency

Strip `__init__.py` to a lightweight marker. Import agents lazily.

### vLLM model names: use the API-returned ID

Query `/v1/models` first, then use the `"id"` field as `LLM_MODEL`.

### Always guard rework loops

Without `MAX_REWORK_COUNT`, a failing review → developer loop runs forever. Set a hard cap (2–3).

### `init_project` Variable Scoping After Refactor

After refactoring `init_project()` to resolve `project_name` from `initial_inputs`, all downstream references must use the resolved variable, not a stale alias.

```python
# BAD — after refactor, 'name' is undefined
project_name = initial_inputs.get("project_name", "my-project")
logger.info(f"[{name}] Scaffold initialized")  # NameError!

# GOOD — use the resolved variable everywhere
logger.info(f"[{project_name}] Scaffold initialized")
```

### LLM 404 Graceful Fallback

When the configured model doesn't exist on the endpoint, the pipeline must degrade gracefully rather than crash.

```python
# In agent_delegation handlers — wrap LLM calls with fallback
if self.llm_client:
    result = self.llm_client.chat(prompt, system=prompt_text)
else:
    result = ""  # or template-based fallback

# If LLM returns 404 (model not found), continue with template generation
# Don't fail the entire pipeline — write what you can
```

### JSON extraction is fragile

Implement 3-stage fallback: direct parse → strip fences → bracket matching.

### Token limits on inputs

When passing large artifacts to review agents, truncate: `state["code_files"][:4000]`.

### `messages` field must use `add_messages` reducer

```python
class PipelineState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
```

### Test mode: auto-approve checkpoints with `mode` flag

```python
def human_checkpoint(state: PipelineState) -> dict:
    if state.get("mode") == "test":
        return {"tech_approach_approved": True}
```

### State merge is shallow

Returning a nested dict replaces, not deep-merges. Keep state flat.

### `stream()` returns deltas — accumulate for final state summary

```python
accumulated = dict(initial_state)
for event in graph.stream(initial_state, config):
    for node, output in event.items():
        if isinstance(output, dict):
            accumulated.update(output)
```

### Dry-Run / Missing-Dependency Pitfalls

When testing pipelines without all dependencies installed (e.g. local Python lacks `langchain-ollama` or `chromadb`):

- **`get_llm()` returns `None`** — ALL callers must check `if llm is None` before calling `.invoke()`. Never assume `llm` is truthy. Use `if llm and llm.invoke(...)` pattern.
- **`MemorySaver()` checkpointer requires `thread_id`** — `graph.invoke(state)` without `config["configurable"]["thread_id"]` raises `KeyError: 'thread_id'`. Either pass `{"config": {"configurable": {"thread_id": "test"}}}` or build without checkpointer: `build_graph(checkpointer=None)`.
- **`END` is a LangGraph constant, not a string** — Must import from `langgraph.graph import END`. Returning string `"END"` or `"__end__"` fails silently. Conditional edges must `return Command(goto=END)` or wire with `workflow.add_edge(node, END)`.
- **Infinite loop on quality gate failure** — If `spec_confidence < 0.9` in DEFINE, `route_phase` loops back to DEFINE forever. Always add loop counters: track per-cycle per-phase retry count in `state["artifacts"]["loop_counts"]` (NOT module-level globals), force forward after 2 retries. See `references/loop-engine-self-optimizing-patterns.md` for the complete self-optimizing pattern set.

### Testing Pitfalls

- **3-Tier Strategy**: Unit tests (per agent with mocked LLM), Graph wiring tests, E2E tests with mocked LLM.
- **Don't patch `Path.resolve()` globally** — breaks `.parent` navigation.
- **Verify state artifacts, not file I/O** — check that each node produces expected state keys.
- **`invoke()` + `stream()` double-runs** — use `stream()` with manual accumulation.
- **Mock `ainvoke` with `AsyncMock`** for async agents.
- **`context=` is a separate kwarg** in LangGraph 1.x, NOT inside `configurable`.
- **`rework_count` double-counted** — only ONE node should increment the counter.

### Post-Generation Quality Gate

Check: `__init__.py` in every package, `main.py` has router mounting, `requirements.txt` has version pins, imports succeed.

### Always verify graph edges match the documented pipeline

```python
graph = build_graph()
print(graph.get_graph().draw_ascii())
```

### rglob() returns Paths, not tuples

```python
# WRONG
for root, dirs, files in sorted(PROJECT_DIR.rglob("*")):
# RIGHT
for root, dirs, files in os.walk(PROJECT_DIR):
```

## References

- `references/12-step-full-lifecycle.md` — Full 12-step pipeline: requirements→UI→architecture→code→test→deploy with 4 human gates
- `references/react-agent-node.md` — Complete ReAct coding agent implementation
- `references/testing-patterns.md` — 3-tier testing strategy, stream() accumulation, mock patterns
- `references/complete-pipeline.md` — Original 6-agent pipeline architecture
- `references/post-generation-quality.md` — Post-generation validation checklist
- `references/integration-audit-checklist.md` — Verifying real vs. fake OSS tool integration (from agent-pipeline-integration-audit)

## Integration Audit

**CRITICAL: Always verify actual integration, not conceptual similarity.** Many custom implementations build homegrown equivalents of standard tools that share naming but not substance.

### What to Verify

For each OSS tool the project claims to use (SpecKit, Agent-Skills, OpenSpec):

| Check | Pass | Fail |
|-------|------|------|
| Real API/CLI calls to the tool | Calls actual CLI or library | Calls homegrown function with same name |
| Follows the tool's file structure | Uses standard directory layout | Custom layout that happens to look similar |
| Uses the tool's data formats | RFC 2119 keywords, delta specs, phase artifacts | Custom JSON/schema that just has a "specs" key |
| Leverages the tool's workflow | Runs `/speckit.*`, `/opsx:*`, or skill commands | Runs custom phases with similar names |

### Three Common Anti-Patterns

1. **Fake converter** — A script named `openspec_converter.py` that reads custom JSON and produces markdown. Not a real OpenSpec integration.
2. **Skill shell** — A `skills/` directory with 4-5 files containing basic markdown descriptions, vs. 24+ production-grade skills with detailed workflows and verification gates.
3. **Phase mimic** — A custom "7-phase pipeline" that looks like SpecKit but doesn't use SpecKit's CLI, templates, extensions, or integration layer.

### Integration Strategy

- **Thin scaffolding layer** — The orchestrator's only job is initialization, tool setup, and handoff
- **Real tool execution** — Call `openspec init`, `specify init`, copy Agent-Skills `skills/`
- **AGENTS.md as integration point** — Wire slash commands from all tools into one manifest
- **Credentials safe** — All config uses placeholders, never baked-in secrets
