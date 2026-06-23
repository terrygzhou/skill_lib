# Loop Engine: Self-Optimizing Patterns

Concrete implementation patterns for building a self-correcting, project-agnostic LangGraph loop engine. Derived from full refactor of `/home/terry/workspace/projects/loop_engineering` (2026-06-20).

## 1. State-Based Loop Counters (Not Global)

**Problem**: `_loop_counter = {}` at module level causes cross-cycle state bleed in the same Python process. Cycle 2's retry count is contaminated by cycle 1's.

**Fix**: Store loop counts in `state["artifacts"]["loop_counts"]`.

```python
def _get_loop_count(state, phase):
    counts = state.get("artifacts", {}).get("loop_counts", {})
    return counts.get(phase, 0)

def _inc_loop_count(state, phase):
    counts = state.setdefault("artifacts", {}).setdefault("loop_counts", {})
    counts[phase] = counts.get(phase, 0) + 1
```

In routing: cap at 2 retries per phase, then force-forward to next phase to prevent livelock.

```python
def route_phase(state):
    phase = state["phase"]
    if _get_loop_count(state, phase) >= 2:
        # Force forward — reset counter
        state["artifacts"]["loop_counts"][phase] = 0
        return _forward_paths[phase]  # e.g. "DEFINE" -> "PLAN"
    # ... quality gate logic ...
```

**Key principle**: Any per-cycle mutable state belongs in `state["artifacts"]`, never as module-level globals.

## 2. Dynamic Quality Gates (Not Hardcoded)

**Problem**: Hardcoded `spec_confidence=0.9` and `arch_uncertainty=0.3` bypass the quality gate entirely — the loop never reworkss because the values are always "good enough."

**Fix**: Derive scores from actual artifact content.

```python
def _estimate_spec_confidence(artifacts):
    score = 0.0
    spec = artifacts.get("spec_refined", "")
    api = artifacts.get("api_contract", "")
    interview = artifacts.get("interview_notes", "")

    if len(spec) > 100: score += 0.3
    if len(api) > 50: score += 0.2
    if len(interview) > 50: score += 0.15
    spec_lower = spec.lower()
    if any(kw in spec_lower for kw in ["given","when","then","acceptance"]): score += 0.15
    if any(kw in spec_lower for kw in ["edge case","error"]): score += 0.1
    if any(kw in spec_lower for kw in ["error handling","rollback"]): score += 0.1
    return min(score, 1.0)
```

```python
def _estimate_arch_uncertainty(artifacts):
    score = 0.6  # Start uncertain
    plan = artifacts.get("plan", "")
    tasks = artifacts.get("tasks", "")
    analysis = artifacts.get("analysis", "")

    if len(plan) > 200: score -= 0.15
    task_count = tasks.count("- [") + tasks.count("1.")
    if task_count >= 5: score -= 0.15
    elif task_count >= 1: score -= 0.1
    if len(analysis) > 50: score -= 0.1
    analysis_lower = analysis.lower()
    if any(kw in analysis_lower for kw in ["unclear","unknown","high risk"]): score += 0.15
    if any(kw in analysis_lower for kw in ["low risk","solid"]): score -= 0.05
    return max(0.0, min(1.0, score))
```

**Principle**: Quality metrics must derive from what was actually produced. Hardcoded values make the loop a no-op.

## 3. Pre-Built Skill Registry (Not Per-Node)

**Problem**: Each node calls `build_skill_registry()` which scans the filesystem. Wastes seconds per phase and causes race conditions if skills are modified during execution.

**Fix**: Build once at graph init, inject into state.

```python
# main.py
skill_registry = build_skill_registry(os.getenv("SKILLS_DIR", "~/.hermes/skills"))
state = WorkflowState(
    # ...
    artifacts={"skill_registry": skill_registry, "loop_counts": {}},
)

# Each node reads from state, with fallback
def node_func(state):
    skills = state.get("artifacts", {}).get("skill_registry")
    if skills is None:
        skills = build_skill_registry(os.getenv("SKILLS_DIR", "~/.hermes/skills"))
        state.setdefault("artifacts", {})["skill_registry"] = skills
```

## 4. Git Rollback Safety on Build Failure

**Problem**: Build phase writes files to disk. If validation fails (Docker build, tests), the partially-written files corrupt the project state for the retry.

**Fix**: Stash before writes, pop on failure, drop on success.

```python
def build_node(state):
    project_path = state["project_path"]
    stash_created = False

    # Pre-write: stash
    if is_git_repo(project_path):
        rc, out = run("git status --porcelain", workdir=project_path)
        if out.strip():  # Has changes
            run("git stash push -m 'loop-engine: build rollback'", workdir=project_path)
            stash_created = True

    # ... generate code, write files, build, test ...

    if errors:
        run("docker compose down api", workdir=docker_proj)
        if stash_created:
            run("git stash pop", workdir=project_path)  # Restore pre-build state
    else:
        if stash_created:
            run("git stash drop", workdir=project_path)  # Keep new changes
```

## 5. AST Validation Before Writing Generated Code

**Problem**: LLM output may not be valid Python. Writing raw output to `seed.py` or other `.py` files causes import/runtime failures.

**Fix**: Validate with `ast.parse()` before writing.

```python
# Strip markdown fences
clean = seed_script.strip()
if clean.startswith("```"):
    lines = clean.split("\n")
    lines = lines[1:] if lines[0].startswith("```") else lines
    if lines and lines[-1].strip() == "```": lines = lines[:-1]
    clean = "\n".join(lines)

try:
    ast.parse(clean)
except SyntaxError as e:
    state["error"] = f"AST validation failed: {e}"
    state["next_phase"] = "BUILD"  # Loop back
    return state
```

## 6. Dynamic Route Discovery for UAT (Not Hardcoded Endpoints)

**Problem**: `curl http://localhost:8010/api/v1/vehicles/` hardcoded in UAT only works for one specific project.

**Fix**: Derive endpoints from DISCOVER's `project_context` JSON and spec keywords.

```python
project_ctx = json.loads(state["artifacts"]["project_context"])
api_endpoints = [f"{r['method']} {r['path']}" for r in project_ctx.get("routes", [])]
page_routes = [f"/{t['name'].replace('.html','-')}" for t in project_ctx.get("templates", [])]

# Extract edge cases from spec
spec_lower = state["artifacts"]["spec_refined"].lower()
edge_cases = []
if "empty" in spec_lower: edge_cases.append("Empty result sets")
if "404" in spec_lower: edge_cases.append("Invalid IDs return 404")
if "auth" in spec_lower: edge_cases.append("Unauthenticated access")
```

Inject these into the UAT skill prompt. Zero hardcoded project references.

## 7. Real `apply_yaml_diff` (Not a Stub)

**Problem**: The REFLECT phase generates config change proposals but `apply_yaml_diff` was `pass` — changes never got applied.

**Fix**: Parse change descriptions with regex for operations.

```python
def apply_yaml_diff(config_path, diffs):
    config = yaml.safe_load(open(config_path))
    for change in diffs.get("changes", []):
        skill_name = change.get("skill", "")
        target = _find_config_target(config, skill_name)
        if not target or not isinstance(target, dict): continue
        desc = change.get("change", "").lower()

        # threshold X from A to B
        m = re.search(r'threshold\s+(\w+)\s+(from|to)\s+([\d.]+)', desc)
        if m and m.group(1) in target:
            target[m.group(1)] = _parse_numeric(m.group(3))
            continue

        # add X = Y
        m = re.search(r'(?:add|new)\s+(\w+)\s*[=:]\s+([\d.\w]+)', desc)
        if m:
            target[m.group(1)] = _parse_numeric(m.group(2)) or m.group(2)
            continue

        # remove X
        m = re.search(r'(?:remove|delete)\s+(\w+)', desc)
        if m and m.group(1) in target:
            del target[m.group(1)]
            continue

        # set/change X to Y
        m = re.search(r'(?:set|change|update)\s+(\w+)\s+to\s+([\d.\w]+)', desc)
        if m and m.group(1) in target:
            target[m.group(1)] = _parse_numeric(m.group(2)) or m.group(2)
            continue

    yaml.dump(config, open(config_path, 'w'), sort_keys=False)
```

## 8. Graceful Dependency Skipping (Bandit, etc.)

**Problem**: `docker compose exec api python -m bandit` crashes the build when bandit isn't installed.

**Fix**: Run and check stderr for "No module named".

```python
rc, out, err = run_command(
    "docker compose exec api python -m bandit -r app/ -ll -ii 2>/dev/null",
    timeout=60, workdir=docker_proj
)
if "No module named bandit" in err or "No module named 'bandit'" in err:
    print("  Bandit not installed — skipping")
elif rc == 0:
    high = len(re.findall(r'HIGH', out))
    if high > 0: total_sec_findings += high
```

## Execution Safety Checklist

Every phase must satisfy these constraints:

| Constraint | Implementation |
|------------|---------------|
| No infinite loops | Hard cap at 2 retries per phase → force-forward |
| No global mutable state | All counters in `state["artifacts"]` |
| No project-specific logic | Routes, endpoints, edge cases from DISCOVER/spec |
| No corrupt code on disk | `ast.parse()` validation before write |
| No orphaned partial writes | Git stash/pop on build failure |
| No dependency crashes | Graceful skip with stderr check |
| No hardcoded quality metrics | Derive from artifact content analysis |
| No per-node disk scans | Pre-built skill registry in state |

## Self-Optimization Loop Closure

The complete self-improvement cycle:

```
DISCOVER → DEFINE → PLAN → BUILD → SEED_DATA → VERIFY → SHIP → REFLECT → END
                                    ↑                                                        |
                                    └── loop-back on failure (max 2 retries) ────────────────┘

REFLECT generates config diffs → human approval → applies to guardrails.yaml →
next cycle uses updated thresholds → self-calibrating quality gates
```

**Key insight**: Self-optimization requires THREE working components simultaneously:
1. **Real quality metrics** (dynamic, from artifacts) — without these, gates never trigger
2. **Real loop-back execution** (with safety: stash, AST, hard caps) — without this, gates are cosmetic
3. **Real diff application** (parsing, validation, human gate) — without this, reflection is a no-op

If any one is stub/hardcoded, the loop doesn't self-optimize — it just runs once and stops.
