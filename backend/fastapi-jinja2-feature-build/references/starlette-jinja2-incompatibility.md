# Starlette + Jinja2 Dict Cache Bug — Full Debug Notes

## Environment
- Starlette 1.3.1 (pinned by FastAPI)
- Jinja2 3.1.6 (latest at time of bug)
- Python 3.11-slim Docker base
- Docker volume mount (`volumes: - .:/app`) + `uvicorn --reload`

## Symptom
Any endpoint returning `TemplateResponse` crashes with:
```
TypeError: unhashable type: 'dict'
```
at `jinja2/utils.py:515` in `LRUCache.__getitem__`.

Root cause: Starlette 1.3.1's `Jinja2Templates` passes the template context dict as the cache key. Jinja2 3.1.6+ changed `LRUCache` to use `self._mapping[key]` which fails on unhashable types.

## What DID NOT Work (and why)

### `templates.env.cache = {}` (empty dict)
- `dict.get()` fails on dict keys the same way. Same crash.

### `templates.env.cache = None`
- Broke template loading entirely — `AttributeError: 'dict' object has no attribute 'split'`.
- Jinja2 `FileSystemLoader` expects `.get_source()` to return a tuple, and the None cache breaks the loader chain.

### `templates.env.cache = DictLoader({})`
- Wrong type — `DictLoader` is a loader, not a cache. Causes `split` error on the loader's internal dict handling.

### Pinning `jinja2==3.1.2`
- Worked for the cache bug, but `--reload` + volume mount didn't pick up the fix because the container had old Jinja2 baked in. Required full `docker compose down --rmi local` + rebuild.

### `docker cp` to update files
- Volume mount (`volumes: - .:/app`) overwrites container files with host files. `docker cp` changes are immediately overwritten.

## What WORKED

### SafeCache custom class
Create `app/templates_loader.py`:
```python
from fastapi.templating import Jinja2Templates
import os

class SafeCache:
    """Jinja2 cache that handles dict keys from Starlette 1.3.1."""
    def __init__(self):
        self._mapping = {}
    def get(self, key):
        if isinstance(key, dict):
            key = str(sorted(key.items()))
        return self._mapping.get(key)
    def set(self, key, value):
        if isinstance(key, dict):
            key = str(sorted(key.items()))
        self._mapping[key] = value
    def clear(self):
        self._mapping.clear()

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)
templates.env.cache = SafeCache()
```

Import from this module in both `main.py` AND all router files:
```python
from app.templates_loader import templates
```

### Version pinning (upstream fix)
- `starlette>=0.41.0` fixes the dict-key issue on Starlette's side
- `jinja2>=3.1.7` fixes the cache issue on Jinja2's side
- Pin at least one of these in Dockerfile

## Circular Import Trap
When `main.py` creates `templates` and routers also need it:
```
main.py → imports routers/words.py → imports main.py for templates → CIRCULAR
```
**Solution:** Always use a separate `templates_loader.py` module. Import from there in both `main.py` and any router that serves templates.

## Docker Deployment Notes
- `--reload` does NOT clear Jinja2 cache. Use `docker compose restart api` after code changes.
- `docker cp` changes are wiped by volume mount. Write to host, restart container.
- `pip install .` with `pyproject.toml` using `setuptools.backends._legacy:_Backend` fails. Install deps directly via `pip install` in Dockerfile.

## Version Fix Status
- Starlette 0.41.0+ fixes dict key handling
- Jinja2 3.1.7+ fixes LRU cache to handle unhashable types
- Current recommendation: pin `starlette>=0.41.0` or `jinja2>=3.1.7`
- SafeCache is fallback when you can't pin (e.g., legacy FastAPI pins Starlette < 0.41.0)