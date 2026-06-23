# CrewAI BaseTool Subclass Pattern

## Minimal Example
```python
from crewai.tools import BaseTool
from typing import Optional

class MyTool(BaseTool):
    name: str = "My Tool"
    description: str = "What the tool does. Be specific for agent prompt quality."

    config: str = "default"

    def __init__(self, config: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)  # REQUIRED: passes CrewAI metadata
        if config:
            self.config = config

    def _run(self, arg: str) -> str:
        # MUST return str, not dict/list
        return json.dumps({"result": arg}, indent=2)
```

## Resource-Managed Tool (e.g., database connections)
```python
class DBTool(BaseTool):
    _conn: Optional[sqlite3.Connection] = None

    def __init__(self, db_path: str, **kwargs):
        super().__init__(**kwargs)
        self.db_path = db_path
        self._ensure_db()

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def _ensure_db(self):
        conn = self._get_conn()
        conn.execute("CREATE TABLE IF NOT EXISTS ...")
        conn.commit()

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None
```

## Dispatcher Pattern (multi-operation tool)
```python
def _run(self, operation: str = "default", **kwargs) -> str:
    if operation == "track":
        return json.dumps(self._track(**kwargs), indent=2)
    if operation == "summary":
        return json.dumps(self._summary(**kwargs), indent=2)
    if operation == "reset":
        return json.dumps(self._reset(**kwargs), indent=2)
    return json.dumps({"error": f"Unknown operation: {operation}"})
```

## Critical Rules
1. **`_run()` returns `str`** — never dict, list, or other types. Use `json.dumps()` for structured output.
2. **`super().__init__(**kwargs)`** — required for CrewAI to inject tool name/description/metadata.
3. **Pydantic class attributes** — CrewAI uses Pydantic for tool definition. Use `attr: str = "default"` syntax.
4. **Description quality** — the agent's ability to use your tool depends on the `description` string. Be explicit about parameters and return format.
5. **Error handling** — return structured error JSON, don't throw exceptions. Agents handle string errors but crash on unhandled exceptions.
