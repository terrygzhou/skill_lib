# Human-in-the-Loop Interview Flow

Skill-driven HIL pattern where the `interview-me` skill generates questions, UI presents them as a structured form, and answers feed back into the workflow.

## Flow

1. **Backend triggers**: When `DEFINE` phase runs, `workflow_bridge.py` sends `_send_interview()` → WebSocket `{"action": "interview", "data": {"questions": [...]}}` 
2. **Frontend intercepts**: `handleProgressEvent()` detects `event.action === 'interview'`, calls `renderInterview(phase, questions)`
3. **UI renders**: Dynamically generates labeled textareas per question, protected by `state.interviewActive` flag
4. **User submits**: Answers POST to `/api/input` as `{"phase": "DEFINE", "value": {...answers...}}`
5. **Backend unblocks**: `_wait_for_user_input()` detects `phase in self.user_inputs`, returns and resumes `astream()`
6. **Answers injected**: Into LangGraph state as `artifacts.interview_notes`

## Key Implementation

### Backend bridge (`workflow_bridge.py`)

```python
async def _send_interview(self, phase):
    ev = self.add_event(phase, "interview",
        f"{phase}: skill-driven interview",
        {"type": "interview", "questions": INTERVIEW_QUESTIONS})
    await self.broadcast(ev)

async def _wait_for_user_input(self, phase):
    self.status = "waiting"
    self.waiting_for = phase
    # ... broadcast waiting event ...
    for _ in range(1800):  # 30 min timeout
        await asyncio.sleep(1)
        if phase in self.user_inputs:
            inp = self.user_inputs.pop(phase)
            return inp
    return None  # auto-approve on timeout
```

### Frontend state guard

```javascript
function renderDetail() {
  if (state.interviewActive) return;  // protect interview form
  // ... normal detail rendering ...
}

function handleProgressEvent(event) {
  if (event.phase === 'SYSTEM' && event.action === 'completed') {
    state.interviewActive = false;  // clear on completion
    renderAll();
    return;
  }
}
```

### Question format from `interview-me` skill

```python
INTERVIEW_QUESTIONS = [
    {"category": "core_behavior", "label": "Core Behavior", "question": "...", "required": True},
    {"category": "data_model", "label": "Data Model", "question": "...", "required": True},
    {"category": "api_surface", "label": "API Surface", "question": "...", "required": True},
    # ... 6 more optional categories
]
```

## Answer injection into workflow

```python
# After _wait_for_user_input returns:
if inp:
    state["artifacts"]["interview_notes"] = format_answers(inp)
```

## CSS for interview panel

- `.detail-content`: `overflow-y: auto`, `flex: 1`, `min-height: 0` (scroll container)
- `.interview-question`: compact layout, 2-row textarea
- Avoid nested scroll — let parent `.detail-content` handle all scrolling
