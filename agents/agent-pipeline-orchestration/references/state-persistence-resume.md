# State Persistence for Session Resume

## Problem

Pipeline stages take a long time (LLM calls, code generation, builds). If a session is interrupted, a new agent must resume without re-doing completed work. The FSM state machine must persist:
- Current state
- Stage results with artifacts
- **Initial user inputs** (project_name, objective, constraints)

## Architecture

```
PipelineStateMachine
├── current_state: str
├── context: PipelineContext
│   ├── initial_inputs: dict      # ← survives save/load
│   ├── completed_stages: dict    # stage_name → StageResult
│   ├── pending_stages: list
│   ├── current_state: str
│   └── last_transition: str
├── artifacts: dict[str, list]
├── history: list[StateEvent]
├── _save(file) → persists to JSON
└── load(file) → restores from JSON
```

## PipelineContext Dataclass

```python
@dataclass
class PipelineContext:
    initial_inputs: dict = None
    completed_stages: dict = None
    pending_stages: list = None
    current_state: str = "initialized"
    last_transition: str = ""
    last_error: str = ""
    pipeline_name: str = ""

    def to_dict(self):
        return {
            "initial_inputs": self.initial_inputs or {},
            "completed_stages": {k: v.to_dict() for k, v in (self.completed_stages or {}).items()},
            "pending_stages": self.pending_stages or [],
            "current_state": self.current_state,
            "last_transition": self.last_transition,
            "last_error": self.last_error,
            "pipeline_name": self.pipeline_name,
        }

    @classmethod
    def from_dict(cls, data):
        ctx = cls(
            initial_inputs=data.get("initial_inputs", {}),
            completed_stages={
                k: StageResult.from_dict(v)
                for k, v in data.get("completed_stages", {}).items()
            },
            pending_stages=data.get("pending_stages", []),
            current_state=data.get("current_state", "initialized"),
            last_transition=data.get("last_transition", ""),
            last_error=data.get("last_error", ""),
            pipeline_name=data.get("pipeline_name", ""),
        )
        return ctx
```

## set_initial_inputs() — The Critical Method

```python
# In PipelineStateMachine
def set_initial_inputs(self, inputs: dict):
    """Set initial user inputs that survive session resume.
    
    These inputs are stored in context.initial_inputs and serialized
    to the state file, so a new agent session can resume with full
    context of the original user intent.
    """
    self.context.initial_inputs = dict(inputs)
    logger.info(f"[{self.pipeline_name}] Stored {len(inputs)} initial inputs")
```

## Handler Module Pattern — Read from Context

```python
# BAD — instance attributes lost on reload
def run_planner(config, state_machine):
    objective = getattr(state_machine, "_input_objective", "")  # LOST on resume

# GOOD — context.initial_inputs survives save/load
def run_planner(config, state_machine):
    inputs = state_machine.context.initial_inputs
    objective = inputs.get("objective", "")
```

## Pipeline Orchestrator Pattern

```python
class PipelineOrchestrator:
    def __init__(self, config_path, state_file=None):
        self.config = self._load_config(config_path)
        self.state_machine = self._create_state_machine(config, state_file)
        self._inputs = {}  # transient — populated from config or run() args
        self.llm_client = self._init_llm_client(self.config.get("llm"))

    def run(self, initial_inputs=None):
        # Merge config-level inputs with run-time inputs
        merged = {**self.config.get("inputs", {})}
        if initial_inputs:
            merged.update(initial_inputs)
        self._inputs = merged
        
        # Persist to state machine context for session resume
        self.state_machine.set_initial_inputs(merged)
        self.state_machine._save(self.state_file)
        
        # ... run pipeline stages ...

    def _get_input(self, key, default=""):
        """Get a persisted input value. Survives session resume via state context."""
        return self._inputs.get(key, default)
```

## Test Fixture Pattern — FakeSM

```python
class FakeSM:
    pipeline_name = "test"
    context = type('C', (), {
        'initial_inputs': {'project_root': '/tmp', 'project_name': 'test'}
    })()
```

## Round-Trip Verification Test

```python
def test_initial_inputs_roundtrip(self):
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        state_file = f.name
    try:
        # Session 1: set inputs and advance state
        sm = PipelineStateMachine(state_file=state_file, pipeline_name="test")
        sm.set_initial_inputs({
            "project_name": "test",
            "objective": "Test resume",
            "tech_stack": "fastapi",
        })
        sm.transition_to("planning")
        
        # Session 2: new instance loads state with inputs intact
        sm2 = PipelineStateMachine(state_file=state_file, pipeline_name="test")
        sm2.load()
        assert sm2.current_state == "planning"
        assert sm2.context.initial_inputs["project_name"] == "test"
    finally:
        Path(state_file).unlink(missing_ok=True)
```

## Pitfalls

- **Never store inputs as instance attributes** — `self._input_foo` is lost on reload. Always use `context.initial_inputs`.
- **Always call `set_initial_inputs()` BEFORE first `transition_to()`** — The first transition triggers `_save()`. If inputs aren't set yet, they won't be in the saved state.
- **`save()` vs `_save(file)`** — Some implementations use `state_file` from `__init__`, others accept a file parameter. Know your API.
- **Parent directories** — `path.parent.mkdir(parents=True, exist_ok=True)` before `path.write_text()` for state files in nested directories.
- **`context = type('C', (), {...})()`** — This creates an anonymous class instance with fixed attributes. Works for test mocks but doesn't support attribute assignment. Use `SimpleNamespace` if you need mutability.