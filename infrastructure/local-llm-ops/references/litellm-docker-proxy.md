# LiteLLM Docker Proxy — Architecture & Setup

**Current stack architecture (Docker LiteLLM + Middleware):**
```
OpenCode → responses-middleware Docker (:8082) → LiteLLM Docker (:4002) → vLLM (:8080)
```

**⚠️ LiteLLM v1.82 native Responses API limitation:**
- `openai_responses_api: true` + `custom_openai_endpoints: [/v1/responses]` enables **single-turn** `/v1/responses` (simple text → text)
- **Multi-turn with tool calls FAILS** (213-219 validation errors) — LiteLLM's translation of tool output items is incomplete
- The `vllm/` prefix loads a local vLLM engine inside the container (requires `pip install vllm` + GPU)

**Fix: Dedicated middleware container** — `responses_middleware.py` (aiohttp)
- Accepts `/v1/responses` from OpenCode
- Translates full conversation history (including multi-turn tool outputs) → Chat Completions
- Forwards to LiteLLM `/v1/chat/completions`, translates response back to Responses format
- Runs as separate Docker container on port 8082

**⚠️ Legacy proxy cleanup:** Kill legacy aiohttp proxy if running on port 8082.
**⚠️ DNS:** Both containers need `extra_hosts` with `host.docker.internal` → host IP.
**⚠️ Container networking:** Middleware reaches LiteLLM via `http://litellm:4000` (Docker DNS), not `localhost`.

See `references/litellm-docker-proxy.md` for full docker-compose.yml, config.yaml, and management commands.

## docker-compose.yml

```yaml
services:
  litellm:
    image: ghcr.io/berriai/litellm:latest-stable
    container_name: litellm
    restart: unless-stopped
    extra_hosts:
      - "host.docker.internal:<HOST_IP>"
    ports:
      - "4002:4000"
    volumes:
      - ./config.yaml:/app/config.yaml
    command: ["--config", "/app/config.yaml"]
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:4000/health"]
      interval: 15s
      timeout: 5s
      retries: 3
  responses-middleware:
    image: python:3.12-slim
    container_name: responses-middleware
    restart: unless-stopped
    extra_hosts:
      - "host.docker.internal:<HOST_IP>"
    ports:
      - "8082:8082"
    volumes:
      - ./responses_middleware.py:/app/responses_middleware.py
    command: >
      bash -c "pip install --no-cache-dir aiohttp &&
                  python /app/responses_middleware.py --port 8082 --upstream http://litellm:4000"
    depends_on:
      - litellm
```

## config.yaml

```yaml
model_list:
  - model_name: "gpt-4o"
    litellm_params:
      model: "openai/Qwen3.6-27B"
      api_base: "http://host.docker.internal:8080/v1"
      api_key: "dummy-key"
```

Note: `openai_responses_api: true` can be omitted since middleware handles `/v1/responses` translation.

## OpenCode Configuration

Set `OPENAI_BASE_URL=http://localhost:8082/v1` and model name `gpt-4o`. The middleware container accepts `/v1/responses`, translates to Chat Completions, routes through LiteLLM (model aliasing), and forwards to vLLM.

## Pitfalls

### DNS Resolution Failure
Without `extra_hosts`, the `python:3.12-slim` container fails during `pip install` with `Temporary failure in name resolution`. Map `host.docker.internal` to your host IP.

### Legacy Proxy Port Conflict
If a legacy aiohttp proxy was running on port 8082, kill it: `kill <PID>` before starting the middleware container.

### Container Internal DNS
The middleware reaches LiteLLM via Docker internal name `http://litellm:4000`, NOT `localhost:4002`.

### LiteLLM `openai_responses_api` Limitation
Works for single-turn (user → assistant text exchange). Fails for multi-turn with tool calls due to incomplete tool output translation.

### LiteLLM `vllm/` Prefix
Attempts to load a local vLLM engine inside the container — requires GPU and `pip install vllm`. For routing to an external vLLM instance, use `model: "openai/<model_name>"` with `api_base`.

## Management Commands

| Task | Command |
|---|---|
| Start | `cd ~/workspace/litellm && docker compose up -d` |
| Stop | `cd ~/workspace/litellm && docker compose down` |
| Restart | `cd ~/workspace/litellm && docker compose restart` |
| Status | `docker ps --filter name=litellm && docker ps --filter name=responses-middleware` |
| LiteLLM logs | `docker logs litellm` |
| Middleware logs | `docker logs responses-middleware` |

## LiteLLM Version Notes (v1.82+)

- `openai_responses_api: true` flag enables `/v1/responses` endpoint (single-turn only)
- `custom_openai_endpoints: [/v1/responses]` adds the Responses endpoint
- Model aliasing via `model_list` allows mapping `gpt-4o` → `openai/Qwen3.6-27B`
- **LiteLLM is battle-tested** for model aliasing, multi-provider routing, and centralized API gateway
- The `vllm/` model prefix loads a local vLLM engine inside the container (requires `pip install vllm`)
