# LangGraph Anti-Patterns

Discovered during audit of solo-entrepreneur project (May 2026). These patterns
cause subtle bugs that pass casual review but break at runtime.

## 1. State Mutation in Routing Functions

**Bad:** Routing function modifies state to track counters.

```python
# BUG: routing functions must be pure
def route_from_code_review(state: dict) -> str:
    if state.get("code_review_passed"):
        return "QA"
    state["rework_count"] = state.get("rework_count", 0) + 1  # ← mutation!
    if state["rework_count"] > MAX_REWORK_COUNT:
        return END
    return "Developer"
```

**Fix:** Increment counters in the node that produces the condition, return
the count in the route dict.

```python
# In CodeReview node
return {"code_review": review, "code_review_passed": passed,
        "rework_count": state.get("rework_count", 0) + 1}

# Pure router
def route_from_code_review(state: dict) -> str:
    if state.get("code_review_passed"):
        return "QA"
    if state.get("rework_count", 0) > MAX_REWORK_COUNT:
        return END
    return "Developer"
```

## 2. Conditional Edges with Linear Wiring

**Bad:** Using `add_edge()` when spec calls for conditional routing.

```python
# BUG: unconditional edge — rejects are ignored
workflow.add_edge("Checkpoint", "UX")  # always goes to UX
```

**Fix:** Use `add_conditional_edges()` with a routing function.

```python
workflow.add_edge("TechLead", "HumanCheckpoint")
workflow.add_conditional_edges(
    "HumanCheckpoint",
    lambda s: "TechLead" if not s.get("tech_approach_approved") else "UXDesigner",
    {"TechLead": "TechLead", "UXDesigner": "UXDesigner"},
)
```

## 3. Auto-Approve Human Checkpoints

**Bad:** Checkpoint node prints a message but always returns approved.

```python
# BUG: no real human gate
def human_checkpoint(state):
    print("Review technical approach...")
    return {"tech_approach_approved": True}  # always passes
```

**Fix:** Use `input()` for interactive approval with auto-approve fallback
for non-interactive environments.

```python
def human_checkpoint(state):
    decision = input("Approve? (Enter=yes, reject=no): ").strip().lower()
    if decision == "reject":
        feedback = input("Feedback: ")
        return {"tech_approach_approved": False, "tech_approach_feedback": feedback}
    return {"tech_approach_approved": True}
```

## 4. Node Naming Inconsistency

**Bad:** Node registered under one name, referenced under another, or
doesn't match spec naming.

```python
workflow.add_node("UX", agent_ux_designer)  # spec says "UXDesigner"
workflow.add_edge("Checkpoint", "UX")         # spec says "HumanCheckpoint"
```

**Consequence:** Works at runtime but breaks traceability between spec
and code. Makes audits harder. Future devs don't know which name is canonical.

**Fix:** Always match spec naming exactly. Use full descriptive names:
`UXDesigner`, `HumanCheckpoint`, `CodeReview`.

## 5. Missing Rework Feedback Loop

**Bad:** Rework node ignores feedback from the rejecting node.

```python
# BUG: UXDesigner doesn't read feedback
def agent_ux_designer(state):
    requirements = read_obsidian_note(...)
    # missing: feedback = state.get("ux_design_feedback", "")
    # missing: existing = read_obsidian_note(..., "ux_design.md")
```

**Fix:** Rework nodes must read both the feedback AND their own prior output.

## 6. Single LLM for All Nodes

**Bad:** Every node uses the same LLM. Spec assigns different models per node.

```python
# BUG: all nodes use get_llm() which points to one model
def agent_developer(state):
    raw = llm_reply(prompt, user_content, temp=0.5)  # should be get_dev_llm()
```

**Fix:** Per-node LLM selection. Developer node should use `get_dev_llm()`
pointing to DeepSeek V4 commercial API. Creative nodes use self-hosted model.

## 7. Eager Imports in `__init__.py`

**Bad:** `__init__.py` imports all agent modules at load time, creating circular
dependency chains when other modules in the same package try to import from each other.

```python
# agents/__init__.py — BUG
from agents.pm import agent_pm           # triggers circular import
from agents.graph import build_graph     # when graph imports pm, pm re-imports graph
```

**Symptom:** `ModuleNotFoundError: No module named 'agents.graph'` — the module
actually exists but the import chain crashed before it could be registered.

**Fix:** Strip `__init__.py` to a lightweight marker. Import agents lazily inside
the modules that need them.

```python
# agents/__init__.py — FIXED
"""Agent nodes package."""
```

## 8. Model Name Mismatch Between vLLM Internal and API

**Bad:** Using vLLM's internal model path (`/model`) as the API model name.

```python
# config.py — BUG
LLM_MODEL = "/model"  # internal vLLM path, not the API-registered name
```

**Symptom:** `openai.NotFoundError: Error code: 404 - The model '/model' does not exist.`

**Fix:** Query the vLLM API to discover the registered model name, then use that.

```bash
curl -s http://<vllm-host>:8080/v1/models | python3 -m json.tool
```

The `"id"` field is the name to use in `LLM_MODEL`. In this case: `Qwen3.6-27B-AWQ-INT4`.
