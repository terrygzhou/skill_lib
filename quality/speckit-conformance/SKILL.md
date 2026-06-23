---
name: "speckit-conformance"
description: "Build and run automated conformance tests verifying spec↔code alignment — routers, models, services, templates, schemas, and API endpoints."
compatibility: "Requires spec-kit project structure with specs/ directory and app/ source tree (FastAPI or similar)."
metadata:
  author: "hermes-agent"
  source: "session: GloryEV spec conformance, 2026-06-13"
---

## Trigger

Use when you need to verify that feature specs (`specs/NNN-feature/spec.md`) match the actual codebase. Run after retroactive spec creation or after significant code changes.

## Workflow

### 1. Discover Artifacts

```python
# Enumerate actual files
routers = {p.stem for p in ROUTERS_DIR.glob("*.py") if not p.stem.startswith("__")}
models = {p.stem for p in MODELS_DIR.glob("*.py") if not p.stem.startswith("__")}
services = {p.stem for p in SERVICES_DIR.glob("*.py") if not p.stem.startswith("__")}
templates = {p.name for p in TEMPLATES_DIR.glob("*.html")}
schemas = {p.stem for p in SCHEMAS_DIR.glob("*.py") if not p.stem.startswith("__")}
```

### 2. Parse Routes from Source

Read router files with regex — do NOT import the app (avoids DB/connection deps):

```python
import re

def _discover_routes(router_dir, prefix_map, main_py):
    routes = []
    for mod_name, prefix in prefix_map.items():
        rp = router_dir / f"{mod_name}.py"
        if not rp.exists():
            continue
        for raw in rp.read_text().splitlines():
            raw = raw.strip()
            m = re.match(r"@router\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)", raw)
            if m:
                full = prefix + "/" + m.group(2).lstrip("/")
                routes.append((m.group(1).upper(), full))
    # Also scan main.py for @app.get/...
    for raw in main_py.read_text().splitlines():
        raw = raw.strip()
        m = re.match(r"@app\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)", raw)
        if m:
            routes.append((m.group(1).upper(), m.group(2)))
    return routes
```

### 3. Normalize Paths for Matching

Spec endpoints use generic param names (`{id}`, `{vehicle_id}`) while code uses specific ones (`{booking_id}`, `{order_id}`). Normalize both sides:

```python
import re

def _normalize(path):
    """Strip trailing slash, normalize all {param} to {p}."""
    path = path.rstrip("/")
    return re.sub(r"\{[\w_]+\}", "{p}", path)
```

Match: `_normalize(spec_path) == _normalize(actual_path)` and `method == method`.

### 4. Categorize Gaps

For every spec endpoint not found in code:

| Category | Meaning | Action |
|----------|---------|--------|
| **Genuine gap** | Spec declares endpoint, code has nothing similar | Document, implement later |
| **Spec inaccuracy** | Code has similar endpoint with different path | Fix spec to match code |
| **Sub-path variant** | Code has more specific path (e.g. `/bookings/{id}/status` instead of `PATCH /bookings/{id}`) | Fix spec to use actual path |

### 5. Test Structure

Organize as pytest classes, one per artifact type:

```
tests/test_spec_conformance.py
├── TestRouterRegistration      # all routers in main.py
├── TestModelExistence          # model files exist
├── TestServiceExistence        # service files exist
├── TestTemplateExistence       # template files exist
├── TestSchemaExistence         # schema files exist
├── TestEndpointConformance     # spec endpoints ↔ code routes
├── TestSpecFileStructure       # specs/ dirs have spec.md + checklists
├── TestWebPageRoutes           # web routes in main.py
└── test_conformance_summary    # printable summary
```

### 6. Run and Report

```bash
cd mvp_output && python3 -m pytest tests/test_spec_conformance.py -v
```

Output: pass/fail per test + summary table + gap report.

## Pitfalls

- **Do not import the app module** in tests — this triggers DB connections, env var requirements, and import errors. Read source files as text and parse with regex.
- **Do not hardcode param names** — `{vehicle_id}`, `{booking_id}`, `{id}` all normalize to `{p}`. Always normalize before comparing.
- **Trailing slashes matter** — `GET /api/v1/vehicles/` and `GET /api/v1/vehicles` are different in FastAPI. Strip trailing slash during normalization.
- **Garage sub-routers** — nested routers (e.g. `service_types`, `service_bookings`) get prefixes like `/api/v1/garage/service/types`. Build the prefix map from `main.py` `include_router` calls.
- **Spec endpoints list should be maintained as data** — use a `SPEC_ENDPOINTS` list of `(method, path, feature_id, implemented)` tuples. Mark `implemented=False` for known gaps to skip them in positive tests.
- **Subagent delegation fails for test creation** — conformance tests with 80+ endpoints hit iteration limits. Write directly with `write_file`.

## Integration with Speckit Workflow

Position in workflow: after `speckit-specify` (retroactive), before `speckit-implement`.

```
speckit-specify → speckit-conformance → speckit-analyze → speckit-implement
     (specs)        (verify specs↔code)  (cross-artifact)    (fill gaps)
```

For new features: `speckit-conformance` validates that the spec you just wrote matches what already exists in code, surfacing what needs to be built.

## Support Files

- `templates/conformance_test.py` — starter test file with all test classes
- `references/endpoint-matching.md` — path normalization patterns and gap analysis technique
