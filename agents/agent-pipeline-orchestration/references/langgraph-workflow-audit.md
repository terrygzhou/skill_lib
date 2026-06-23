# LangGraph Workflow Graph Audit

Systematic review of a LangGraph workflow's nodes, edges, state handoff, and loop guards. Use before deploying or iterating on any multi-phase agent pipeline.

## Audit Checklist

### 1. Edge Routing — No Dead Code Paths

**Check:** Does `route_phase()` short-circuit before phase-specific gates can fire?

```python
# DEAD CODE — error check MUST come AFTER phase-specific gates
def route_phase(state):
    if state.get("error"):       # ← Kills retry before BUILD self-loop can run
        return END
    # ... phase-specific gates below never see error state
```

**Fix:** Remove blanket error check; let `_loop_counter` exhaustion handle terminal failure. Or place it AFTER all phase-specific gates with `loop_count >= max_retries` guard.

### 2. Loop Guard Force-Forward — No Stale `next_phase`

**Check:** Does the force-forward path use `state.get("next_phase")`?

```python
# BUG — node that just failed set next_phase to ITSELF
_loop_counter[loop_key] = 0
return state.get("next_phase", "PLAN")  # ← "BUILD" on BUILD failure → spins
```

**Fix:** Hardcode forward paths per phase.

```python
_forward_paths = {
    "DEFINE": "PLAN",
    "PLAN": "BUILD",
    "BUILD": "SEED_DATA",
    "SEED_DATA": "VERIFY",
    "VERIFY": "SHIP",
}
return _forward_paths.get(phase, END)
```

### 3. State Markers — No Stale Cache on Retry

**Check:** Does a success marker (`.build_status`, `.deploy_ok`) survive into retry paths?

**Pattern:** Clear the marker on retry entry, skip only on first-run:

```python
build_status_file = os.path.join(docker_proj, '.build_status')

if is_retry and os.path.exists(build_status_file):
    os.remove(build_status_file)  # Clear stale cache

if not is_retry:
    # Only skip on first-run
    if os.path.exists(build_status_file):
        prev = json.loads(Path(build_status_file).read_text())
        if prev.get("status") == "pass":
            return state  # Skip regeneration
```

### 4. File Write Path — Match Docker Mount

**Check:** Does the node write files to `project_path` while Docker Compose mounts `project_path/mvp_output`?

**Fix:** Use `find_docker_project()` to resolve the actual Docker project root, write there:

```python
docker_proj = find_docker_project(project_path)
write_files_to_project(all_files, docker_proj)  # Not project_path
```

### 5. Container Lifecycle — Stop Before Retry Rebuild

**Check:** Does retry start a new container without stopping the old one?

**Fix:** `docker compose down` before retry rebuild to avoid port conflicts:

```python
if is_retry:
    run_command("docker compose down api", timeout=30, workdir=docker_proj)
```

### 6. Node-to-Node Contract — Consistent Docker Commands

**Check:** Do SEED_DATA and BUILD use the same Docker invocation pattern?

**Common mismatch:**
```python
# BUILD — uses docker compose exec api
run_command("docker compose exec api python -m app.seed")

# SEED_DATA — derives container name manually (WRONG)
container_name = os.path.basename(project_path).replace("_", "-") + "-api-1"
```

**Fix:** Share `find_docker_project()` and use `docker compose exec api` everywhere.

### 7. Metrics Population — Upstream Must Feed Downstream Gates

**Check:** Does a node that produces metrics actually set the fields that downstream gates check?

**Common gap:** VERIFY sets `uat_pass_rate` but not `latency_ms` or `test_flakiness_rate`. Downstream steps (performance-optimization, systematic-debugging) check those fields — they never trigger because defaults are 0.

**Fix:** Parse all metrics in the producing node and set them in `state["metrics"]`:

```python
state["metrics"] = state["metrics"].model_copy(update={
    "uat_pass_rate": uat_pass,
    "latency_ms": latency_ms,
    "test_flakiness_rate": flakiness,
})
```

### 8. LLM Output Parsing — Validate and Report

**Check:** Does `parse_llm_output()` report when structured markers are missing?

**Fix:** Return `parse_info` dict alongside parsed output:

```python
def parse_llm_output(text):
    # ... parsing logic ...
    parse_info = {
        "markers_found": len(files) + len(commands),
        "bare_blocks": bare_blocks,
        "total_code_blocks": total_code_blocks,
        "unstructured": bare_blocks > markers_found,
    }
    return files, commands, parse_info
```

Call site should warn and include diagnostics:

```python
if parse_info["unstructured"]:
    print(f"  WARNING: {parse_info['bare_blocks']} unstructured blocks")

if not all_files:
    state["error"] = f"No files generated (markers={parse_info['markers_found']}, bare={parse_info['bare_blocks']})"
```

### 9. SEED_DATA — Generation Before Execution Ordering

**Check:** Does SEED_DATA resolve `docker_proj` BEFORE writing files, and write to `docker_proj` not `project_path`?

**Bug pattern:** `find_docker_project()` called after writing `seed.py` to `project_path/app/seed.py`, but `docker compose` mounts `project_path/mvp_output/app/`. The file is invisible to the container.

**Fix:** Resolve `docker_proj` first, write there, enforce strict generation→persist→execute ordering:

```python
def seed_data_node(state: dict) -> dict:
    # Step 0: Resolve BEFORE any file writes
    docker_proj = find_docker_project(project_path)

    # Step 1: GENERATION — LLM produces seed script text
    seed_script = invoke_skill(seed_skill["content"], task, context, llm=None)
    state["artifacts"]["seed_script"] = seed_script

    # Step 2: PERSIST — write to docker_proj (NOT project_path)
    seed_path = os.path.join(docker_proj, "app", "seed.py")
    os.makedirs(os.path.dirname(seed_path), exist_ok=True)
    with open(seed_path, "w") as f:
        f.write(seed_script)

    # Step 3: EXECUTE — only after generation + persist
    subprocess.run(
        ["docker", "compose", "exec", "-T", "api", "python", "-m", "app.seed"],
        capture_output=True, text=True, timeout=60, cwd=docker_proj,
    )
```

**CRITICAL:** Never attempt to load or execute a seed script before it has been generated by the LLM and persisted to the Docker-visible path. The three phases are strict dependencies — execution cannot precede generation.

### 10. SEED_DATA — Error State Propagation for Retry Detection

**Check:** Does SEED_DATA failure set `state["error"]` so that a SEED_DATA→BUILD loop triggers BUILD's retry path?

**Bug pattern:** SEED_DATA sets `state["artifacts"]["seed_errors"]` and `state["next_phase"] = "BUILD"` but does NOT set `state["error"]`. BUILD's `is_retry` check (`bool(state.get("error"))`) returns False. BUILD thinks it's a fresh run — skips stale marker cleanup, skips container stop, and may serve cached output.

**Fix:** All SEED_DATA failure paths must set `state["error"]`:

```python
if result.returncode != 0:
    state["error"] = f"Seed script failed: {seed_output[:300]}"
    state["artifacts"]["seed_errors"] = seed_output
    state["next_phase"] = "BUILD"

except subprocess.TimeoutExpired:
    state["error"] = "Seed script timed out after 60s"
    state["artifacts"]["seed_errors"] = "Seed script timed out"
    state["next_phase"] = "BUILD"

except Exception as e:
    state["error"] = f"Seed execution failed: {e}"
    state["artifacts"]["seed_errors"] = str(e)
    state["next_phase"] = "BUILD"
```

On success, explicitly clear: `state["error"] = None`.

### 11. SHIP — Skip Redundant Docker Rebuild

**Check:** Does SHIP skip Docker rebuild when BUILD already compiled and deployed?

**Bug pattern:** BUILD runs `docker compose build --no-cache api` + `up -d api`. SHIP runs `docker-compose-deployment` skill which does another full `docker compose up -d --build`. Wastes 2-3 minutes.

**Fix:** Check `build_status` and skip rebuild, falling back to a health check:

```python
build_status = state.get("artifacts", {}).get("build_status", "")
if build_status == "pass":
    print("  → BUILD already compiled and deployed. Skipping Docker rebuild.")
    result = subprocess.run(
        ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "http://localhost:8010/"],
        capture_output=True, text=True, timeout=15,
    )
    state["artifacts"]["deploy_logs"] = f"SKIP_REBUILD: health={result.stdout.strip()}"
else:
    # BUILD did not deploy — do full docker compose build + up
    result = invoke_skill(deploy_skill["content"], task, ...)
```

## Quick Audit Script

Run this to verify graph wiring matches your mental model:

```python
from graph.main import build_graph

g = build_graph()
print(g.get_graph().draw_ascii())
```

Check that:
- All nodes are present and wired
- Conditional edges go to `route_phase`, not hardcoded strings
- No missing edges (node exists but never reached)
