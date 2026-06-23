# MyWords UAT Debugging — Loop Engineering Generated App

## Session: 2026-06-22

### Problem 1: PEP 668 "externally managed" pip error
- **Error:** `× This environment is externally managed` when BUILD node runs `pip install` on host
- **Cause:** LLM generates `pip install -r requirements.txt` in bash blocks; BUILD node executes on host shell (Ubuntu 24.04 enforces PEP 668)
- **Fix:** Added skip filter in `graph/nodes/build.py` for `pip install`, `uvicorn`, `gunicorn`, `sudo`, `npm start`

### Problem 2: uvicorn blocking → 180s timeout
- **Error:** `⚠ Command 'Start server & verify slice' failed: Command timed out after 180s`
- **Cause:** LLM generates `python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000` without `&` backgrounding. BUILD node's `subprocess.run()` blocks forever.
- **Fix:** Same skip filter as Problem 1

### Problem 3: Starlette + Jinja2 unhashable type
- **Error:** `TypeError: unhashable type: 'dict'` on all page routes (`/`, `/words`, `/packs`)
- **Cause:** Starlette 1.3.1 + Jinja2 3.1.6 incompatibility with `TemplateResponse`
- **Fix documented in:** `fastapi-jinja2-feature-build` skill → use raw `Jinja2Templates.get_template().render()` + `HTMLResponse`

### Problem 4: Docker volume mount overwrites container files
- **Issue:** Edits to `app/main.py` on host were overwritten by `volumes: - .:/app` mount pulling old container files
- **Pattern:** When container has baked-in files from `COPY . .` and you also mount `./app`, the mount overlays the host dir. But if `uvicorn --reload` restarts, it re-imports from the mounted path. Host edits ARE picked up, but only after reload triggers.

### Problem 5: Jinja2 template field mismatch with API schema
- **Error:** Template JS references `w.word` but schema returns `w.term`
- **Cause:** Loop Engineering generates schemas and templates independently — field names don't always align
- **Fix:** Always verify template JS field names against actual API response (check Pydantic schema first)

### Problem 6: `--reload` doesn't clear Jinja2 cache
- **Issue:** After fixing `app/main.py` and `app/routers/words.py`, container still served 500 errors despite `--reload`
- **Root cause:** Jinja2's internal LRU cache held stale template references. `--reload` restarts uvicorn but doesn't guarantee cache invalidation
- **Fix:** `docker compose restart api` (full process restart)

### Problem 7: Port conflict with ChromaDB
- **Error:** `Bind for 0.0.0.0:8000 failed: port is already allocated`
- **Cause:** ChromaDB also binds to port 8000
- **Fix:** Changed MyWords docker-compose from `8000:8000` to `8002:8000`

### Outcome
App was too broken for UAT — multiple fundamental issues in generated code (schema mismatch, missing Request imports, Jinja2 incompatibility). Deleted folder per user request.
