---
name: websocket-workflow-ui
description: Connect LangGraph (or any state-machine workflow) to a real-time web UI via WebSocket — bridge pattern, artifact streaming, event handling, and state management.
triggers:
  - "connecting LangGraph workflow to web UI"
  - "streaming workflow state via WebSocket"
  - "real-time workflow progress UI"
  - "frontend event handling for workflow nodes"
---
# WebSocket Workflow UI

Connect LangGraph (or any state-machine workflow) to a real-time web UI via WebSocket.
Covers the bridge pattern, frontend event handling, artifact streaming, and state management.

## Trigger

Building a web UI that displays real-time progress from a LangGraph workflow (or similar orchestrator) where each node execution produces state artifacts.

## Pattern

### Backend: `workflow_bridge.py`

```python
# Extract artifacts from astream() chunks and stream as events
async for chunk in runner._astream_with_hil(state, effective_auto_approve, on_hil_bridge):
    phase = chunk.get("phase", "UNKNOWN")
    artifacts = chunk.get("artifacts", {})
    
    # Capture artifacts into phase state
    if artifacts and phase in self.phase_states:
        self.phase_states[phase]["artifacts"].update(artifacts)
        # Stream artifact content as progress events — DE-DUPLICATE!
        for artifact_name, artifact_value in artifacts.items():
            artifact_key = f"{phase}:{artifact_name}"
            if artifact_key not in self._seen_artifacts or self._seen_artifacts[artifact_key] != artifact_value:
                self._seen_artifacts[artifact_key] = artifact_value
                ev = self.add_event(phase, "artifact", f"{artifact_name}: {str(artifact_value)[:200]}", {
                    "artifact_name": artifact_name,
                    "artifact_value": artifact_value,
                })
                await self.broadcast(ev)
```

Key rules:
- Always extract `artifacts` from the state chunk, not just `phase`
- Stream each artifact as an `artifact` action event with `artifact_name` + `artifact_value` in `data`
- Store artifacts in `phase_states[phase]["artifacts"]` for the UI to query
- Simulated mode MUST also generate artifacts for testing
- **DE-DUPLICATE:** `astream` returns full state each chunk — stable artifacts repeat every tick. Track `_seen_artifacts: Dict[str, Any]` keyed on `f"{phase}:{artifact_name}"` and only broadcast if value changed. Reset on new workflow start and on abort.

### Frontend: Event Handling

```javascript
function updatePhaseState(phase, action, data, event) {
  if (!state.phases[phase]) {
    state.phases[phase] = { phase, status: 'pending', messages: [], artifacts: {} };
  }
  const ps = state.phases[phase];
  // ... handle started/progress/completed ...
  case 'artifact':
    ps.messages.push(event);
    if (data && data.artifact_name) {
      ps.artifacts[data.artifact_name] = data.artifact_value;
    }
    break;
}
```

### Frontend: Detail Panel

```javascript
function renderDetail() {
  // Show artifacts from latest completed phase
  const completed = Object.values(state.phases)
    .filter(p => p.status === 'complete' && p.artifacts?.length > 0);
  if (completed.length > 0) {
    const latest = completed[completed.length - 1];
    for (const [name, value] of Object.entries(latest.artifacts)) {
      const display = typeof value === 'object'
        ? JSON.stringify(value, null, 2)
        : String(value);
      // render as <pre> with artifact name header
    }
  }
}
```

## Pitfalls

1. **State flag leaks**: If using a flag like `interviewActive` to control UI panels, CLEAR it on `SYSTEM.completed` events. Otherwise the panel stays stuck after workflow completion.
   ```javascript
   if (event.phase === 'SYSTEM' && event.action === 'completed') {
     state.interviewActive = false;
     state.workflow.status = 'complete';
     renderAll();
     return;
   }
   ```

2. **`String()` on objects**: `String(obj)` produces `[object Object]`. Always check type: `typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value)`.

3. **Nested scroll containers**: When a detail panel contains scrollable content, the parent container (`.detail-content`) must handle scrolling (`overflow-y: auto`, `flex: 1`, `min-height: 0`). Do NOT nest `overflow: scroll` inside an already-scrolling flex child.

4. **`browser_click` vs real click**: The browser automation tool's `browser_click` does NOT fire JavaScript `click` event listeners on custom elements. For testing, use `document.getElementById('id').click()` in console or `curl` the API directly.

5. **astream values mode**: `stream_mode="values"` returns the full state each time, not incremental changes. Compare against `self._last_phase` to detect phase transitions.

6. **Node self-skip breaks phase tracking**: When a node short-circuits (e.g., DISCOVER skips because no `context_folder`) and returns with `state["phase"]` already changed to the next phase, `astream` never emits the original phase as "entered" — the first chunk already shows the next phase. The UI gets stuck on the skipped phase. **Fix**: (a) In the node, set `state["phase"]` to the next phase on skip. (b) In the bridge, before entering the `astream` loop, if a skip condition is known, pre-emit `started` + `completed` events for the skipped phase and set `self._last_phase` so the loop picks up the next phase cleanly.
   ```python
   # In bridge, before astream loop:
   if state.get("skip_discover"):
       self._last_phase = "DISCOVER"
       ev = self.add_event("DISCOVER", "started", "Entering DISCOVER phase")
       await self.broadcast(ev)
       ev = self.add_event("DISCOVER", "completed", "DISCOVER skipped — no context folder")
       await self.broadcast(ev)
   else:
       self._last_phase = None  // First phase will be detected normally
   ```

7. **Abort endpoint** — `POST /api/abort` returns `{"status":"not_running"}` if idle, `{"status":"aborted"}` on success. Bridge sets `_aborted = True`, cancels `_run_task`, resets state, and clears `_seen_artifacts`. UI: abort button hidden in idle state, shown when `status` is `running` or `waiting`.

## Docker

- Mount backend code via volume OR COPY in Dockerfile for build
- Frontend static files COPY to nginx container
- Always `docker compose build --no-cache` when JS/Python changes to ensure fresh state

## See Also

- `references/loop-engineering-hil.md` — Human-in-the-Loop interview flow specifics
