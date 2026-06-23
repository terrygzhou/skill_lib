# Bridge HIL Deadlock — Dry-Run / Headless Mode

## Problem

`workflow_bridge.run_real()` deadlocked at the DEFINE phase when no WebSocket clients were connected. The bridge called `_wait_for_user_input()` which waited forever on an empty set of WS clients.

## Root Causes (2)

### 1. Bridge bypassed executor HIL handling

**Before (broken):**
```python
async for chunk in runner.graph.astream(state, stream_mode="values"):
    # Bridge's own HIL checks — but executor never auto-approves
    if chunk.get("human_approval_required") and phase in self.HIL_PHASES:
        await self._wait_for_user_input(phase)  # blocks forever
```

`runner.graph.astream()` streams raw graph state. The executor's `_astream_with_hil()` method (which auto-injects `user_input` and clears `human_approval_required` when `auto_approve=True`) was never called.

**After (fixed):**
```python
effective_auto_approve = auto_approve or (self._auto_approve or not self.websocket_clients)

def on_hil_bridge(phase, chunk):
    if effective_auto_approve:
        return {"approved": True}
    return None  # outer loop handles via _wait_for_user_input

async for chunk in runner._astream_with_hil(state, effective_auto_approve, on_hil_bridge):
```

Now the executor handles HIL gates. When `effective_auto_approve=True` (no WS clients), it auto-injects default interview answers and clears `human_approval_required` before the bridge ever sees it.

### 2. `app.py` didn't set `_auto_approve` for dry-run

**Before (broken):**
```python
asyncio.create_task(
    bridge.run(
        spec_text=req.spec,
        project_name=req.project_name,
        context_folder=req.context_folder,
    )
)
```

`bridge.run()` → `bridge.run_real()` → `self._auto_approve` defaults to `False` in `__init__`.

**After (fixed):**
```python
bridge._spec_text = req.spec
bridge._project_name = req.project_name
bridge._context_folder = req.context_folder
bridge._auto_approve = True  # dry-run: auto-approve HIL gates when no WS clients
asyncio.create_task(bridge.run_real())
```

## Auto-Approve Logic

```python
effective_auto_approve = auto_approve or (self._auto_approve or not self.websocket_clients)
```

Truth table:
| auto_approve | _auto_approve | websocket_clients | Result |
|---|---|---|---|
| False | True | [] | **True** (dry-run) |
| False | False | [] | **True** (no clients) |
| False | False | [ws1] | False (wait for user) |
| True | any | any | **True** (forced) |

## Path Resolution Fix

Bridge lives at `frontend/backend/workflow_bridge.py`. Three `parent` calls reach project root:
```python
project_root = Path(__file__).resolve().parent.parent.parent
# /home/terry/workspace/projects/loop_engineering/frontend/backend/ → loop_engineering/
```

**Never** append the project directory name — it's already the root.

## Skill Loading Verification

All 22 local skills must have `---` YAML frontmatter (not ` ```yaml` code blocks):
```python
from tools.loader import build_skill_registry
reg = build_skill_registry("skills")
assert all(s.get("name") != "N/A" for s in reg.values())
```

Skills patched: `interview-me`, `api-and-interface-design`, `incremental-implementation`, `doubt-driven-development`, `observability-and-instrumentation`, `performance-optimization`, `shipping-and-launch`.
