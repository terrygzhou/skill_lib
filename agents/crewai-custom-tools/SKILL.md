---
name: crewai-custom-tools
description: Build, test, and containerize custom CrewAI BaseTool subclasses — schema validation, SQLite persistence, cost tracking, and the tool development workflow.
---

# CrewAI Custom Tools

Build custom CrewAI tools as `BaseTool` subclasses, test in Docker, and package for pipeline use.

## BaseTool Pattern

Every custom tool follows this structure:

```python
from crewai.tools import BaseTool
from typing import Optional

class MyTool(BaseTool):
    name: str = "My Tool"
    description: str = "What the tool does for the agent."

    config_param: str = "default"

    def __init__(self, config_param: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        if config_param:
            self.config_param = config_param

    def _run(self, required_arg: str, optional_arg: Optional[str] = None) -> str:
        """Return a STRING — CrewAI agents expect string output."""
        result = do_something(required_arg, optional_arg)
        return json.dumps(result, indent=2)  # Always return JSON string
```

**Key rules:**
- `_run()` MUST return a `str` (JSON string preferred)
- Constructor must call `super().__init__(**kwargs)` to pass through CrewAI kwargs
- Use Pydantic-style class attributes for typed config
- Keep tools focused — one responsibility per tool

## Standard Tier 1 Tools

### JSONSchemaValidatorTool
Validates agent outputs against predefined JSON schemas. Every agent output passes through this before persistence.

```python
from tools import JSONSchemaValidatorTool
validator = JSONSchemaValidatorTool(schemas_dir="/app/schemas")
result = validator.run(json_string, schema_name="prd")  # returns JSON string
```

Schemas: `prd.json`, `tech_specs.json`, `ux_flows.json`, `acceptance_criteria.json`.
See `references/schema_patterns.md` for schema definitions and extension guide.

### SQLiteTool
Structured CRUD for pipeline state: `tests`, `benchmarks`, `signoffs`, `crs`, `audit_log`.

```python
from tools import SQLiteTool
tool = SQLiteTool(db_path="workspace/qa_results.db")
tool.run(operation="init")
tool.run(operation="insert", table="tests", record=json.dumps({...}))
tool.run(operation="query", table="tests", where_clause="status='PASS'")
```

See `references/sqlite_tool_guide.md` for table schemas and operations.

### CostTrackerTool
Tracks token usage per agent/phase, estimates costs, budget alerts.

```python
from tools import CostTrackerTool
tracker = CostTrackerTool(db_path="workspace/qa_results.db")
tracker.run(operation="track", agent="agent_a", phase=1,
            prompt_tokens=2000, completion_tokens=1500, model="local")
tracker.run(operation="summary")
tracker.run(operation="check_budget", phase=1)
```

## Docker Testing Workflow

1. Tools live in `crews/tools/`, schemas in `crews/schemas/`
2. Dockerfile copies `crews/` to `/app/crews/`, installs deps from `requirements.txt`
3. Test in container: `sudo docker run --rm crewai-tools python tests/test_*.py`
4. Build with: `sudo docker build -t crewai-tools ~/crewai/`

## Known Pitfalls

- **Budget threshold ordering**: Always check `>= 100` (over_budget) BEFORE `> 90` (warning). The reversed order caused the over_budget status to never trigger.
- **Schema paths in tests**: When running from inside the container, schemas live at `/app/crews/schemas/` — use `Path(__file__).parent.parent / "schemas"` from tests, NOT `parent.parent.parent`.
- **`_run()` return type**: Must be `str`. Returning a dict causes CrewAI agent parsing failures — always `json.dumps()`.
- **CrewAI kwargs**: Always pass `**kwargs` to `super().__init__()` — CrewAI injects tool metadata through this channel.

## Support Files
- `references/schema_patterns.md` — JSON schema definitions for pipeline artifacts
- `references/sqlite_tool_guide.md` — table schemas, operations, agent usage patterns
- `references/crewai_base_tool_pattern.md` — complete BaseTool subclass examples and pitfalls
