# OpenCode Proxy — Local LLM via Model Name Translation

**Created**: 2026-06-02
**Purpose**: Route OpenCode requests to local vLLM by translating model names and API formats

## Problem

OpenCode validates model names against a built-in list (gpt-4o, gpt-5, etc.). Setting `OPENAI_BASE_URL` alone is insufficient — the tool rejects unknown model names. Additionally, OpenCode v1.15+ uses OpenAI's `/responses` API which vLLM doesn't support.

## Solution: aiohttp Proxy

A Python proxy on port 8082 that:
1. Rewrites model names (`gpt-4o` → `Qwen3.6-27B-AWQ-INT4`)
2. Translates `/responses` API → `/v1/chat/completions` API
3. Forwards to vLLM on port 8080
4. Streams responses back to OpenCode

## Architecture

```
OpenCode → localhost:8082 (proxy) → localhost:8080 (vLLM Docker)
```

The proxy rewrites model names and translates `/responses` API → `/v1/chat/completions`, forwarding directly to vLLM.

**llama-swap removed (2026-06-02):** For single-model setups, llama-swap adds an unnecessary Docker hop. The proxy points directly to vLLM on port 8080. See Section 10 of the main skill for when llama-swap IS useful (multi-model hot-swapping).

## Key Implementation Details

### `/responses` API Translation

OpenCode v1.15.13 sends `POST /responses` with:
- `input`: array of messages (same format as Chat Completions `messages`)
- `model`: e.g. "gpt-4o"
- `max_tokens`, `temperature`, etc.

The proxy translates this to `/v1/chat/completions` format:

```python
# Strip 'text/' prefix from role values (Responses API quirk)
cleaned_input = []
for msg in req.get('input', []):
    role = msg.get('role', '').removeprefix('text/')
    cleaned_input.append({
        'role': role,
        'content': msg.get('content', ''),
        'type': msg.get('type', 'message')
    })

chat_payload = {
    'model': MODEL_MAP.get(req.get('model', 'gpt-4o'), req.get('model', 'gpt-4o')),
    'messages': cleaned_input,
}
```

### Response Translation

Chat Completions response → Responses format:

```python
resp = {
    'type': 'response',
    'id': f'resp_{uuid4().hex[:24]}',
    'output': [
        {
            'type': 'message',
            'role': 'assistant',
            'content': choices[0].get('message', {}).get('content', '')
        }
    ],
    'usage': {
        'input_tokens': usage.get('prompt_tokens', 0),
        'output_tokens': usage.get('completion_tokens', 0),
        'total_tokens': usage.get('total_tokens', 0)
    }
}
```

### Streaming (SSE)

For streaming responses, the proxy converts Chat Completions SSE events to Responses SSE format:

```python
# Chat Completions SSE: {"choices": [{"delta": {"content": "text"}}]}
# Responses SSE: {"output": [{"type": "message", "content": "text"}]}
```

### Model Mapping

```python
MODEL_MAP = {
    "gpt-4o": "Qwen3.6-27B-AWQ-INT4",
    "gpt-5": "Qwen3.6-27B-AWQ-INT4",
}
```

## Deployment

### Systemd Service

```ini
[Unit]
Description=OpenCode Proxy (model name translation + API format translation)
After=network.target

[Service]
Type=simple
User=terry
WorkingDirectory=/home/terry/workspace
ExecStart=/home/terry/.local/bin/python3 /home/terry/workspace/opencode_proxy.py
Restart=on-failure
RestartSec=3
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

Commands:
```bash
sudo systemctl daemon-reload
sudo systemctl enable opencode-proxy.service
sudo systemctl restart opencode-proxy.service
systemctl status opencode-proxy.service --no-pager -l
```

### OpenCode Configuration

Set environment variable:
```bash
export OPENAI_BASE_URL=http://localhost:8082
```

Then use any model name from OpenCode's built-in list (e.g., `gpt-4o`).

### Proxy Target

```python
# proxy.py — line 19
VLLM_HOST = "http://localhost:8080"  # Direct to vLLM (llama-swap removed)
```

## Testing

```bash
# Test /v1/chat/completions through proxy to vLLM
curl -s http://localhost:8082/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"test"}],"max_tokens":10}'

# Test /responses through proxy to vLLM
curl -s http://localhost:8082/responses \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o","input":[{"role":"user","content":"test"}],"max_tokens":10}'

# Test vLLM directly (bypass proxy)
curl -s http://localhost:8080/v1/models | python3 -m json.tool

# Test with reasoning model — needs max_tokens ≥ 4096 for complete `` block
curl -s http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"Qwen3.6-27B-AWQ-INT4","messages":[{"role":"user","content":"Say hello"}],"max_tokens":4096}'
```

## Troubleshooting

### "Not found: {retrying in X seconds}" from OpenCode

This means OpenCode received no content before timing out. Root cause: the proxy was not forwarding reasoning tokens.

**vLLM sends reasoning tokens in `delta.reasoning` (NOT `delta.reasoning_content`).** If the proxy silently drops reasoning-only deltas, OpenCode sees no streaming output for several seconds (while the model fills the `` block) and times out.

**Fix:** Forward reasoning tokens as content deltas in the streaming handler:

```python
content = delta.get("content") or ""
reasoning = delta.get("reasoning_content") or delta.get("reasoning") or ""
text = content or reasoning  # Forward reasoning so client sees progress
```

### Empty Content (`content: null`) with Short `max_tokens`

With `max_tokens < 4096`, the model hits `finish: length` inside the `` block. The response is truncated before producing visible content.

**Fix:** Proxy default `max_tokens` should be **4096** for reasoning models. Set in the proxy:
```python
chat_req = {
    "max_tokens": data.get("max_output_tokens") or 4096,  # was 1024
}
```

### OPENAI_BASE_URL Conflicts

Having multiple `export OPENAI_BASE_URL=...` lines in `.bashrc` causes the LAST one to win. If an old value (e.g., direct to `:8080`) exists before the proxy value (`:8082`), old shell sessions will bypass the proxy.

**Check:**
```bash
grep -n "OPENAI_BASE_URL" ~/.bashrc    # Should show only :8082
echo $OPENAI_BASE_URL                   # Should match :8082
```

**Fix:** Consolidate to a single `export OPENAI_BASE_URL=http://localhost:8082` in `.bashrc`. Run `source ~/.bashrc` or open a new terminal.

## File Locations

- Proxy script: `~/.venvs/opencode-proxy/proxy.py`
- Systemd service: `opencode-proxy.service` (user-level)
- Proxy port: 8082
- vLLM target: localhost:8080
- llama-swap config (retired): `~/workspace/llama-swap/config.yaml`
