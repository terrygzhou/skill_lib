# Chain Debugging Checklist — OpenCode → Proxy → vLLM

**Created:** 2026-06-04
**Purpose:** Systematic diagnostic protocol when the inference chain produces HTTP 400/500 errors, timeouts, or silent failures.

## The Chain

```
OpenCode (:9999) → Proxy (:8082) → vLLM (:8080)
```

1. **OpenCode serve** — runs on port 9999, proxies to `OPENAI_BASE_URL`
2. **Proxy (aiohttp/LiteLLM)** — translates model names + `/responses` API → `/v1/chat/completions`
3. **vLLM (Docker)** — actual inference engine on port 8080

## Diagnostic Flow

### Step 1: Is vLLM running?

```bash
# Check process
ps aux | grep -i vllm | grep -v grep

# Check Docker
docker ps --filter name=vllm

# Check port
ss -tlnp | grep 8080
```

**Expected:** Process or Docker container running, port 8080 in LISTEN.
**Actual (if down):** Nothing — this is the root cause of most HTTP 400/500 errors.

### Step 2: Is the proxy responding?

```bash
# List models (should work even if vLLM is down — hardcoded list)
curl -s http://localhost:8082/v1/models | head -30

# Try a completion (this is the real test)
curl -s http://localhost:8082/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"hello"}],"max_tokens":10}'
```

**Expected (everything healthy):** 200 with completion response.
**Expected (vLLM down):** 500 Internal Server Error ("Server got itself in trouble").
**Expected (model name mismatch):** 400 Bad Request.

### Step 3: Talk to vLLM directly (bypass proxy)

```bash
# Models endpoint
curl -s http://localhost:8080/v1/models

# Health check
curl -s http://localhost:8080/health

# Actual completion (requires vLLM running)
curl -s http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"Qwen3.6-27B-AWQ-INT4","messages":[{"role":"user","content":"hi"}],"max_tokens":10}'
```

**Expected (vLLM up):** Returns model list / health OK / completion.
**Expected (vLLM down):** Connection refused (port not listening) or empty response.

### Step 4: Check OpenAI-compatible services on other ports

Some non-vLLM services may occupy inference ports:

```bash
# List all listening TCP ports
ss -tlnp
```

**Known services on this system:**
| Port | Service | Note |
|---|---|---|
| 8080 | vLLM (Docker) | Inference engine |
| 8082 | OpenCode proxy | Model name + API translation |
| 8090 | SearXNG | Metasearch engine — NOT inference |
| 8010 | Glory EV website | Unrelated |
| 8888 | Node.js | Various (code-server, etc.) |

### Step 5: Check the proxy's upstream target

```bash
# Find the proxy script and check VLLM_HOST
grep -r "VLLM_HOST\|BASE_URL\|upstream" ~/.venvs/opencode-proxy/proxy.py 2>/dev/null
grep -r "VLLM_HOST\|BASE_URL\|upstream" ~/workspace/opencode_proxy.py 2>/dev/null
```

The proxy may be pointing to a stale port if the architecture changed (e.g. llama-swap was removed).

## Common Failure Modes

| Symptom | Likely Root Cause | Check |
|---|---|---|
| HTTP 400 "Non-retryable error" | vLLM down, or model name mismatch | Steps 1, 3 |
| HTTP 500 on POST, but /v1/models works | vLLM down — proxy can list models but not complete | Step 1 (vLLM process) |
| Connection refused on :8080 | vLLM Docker not started | `docker ps`, `docker compose up -d` |
| Connection refused on :8082 | Proxy not running | `systemctl status opencode-proxy` |
| Empty response / timeout | Reasoning tokens not forwarded; or vLLM overloaded | Check proxy streaming handler |
| OpenCode says "Not found, retrying" | No streaming progress visible during reasoning | Check `delta.reasoning` forwarding |
| Proxy returns 500 after architecture change | Upstream port changed (e.g. llama-swap removed) | Step 5 — verify proxy target |

## Quick Triage (30 seconds)

```bash
# 1. vLLM alive?
docker ps --filter name=vllm --format "{{.Names}} {{.Status}}"

# 2. Proxy alive?
curl -s -o /dev/null -w "%{http_code}" http://localhost:8082/v1/models

# 3. Direct vLLM health?
curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/health

# 4. Full chain live?
curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:8082/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"test"}],"max_tokens":5}'
```

Each returns HTTP status code. Expected: 200, 200, 200, 200. Anything else = that component is the problem.

## Context: vLLM Start / Stop

```bash
# Start
cd ~/vllm_launch/qwen3.6-27b && docker compose up -d

# Stop
cd ~/vllm_launch/qwen3.6-27b && docker compose down

# Status
docker ps --filter name=vllm

# Logs
docker logs --tail 50 vllm
```
