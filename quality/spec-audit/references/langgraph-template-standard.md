# LangGraph Standard Template Structure

Canonical structure from `langchain-ai/react-agent` and other official templates.
Use as reference when scaffolding or restructuring LangGraph projects.

## Standard Directory Layout

```
project/
├── langgraph.json              # LangGraph Platform config (entry point, env vars)
├── pyproject.toml              # Packaging: deps, scripts, metadata
├── uv.lock                     # Lock file (uv package manager)
├── Makefile                    # Dev commands: make run, make test, make lint
├── .env.example                # Env var template (NO secrets)
├── .gitignore
├── README.md
├── LICENSE
├── .github/workflows/          # CI: unit + integration tests
│   ├── unit-tests.yml
│   └── integration-tests.yml
├── tests/
│   ├── conftest.py
│   ├── __init__.py
│   ├── test_graph.py
│   └── test_configuration.py
└── src/<package_name>/
    ├── __init__.py
    ├── state.py                # InputState + State schemas (TypedDict)
    ├── context.py              # Runtime context (model config, prompt config)
    ├── graph.py                # StateGraph builder + compile(name=...)
    ├── prompts.py              # System prompts extracted to separate file
    ├── tools.py                # Tool definitions extracted to separate file
    └── utils.py                # Shared utilities (model loading, etc.)
```

## Key Files

### `langgraph.json`

Required for LangGraph Platform/Studio deployment. Specifies entry point,
environment variables, and graph metadata.

```json
{
  "dependencies": ["."],
  "graphs": {
    "agent": "./src/react_agent/graph.py:graph"
  },
  "env": ".env"
}
```

### `pyproject.toml`

Proper packaging with dependency manifest and scripts.

```toml
[project]
name = "my-langgraph-agent"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "langgraph>=1.2",
    "langchain-openai",
]

[project.scripts]
run = "my_agent.main:main"
```

### `context.py`

Runtime context injected via `Runtime[Context]` for model and prompt config.

```python
from pydantic import BaseModel

class Context(BaseModel):
    model: str = "gpt-4o"
    system_prompt: str = "You are a helpful assistant."
```

### `state.py`

Separate `InputState` (what user provides) from `State` (full pipeline state).

```python
from typing import Annotated, NotRequired
from langgraph.graph.message import add_messages

class InputState(BaseModel):
    messages: Annotated[list, add_messages]

class State(InputState):
    is_last_step: bool
    tool_output: NotRequired[str]
```

### `graph.py`

Graph builder compiled with `name=` for Studio tracing.

```python
from langgraph.graph import StateGraph

builder = StateGraph(State, input_schema=InputState, context_schema=Context)
builder.add_node(call_model)
builder.add_node("tools", ToolNode(TOLS))
builder.add_edge("__start__", "call_model")
# ... edges and conditional edges
graph = builder.compile(name="ReAct Agent")
```

## Key Standards vs Common Anti-Patterns

| Standard | Anti-Pattern |
|---|---|
| `src/` package layout | Flat root-level modules |
| `pyproject.toml` for deps | Ad-hoc `config.py` with globals |
| `context.py` + `Runtime[Context]` | Hardcoded config in agents |
| `prompts.py` extracted | Prompts baked into each agent |
| `InputState` / `State` separation | Single monolithic state dict |
| `ainvoke` (async-first) | Sync `invoke` only |
| `.env.example` + real `.env` | Secrets in `config.py` |
| `compile(name="...")` | `compile()` with no name |

## When to Align

- ✅ Using LangGraph Studio for visual debugging
- ✅ Deploying via LangGraph Platform
- ✅ Sharing code with others who expect the standard
- ✅ Building reusable agent templates
- ⚠️ Solo project, local-only, single workflow — standard adds ceremony