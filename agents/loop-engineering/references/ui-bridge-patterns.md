# UI Bridge Patterns — Loop Engineering Frontend

## Artifact Deduplication

### Server-side (`workflow_bridge.py`)

```python
# In __init__:
self._seen_artifacts: Dict[str, Any] = {}

# In the streaming loop:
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

### Reset points
- `__init__`: `{}`
- `/api/start`: `bridge._seen_artifacts = {}` (new workflow)
- `abort()`: `self._seen_artifacts = {}` (state reset)

### Client-side (`app.js`)

```javascript
const seenArtifacts = new Set();

function processArtifactEvent(event) {
    const key = `${event.phase}:${event.data.artifact_name}`;
    if (seenArtifacts.has(key)) return;  // skip duplicate
    seenArtifacts.add(key);
    // ... render to log
}
```

## Abort Endpoint

### Backend (`app.py`)

```python
@app.post("/api/abort")
async def abort_workflow():
    if bridge.status not in ("running", "waiting"):
        return {"status": "not_running"}
    result = await bridge.abort()
    bridge.status = "idle"
    return result
```

### Bridge abort method (`workflow_bridge.py`)

```python
async def abort(self):
    if self._aborted:
        return {"status": "already_aborted"}
    self._aborted = True
    if self._run_task and not self._run_task.done():
        self._run_task.cancel()
        try:
            await self._run_task
        except (asyncio.CancelledError, Exception):
            pass
    self.status = "idle"
    self.current_phase = ""
    self.waiting_for = None
    self._aborted = False
    self._seen_artifacts = {}
    ev = self.add_event("SYSTEM", "error", "Workflow aborted by user")
    await self.broadcast(ev)
    return {"status": "aborted"}
```

### Streaming loop abort check

```python
async for chunk in runner._astream_with_hil(state, effective_auto_approve, on_hil_bridge):
    if self._aborted:
        break
```

### UI toggle

```javascript
function updateUI(state) {
    dom.btnAbort.style.display = (state.status === 'running' || state.status === 'waiting') ? 'inline-flex' : 'none';
}
```

## Phase Duration Tracking

### HTML (per pipeline phase)

```html
<span class="phase-duration" id="duration-DISCOVER"></span>
```

### JS timing

```javascript
const phaseTimers = {};  // phaseName → performance.now() value

function onPhaseStarted(phase) {
    phaseTimers[phase] = performance.now();
}

function onPhaseCompleted(phase) {
    const start = phaseTimers[phase];
    if (start) {
        const elapsed = ((performance.now() - start) / 1000).toFixed(1);
        document.getElementById(`duration-${phase}`).textContent = `${elapsed}s`;
    }
}
```

## Quality Gates / Metrics Card

### Backend endpoint (`app.py`)

```python
@app.get("/api/metrics")
async def get_metrics():
    from config.guardrails import _DEFAULTS
    metrics = {}
    if bridge._use_real_workflow and bridge._last_phase:
        for ps in bridge.phase_states.values():
            if ps.get("status") == "complete":
                artifacts = ps.get("artifacts", {})
                if "metrics" in artifacts:
                    metrics = artifacts["metrics"]
    return {"current": metrics if metrics else {}, "thresholds": _DEFAULTS}
```

### Guardrails thresholds (`config/guardrails.py`)

```python
_DEFAULTS = {
    "min_spec_confidence": 0.9,
    "max_arch_uncertainty": 0.8,
    "max_security_findings": 0,
    "max_review_revisions": 2,
    "uat_pass_rate": 0.95,
    "max_latency_ms": 500,
    "max_test_flakiness_rate": 0.1,
}
```

### UI polling (`app.js`)

```javascript
async function fetchMetrics() {
    const res = await fetch(`${CONFIG.apiBase}/metrics`);
    const data = await res.json();
    renderMetrics(data);
}
// Called every 5s when workflow is running
```

## Tabbed Detail Panel

### HTML structure

```html
<div class="phase-tabs" id="phase-tabs"></div>
<div class="detail-content" id="detail-content">
    <div class="detail-placeholder">Workflow output will appear here.</div>
</div>
```

### JS tab generation

```javascript
function renderPhaseTabs() {
    const phasesWithArtifacts = phases.filter(p => p.artifacts && Object.keys(p.artifacts).length > 0);
    dom.phaseTabs.innerHTML = phasesWithArtifacts.map(p => `
        <button class="phase-tab ${p.phase === currentPhase ? 'active' : ''}"
                data-phase="${p.phase}"
                onclick="selectPhaseTab('${p.phase}')">
            ${p.phase} (${Object.keys(p.artifacts).length})
        </button>
    `).join('');
}

window.selectPhaseTab = function(phaseName) {
    dom.phaseTabs.querySelectorAll('.phase-tab').forEach(tab => {
        tab.classList.toggle('active', tab.dataset.phase === phaseName);
    });
    renderDetailForPhase(phaseName);
};
```

### Detail rendering

```javascript
function renderDetailForPhase(phaseName) {
    const phaseState = state.phases.find(p => p.phase === phaseName);
    if (!phaseState || !phaseState.artifacts) {
        dom.detailContent.innerHTML = '<div class="detail-placeholder">No artifacts yet.</div>';
        return;
    }
    const artifacts = phaseState.artifacts;
    let html = '';
    for (const [name, value] of Object.entries(artifacts)) {
        const truncated = typeof value === 'string' ? value.substring(0, 500) : JSON.stringify(value).substring(0, 500);
        html += `<div class="detail-artifact">
            <span class="detail-artifact-name">${name}</span>
            <pre class="detail-artifact-value">${escapeHtml(truncated)}</pre>
        </div>`;
    }
    dom.detailContent.innerHTML = html;
}
```

## CSS Key Classes

| Class | Purpose |
|-------|---------|
| `.phase-duration` | Small badge below phase label showing elapsed time |
| `.phase-tab` | Button in tab bar; `.active` state highlights current selection |
| `.phase-tabs` | Flex container holding tab buttons |
| `.detail-content` | Scrollable area showing artifacts for selected phase |
| `.detail-artifact` | Single artifact entry with name + pre-formatted value |
| `.metrics-grid` | Grid container for quality gate cards |
| `.metric-card` | Individual metric card; status classes: `.pass`, `.fail`, `.pending`, `.warn` |
| `.metric-status` | Colored status indicator (green/red/gray/yellow) |
| `.btn-danger` | Abort button styling (red background) |
