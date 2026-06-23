# Refactoring Traps: Post-Migration Audit Checklist

Discovered during solo-entrepreneur package migration (May 2026): `agents/` →
`src/solo_entrepreneur/`. These traps are especially common when restructuring
from flat layout to `src/` package layout.

## 1. Stale Test Imports

Tests reference old package paths. Even a single-file rename breaks every test
import. **Always run grep after refactoring:**

```bash
grep -rn "from old_package\." tests/
grep -rn "import old_package\." tests/
```

## 2. Mock Target Drift

Old tests: `patch("agents.pm.llm_reply", ...)`.
New code: `Runtime[Context]` → `llm.ainvoke(...)`.

Mocks targeting non-existent functions silently become no-ops. Tests pass but
verify nothing. **Fix:** Update every `patch()` path and switch to `AsyncMock`
for async targets.

## 3. pyproject.toml Entry Point

```toml
[project.scripts]
mytool = "package.module:async_func"  # ← crashes: coroutine not awaited
```

Must be: `mytool = "package.module:sync_main"` where `sync_main` calls
`asyncio.run(...)`.

## 4. Missing `package-data` for Subpackages

```toml
[tool.setuptools.packages.find]
where = ["src"]
```

If you have non-Python assets in subpackages (e.g. `utils/templates/`), add:

```toml
[tool.setuptools.package-data]
"*" = ["*.html", "*.json", "*.yaml", "*.md"]
```

## 5. Observability Gap: Routing Functions Can't Return State

LangGraph routing functions must return `str` (node name), not `dict`. If you
need to mutate state during routing (e.g. increment `rework_count`), the
increment must happen in the **previous node**, not the router.

**Pattern:** Have the rejecting node return the incremented counter in its
output dict. The router reads it purely for routing.

```python
# In CodeReview node (the one that decides pass/fail):
return {"code_review": review, "code_review_passed": passed,
        "rework_count": state.get("rework_count", 0) + 1}

# In router (pure, no mutation):
def route_from_code_review(state) -> str:
    if state.get("code_review_passed"):
        return "QA"
    if state.get("rework_count", 0) > MAX_REWORK_COUNT:
        return END
    return "Developer"
```

## 6. Documentation Stale After Node Additions

Adding nodes to a graph (e.g. UXDesigner, UXCheckpoint) changes the pipeline
diagram. If the design document has a visual pipeline, it must be updated or
future audits will flag "missing nodes" as gaps.
