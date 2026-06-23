# Codex + LiteLLM Integration

**Discovered:** 2026-06-03
**Updated:** 2026-06-05 — LiteLLM's native `/v1/responses` support makes custom middleware optional

## Architecture (Two Options)

### Option A: LiteLLM Direct (Recommended — No Middleware)

```
Codex → LiteLLM Docker (:4002) → vLLM (:8080)
```

LiteLLM (v2+) natively translates `/v1/responses` to `/v1/chat/completions` for upstream vLLM. No custom middleware needed.

See `codex/references/litellm-direct-integration.md` for full setup.

### Option B: With Custom Middleware (Legacy)

```
Codex → responses-middleware (:8082) → LiteLLM Docker (:4002) → vLLM (:8080)
```

Only needed if LiteLLM's native translation doesn't support a specific feature.

## Why Option A Works

When you `curl -X POST http://localhost:4002/v1/responses ...`, LiteLLM:
1. Receives the Responses API request (with `input`, `stream: true`, etc.)
2. Translates to Chat Completions format internally
3. Forwards to vLLM at `host.docker.internal:8080/v1`
4. Translates the Chat Completions SSE response back to Responses API SSE format

The SSE output from LiteLLM uses `data: {"type": "response.created", ...}` events — a different format from both OpenAI's official Responses API (which uses `event:` headers) and the custom middleware. Codex accepts this format natively.

## Architecture

```
Codex (wire_api=responses) → responses-middleware (:8082) → LiteLLM Docker (:4002) → vLLM (:8080)
```

## Current Error: "Unexpected message role"

When running `codex exec --skip-git-repo-check "What is 2+2?"`, the chain returns:
```
ERROR: {"error":{"message":"Unexpected message role.","type":"BadRequestError","param":null,"code":400}}
```

### Root Cause Analysis

1. **Error source:** The 400 error comes from **vLLM** (not the middleware itself). The middleware translates the request to Chat Completions, forwards it to LiteLLM → vLLM, and vLLM rejects it with "Unexpected message role."

2. **Why?** vLLM only accepts these roles: `system`, `user`, `assistant`, `tool`. If the middleware's translation produces a role outside this set (e.g., `function_call`, `function_call_output`, `system` in wrong position), vLLM rejects it.

3. **Codex-specific payload:** Codex sends a different format than OpenCode. The middleware's `responses_to_chat()` likely doesn't handle Codex's specific message structure, producing invalid roles in the translated Chat Completions request.

4. **Logging gap:** Docker `docker logs responses-middleware` returns empty despite TIME-WAIT connections to :8082. The `log()` function writes to `/tmp/middleware.log` inside the container, which gets cleared on container restart. Always rebuild and check immediately after restart.

### Debugging Steps

1. **Verify middleware is receiving requests:**
   ```bash
   ss -tanp | grep ':8082'
   # Look for ESTAB or TIME-WAIT connections
   ```

2. **Check middleware log:**
   ```bash
   docker exec $(docker ps -q --filter name=responses-middleware) cat /tmp/middleware.log
   ```

3. **If log is empty or missing:** The handler crashed before `log()` was called, or `/tmp` was cleared on container rebuild. Add a `try/except` at the top of `handle_responses` that logs the raw request BEFORE any processing:
   ```python
   try:
       body = await request.json()
       log(f"RAW_REQUEST: {json.dumps(body)[:2000]}")
       # ... rest of handler ...
   except Exception as e:
       log(f"PRE_LOG_ERROR: {e}")
       log(traceback.format_exc())
   ```

4. **Test with curl to isolate the issue:**
   ```bash
   # Test the middleware directly — this works
   curl -s -X POST http://localhost:8082/v1/responses \
     -H "Content-Type: application/json" \
     -d '{"model": "gpt-4o", "input": "What is 2+2?"}'

   # Test chat completions proxy directly — this also works
   curl -s -X POST http://localhost:8082/v1/chat/completions \
     -H "Content-Type: application/json" \
     -d '{"model": "gpt-4o", "messages": [{"role": "user", "content": "What is 2+2?"}]}'
   ```

5. **Check what Codex actually sends:** The `request_logger` middleware should capture ALL requests. If the log file is empty after a Codex run, the `request_logger` middleware may not be firing — check `create_app()` to ensure `app_instance.middlewares.append(web.middleware(request_logger))` is called.

### Fix Strategy

The `responses_to_chat()` function needs to handle Codex's payload format. Key areas to check:

1. **Role mapping:** Ensure all output roles are in `{system, user, assistant, tool}`
2. **Message ordering:** `system` must come first, then alternating `user`/`assistant` pairs
3. **Tool call linkage:** `tool_call_id` must match between assistant's `tool_calls` and subsequent `tool` messages
4. **Content format:** Ensure `content` is a string, not a nested array that vLLM doesn't expect

### Known-Good Config

```toml
# ~/.codex/config.toml
model = "gpt-4o"
model_provider = "litellm"

[model_providers.litellm]
name = "litellm"
base_url = "http://localhost:8082/v1"
wire_api = "responses"
```

Or via environment (takes precedence):
```bash
OPENAI_BASE_URL=http://localhost:8082/v1 codex exec --skip-git-repo-check "..."
```

### Middleware File Logging Pattern

```python
LOG_FILE = "/tmp/middleware.log"

def log(msg):
    with open(LOG_FILE, "a") as f:
        from datetime import datetime
        ts = datetime.now().isoformat()
        f.write(f"[{ts}] {msg}\n")
        f.flush()
```

**Note:** `/tmp` is a `tmpfs` that gets cleared on container rebuild. Always check the log immediately after a Codex test, not after a container restart.
