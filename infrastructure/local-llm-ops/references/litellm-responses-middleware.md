# LiteLLM Responses API Middleware

**Purpose:** Docker-hosted middleware that translates OpenAI's `/v1/responses` API ↔ `/v1/chat/completions` API. Required for OpenCode compatibility with local LLM servers.

## Architecture

```
OpenCode (uses /responses)
  → responses-middleware (:8082)  ← Docker container
    → LiteLLM Docker (:4002)  ← model name proxy + routing
      → vLLM (:8080)  ← actual inference
```

## Dockerfile.middleware

```dockerfile
FROM python:3.12-slim
RUN pip install --no-cache-dir aiohttp
COPY responses_middleware.py /app/responses_middleware.py
CMD ["python", "/app/responses_middleware.py", "--port", "8082", "--upstream", "http://litellm:4000"]
```

**Why custom Dockerfile:** The `python:3.12-slim` image has DNS resolution issues with PyPI. Pre-installing `aiohttp` in the Dockerfile avoids runtime `pip install` failures caused by container DNS.

## docker-compose.yml (middleware service)

```yaml
  responses-middleware:
    build:
      dockerfile: Dockerfile.middleware
    container_name: responses-middleware
    restart: unless-stopped
    extra_hosts:
      - "host.docker.internal:<HOST_IP>"
    ports:
      - "8082:8082"
    depends_on:
      - litellm
```

## Critical Translation Rules

### 0. `input` can be a plain string — not just an array

OpenCode v1.15+ sends `input` as a **plain string** (e.g., `"What is 2+2?"`), NOT an array of `ResponseInputItem` objects. If the middleware iterates directly over `body["input"]`, a string yields individual characters → `AttributeError: 'str' object has no attribute 'get'`.

**Fix:** Check type and wrap string into `[{role: "user", content: input}]`:
```python
raw_input = body.get("input", [])
if isinstance(raw_input, str):
    raw_input = [{"role": "user", "content": raw_input}]
elif not isinstance(raw_input, list):
    raw_input = []
```

### 0b. Empty tool placeholders cause vLLM 400

Codex sends tool definitions with empty `name`, `description`, and `parameters`. vLLM rejects these with **400 Bad Request**. The middleware's `to_chat` function MUST filter out tools where `name` is empty:

```python
if ttype == "function":
    func = t.get("function", {})
    # Filter out tools with empty names (Codex sends placeholders)
    if func.get("name", ""):
        tools_chat.append({
            "type": "function",
            "function": {
                "name": func.get("name", ""),
                "description": func.get("description", ""),
                "parameters": func.get("parameters", {})
            }
        })
```

**Diagnosis:** Check middleware logs for `UPSTREAM_RESP: status=400` and inspect the `CHAT_BODY` log line for tools with `"name": ""`.

### 0c. Streaming `UnboundLocalError` — `payload` must be initialized before the loop

The streaming handler references `upstream_usage = payload.get("usage")` **before** the `async for` loop where `payload` is assigned. On the first iteration, this raises `UnboundLocalError`.

**Fix:** Initialize `payload = {}` before the loop:
```python
accumulated_tool_call = None
payload = {}
async for chunk in resp.content:
    # ... parse chunk ...
```

### 0d. vLLM Streaming Usage Limitation

vLLM's streaming endpoint sends `[DONE]` as the final SSE chunk but **does NOT include `usage` in any SSE chunk**. Therefore, `output_tokens` will always be `0` for streaming responses. This is a vLLM limitation, not a middleware bug. Token counts are only available in the non-streaming `/v1/chat/completions` response.

**Workaround:** For accurate token counts, use non-streaming mode or post-hoc word-based estimation (less accurate).

### 1. `function_call_output` → `role: tool` + `tool_call_id`

The **most common failure mode**: mapping `function_call_output` to `role: user` causes 219+ validation errors on multi-turn tool calls.

**Correct:**
```python
messages.append({
    "role": "tool",
    "content": part["output"],
    "tool_call_id": f"call_{part['id']}"
})
```

**Common mistake:**
```python
# WRONG — causes validation errors
messages.append({
    "role": "user",
    "content": part["output"]
})
```

### 2. `function_call` → `tool_calls` with `call_` prefix

The `id` field from Responses API must be prefixed with `call_` to create a valid `tool_call_id` for Chat Completions:

```python
tool_calls.append({
    "id": f"call_{part.get('id', 'fc')}",
    "type": "function",
    "function": {"name": part["name"], "arguments": part.get("arguments", "{}")}
})
```

### 3. Response Translation

Chat Completions response → Responses format:

```python
resp = {
    "type": "response",
    "id": f"resp_{uuid4()}",
    "status": "completed",
    "output": [{
        "type": "message",
        "role": "assistant",
        "content": [
            {"type": "text", "text": choices[0].message.content}
        ]
    }],
    "usage": {...}
}
```

## Port Cleanup

Zombie containers or old Python processes often hold port 8082:

```bash
# Check who holds the port
ss -tlnp | grep 8082

# Kill the process
kill <pid>

# Remove stale containers
docker rm -f <container-id>

# Then restart
cd ~/workspace/litellm && docker compose up -d
```

## Verification

```bash
# Health check
curl -s http://localhost:8082/health

# Test single-turn (array input)
curl -s -X POST http://localhost:8082/v1/responses \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer dummy-local-key" \
  -d '{
    "model": "gpt-4o",
    "input": [{"role": "user", "content": "What is 2+2?"}],
    "text": {"max_output_tokens": 50}
  }'

# Test single-turn (string input — how OpenCode actually sends it)
curl -s -X POST http://localhost:8082/v1/responses \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer dummy-local-key" \
  -d '{
    "model": "gpt-4o",
    "input": "What is 2+2?"
  }'

# Test multi-turn tool call
curl -s -X POST http://localhost:8082/v1/responses \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer dummy-local-key" \
  -d '{
    "model": "gpt-4o",
    "input": [
      {"role": "user", "content": "What is the weather in Melbourne?"},
      {"role": "assistant", "content": [{"type": "function_call", "name": "get_weather", "arguments": "{\"location\": \"Melbourne\"}", "id": "msg_1"}]},
      {"role": "user", "content": [{"type": "function_call_output", "output": "25°C, Partly Cloudy", "id": "msg_1"}]}
    ],
    "text": {"max_output_tokens": 100}
  }'
```

## Error Handling

**Pitfall: Silent failures with no logs.** The middleware's `handle_responses` must have a `try/except` block that prints errors to `stderr` — otherwise Docker `docker logs` shows nothing on failure, making debugging nearly impossible.

**Required pattern:**
```python
async def handle_responses(request: web.Request) -> web.Response:
    try:
        body = await request.json()
        chat_req = app.middleware.responses_to_chat(body)
        # ... forward to upstream ...
        return web.json_response(responses_resp, status=resp.status)
    except Exception as e:
        import sys, traceback
        print(f"MIDDLEWARE ERROR: {e}", flush=True, file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        return web.json_response(
            {"error": {"message": str(e), "type": "middleware_error"}},
            status=500,
        )
```

Without this, a container with `docker logs` returning empty output means the handler silently swallowed the exception.

## Debugging "No Response" in OpenCode

When OpenCode sends a message but nothing returns, check this chain:

1. **OpenCode env:** `cat /proc/<opencode-pid>/environ | tr '\0' '\n' | grep OPENAI` — confirm `OPENAI_BASE_URL=http://localhost:8082/v1`
2. **Network connections:** `ss -tnp | grep <opencode-pid>` — confirm ESTAB to `127.0.0.1:8082`
3. **Middleware logs:** `docker logs --tail 50 responses-middleware` — check for errors
4. **LiteLLM logs:** `docker logs --tail 30 litellm` — check for forwarded requests
5. **Middleware health:** `curl -s http://localhost:8082/v1/health`

If middleware logs are **empty** but OpenCode has an established connection to port 8082, the handler is likely crashing silently → add `try/except` with stderr logging (see "Error Handling" above).

## OpenCode Integration

### Update `.bashrc` for OpenCode

OpenCode reads `OPENAI_BASE_URL` from the environment. To route through the middleware:

```bash
# In ~/.bashrc, replace ALL occurrences of port 4002 with 8082:
sed -i 's|http://localhost:4002/v1|http://localhost:8082/v1|g' ~/.bashrc
```

**Verify:** `source ~/.bashrc && echo $OPENAI_BASE_URL` → should print `http://localhost:8082/v1`

### OpenCode `--prompt` Behavior

OpenCode `--prompt "..."` spawns a TUI server process, NOT a one-shot CLI call. This means:
- It does **not** exit after a single response
- Piping output (`| head -80`, `| tee`) causes `SIGPIPE` (exit code 143)
- For programmatic testing, use `curl` against the middleware endpoint directly

### `opencode serve` — Headless Server

`opencode serve --port 9999` starts a headless web UI server. The API endpoints return HTML, not JSON — the real interaction is WebSocket-based. For testing the chain, direct `curl` against `:8082` is the cleanest approach.

### Legacy Proxy Superseded

The old systemd-deployed aiohttp proxy at `~/.venvs/opencode-proxy/proxy.py` has been superseded by the Docker middleware. After Docker middleware is verified working:

```bash
# Kill legacy proxy
kill $(pgrep -f opencode_proxy.py) 2>/dev/null
```
